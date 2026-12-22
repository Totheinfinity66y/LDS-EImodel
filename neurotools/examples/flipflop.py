"""Independent FORCE retraining, Sussillo & Barak §6.2. See PLAN.md for scope."""

import numpy as np
from itertools import product
from pathlib import Path
from lds_tools.dynamics import Model, fixed_points


def train(n=128, seed=42, pulses=900):
    rng = np.random.default_rng(seed)
    J = rng.normal(size=(n, n)) * 0.85 / np.sqrt(n)
    F = rng.uniform(-1, 1, (n, 3))
    B = rng.normal(size=(n, 3)) * 2
    P = np.eye(n)
    read = np.zeros((3, n))
    x = np.zeros(n)
    target = np.zeros(3)
    for _ in range(pulses):
        i = rng.integers(3)
        target[i] = rng.choice([-1, 1])
        for t in range(rng.integers(25, 60)):
            r = np.tanh(x)
            z = read @ r
            x += 0.1 * (-x + J @ r + F @ z + (B[:, i] * target[i] if t < 5 else 0))
            if t % 2 == 0:
                k = P @ r
                g = k / (1 + r @ k)
                read -= np.outer(z - target, g)
                P -= np.outer(g, k)
    W = J + F @ read
    model = Model(W)
    paths = []
    targets = []
    for state in product((-1, 1), repeat=3):
        for bit in range(3):
            x = np.zeros(n)
            for i in range(3):
                for t in range(40):
                    x += 0.1 * (model.f(x) + (B[:, i] * state[i] if t < 5 else 0))
            path = [x.copy()]
            goal = np.array(state)
            goal[bit] *= -1
            for t in range(100):
                x += 0.1 * (model.f(x) + (B[:, bit] * goal[bit] if t < 5 else 0))
                path.append(x.copy())
            paths.append(path)
            targets.append([state, goal])
    paths = np.array(paths)
    decoded = np.tanh(paths) @ read.T
    ok = (np.sign(decoded[:, [0, -1]]) == targets).all(axis=(1, 2))
    return dict(
        W=W,
        J=J,
        F=F,
        B=B,
        read=read,
        paths=paths,
        decoded=decoded,
        correct=ok,
        targets=targets,
    )


if __name__ == "__main__":
    Path("runs").mkdir(exist_ok=True)
    a = train()
    print("correct transitions", a["correct"].sum(), flush=True)
    z = a["paths"].reshape(-1, len(a["W"]))
    seeds = z[np.random.default_rng(42).choice(len(z), 600, replace=False)]
    r = fixed_points(Model(a["W"]), seeds, max_eval=120)
    print(
        "points",
        len(r["points"]),
        np.unique(r["unstable_dim"], return_counts=True),
        sum(r["group"] == -1),
    )
    np.savez_compressed(Path("runs/flip.npz"), kind="tanh", **a, **r)
