"""Low-rank connectivity and latent vector fields."""

import numpy as np
from numpy.polynomial.hermite import hermgauss


def spectrum(w, rank):
    u, s, vh = np.linalg.svd(w, full_matrices=False)
    if not 1 <= rank <= len(s) or s[0] == 0:
        raise ValueError("invalid rank or zero matrix")
    m = u[:, :rank] * np.sqrt(s[:rank] * len(w))
    n = vh[:rank].T * np.sqrt(s[:rank] * len(w))
    return dict(
        M=m,
        N=n,
        overlap=n.T @ m / len(w),
        singular=s,
        energy=np.cumsum(s * s) / (s @ s),
        relative_error=np.linalg.norm(s[rank:]) / np.linalg.norm(s),
    )


def reduced(m, n, k, bias=0.0, tau=1.0):
    """W=M N^T / units. x=bias + M k. Exact on this invariant affine subspace."""
    m, n, k = map(np.asarray, (m, n, k))
    if m.shape != n.shape or m.ndim != 2 or k.shape[-1] != m.shape[1] or tau <= 0:
        raise ValueError("factor mismatch")
    return (-k + np.tanh(k @ m.T + bias) @ n / len(m)) / tau


_nodes, _weights = hermgauss(200)


def mean_field(k, sigma, variances=None, fractions=None):
    """Zero-mean Gaussian populations. sigma[p]=E[n m^T | p]."""
    k = np.asarray(k, float)
    a = np.asarray(sigma, float)
    if a.ndim == 2:
        a = a[None]
    r = k.shape[-1]
    if a.ndim != 3 or a.shape[1:] != (r, r):
        raise ValueError("overlap dimensions")
    p = len(a)
    var = (
        np.broadcast_to(np.eye(r), a.shape)
        if variances is None
        else np.asarray(variances, float)
    )
    f = np.ones(p) / p if fractions is None else np.asarray(fractions, float)
    if (
        f.shape != (p,)
        or np.any(f < 0)
        or not np.isclose(f.sum(), 1)
        or var.shape != a.shape
        or not np.allclose(var, var.transpose(0, 2, 1))
        or np.linalg.eigvalsh(var).min() < -1e-10
    ):
        raise ValueError("invalid population weights or covariance")
    flow = -k
    for w, v, s in zip(f, var, a):
        d = np.einsum("...i,ij,...j->...", k, v, k)
        gain = (
            (1 - np.tanh(np.sqrt(2 * np.maximum(0, d))[..., None] * _nodes) ** 2)
            @ _weights
            / np.sqrt(np.pi)
        )
        flow = flow + w * (k @ s.T) * gain[..., None]
    return flow


def populations(features, components=2, seed=42):
    """Fit joint loading vectors by full-covariance Gaussian mixture, resample and retain labels."""
    from sklearn.mixture import GaussianMixture

    g = GaussianMixture(n_components=components, n_init=5, random_state=seed).fit(
        features
    )
    x, y = g.sample(len(features))
    idx = np.random.default_rng(seed).permutation(len(y))
    return dict(
        labels=g.predict(features),
        posterior=g.predict_proba(features),
        weights=g.weights_,
        means=g.means_,
        covariances=g.covariances_,
        resampled=x[idx],
        sample_labels=y[idx],
        bic=g.bic(features),
        converged=g.converged_,
    )
