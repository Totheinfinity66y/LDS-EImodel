"""Bondanelli & Ostojic, two-population continuous-time peak gain."""

import numpy as np


def two_population_peak(trace, det, delta):
    """Real-spectrum 2x2 J with generator J-I and Δ=(J12-J21)/2. Unstable points masked."""
    h, det, delta = np.broadcast_arrays(np.asarray(trace, float) / 2, det, delta)
    if np.any(h * h - det < -1e-10):
        raise ValueError("real spectrum required")
    d = np.sqrt(np.maximum(0, h * h - det))
    a = 1 - h
    b = np.hypot(d, delta)
    stable = a > d
    active = stable & (b > a)
    # d/dt log gain = -a + b cosh(dt)/sqrt(1+(b sinh(dt)/d)^2).
    y = np.zeros_like(a)
    y[active] = np.sqrt(
        ((b - a) * (b + a))[active] / (b * b * (a - d) * (a + d))[active]
    )
    t = np.divide(np.arcsinh(d * y), d, out=y.copy(), where=d > 0)
    g = np.exp(np.arcsinh(b * y) - a * t)
    return np.where(stable, t, np.nan), np.where(stable, g, np.nan)
