"""Frozen WM_Plain_v11 experiment adapter. Source equations at LDS-EImodel 70b952a.

Only the numeric leaves are read. No training module, compiled tape, network
connection or external Python code is needed. Arrays use the unit-last convention.
"""

import re
from itertools import product

import numpy as np
from scipy.special import expit

CONDITIONS = np.array(list(product(range(6), [-1, 1], [1, 2])))
L, D, S = CONDITIONS.T
SEQUENCES = np.stack([L, L + D, L + D * (1 + S), L + D * (2 + S)], axis=1) % 6
GRAY = np.array(
    [[1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 1, 1], [0, 0, 1], [1, 0, 1]], float
)
# final128_tied.npz rho at 0, 6, 18, 42. WM_Mini_E5/student.py.
RHO = np.r_[
    np.ones(5),
    np.repeat([1.0766958126838864, 1.0010475165073731, 1.1957746280222383, 1.25], 3),
]
KEY = re.compile(r"locked_joint_([ABCD])([0-9]{1,9})_work")
DELAYS = (40, 80, 1000)
SAMPLES = np.array([0, 20, 40, 60, 80, 100, 200, 400, 600, 800, 1000])


def ring(y):
    a, b, c = np.moveaxis(y, -1, 0)
    return np.stack(
        [
            a * (a - b - c) ** 2,
            a * b * (a + b) / 2,
            b * (b - a - c) ** 2,
            b * c * (b + c) / 2,
            c * (c - a - b) ** 2,
            a * c * (a + c) / 2,
        ],
        -1,
    )


class Frozen:
    kind = "continuous"
    n = 17
    # The fixed-point solver reads len(W) only. These graphs have no single
    # dense recurrent W; never expose this placeholder as connectivity.
    W = np.empty((17, 0))

    def __init__(self, arm, weights):
        if (
            weights.shape != (36,)
            or not np.isfinite(weights).all()
            or weights.dtype.kind != "f"
        ):
            raise ValueError("expected 36 finite floating point parameters per student")
        self.w = weights.astype(float)
        self.additive = arm in "AB"
        self.tau = (
            np.repeat([35.0, 2.0, 2.0, 4.0, 8.0, 16.0, 32.0], [6, 6, 1, 1, 1, 1, 1])
            if self.additive
            else np.repeat([5.0, 10.5], [5, 12])
        )
        self.rho = np.ones(17) if self.additive else RHO
        self.pair = (0, 5) if self.additive else (3, 4)
        self.axes = (
            ("slow channel 0", "slow channel 5")
            if self.additive
            else ("direction D", "step S")
        )
        self.bounds = np.column_stack([np.zeros(17), 1 / (1 + self.rho)])

    def _ordinary(self, x, u, go):
        # WM_Plain_v11/models.py Ordinary with the two pooled symbol channels.
        a, b, z = x[..., :6], x[..., 6:12], x[..., 12:]
        ma, mb = a.mean(-1, keepdims=True), b.mean(-1, keepdims=True)
        w = self.w

        def group(i, h):
            pool = (
                w[i + 2] * ma
                + w[i + 3] * mb
                + w[i + 5] * go
                + w[i + 6]
                + (z[..., :h] @ w[i + 7 : i + 7 + h])[..., None]
            )
            return a * w[i] + b * w[i + 1] + w[i + 4] * u + pool

        current = np.concatenate(
            [
                group(0, 2),
                group(9, 5),
                w[31] * ma + w[32] * mb + w[21:26] * go + w[26:31],
            ],
            -1,
        )
        return current, np.concatenate([w[33] * a + w[34] * b + w[35], 0 * ma], -1)

    def _routed(self, x, u, go):
        # WM_ABCD_Scale/graph.py Graph.bio, native 17-unit case.
        w = self.w
        a, b, c, d, s = np.moveaxis(x[..., :5] * 2, -1, 0)
        loc = ring(x[..., :3] * 2)
        r = a * b * c
        good = a + b + c - a * b - a * c - b * c
        mem = np.stack([a - r, b - r, c - r, d * good, s * good], -1)

        def detect(k):
            return (np.roll(loc, k, -1) * u).sum(-1)

        sens = np.concatenate(
            [
                ((1 - a) * (1 - b) * (1 - c))[..., None] * (u @ GRAY),
                np.stack([detect(1), (1 - d) * detect(-2) + d * detect(2)], -1),
            ],
            -1,
        )
        i = np.array([0, 0, 0, 3, 6])
        mem = w[i] + mem * w[i + 1] + sens * w[i + 2]
        y = (x[..., 5:] * (1 + RHO[5:])).reshape(*x.shape[:-1], 4, 3)
        q = ring(y)

        def mix(j, k):
            z = q[..., j, :]
            return (1 - d[..., None]) * np.roll(z, -k, -1) + d[..., None] * np.roll(
                z, k, -1
            )

        h = (
            np.stack(
                [
                    loc * go,
                    mix(0, 1),
                    s[..., None] * mix(1, 1) + (1 - s[..., None]) * mix(1, 2),
                    mix(2, 1),
                ],
                -2,
            )
            @ GRAY
        )
        total = q.sum(-1)
        j = np.array([9, 14, 19, 23])
        bias = (
            w[j]
            + w[j + 3] * total[..., [1, 2, 3, 3]]
            + total[..., 3:4] * np.array([w[13], w[18], 0.0, 0.0])
        )
        curr = (
            bias[..., None]
            + w[j + 1, None] * (y * h / (0.001 + h))
            + w[j + 2, None] * h
        )
        out = (w[27:31, None] * q).sum(-2)
        blank = w[35] + total @ w[31:35]
        return np.concatenate(
            [mem, curr.reshape(*x.shape[:-1], 12)], -1
        ), np.concatenate([out, blank[..., None]], -1)

    def step(self, x, go=0.0, u=None):
        if u is None:
            u = np.zeros(6)
        current, y = (self._ordinary if self.additive else self._routed)(x, u, go)
        h = expit(current.real)
        if np.iscomplexobj(current):
            h = h + 1j * current.imag * h * expit(-current.real)
        return ((1 - self.rho * x) * h - x) / self.tau, y

    def current(self, x):
        """Recurrent current at zero external input, before the saturating response."""
        return (self._ordinary if self.additive else self._routed)(x, np.zeros(6), 0.0)[
            0
        ]

    def f(self, x):
        return self.step(x)[0]

    def jac(self, x, go=0.0):
        return self.step(x + 1j * 1e-24 * np.eye(self.n), go)[0].imag.T / 1e-24

    def valid(self, x):
        return bool(np.isfinite(x).all() and x.min() >= -1e-8 and x.max() <= 1 + 1e-8)


def replay(m):
    x = np.zeros((len(SEQUENCES), 17))
    for t in range(96):
        u = np.eye(6)[SEQUENCES[:, t // 26]] if t % 26 < 18 else None
        x = x + m.step(x, u=u)[0]
    keep = []
    silent = np.ones(len(x), bool)
    quiet = []
    for t in range(max(DELAYS) + 1):
        if t in SAMPLES:
            keep.append(x)
        if t in DELAYS:
            quiet.append(silent.copy())
        dx, y = m.step(x)
        silent &= y.argmax(-1) == 6
        x = x + dx
    waiting = np.stack(keep, axis=1)
    x = np.stack([waiting[:, np.searchsorted(SAMPLES, t)] for t in DELAYS])
    states = []
    outputs = []
    for t in range(121):
        states.append(x)
        dx, y = m.step(x, float(t < 16))
        outputs.append(y.argmax(-1))
        x = x + dx
    cue = np.stack(states, axis=2)
    labels = np.stack(outputs, axis=2)
    order = np.array(
        [
            [
                np.array_equal(a[(a != 6) & (a != np.r_[6, a[:-1]])], seq)
                for a, seq in zip(row, SEQUENCES)
            ]
            for row in labels
        ]
    )
    return {
        "states": waiting,
        "time": SAMPLES,
        "condition": CONDITIONS,
        "cue": cue,
        "labels": labels,
        "delays": np.array(DELAYS),
        "go_off": 16,
        "quiet": np.array(quiet),
        "order": order,
        "strict": order & np.array(quiet),
        "target": SEQUENCES,
    }
