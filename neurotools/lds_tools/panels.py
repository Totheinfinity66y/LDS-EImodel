"""Separate Xie 2A-D and Bondanelli 1A-C panels for measured RNN states."""

from pathlib import Path
import numpy as np
import itertools, json
from scipy.optimize import minimize
from .geometry import fit_weights, harmonic_weights, sequence_geometry
from . import xie_panels as xp
from . import bondanelli_panels as bp


def probe3(d):
    """New, out-of-protocol stimuli. No stored activity or targets overwritten."""
    if str(d["mode"]) not in ("I", "C") or str(d["kind"]) != "leaky_map":
        raise ValueError("three-item input requires a sequence-input leaky map")
    y = np.array(list(itertools.permutations(range(6), 3)))
    g = 15 + int(d["delay"])
    if g < 19 or g > 500:
        raise ValueError("delay outside probe range")
    u = np.zeros((len(y), g, 17))
    for j in range(3):
        for t in range(3):
            u[np.arange(len(y)), 4 * j + t, y[:, j]] = 1
    h = np.zeros((len(y), g + 1, len(d["W"])))
    for t in range(g):
        h[:, t + 1] = h[:, t] + float(d["alpha"]) * (
            np.tanh(h[:, t] @ d["W"].T + u[:, t] @ d["U"] + d["b"]) - h[:, t]
        )
    return y, h[:, g - 3 : g + 1].mean(1), h[:, 0], dict(stimulus=u, states=h)


def canon(z, j):
    # Fit proper rotations and resolve reflection via neighbors.
    a = np.arctan2(z[:, j, 1], z[:, j, 0])
    c = np.cos(a)
    s = np.sin(a)
    pts = z @ np.stack([c, -s, s, c], axis=1).reshape(3, 2, 2)
    pts[pts[:, j - 1, 1] > pts[:, j + 1, 1], :, 1] *= -1
    return pts


def joint(z, bootstrap):
    """Use the ratio-of-sums objective in bootstrap_approximation.m. L-BFGS solve."""
    z = canon(z, 1 if bootstrap else 2)
    # Homogeneous scaling of input improves conditioning. Restore physical units.
    size = np.linalg.norm(z)
    if not np.isfinite(size) or size < 1.0e-14:
        raise ValueError("negligible coefficients")
    w = (z[:, :, 0] + 1j * z[:, :, 1]) / size
    sig = np.array([2.0, 1.0, 1.0]) if bootstrap else np.array([0.8, 0.8, 1.0])
    start = sig * 1j
    tpl = (w * start[:, None])[:2].mean(0)
    initial = np.r_[start.real, start.imag, tpl.real, tpl.imag]

    def cost(p):
        g = p[:3] + 1j * p[3:6]
        b = p[6:12] + 1j * p[12:]
        m = w * g[:, None]
        delta = m - b
        norms = np.sqrt((abs(delta) ** 2).sum(1) + 1.0e-18)
        den = np.sqrt((abs(m) ** 2).sum(1) + 1.0e-18)
        L = norms.sum() / den.sum()
        q = delta / norms[:, None]
        d = ((q - L * m / den[:, None]) * np.conj(w)).sum(1) / den.sum()
        db = -q.sum(0) / den.sum()
        return L, np.r_[d.real, d.imag, db.real, db.imag]

    opt = minimize(
        cost,
        initial,
        method="L-BFGS-B",
        jac=True,
        options={"ftol": 1e-10, "maxiter": 350, "maxls": 50},
    )
    a = opt.x
    g = a[:3] + 1j * a[3:6]
    tpl = a[6:12] + 1j * a[12:]
    # Fix the otherwise arbitrary common scale by matching the first rank's gain.
    if min(abs(g)) < 1e-9 or np.linalg.norm(tpl) < 1e-9:
        raise ValueError("degenerate shared template")
    T = tpl * size / g[0]
    return (
        1 / abs(g),
        np.column_stack([T.real, T.imag]),
        float(opt.fun),
        bool(opt.success),
    )


def resplit(d, protocol, repeat, seed):
    if not 2 <= repeat <= 500:
        raise ValueError("2..500 splits required")
    rng = np.random.default_rng(seed)
    extra = {}
    if protocol == "probe3":
        y, x, onset, extra = probe3(d)
    elif protocol in ("trial3", "harmonic4"):
        x, y = d["activity"], d["labels"]
        onset = d.get("onset_activity")
        if (
            len(x) > 5000
            or x.ndim != 2
            or y.shape != (len(x), 4 if protocol == "harmonic4" else 3)
        ):
            raise ValueError("check trial and rank counts")
    elif protocol == "weights3":
        w = d["weights_pool"]
        pool = d["weights_pool0"]
        if (
            w.ndim != 2
            or w.shape[1] != 18
            or pool.ndim != 4
            or pool.shape[:3] != (*w.shape, 2)
            or not 2 <= pool.shape[3] <= 500
        ):
            raise ValueError(
                "weights_pool must be [neurons,18] and weights_pool0 must be [neurons,18,2,repeat]"
            )
        return w, pool, d.get("onset_weights"), extra
    else:
        raise ValueError("trial3, weights3, probe3 or harmonic4")
    fit = harmonic_weights if protocol == "harmonic4" else fit_weights
    w = fit(x, y)[:, :18]
    pool = []
    splits = []
    retries = 0
    if len(x) // 2 < (9 if protocol == "harmonic4" else 16):
        raise ValueError("too few trials for full-rank half designs")
    while len(pool) < repeat:
        if retries > 20 * repeat:
            raise ValueError("cannot generate two identifiable halves")
        order = rng.permutation(len(x))
        try:
            h = np.stack(
                [fit(x[i], y[i])[:, :18] for i in np.array_split(order, 2)], axis=2
            )
        except ValueError:
            retries += 1
            continue
        splits.append(order)
        pool.append(h)
    extra.update(
        activity=x, labels=y, permutations=np.stack(splits), rejected_splits=retries
    )
    early = fit(onset, y)[:, :18] if onset is not None else None
    return w, np.stack(pool, axis=3), early, extra


def serial(d, out, protocol, repeat=100, seed=42):
    w, pool, early, extras = resplit(d, protocol, repeat, seed)
    geom = sequence_geometry(w, 6, pool)
    if np.any(geom["ambiguous_plane"]):
        raise ValueError("nonunique PC2 plane")
    vaf = geom["between"][..., 2].copy()
    ang = geom["between"][..., 0].copy()
    for j in range(3):
        vaf[:, j, j] = geom["within"][:, j, 2]
        ang[:, j, j] = geom["within"][:, j, 0]
    onset = None
    if early is not None:
        ze = early.T.reshape(3, 6, -1)
        onset = (ze - ze.mean(1, keepdims=True)) @ geom["basis"]
    # No hand-placed central dots if the sample-onset recording is unavailable.
    xp.draw_a(geom["scores"], onset, out)
    cut = xp.draw_bc(vaf, ang, out)
    extras.update(
        weights_pool=w, weights_pool0=pool, vaf_splits=vaf, angle_splits=ang, **geom
    )
    if early is not None:
        extras["onset_weights"] = early
    info = dict(
        protocol=protocol,
        splits=len(vaf),
        seed=seed,
        axis_break=cut,
        selection="provided" if protocol == "weights3" else "all conditions",
        mi_rendered=False,
    )
    if protocol != "harmonic4":
        fits = []
        for i in range(len(vaf)):
            row = []
            for j in range(2):
                f = sequence_geometry(pool[:, :, j, i])
                if f["ambiguous_plane"].any():
                    raise ValueError("nonunique half plane")
                row.append(joint(f["scores"], True))
            fits.append(row)
        mg = np.array([[a[0] for a in row] for row in fits])
        errors = np.array([[a[2] for a in row] for row in fits])
        ok = np.array([[a[3] for a in row] for row in fits])
        _, template, loss, conv = joint(geom["scores"], False)
        extras.update(modulation_raw=mg, loss=errors, converged=ok, template=template)
        info.update(template_loss=loss, failed_solves=int((~ok).sum()) + int(not conv))
        if conv and ok.all():
            xp.draw_d(mg.mean(1), template, out)
            info["mi_rendered"] = True
    if protocol == "harmonic4":
        info.update(
            warning="Constrained first harmonic, four ranks fitted, first three displayed. Random condition splits, not independent repeated trials. No joint gain inference."
        )
    if protocol == "probe3":
        info.update(
            warning="120 distinct three-item permutations, fourth slot blank. Off-task probe, not behavioral accuracy or animal data. Ratios use numerical joint template fit. Template scale fixed by rank 1."
        )
    if protocol == "trial3":
        info.update(
            warning="Caller supplies trial selection. Random half splits. Template scale fixed by rank 1."
        )
    np.savez_compressed(out / "analysis.npz", **extras)
    return info


def response(d, out):
    if "fixed_response" in d:
        z = d["fixed_response"]
        label = "Fixed linear response"
    elif "control" in d and "perturbed" in d:
        z = d["perturbed"] - d["control"]
        label = "Paired finite perturbation"
    elif "response" in d:
        z = d["response"]
        label = "Provided response"
    else:
        raise ValueError(
            "supply arrays from transient_gain, perturbation or a time-by-unit response"
        )
    idx = np.argsort(-np.max(abs(z), axis=0))[:10]
    bp.fig1(out, z, d.get("time"), prefix="LDS", units=idx, source=label)
    return dict(
        label=label,
        selected_units=idx.tolist(),
        selection="largest absolute response",
        peak=float(np.linalg.norm(z, axis=1).max()),
    )
