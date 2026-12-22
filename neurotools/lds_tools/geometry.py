"""Sequence geometry. Columns are grouped by rank, then by item."""

import numpy as np


def fit_weights(activity, labels, items=6):
    """OLS with centered contrasts. Reject confounded designs."""
    x = np.asarray(activity, float)
    y = np.asarray(labels)
    if (
        x.ndim != 2
        or y.ndim != 2
        or len(x) != len(y)
        or not np.issubdtype(y.dtype, np.integer)
        or y.min() < 0
        or y.max() >= items
    ):
        raise ValueError(
            "need [trial,unit] responses and zero-based integer [trial,rank] labels"
        )
    design = np.eye(items)[y].reshape(len(y), -1)
    design -= design.mean(0)
    beta, _, rank, _ = np.linalg.lstsq(design, x - x.mean(0), rcond=None)
    if rank != y.shape[1] * (items - 1):
        raise ValueError(f"confounded item/rank design (rank {rank})")
    return beta.T


def _planes(w, items):
    if w.ndim != 2 or w.shape[1] % items or not w.shape[1] or items < 3:
        raise ValueError("expected [units, ranks * items]")
    planes = []
    for b in np.split(w, w.shape[1] // items, axis=1):
        centered = b - b.mean(1, keepdims=True)
        u, s, _ = np.linalg.svd(centered, full_matrices=False)
        if len(s) < 2 or s[1] <= s[0] * 1e-10:
            raise ValueError("rank-deficient plane")
        # As in mainlen3.m, anchor item 3 and use its neighbors for handedness.
        q = u[:, :2]
        a = np.arctan2(*(centered[:, 2] @ q)[::-1])
        q = q @ np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        if (centered[:, 1] - centered[:, 3 % items]) @ q[:, 1] > 0:
            q[:, 1] *= -1
        planes.append(
            (
                q,
                centered.T @ q,
                s**2 / (s @ s),
                bool(len(s) > 2 and s[1] - s[2] < s[0] * 1e-7),
            )
        )
    return planes


def _compare(a, b):
    cos = np.linalg.svd(a[0].T @ b[0], compute_uv=False)
    angle = np.degrees(np.arccos(np.minimum(1.0, cos)))
    score = a[1]
    vaf = np.linalg.norm(score @ (a[0].T @ b[0])) ** 2 / np.linalg.norm(score) ** 2
    return angle, vaf


def sequence_geometry(weights_pool, items=6, weights_pool0=None):
    """Source rows → target columns. VAF denominator is the rank-two reconstruction."""
    w = np.asarray(weights_pool, float)
    planes = _planes(w, items)
    p = len(planes)
    angles = np.empty((p, p, 2))
    vaf = np.empty((p, p))
    for i, a in enumerate(planes):
        for j, b in enumerate(planes):
            angles[i, j], vaf[i, j] = _compare(a, b)
    out = dict(
        basis=np.stack([a[0] for a in planes]),
        scores=np.stack([a[1] for a in planes]),
        explained=np.stack([a[2] for a in planes]),
        ambiguous_plane=np.array([a[3] for a in planes]),
        angles_deg=angles,
        first_angle_deg=angles[:, :, 0],
        vaf=vaf,
    )
    if weights_pool0 is not None:
        z = np.asarray(weights_pool0, float)
        if z.ndim != 4 or z.shape[:3] != (*w.shape, 2) or not z.shape[3]:
            raise ValueError("expect [units,items*ranks,2,repeats]")
        # Preserve both within-rank directions across halves and all between-rank entries.
        arrays = []
        for k in range(z.shape[3]):
            a, b = (_planes(z[:, :, i, k], items) for i in (0, 1))

            def pair(x, y):
                angle, f = _compare(x, y)
                return [*angle, f, _compare(y, x)[1]]

            arrays.append(
                (
                    [[pair(x, y) for y in a] for x in a],
                    [pair(x, y) for x, y in zip(a, b)],
                )
            )
        out.update(
            between=np.stack([r[0] for r in arrays]),
            within=np.stack([r[1] for r in arrays]),
        )
    return out


def trajectories(states, reference=None, subtract_condition_mean=False, align_at=None):
    """Fit once and project every trial in a common plane. Alignment is display-only."""
    x = np.array(states, dtype=float, copy=True)
    if x.ndim != 3 or min(x.shape) < 2:
        raise ValueError("expected [trial,time,unit]")
    if subtract_condition_mean:
        x -= x.mean(axis=0)
    ref = x if reference is None else np.asarray(reference, float)
    if ref.ndim != 3 or ref.shape[-1] != x.shape[-1]:
        raise ValueError("incompatible reference")
    if subtract_condition_mean and reference is not None:
        ref = ref - ref.mean(0)
    z = ref.reshape(-1, ref.shape[-1])
    mu = z.mean(0)
    _, s, vt = np.linalg.svd(z - mu, full_matrices=False)
    if len(s) < 2 or s[1] <= s[0] * 1e-10:
        raise ValueError("rank-deficient reference")
    raw = (x - mu) @ vt[:2].T
    shown = raw if align_at is None else raw - raw[:, [align_at]]
    return dict(
        scores=raw, display=shown, basis=vt[:2].T, explained=s * s / (s @ s), center=mu
    )


def harmonic_weights(activity, labels, items=6):
    """First spatial harmonic only. A constrained LDS adaptation, not the saturated GLM."""
    y = np.asarray(labels)
    x = np.asarray(activity, float)
    if (
        x.ndim != 2
        or y.ndim != 2
        or len(x) != len(y)
        or not np.issubdtype(y.dtype, np.integer)
        or y.min() < 0
        or y.max() >= items
    ):
        raise ValueError("invalid labels or activity")
    angles = np.arange(items) * 2 * np.pi / items
    circle = np.stack((np.cos(angles), np.sin(angles)), axis=1)
    z = circle[y].reshape(len(y), -1)
    z -= z.mean(0)
    beta, _, rank, _ = np.linalg.lstsq(z, x - x.mean(0), rcond=None)
    if rank != z.shape[1]:
        raise ValueError("confounded harmonic design")
    return np.hstack([part.T @ circle.T for part in np.split(beta, y.shape[1])])
