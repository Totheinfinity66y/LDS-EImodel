"""Leaky discrete maps and phase-space diagnostics; W[post,pre]."""

import numpy as np
from scipy.linalg import expm
from .dynamics import Model
from .geometry import trajectories


def ismap(d):
    return str(d.get("kind", "")) == "leaky_map"


def leaky(d):
    alpha = float(d["alpha"])
    if not 0 < alpha <= 1:
        raise ValueError("alpha must lie in (0, 1]")
    # Use the residual as an optimization objective only, never as a generator.
    return Model(d["W"], d.get("b", 0.0), 1 / alpha, "rate")


def spectrum_map(m, x):
    J = np.eye(len(x)) + m.jac(x)
    eig, V = np.linalg.eig(J)
    order = np.argsort(-abs(eig))
    eig = eig[order]
    r = abs(eig)
    times = np.full_like(r, np.nan)
    times[r == 0] = 0
    stable = (r > 0) & (r < 1)
    times[stable] = -1 / np.log(r[stable])
    return dict(
        jacobian=J,
        eigenvalues=eig,
        directions=V[:, order],
        timescales=times,
        drift=m.f(x),
        spectral_radius=r[0],
        discrete=True,
    )


def classify(a, d):
    if not ismap(d):
        return
    ev = a["eigenvalues"] + 1
    rho = abs(ev).max(axis=1)
    a.pop("spectral_abscissa", None)
    a.update(
        eigenvalues=ev,
        spectral_radius=rho,
        unstable_dim=(abs(ev) > 1 + 1e-8).sum(1),
        stability=np.where(
            a["point_type"] != "fixed",
            "unclassified",
            np.where(
                rho < 1 - 1e-8,
                "stable",
                np.where(rho > 1 + 1e-8, "unstable", "marginal"),
            ),
        ),
        alpha=d["alpha"],
        kind="leaky_map",
        discrete=True,
    )


def direct(m, x, delta, n, dW=None):
    from dataclasses import replace

    q = m if dW is None else replace(m, W=m.W + dW)
    ctrl = [x]
    alt = [x + delta]
    lin = [x + delta]
    G = m.jac(x) + np.eye(len(x))
    for _ in range(n):
        ctrl.append(ctrl[-1] + m.f(ctrl[-1]))
        alt.append(alt[-1] + q.f(alt[-1]))
        lin.append(x + m.f(x) + G @ (lin[-1] - x))
    v = dict(
        time=np.arange(n + 1),
        control=np.array(ctrl),
        perturbed=np.array(alt),
        distance=np.linalg.norm(np.subtract(alt, ctrl), axis=1),
        discrete=True,
    )
    if dW is None:
        v["affine"] = np.array(lin)
    return v


def gain_paths(J, time, discrete=False):
    if discrete:
        if int(time[-1]) != time[-1] or time[-1] > 500:
            raise ValueError("use 1..500 whole steps for maps")
        time = np.arange(int(time[-1]) + 1)
    P = np.eye(len(J))
    step = J if discrete else expm(J * (time[1] - time[0]))
    gains = []
    s0 = None
    for i, t in enumerate(time):
        if i:
            P = step @ P
        val = np.linalg.svd(P, compute_uv=False)[0]
        if s0 is None or val > s0:
            s0 = val
            best = P.copy()
            idx = i
        gains.append(val)
    u, s, v = np.linalg.svd(best)
    vector = v[0]
    if idx == 0:
        _, _, v1 = np.linalg.svd(step)
        vector = v1[0]
    z = vector.copy()
    ys = [z]
    for i in range(1, len(time)):
        z = step @ z
        ys.append(z)
    y = np.array(ys)
    ev = np.linalg.eigvals(J)
    a = dict(
        time=time,
        gain=np.array(gains),
        peak_gain=s0,
        peak_time=time[idx],
        input_direction=vector,
        output_direction=best @ vector / s0,
        peak_spectrum=s,
        fixed_response=y,
        fixed_norm=np.linalg.norm(y, axis=1),
        eigenvalues=ev,
        discrete=discrete,
    )
    if discrete:
        a.update(spectral_radius=abs(ev).max(), one_step=gains[1])
    else:
        a.update(alpha=ev.real.max(), omega=np.linalg.eigvalsh((J + J.T) / 2)[-1])
    return a


def root_space(a, d):
    if "states" not in d:
        return
    x = d["states"]
    if x.ndim != 3 or min(x.shape) < 2:
        return
    flat = x.reshape(-1, x.shape[-1])
    center = flat.mean(0)
    _, s, v = np.linalg.svd(flat - center, full_matrices=False)
    if s[1] <= s[0] * 1e-10:
        return
    q = v[: min(3, len(v))].T
    a.update(
        paths=(x - center) @ q,
        projected=(a["points"] - center) @ q,
        basis=q,
        center=center,
        variance=(s[: q.shape[1]] ** 2) / (s @ s),
    )
    if len(a["points"]):
        from scipy.spatial.distance import pdist, squareform

        a["full_distances"] = squareform(pdist(a["points"]))
        a["visual_groups"] = len(np.unique(np.round(a["projected"][:, :2], 4), axis=0))
    if "kind" not in d and "rho" in d:
        d = d | dict(kind="ei")
    # Reintegrate each side of an actual 1D unstable eigendirection.
    m = (
        leaky(d)
        if ismap(d)
        else Model(
            **{
                k: d[k]
                for k in ["W", "b", "tau", "kind", "theta", "rho", "gain"]
                if k in d
            }
        )
    )
    paths = []
    for i, x0 in enumerate(a["points"]):
        if a["unstable_dim"][i] != 1 or a["point_type"][i] != "fixed":
            continue
        vals, dirs = np.linalg.eig(m.jac(x0))
        j = np.argmax(abs(vals + 1)) if ismap(d) else np.argmax(vals.real)
        for sign in [-1, 1]:
            y0 = x0 + sign * 0.01 * dirs[:, j].real
            if not m.valid(y0):
                continue
            if ismap(d):
                y = [y0]
                for _ in range(60):
                    y.append(y[-1] + m.f(y[-1]))
            else:
                from scipy.integrate import solve_ivp

                y = solve_ivp(
                    lambda t, z: m.f(z),
                    (0, 40),
                    y0,
                    t_eval=np.linspace(0, 40, 100),
                    rtol=1e-7,
                    atol=1e-9,
                ).y.T
            paths.append((np.asarray(y) - center) @ q)
    if paths:
        a["unstable_paths"] = np.stack(paths)


def task_gain(d, trial, start, steps):
    """Ordered products of time-dependent map Jacobians vs a frozen Jacobian."""
    if not ismap(d):
        raise ValueError("prepare leaky_map states and stimuli")
    model = leaky(d)
    if len(d["W"]) > 512 or steps * len(d["W"]) ** 2 > 16_000_000:
        raise ValueError("reduce window or state dimension")
    if (
        d["states"].ndim != 3
        or d["stimuli"].ndim != 3
        or d["states"].shape[:2] != (len(d["stimuli"]), d["stimuli"].shape[1] + 1)
        or d["states"].shape[2] != len(model.W)
        or d["U"].shape != (d["stimuli"].shape[2], len(model.W))
    ):
        raise ValueError("need h[0:T+1] and u[0:T] aligned")
    if not 0 <= trial < len(d["states"]):
        raise ValueError("trial index")
    h = d["states"][trial]
    u = d["stimuli"][trial]
    a = float(d["alpha"])
    W = d["W"]
    I = np.eye(len(W))
    if start < 0 or steps < 1 or start + steps > len(u) or steps > 500:
        raise ValueError("outside task time range")
    base = h[start]
    P = I
    Q = I
    gains = [1.0]
    frozen = [1.0]
    rho = []
    errors = []
    prop = [I]
    for t in range(start, start + steps):
        v = np.tanh(W @ h[t] + model.b + d["U"].T @ u[t])
        errors.append(np.linalg.norm((1 - a) * h[t] + a * v - h[t + 1]))
        J = (1 - a) * I + a * (1 - v**2)[:, None] * W
        if t == start:
            J0 = J
        P = J @ P
        Q = J0 @ Q
        prop.append(P)
        rho.append(abs(np.linalg.eigvals(J)).max())
        gains.append(np.linalg.svd(P, compute_uv=False)[0])
        frozen.append(np.linalg.svd(Q, compute_uv=False)[0])
    if not np.all(np.isfinite(gains + frozen)):
        raise ValueError("nonfinite gain")
    if max(errors) > 1e-5:
        raise ValueError("states and inputs are not step-aligned")
    p = int(np.argmax(gains))
    v = np.linalg.svd(prop[p])[2][0]
    # Independent central-difference replay of the full nonlinear task.
    y = np.stack([base - 1e-6 * v, base + 1e-6 * v])
    fd = [1.0]
    for t in range(start, start + steps):
        y = (1 - a) * y + a * np.tanh(y @ W.T + model.b + u[t] @ d["U"])
        fd.append(np.linalg.norm(y[1] - y[0]) / 2e-6)
    exact = np.linalg.norm(np.array([j @ v for j in prop]), axis=1)
    return dict(
        time=np.arange(start, start + steps + 1),
        rho=np.array(rho),
        frozen=np.array(frozen),
        gain=np.array(gains),
        actual=exact,
        fd=np.array(fd),
        go=int(d.get("go", -1)),
        input_direction=v,
        replay_error=max(errors),
        fd_error=np.max(abs(exact - fd)),
    )


def phase_slice(m, d):
    """Full-model conditional drift on an empirical PC section. Not a closed reduction."""
    z = trajectories(d["states"])
    q = z["basis"]
    center = z["center"]
    scores = z["scores"]
    lim = np.maximum(np.abs(scores).max((0, 1)) * 1.1, 1.0e-6)
    k = np.stack(np.meshgrid(*[np.linspace(-v, v, 51) for v in lim]), -1)
    full = k @ q.T + center
    drift = np.stack([m.f(x) for x in full.reshape(-1, len(center))]).reshape(
        full.shape
    )
    F = drift @ q
    loss = np.linalg.norm(drift - F @ q.T) / max(1.0e-15, np.linalg.norm(drift))
    return dict(
        grid=k,
        flow=F,
        offplane=loss,
        variance=z["explained"][:2],
        section_basis=q,
        section_center=center,
        projection=True,
        discrete=ismap(d),
    )
