"""Data-aware measurements. No fitting to reference pixels."""

import numpy as np
from .diagnostics import ismap, phase_slice
from .structure import mean_field
from scipy.optimize import root
from scipy.special import softmax


def equilibria(fun, extent):
    points = []
    tags = []
    res = []
    for u in np.linspace(-extent, extent, 9):
        for v in np.linspace(-extent, extent, 9):
            r = root(fun, [u, v])
            p = r.x
            if (
                not np.isfinite(p).all()
                or np.max(abs(p)) > extent
                or np.linalg.norm(r.fun) > 1e-8
            ):
                continue
            if any(np.linalg.norm(q - p) < 1e-5 for q in points):
                continue
            J = np.column_stack(
                [(fun(p + e) - fun(p - e)) / 2e-5 for e in 1e-5 * np.eye(2)]
            )
            eig = np.linalg.eigvals(J).real
            tag = (
                "marginal"
                if min(abs(eig)) < 1.0e-6
                else "stable"
                if max(eig) < 0
                else "source"
                if min(eig) > 0
                else "saddle"
            )
            points.append(p)
            tags.append(tag)
            res.append(np.linalg.norm(r.fun))
    return dict(
        roots2d=np.array(points).reshape(-1, 2),
        tags=np.array(tags, dtype="U10"),
        speed_at_roots=np.array(res),
    )


def compare_fields(d, a, s):
    fun = lambda k: mean_field(k, d["sigma"], d.get("variances"), d.get("fractions"))
    extent = a["grid"].max()
    a.update(equilibria(fun, extent), sigma=d["sigma"])
    s.update(
        isolated_candidates=int(sum(a["tags"] != "marginal")),
        marginal_samples=int(sum(a["tags"] == "marginal")),
    )
    if {"m", "n"} <= d.keys():
        m, n = d["m"], d["n"]
        if (
            m.shape != n.shape
            or m.shape[1] != 2
            or not np.allclose(n.T @ m / len(m), d["sigma"])
        ):
            raise ValueError("finite and mean-field overlap mismatch")

        def finite(k):
            return -k + np.tanh(k @ m.T) @ n / len(m)

        a["finite"] = finite(a["grid"])
        a.update({"finite_" + k: v for k, v in equilibria(finite, extent).items()})
        s.update(
            relative_field_difference=np.linalg.norm(a["finite"] - a["flow"])
            / max(np.linalg.norm(a["finite"]), 1e-15)
        )
    if "surrogate" in d:
        a["surrogate"] = d["surrogate"]


def replay(d, F, delay):
    """Apply original strict windows to a joint loading draw. LDS v0.4 only."""
    r = int(d["rank"])
    M = F[:, :r]
    N = F[:, r : 2 * r]
    U = F[:, 2 * r : 2 * r + 17]
    b = F[:, 2 * r + 17]
    O = F[:, 2 * r + 18 :]
    x = d["stimuli"]
    labels = d["lds"]
    y = d["target"]
    g = 15 + delay
    old = 15 + int(d["delay"])
    if (
        x.shape[-1] != 17
        or O.shape[1] != 17
        or np.any(x[:, 15:old] != 0)
        or np.any(y[:, 15:old] != 6)
    ):
        raise ValueError("unsupported LDS trial layout")
    X = np.concatenate([x[:, :15], np.zeros((len(x), delay, 17)), x[:, old:]], 1)
    Y = np.concatenate([y[:, :15], np.full((len(y), delay), 6), y[:, old:]], 1)
    h = np.zeros((len(X), len(F)))
    out = []
    for u in X.transpose(1, 0, 2):
        h = h + float(d["alpha"]) * (np.tanh((h @ N) @ M.T / len(F) + b + u @ U.T) - h)
        out.append(h @ O + d["o"])
    o = np.stack(out, 1)
    ok = np.ones(len(X), bool)
    if str(d["mode"]) != "D":
        for j, (l, k) in enumerate([(0, 6), (6, 8), (8, 10)]):
            ok &= (o[:, g - 4 : g, l:k].argmax(-1) == labels[:, j, None]).all(1)
    if str(d["mode"]) != "C":
        p = softmax(o[:, :, 10:], -1)
        m = p.max(-1)
        ok &= (
            (p.argmax(-1) == Y)
            & (
                (Y == 6)
                | ((m > 0.5) & (m - np.partition(p, -2, axis=-1)[:, :, -2] > 0.1))
            )
        ).all(1)
    return ok, o


def behavior(d, a, s, seed):
    a.update(features=d["features"])
    if (
        not ismap(d)
        or not {
            "features",
            "rank",
            "stimuli",
            "lds",
            "target",
            "delay",
            "outputs",
            "mode",
            "o",
        }
        <= d.keys()
    ):
        return
    if str(d["mode"]) not in ("C", "D", "I"):
        return
    rng = np.random.default_rng(seed)
    F = d["features"]
    grid = np.unique([6, 8, 12, 16, 24, 36, int(d["delay"])])
    intact, o = replay(d, F, int(d["delay"]))
    err = np.max(abs(o - d["outputs"]))
    if err > 1e-6:
        raise ValueError("joint loading reconstruction does not replay outputs")
    draws = [F, F[rng.permutation(len(F))], a["resampled"]]
    for i in range(11):
        indices = rng.choice(len(a["weights"]), len(F), p=a["weights"])
        f = np.empty_like(F)
        for j, w in enumerate(a["weights"]):
            f[indices == j] = rng.multivariate_normal(
                a["means"][j], a["covariances"][j], sum(indices == j)
            )
        draws.append(f)
    results = np.stack([[replay(d, f, delay)[0] for delay in grid] for f in draws])
    if not np.array_equal(results[0], results[1]):
        raise ValueError("relabeling failed")
    a.update(
        delays=grid,
        strict_mask=results,
        strict_fraction=results.mean(-1),
        rank=int(d["rank"]),
        draws=np.array(draws[2:]),
    )
    s.update(
        replay_max_error=err,
        delays=grid.tolist(),
        strict=results[0].sum(1).tolist(),
        permutation_equal=True,
        draws=12,
        resampled_mean=results[2:].mean((0, 2)).tolist(),
        trials=len(intact),
    )


def geometry(d, a, s, harmonic, items):
    a["harmonic"] = harmonic
    s.update(
        method="first harmonic"
        if harmonic
        else "provided weights"
        if "weights_pool" in d
        else "OLS",
        split_halves="within" in a,
    )
    if "weights_pool" in d:
        return
    y = d["labels"]
    x = d["activity"]
    Z = np.eye(items)[y].reshape(len(x), -1)
    s.update(
        design_rank=int(np.linalg.matrix_rank(Z - Z.mean(0))),
        required=y.shape[1] * (items - 1),
    )
    if not all(len(np.unique(c)) == items for c in y.T):
        return
    raw = np.array([[x[c == k].mean(0) - x.mean(0) for k in range(items)] for c in y.T])
    a["observed"] = raw @ a["basis"]
    a["centroids"] = raw
    s["centroid_rms"] = np.sqrt(np.mean(raw**2))
    s["by_rank_rms"] = np.sqrt(np.mean(raw**2, axis=(1, 2))).tolist()
    u, v, _ = np.linalg.svd(raw, full_matrices=False)
    a["empirical"] = u[:, :, :2] * v[:, None, :2]
    a["empirical_energy"] = v**2 / np.maximum(1.0e-16, (v**2).sum(1, keepdims=True))
    a["empirical_tie"] = (
        (v[:, 1] <= 1.0e-9 * v[:, 0]) | ((v[:, 1] - v[:, 2]) <= 1.0e-7 * v[:, 0])
        if v.shape[1] > 2
        else v[:, 1] <= 1.0e-9 * v[:, 0]
    )
    s["empirical_tie"] = a["empirical_tie"].tolist()
    projected = np.linalg.norm(a["observed"], axis=(1, 2)) ** 2
    total = np.linalg.norm(raw, axis=(1, 2)) ** 2
    a["observed_fraction"] = projected / np.maximum(total, 1.0e-16)
    s.update(centroid_fraction=a["observed_fraction"].tolist())


def enhance(name, d, a, s, params):
    if name == "analyze_fixed_points" and "visual_groups" in a:
        s.update(
            pc12_groups_4dp=a["visual_groups"],
            unstable_rollouts=len(a.get("unstable_paths", [])),
        )
    if name == "perturbation" and "affine" in a:
        from .api import _model, _state
        from scipy.linalg import expm

        m = _model(d)
        J = m.jac(_state(d, params["index"]))
        G = J + np.eye(len(J)) if ismap(d) else expm((a["time"][1] - a["time"][0]) * J)
        response = [d["delta"]]
        for _ in a["time"][1:]:
            response.append(G @ response[-1])
        a["linear_delta"] = np.stack(response)
        s.update(
            max_linear_error=np.linalg.norm(
                a["perturbed"] - a["control"] - a["linear_delta"], axis=1
            ).max()
        )
    if name == "population_flow":
        compare_fields(d, a, s)
    if name == "fit_populations":
        behavior(d, a, s, params["seed"])
    if name == "serial_geometry":
        geometry(d, a, s, params["harmonic"], params["items"])
    if name == "trajectory_pca":
        for k in ("time", "go", "labels", "events", "mode", "condition_count"):
            if k in d:
                a[k] = d[k]
        if "events" in a and (
            a["events"].ndim != 2
            or len(a["events"]) != len(a["display"])
            or a["events"].dtype.kind not in "iu"
            or np.max(a["events"]) >= a["display"].shape[1]
        ):
            raise ValueError("event indices")
        a["aligned"] = params["align_at"] is not None
        a["demeaned"] = params["subtract_condition_mean"]
        if "time" in a and (
            a["time"].shape != (a["display"].shape[1],)
            or np.any(np.diff(a["time"]) <= 0)
        ):
            raise ValueError("time axis")
    if name == "low_rank_analysis":
        a.update(field=params["field"])
        if params["field"] == "W" and ismap(d) and "states" in d:
            from .diagnostics import leaky

            a.update(phase_slice(leaky(d), d))
            s.update(offplane=a["offplane"], section=True)
    if name == "parameter_sweep":
        a["mode"] = s["mode"]
        W = d["W"]
        a["axis"] = np.linalg.svd(W, full_matrices=False)[0][:, 0]
        a["discrete"] = ismap(d)
    if "name" in d:
        a["name"] = d["name"]
    if "delay" in d:
        a["delay"] = d["delay"]
