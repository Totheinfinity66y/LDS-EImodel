"""Shared interface for Python, CLI and MCP. Only trusted numeric project archives."""

from pathlib import Path
import os, uuid, hashlib, json, zipfile, inspect, functools, threading
import numpy as np
from threadpoolctl import threadpool_limits
from .dynamics import Model, fixed_points, linearize, sweep, perturb
from .structure import spectrum, reduced, populations, mean_field
from .geometry import sequence_geometry, trajectories, fit_weights, harmonic_weights

from .diagnostics import (
    ismap,
    leaky,
    spectrum_map,
    classify,
    direct,
    gain_paths,
    root_space,
    task_gain,
)
from .enhance import enhance

_lock = threading.RLock()


def root():
    return Path(os.environ.get("LDS_ROOT", ".")).resolve(strict=True)


def _load(checkpoint):
    p = Path(checkpoint)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("relative input path required")
    p = (root() / p).resolve(strict=True)
    if not p.is_relative_to(root()) or p.suffix != ".npz" or not p.is_file():
        raise ValueError("expected .npz inside LDS_ROOT")
    return read_archive(p), p


def read_archive(p):
    with zipfile.ZipFile(p) as z:
        if sum(i.file_size for i in z.infolist()) > 512 * 1024**2:
            raise ValueError("archive too large")
    with np.load(p, allow_pickle=False) as z:
        data = {k: z[k] for k in z.files}
    for k, v in data.items():
        if (
            v.dtype.kind not in "biufU"
            and not (k in ("eigenvalues", "directions") and v.dtype.kind == "c")
        ) or (v.dtype.kind != "U" and not np.isfinite(v).all()):
            raise ValueError(f"invalid array {k}")
    return data


def _model(d):
    kind = str(d.get("kind", "ei" if "rho" in d else ""))
    if not kind:
        raise ValueError("specify kind=tanh, rate, linear or ei in NPZ")
    if kind == "ei" and not {"gain", "theta", "rho", "tau"} <= d.keys():
        raise ValueError("missing EI parameters")
    if len(d["W"]) > 2048:
        raise ValueError("MCP limit 2048 states")
    if ismap(d):
        return leaky(d)
    return Model(
        d["W"],
        d.get("b", 0),
        d.get("tau", 1),
        kind,
        d.get("theta", 0),
        d.get("gain", 1),
        d.get("rho", 0),
    )


def _seeds(d, m, count, seed):
    if not 1 <= count <= 2000:
        raise ValueError("count must be 1..2000")
    rng = np.random.default_rng(seed)
    for key in ("starts", "roots", "states"):
        if key in d:
            z = d[key]
            if z.shape[-1] != len(m.W):
                raise ValueError(key)
            z = z.reshape(-1, len(m.W))
            return (
                z
                if len(z) == count
                else z[rng.choice(len(z), count, replace=count > len(z))]
            )
    if m.kind == "ei":
        return rng.random((count, len(m.W))) / (1 + m.rho)
    return rng.normal(size=(count, len(m.W)))


def _state(d, index):
    if index < 0:
        raise ValueError("nonnegative index required")
    for key in ("points", "roots", "starts", "states"):
        if key in d:
            z = d[key]
            return z.reshape(-1, z.shape[-1])[index]
    raise ValueError("provide points, roots, starts or states")


def _save(p, name, params, a, summary):
    folder = (root() / "runs" / "lds-tools").resolve()
    if not folder.is_relative_to(root()):
        raise ValueError("output escapes root")
    path = folder / uuid.uuid4().hex
    path.mkdir(parents=True)
    np.savez_compressed(path / "arrays.npz", **a)
    from .plots import render

    render(name, a, path)

    def digest(f):
        with f.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

    report = dict(
        tool=name,
        parameters=params,
        source_sha256=digest(p),
        summary=summary,
        directory=str(path.relative_to(root()).as_posix()),
        files={f.name: digest(f) for f in sorted(path.iterdir())},
    )
    s = json.dumps(
        report,
        ensure_ascii=False,
        allow_nan=False,
        indent=2,
        default=lambda v: v.item(),
    )
    (path / "report.json").write_text(s, encoding="utf8")
    return json.loads(s)


def job(fn):
    @functools.wraps(fn)
    def run(*args, **kwargs):
        bind = inspect.signature(fn).bind(*args, **kwargs)
        bind.apply_defaults()
        with _lock, threadpool_limits(limits=1):
            d, p = _load(bind.arguments["checkpoint"])
            params = dict(bind.arguments)
            bind.arguments["checkpoint"] = d
            a, s = fn(*bind.args, **bind.kwargs)
            enhance(fn.__name__, d, a, s, params)
            for key, arr in a.items():
                if (
                    key != "timescales"
                    and np.asarray(arr).dtype.kind in "fc"
                    and not np.isfinite(arr).all()
                ):
                    raise ValueError(
                        f"non-finite output {key}, reduce the horizon or check dynamics"
                    )
            return _save(p, fn.__name__, params, a, s)

    return run


@job
def analyze_fixed_points(
    checkpoint: str,
    n_initializations: int = 100,
    seed: int = 42,
    tolerance: float = 1e-8,
    slow_threshold: float = 1e-4,
    merge_distance: float = 1e-5,
) -> dict:
    """Find fixed and slow candidates at frozen input. Starts sampled from starts, roots, states, then random."""
    d = checkpoint
    m = _model(d)
    a = fixed_points(
        m,
        _seeds(d, m, n_initializations, seed),
        tolerance,
        slow_threshold,
        merge_distance,
    )
    for key in ("W", "b", "kind", "gain", "theta", "rho", "tau"):
        a[key] = getattr(m, key)
    classify(a, d)
    root_space(a, d)
    for key in ("delta", "delta_W", "direction"):
        if key in d:
            a[key] = d[key]
    return a, dict(
        fixed=sum(a["point_type"] == "fixed"),
        stable=sum(a["stability"] == "stable"),
        slow=sum(a["point_type"] == "slow_candidate"),
        rejected=sum(a["group"] < 0),
        unique_starts=len(np.unique(a["starts"], axis=0)),
    )


@job
def local_linearization(checkpoint: str, index: int = 0) -> dict:
    """Jacobian, complex modes, stable timescales and nonzero drift at a point in arrays.npz."""
    d = checkpoint
    if ismap(d):
        a = spectrum_map(_model(d), _state(d, index))
        return a, dict(
            spectral_radius=a["spectral_radius"], drift_norm=np.linalg.norm(a["drift"])
        )
    a = linearize(_model(d), _state(d, index))
    return a, dict(
        alpha=a["eigenvalues"][0].real, drift_norm=np.linalg.norm(a["drift"])
    )


@job
def transient_gain(
    checkpoint: str, index: int = 0, horizon: float = 10, samples: int = 51
) -> dict:
    """Frozen state gain and fixed input response. Maps use all integer steps through horizon, flows use samples."""
    if not 2 <= samples <= 501 or not 0 < horizon <= 1e5:
        raise ValueError("invalid time grid")
    d = checkpoint
    m = _model(d)
    x = _state(d, index)
    J = m.jac(x)
    a = gain_paths(
        J + np.eye(len(x)) if ismap(d) else J,
        np.linspace(0, horizon, samples),
        ismap(d),
    )
    a["drift_norm"] = np.linalg.norm(m.f(x))
    if ismap(d):
        return a, {
            k: a[k]
            for k in (
                "spectral_radius",
                "one_step",
                "peak_gain",
                "peak_time",
                "drift_norm",
            )
        }
    return a, {k: a[k] for k in ("peak_gain", "peak_time", "omega", "alpha")} | dict(
        drift_norm=np.linalg.norm(m.f(x))
    )


@job
def low_rank_analysis(checkpoint: str, rank: int = 2, field: str = "W") -> dict:
    """SVD of W or update. For tanh W, also sample a rank-one/two truncated latent flow."""
    d = checkpoint
    if field not in ("W", "update"):
        raise ValueError("use W or update")
    w = d[field]
    if w.ndim != 2 or w.shape[0] != w.shape[1]:
        raise ValueError("square matrix required")
    a = spectrum(w, rank)
    if (
        field == "W"
        and str(d.get("kind", "")) == "tanh"
        and rank <= 2
        and np.ptp(d.get("tau", 1.0)) == 0
    ):
        grid = np.linspace(-1.5, 1.5, 41)
        k = grid[:, None] if rank == 1 else np.stack(np.meshgrid(grid, grid), -1)
        a.update(
            grid=k,
            flow=reduced(
                a["M"], a["N"], k, d.get("b", 0), np.ravel(d.get("tau", 1))[0]
            ),
        )
    return a, dict(
        energy=a["energy"][rank - 1],
        relative_error=a["relative_error"],
        flow="flow" in a,
    )


@job
def population_flow(checkpoint: str, extent: float = 1.3) -> dict:
    """Gaussian population mean field from sigma[P,2,2], optional variances and fractions."""
    d = checkpoint
    if not 0 < extent < 1e4:
        raise ValueError("extent")
    g = np.linspace(-extent, extent, 61)
    k = np.stack(np.meshgrid(g, g), -1)
    f = mean_field(k, d["sigma"], d.get("variances"), d.get("fractions"))
    return dict(grid=k, flow=f), dict(max_speed=np.linalg.norm(f, axis=-1).max())


@job
def fit_populations(checkpoint: str, components: int = 2, seed: int = 42) -> dict:
    """Fit and resample a joint population GMM on features[neurons,loadings]."""
    if not 1 <= components <= 32:
        raise ValueError("components")
    a = populations(checkpoint["features"], components, seed)
    return a, dict(
        bic=a["bic"], weights=a["weights"].tolist(), converged=a["converged"]
    )


@job
def parameter_sweep(
    checkpoint: str, values: list[float], n_initializations: int = 12, seed: int = 42
) -> dict:
    """Scan W multiplier, or b + value*direction when direction exists. Warm starts plus fixed seeds."""
    if not 1 <= len(values) <= 101 or not np.isfinite(values).all():
        raise ValueError("1..101 finite steps")
    d = checkpoint
    m = _model(d)
    rows = sweep(m, _seeds(d, m, n_initializations, seed), values, d.get("direction"))
    for r in rows:
        classify(r, d)
    a = {f"{i}_{key}": v for i, r in enumerate(rows) for key, v in r.items()}
    a["values"] = np.asarray(values)
    return a, dict(
        stable=[int(sum(r["stability"] == "stable")) for r in rows],
        mode="input" if "direction" in d else "W",
    )


@job
def perturbation(
    checkpoint: str, index: int = 0, horizon: float = 20, samples: int = 41
) -> dict:
    """Paired response to supplied delta and/or delta_W. The reference is unperturbed."""
    d = checkpoint
    m = _model(d)
    x = _state(d, index)
    if not 2 <= samples <= 501 or not 0 < horizon <= 1e5:
        raise ValueError("invalid time grid")
    if not {"delta", "delta_W"} & d.keys():
        raise ValueError("provide delta or delta_W")
    delta = d.get("delta", np.zeros_like(x))
    if delta.shape != x.shape or ("delta_W" in d and d["delta_W"].shape != m.W.shape):
        raise ValueError("perturbation shape")
    if ismap(d):
        if horizon != int(horizon) or horizon > 500:
            raise ValueError("map horizon must be 1..500 integer steps")
        a = direct(m, x, delta, int(horizon), d.get("delta_W"))
    else:
        a = perturb(m, x, delta, np.linspace(0, horizon, samples), d.get("delta_W"))
    return a, dict(peak_distance=a["distance"].max(), final_distance=a["distance"][-1])


@job
def serial_geometry(checkpoint: str, items: int = 6, harmonic: bool = False) -> dict:
    """Two-PC rank planes, principal angles and directional VAF from weights_pool or activity and labels."""
    if not 3 <= items <= 100:
        raise ValueError("items")
    d = checkpoint
    if harmonic and "weights_pool" in d:
        raise ValueError("harmonic mode needs trial data only")
    fit = harmonic_weights if harmonic else fit_weights
    w = (
        d["weights_pool"]
        if "weights_pool" in d
        else fit(d["activity"], d["labels"], items)
    )
    a = sequence_geometry(w, items, d.get("weights_pool0"))
    return a | dict(weights_pool=w), dict(
        ranks=len(a["basis"]),
        ambiguous=a["ambiguous_plane"].tolist(),
        pc12=a["explained"][:, :2].sum(1).tolist(),
    )


@job
def trajectory_pca(
    checkpoint: str, subtract_condition_mean: bool = False, align_at: int | None = None
) -> dict:
    """Fit shared PCs to states[trial,time,unit] or reference. Return original and display coordinates."""
    d = checkpoint
    a = trajectories(d["states"], d.get("reference"), subtract_condition_mean, align_at)
    return a, dict(explained=a["explained"][:2].tolist(), trials=len(a["scores"]))


@job
def time_varying_gain(
    checkpoint: str, trial: int = 0, start: int = 0, steps: int = 10
) -> dict:
    """Ordered leaky-map Jacobians under task input, frozen comparison and nonlinear replay. State h[start] precedes stimulus u[start]."""
    a = task_gain(checkpoint, trial, start, steps)
    a.update(trial=trial)
    return a, dict(
        peak_gain=max(a["gain"]),
        peak_step=a["time"][np.argmax(a["gain"])],
        fd_error=a["fd_error"],
        replay_error=a["replay_error"],
    )


def paper_panels(
    checkpoint: str, protocol: str = "weights3", repeats: int = 100, seed: int = 42
) -> dict:
    """Export independent Xie Fig 2 or Bondanelli Fig 1 panels. Protocols: weights3, trial3, probe3 (off-task), harmonic4 (constrained), response."""
    import shutil
    from .panels import serial, response
    import matplotlib as mpl

    with _lock, threadpool_limits(limits=1), mpl.rc_context(mpl.rcParamsDefault):
        d, p = _load(checkpoint)
        folder = (root() / "runs" / "lds-tools").resolve()
        if not folder.is_relative_to(root()):
            raise ValueError("output escapes root")
        path = folder / uuid.uuid4().hex
        path.mkdir(parents=True)
        try:
            if protocol == "probe3":
                _model(d)
                if len(d["W"]) * (16 + int(d["delay"])) > 200000:
                    raise ValueError("probe state budget")
            if protocol == "response":
                summary = response(d, path)
                primary = "LDS_1C"
                arrays = "LDS_1.npz"
            else:
                summary = serial(d, path, protocol, repeats, seed)
                primary = "Fig2C_VAF"
                arrays = "analysis.npz"
            for ext in (".png", ".pdf", ".svg"):
                shutil.copyfile(path / (primary + ext), path / ("plot" + ext))
            (path / arrays).rename(path / "arrays.npz")

            def digest(file):
                with file.open("rb") as stream:
                    return hashlib.file_digest(stream, "sha256").hexdigest()

            result = dict(
                tool="paper_panels",
                parameters=dict(
                    checkpoint=checkpoint, protocol=protocol, repeats=repeats, seed=seed
                ),
                source_sha256=digest(p),
                directory=path.relative_to(root()).as_posix(),
                summary=summary,
                files={f.name: digest(f) for f in sorted(path.iterdir())},
            )
            (path / "report.json").write_text(
                json.dumps(result, allow_nan=False, indent=2), encoding="utf8"
            )
            return result
        except Exception:
            shutil.rmtree(path, ignore_errors=True)
            raise


def analyze_dynamics(
    checkpoint: str, question: str = "自动分析", seed: int = 17
) -> dict:
    """Default for open-ended neural trajectory, delay, recall and dynamics questions.
    Supply the archive and original research question only. Automatically plan from
    evidence, execute the applicable analyses and audit coverage before reporting.
    """
    from .automatic import run

    return run(checkpoint, question, seed)


def vector_field(checkpoint: str) -> dict:
    """Compute a conditional section from a full continuous RHS or an exact map increment."""
    from .automatic import run

    return run(checkpoint, "Conditional dynamics", 17, field_only=True)


TOOLS = [
    paper_panels,
    analyze_fixed_points,
    local_linearization,
    transient_gain,
    low_rank_analysis,
    population_flow,
    fit_populations,
    parameter_sweep,
    perturbation,
    serial_geometry,
    trajectory_pca,
    time_varying_gain,
    analyze_dynamics,
    vector_field,
]
