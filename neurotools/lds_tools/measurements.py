"""Unit-last measurements. Each function returns portable numeric evidence."""

import numpy as np
from scipy.integrate import solve_ivp
from scipy.linalg import subspace_angles
from scipy.spatial.distance import cdist, pdist

from . import wm17
from .diagnostics import classify, ismap, task_gain
from .dynamics import fixed_points
from .geometry import trajectories


class Missing(ValueError):
    """An analysis cannot be interpreted on the supplied data."""


def _pc(x, reference=None):
    try:
        a = trajectories(x, reference)
    except ValueError as exc:
        if "rank-deficient" in str(exc):
            raise Missing(str(exc)) from exc
        raise
    a["effective_dimension"] = 1 / np.sum(a["explained"] ** 2)
    a["n90"] = np.searchsorted(a["explained"].cumsum(), 0.9) + 1
    return a


def replay(m, d, z, seed):
    return wm17.replay(m)


def trajectory_pca(m, d, z, seed):
    x = d["states"]
    result = _pc(x)
    result["time"] = d.get("time", np.arange(x.shape[1]))
    result["separation"] = np.array([pdist(s).min() for s in x.transpose(1, 0, 2)])
    return result


def condition_geometry(m, d, z, seed):
    x = d["states"]
    _, ids = np.unique(d["condition"], axis=0, return_inverse=True)
    means = np.stack([x[ids == i].mean(0) for i in np.unique(ids)])
    centered = means - means.mean(0)
    return dict(_pc(centered), counts=np.bincount(ids), condition_means=means)


def factor_geometry(m, d, z, seed):
    """Marginalize other factors at each time. Binary factors can have rank one."""
    x = d["states"]
    labels = d["condition"]
    out = {}
    spaces = []
    for i, name in enumerate("LDS"):
        vals = np.unique(labels[:, i])
        mu = np.stack([x[labels[:, i] == v].mean(0) for v in vals]) - x.mean(0)
        flat = mu.reshape(-1, x.shape[-1])
        _, s, v = np.linalg.svd(flat, full_matrices=False)
        out[name + "_magnitude"] = np.linalg.norm(flat)
        if s[0] <= 1e-10 * max(np.linalg.norm(x), 1e-15):
            # No estimable direction after marginalization. Zero-length arrays
            # explicitly distinguish undefined comparisons from orthogonality.
            out[name + "_mean"] = mu
            out[name + "_levels"] = vals
            out[name + "_basis"] = np.empty((x.shape[-1], 0))
            spaces.append(out[name + "_basis"])
            continue
        dim = min(2, len(vals) - 1, int((s > s[0] * 1e-9).sum()))
        Q = v[:dim].T
        spaces.append(Q)
        out.update(
            {
                name + "_basis": Q,
                name + "_energy": s**2 / (s @ s),
                name + "_mean": mu,
                name + "_scores": mu @ Q,
                name + "_levels": vals,
            }
        )
    for a, p in zip("LDS", spaces):
        f = out[a + "_mean"].reshape(-1, x.shape[-1])
        for b, q in zip("LDS", spaces):
            if not p.size or not q.size:
                out[a + b + "_angle_deg"] = np.empty(0)
                out[a + b + "_vaf"] = np.empty(0)
                continue
            out[a + b + "_angle_deg"] = np.degrees(subspace_angles(p, q))
            out[a + b + "_vaf"] = np.linalg.norm(f @ q) ** 2 / np.linalg.norm(f) ** 2
    return out


def connectivity(m, d, z, seed):
    local = isinstance(m, wm17.Frozen)
    if local:
        x = d["cue"][0, :, 0]
        W = (
            m.current(x[:, None, :] + 1j * 1e-24 * np.eye(m.n)).imag.transpose(0, 2, 1)
            / 1e-24
        )
    else:
        W = np.asarray(d["W"], float)
    s = np.linalg.svd(W, compute_uv=False)
    power = (s * s).sum(-1, keepdims=True)
    frac = np.divide(s * s, power, out=np.zeros_like(s), where=power > 0)
    axes = (-2, -1)
    return {
        "matrix": W,
        "quantity": "current derivative dI/dx at delay 40" if local else "W",
        "singular_values": s,
        "rank": np.linalg.matrix_rank(W),
        "effective_rank": 1
        / np.maximum((frac * frac).sum(-1), 1e-30)
        * (power[..., 0] > 0),
        "energy": np.cumsum(frac, axis=-1),
        "positive": (W > 0).sum(axes),
        "negative": (W < 0).sum(axes),
        "density": (W != 0).mean(axes),
    }


def velocity(m, x, u=0):
    if isinstance(m, wm17.Frozen):
        return m.step(x, u)[0]
    return np.array([m.f(t) for t in x.reshape(-1, x.shape[-1])]).reshape(x.shape)


def vector_field(m, d, z, seed):
    """Condition on the other coordinates, evaluate the *full* RHS at each grid point."""
    x = d.get("states")
    n = len(m.W)
    native = isinstance(m, wm17.Frozen)
    if native:
        ij = np.array(m.pair)
        # Pre-cue and onset share one background. Offset uses the evolved state.
        anchors = d["cue"][0, 0, [0, 0, int(d["go_off"])]]
        drives = np.array([0, 1, 0])
        ranges = m.bounds[ij]
        names = m.axes
    else:
        ij = (
            np.argsort(-x.std((0, 1)), kind="stable")[:2]
            if x is not None
            else np.arange(2)
        )
        anchor = x[0, 0] if x is not None else np.zeros(n)
        anchors = anchor[None]
        drives = np.array([0])
        ranges = np.array([[-1.0, 1.0], [-1.0, 1.0]])
        if x is not None:
            lo, hi = x[..., ij].min((0, 1)), x[..., ij].max((0, 1))
            pad = np.where(hi > lo, (hi - lo) * 0.1, 0.1)
            ranges = np.stack([lo - pad, hi + pad], axis=1)
        if m.kind == "ei":
            ranges = np.stack([np.zeros(2), 1 / (1 + m.rho[ij])], axis=1)
        names = ["unit " + str(i) for i in ij]
    grid = np.stack(np.meshgrid(*[np.linspace(a, b, 21) for a, b in ranges]), axis=-1)
    # For an aligned leaky map compare pre/post stimulus at the identical h[go].
    # Store explicit drives, including any nonzero input baseline.
    if ismap(d) and {"states", "stimuli", "U", "go"} <= d.keys():
        g = int(d["go"])
        u = d["stimuli"]
        if (
            u.ndim != 3
            or not 0 < g < u.shape[1]
            or x.shape[1] != u.shape[1] + 1
            or d["U"].shape != (u.shape[-1], n)
        ):
            raise ValueError("invalid switch timing")
        anchors = np.stack([x[0, g], x[0, g]])
        drives = u[0, [g - 1, g]] @ d["U"]
    directions = []
    for base, u in zip(anchors, drives):
        states = np.broadcast_to(base, (*grid.shape[:2], n)).copy()
        states[..., ij] = grid
        if drives.ndim == 2:
            from dataclasses import replace

            directions.append(velocity(replace(m, b=m.b + u), states))
        else:
            directions.append(velocity(m, states, u))
    full = np.stack(directions)
    proj = full[..., ij]
    rest = full.copy()
    rest[..., ij] = 0

    def norm(y):
        return np.linalg.norm(y.reshape(len(y), -1), axis=1)

    return {
        "grid": grid,
        "axes": ij,
        "axis_names": np.array(names),
        "anchors": anchors,
        "inputs": drives,
        "flow": proj,
        "full": full,
        "offplane": norm(rest) / np.maximum(norm(full), 1e-15),
        "quantity": "one-step increment" if ismap(d) else "time derivative",
    }


def equilibria(m, d, z, seed):
    x = d.get("states")
    if isinstance(m, wm17.Frozen):
        starts = np.vstack([x[:, -1], x[:, 2], x[:, 4], np.zeros((1, m.n))])
    else:
        from .api import _seeds

        starts = _seeds(d, m, min(32, max(4, 16384 // len(m.W) ** 2)), seed)
    a = fixed_points(m, starts, max_eval=120)
    classify(a, d)
    if "trajectory_pca" in z:
        p = z["trajectory_pca"]
        a["projected"] = (a["points"] - p["center"]) @ p["basis"]
    if isinstance(m, wm17.Frozen):
        # Assign by unforced evolution, never by optimizer destination.
        idx = np.flatnonzero(a["stability"] == "stable")
        if not len(idx):
            raise Missing("no stable reference for a task endpoint")
        y = x[:, -1].copy()
        for t in range(1000, 16001):
            if t % 100 == 0:
                dist = cdist(y, a["points"][idx])
                if (dist.min(1) < 1e-5).all():
                    break
            if t < 16000:
                y += m.f(y)
        a.update(
            reached=np.where(dist.min(1) < 1e-5, idx[dist.argmin(1)], -1),
            settle_time=t,
            terminal=y,
            endpoint_error=dist.min(1),
        )
    return a


def linearization(m, d, z, seed):
    if "fixed_points" not in z or not len(z["fixed_points"]["points"]):
        raise Missing("no retained roots or slow candidates")
    x = z["fixed_points"]["points"]
    j = np.stack([m.jac(t) for t in x])
    if ismap(d):
        j += np.eye(len(m.W))
    return {"jacobian": j, "eigenvalues": np.linalg.eigvals(j), "discrete": ismap(d)}


def perturbation(m, d, z, seed):
    a = z.get("fixed_points")
    if a is None:
        raise Missing("fixed-point evidence unavailable")
    idx = np.flatnonzero(a["stability"] == "stable")
    if not len(idx):
        raise Missing("no stable roots in search")
    r = a["points"][idx]
    noise = np.random.default_rng(seed).normal(size=(len(r), 4, r.shape[1]))
    delta = 0.01 * noise / np.linalg.norm(noise, axis=-1, keepdims=True)
    if isinstance(m, wm17.Frozen) or m.kind == "ei":
        maximum = 1 / (1 + m.rho)
        trial = r[:, None] + delta
        delta = np.where((trial < 0) | (trial > maximum), -delta, delta)
        if np.any((r[:, None] + delta < -1e-7) | (r[:, None] + delta > maximum + 1e-7)):
            raise Missing("perturbation outside state domain")
    y = r[:, None] + delta
    if isinstance(m, wm17.Frozen) or ismap(d):
        horizon = 400 if isinstance(m, wm17.Frozen) else 60
        for _ in range(horizon):
            y = y + velocity(m, y)
    else:
        horizon = 20.0

        def integrate(v):
            sol = solve_ivp(lambda t, x: m.f(x), (0, horizon), v, rtol=1e-7, atol=1e-9)
            if not sol.success:
                raise FloatingPointError("integration failed")
            return sol.y[:, -1]

        y = np.array([integrate(v) for v in y.reshape(-1, len(m.W))]).reshape(
            delta.shape
        )
    dist = np.linalg.norm(y - r[:, None], axis=-1)
    return {
        "indices": idx,
        "delta": delta,
        "terminal": y,
        "distance": dist,
        "horizon": horizon,
        "returned": dist < 1e-5,
    }


def cue_response(m, d, z, seed):
    if "cue" not in d or not isinstance(m, wm17.Frozen):
        g = int(d["go"])
        if not 0 < g < d["states"].shape[1] - 1:
            raise Missing("go outside observed interior")
        if ismap(d) and {"U", "stimuli"} <= d.keys():
            return task_gain(
                d, 0, max(0, g - 8), min(48, d["states"].shape[1] - 1 - max(0, g - 8))
            )
        x = d["states"]
        return {
            "before": x[:, g - 1],
            "at": x[:, g],
            "after": x[:, g + 1],
            "measurement": "observed states only",
        }
    y = d["cue"][:, :, :61]
    a = _pc(y.reshape(-1, 61, m.n), y[0])
    v = np.empty_like(y[:, :, :-1])
    off = int(d["go_off"])
    for sl, u in ((slice(0, off), 1), (slice(off, 60), 0)):
        v[:, :, sl] = velocity(m, y[:, :, sl], u)
    scores = a["scores"].reshape(*y.shape[:-1], 2)
    # Tangent products at each observed trial of the reference delay.
    P = np.broadcast_to(np.eye(m.n), (y.shape[1], m.n, m.n)).copy()
    gains = [np.ones(len(P))]
    for t in range(40):
        xx = y[0, :, t]
        j = (
            m.step(xx[:, None, :] + 1j * 1e-24 * np.eye(m.n), float(t < off))[
                0
            ].imag.transpose(0, 2, 1)
            / 1e-24
        )
        P = (np.eye(m.n) + j) @ P
        gains.append(np.linalg.svd(P, compute_uv=False)[:, 0])
    return {
        "scores": scores,
        "basis": a["basis"],
        "center": a["center"],
        "explained": a["explained"],
        "velocity": v,
        "projected_velocity": v @ a["basis"],
        "gain": np.array(gains),
        "off": off,
    }


MEASURES = {
    f.__name__: f
    for f in (
        replay,
        trajectory_pca,
        condition_geometry,
        factor_geometry,
        connectivity,
        vector_field,
        linearization,
        perturbation,
        cue_response,
    )
}
MEASURES["fixed_points"] = equilibria
