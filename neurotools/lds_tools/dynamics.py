"""Fixed-input continuous time. W[post,pre]. Jacobians are generators."""

from dataclasses import dataclass, replace
import numpy as np
from scipy.special import expit
from scipy.linalg import expm, svdvals
from scipy.optimize import least_squares
from scipy.integrate import solve_ivp


@dataclass
class Model:
    W: np.ndarray
    b: object = 0.0
    tau: object = 1.0
    kind: str = "tanh"
    theta: object = 0.0
    gain: object = 1.0
    rho: object = 0.0

    def __post_init__(self):
        self.W = np.asarray(self.W, float)
        d = len(self.W)
        if self.W.shape != (d, d) or d < 1 or not np.isfinite(self.W).all():
            raise ValueError("finite square W required")
        if self.kind not in ("tanh", "rate", "ei", "linear"):
            raise ValueError("unknown model")
        for key in ("b", "tau", "gain", "theta", "rho"):
            v = np.broadcast_to(np.asarray(getattr(self, key), float), (d,))
            if not np.isfinite(v).all():
                raise ValueError(key)
            setattr(self, key, v)
        if np.any(self.tau <= 0) or np.any(self.rho < 0) or np.any(self.gain <= 0):
            raise ValueError("invalid time or response parameters")

    def f(self, x):
        if self.kind == "tanh":
            return (self.W @ np.tanh(x) + self.b - x) / self.tau
        h = self.W @ x + self.b
        if self.kind == "ei":
            h = (1 - self.rho * x) * expit(self.gain * (h - self.theta))
        if self.kind == "rate":
            h = np.tanh(h)
        return (h - x) / self.tau

    def jac(self, x):
        w = self.W
        leak = np.ones(len(w))
        if self.kind == "tanh":
            w = w * (1 - np.tanh(x) ** 2)
        if self.kind == "rate":
            w = (1 - np.tanh(w @ x + self.b) ** 2)[:, None] * w
        if self.kind == "ei":
            q = expit(self.gain * (w @ x + self.b - self.theta))
            w = ((1 - self.rho * x) * self.gain * q * (1 - q))[:, None] * w
            leak = leak + self.rho * q
        return (w - np.diag(leak)) / self.tau[:, None]

    def valid(self, x):
        return self.kind != "ei" or bool(
            np.all(x >= -1e-8) and np.all(x <= 1 / (1 + self.rho) + 1e-8)
        )


def linearize(model, x):
    j = model.jac(x)
    vals, vecs = np.linalg.eig(j)
    idx = vals.real.argsort()[::-1]
    ev = vals[idx]
    return dict(
        jacobian=j,
        drift=model.f(x),
        eigenvalues=ev,
        directions=vecs[:, idx],
        timescales=np.divide(
            -1, ev.real, out=np.full(len(ev), np.inf), where=ev.real < 0
        ),
    )


def fixed_points(model, starts, tol=1e-8, slow=1e-4, merge=1e-5, max_eval=500):
    """Minimize Q=||f||²/2. Retain slow local minima separately. Record every attempt."""
    if not 0 < tol < slow or merge <= 0:
        raise ValueError("require 0 < tol < slow and merge > 0")
    starts = np.asarray(starts, float)
    n = len(model.W)
    if starts.ndim != 2 or starts.shape[1] != n or not len(starts):
        raise ValueError("starts must be [attempt,state]")
    attempts = []
    for z in starts:
        r = least_squares(
            model.f,
            z,
            jac=model.jac,
            gtol=1e-13,
            xtol=1e-13,
            ftol=1e-13,
            max_nfev=max_eval,
        )
        speed = np.linalg.norm(r.fun)
        tag = "rejected"
        if model.valid(r.x):
            if speed <= tol:
                tag = "fixed"
            elif speed <= slow and r.success and r.optimality < 1e-8:
                tag = "slow_candidate"
        attempts.append((speed, r.x, tag, r.status, r.nfev, r.optimality))
    kept = []
    groups = np.full(len(starts), -1)
    for i in sorted(range(len(starts)), key=lambda i: attempts[i][0]):
        speed, x, tag, *_ = attempts[i]
        if tag == "rejected":
            continue
        j = next(
            (
                j
                for j, k in enumerate(kept)
                if tag == attempts[k][2] and np.linalg.norm(x - attempts[k][1]) <= merge
            ),
            len(kept),
        )
        if j == len(kept):
            kept.append(i)
        groups[i] = j
    points = np.array([attempts[i][1] for i in kept]).reshape(-1, n)
    eig = np.array([np.linalg.eigvals(model.jac(x)) for x in points]).reshape(-1, n)
    tags = np.array([attempts[i][2] for i in kept], dtype="U16")
    alpha = eig.real.max(axis=1)
    stability = np.where(
        tags != "fixed",
        "unclassified",
        np.where(
            alpha < -1e-8, "stable", np.where(alpha > 1e-8, "unstable", "marginal")
        ),
    )
    return dict(
        points=points,
        point_type=tags,
        eigenvalues=eig,
        spectral_abscissa=alpha,
        unstable_dim=(eig.real > 1e-8).sum(axis=1),
        stability=stability,
        drift=np.array([model.f(x) for x in points]).reshape(-1, n),
        residual=np.array([attempts[i][0] for i in kept]),
        group=groups,
        starts=starts,
        attempt_speed=np.array([a[0] for a in attempts]),
        status=np.array([a[3] for a in attempts]),
        nfev=np.array([a[4] for a in attempts]),
        optimality=np.array([a[5] for a in attempts]),
    )


def transient(j, times):
    """Largest propagator singular value at each sampled time, and optimal singular vectors."""
    times = np.asarray(times, float)
    if (
        times.ndim != 1
        or not times.size
        or not np.isfinite(times).all()
        or times.min() < 0
    ):
        raise ValueError("nonnegative times required")
    gains = []
    peak = -np.inf
    for t in times:
        p = expm(j * t)
        gains.append(svdvals(p)[0])
        if len(gains) == 1 or gains[-1] > peak:
            peak = gains[-1]
            best = p
            at = t
    u, s, vh = np.linalg.svd(best)
    return dict(
        time=times,
        gain=np.array(gains),
        peak_gain=peak,
        peak_time=at,
        input_direction=vh[0],
        output_direction=u[:, 0],
        peak_spectrum=s,
        omega=np.linalg.eigvalsh((j + j.T) / 2)[-1],
        alpha=np.linalg.eigvals(j).real.max(),
    )


def sweep(model, starts, values, direction=None, **kwargs):
    """Multistart scan plus warm starts. No implied branch identity across steps."""
    output = []
    warm = np.asarray(starts)[:0]
    for v in values:
        trial = (
            replace(model, W=model.W * v)
            if direction is None
            else replace(model, b=model.b + v * np.asarray(direction))
        )
        r = fixed_points(trial, np.vstack((starts, warm)), **kwargs)
        warm = r["points"]
        output.append(r)
    return output


def perturb(model, x, delta, times, delta_w=None):
    """Paired nonlinear responses and local affine prediction for a state perturbation."""
    times = np.asarray(times, float)
    if len(times) < 2 or times[0] != 0 or np.any(np.diff(times) <= 0):
        raise ValueError("increasing time from zero required")

    def path(m, y):
        sol = solve_ivp(
            lambda t, z: m.f(z), (0, times[-1]), y, rtol=1e-8, atol=1e-10, t_eval=times
        )
        if not sol.success:
            raise RuntimeError(sol.message)
        return sol.y.T

    baseline = path(model, x)
    other = model if delta_w is None else replace(model, W=model.W + delta_w)
    if not other.valid(x + delta):
        raise ValueError("perturbed EI state outside physiological bounds")
    shifted = path(other, x + delta)
    out = dict(
        time=times,
        control=baseline,
        perturbed=shifted,
        distance=np.linalg.norm(shifted - baseline, axis=1),
    )
    if delta_w is None:
        a = np.column_stack([model.jac(x), model.f(x)])
        a = np.vstack([a, np.zeros(a.shape[1])])
        out["affine"] = x + np.array(
            [(expm(t * a) @ np.r_[delta, 1])[:-1] for t in times]
        )
    return out
