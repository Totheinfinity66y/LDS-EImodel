"""Row-vector RNN and exact reverse-mode derivatives. No recurrent clipping."""

from functools import lru_cache
import itertools
import numpy as np
from plans import split

cases = list(itertools.product(range(6), (-1, 1), (1, 2)))


def sequence(l, d, s):
    return [l, (l + d) % 6, (l + d + d * s) % 6, (l + 2 * d + d * s) % 6]


def data(mode, d=8, go=True):
    g = 15 + d
    T = g if mode == "C" else g + 25
    rows = [
        (m, c)
        for m in ("s" if mode == "C" else ("d" if mode == "D" else "sd"))
        for c in cases
    ]
    n = len(rows)
    x = np.zeros((T, n, 17))
    y = np.full((T, n), 6)
    a = []
    for i, (m, (l, v, s)) in enumerate(rows):
        p = sequence(l, v, s)
        a.append((l, int(v > 0), s - 1))
        if m == "s":
            for j, w in enumerate(p):
                x[4 * j : 4 * j + 3, i, w] = 1
        else:
            x[10:15, i, [6 + l, 12 + int(v > 0), 14 + s - 1]] = 1
        if mode != "C" and go:
            x[g : g + 3, i, -1] = 1
            for j, w in enumerate(p):
                y[g + 2 + 5 * j : g + 6 + 5 * j, i] = w
    return x, np.array(a), y, g


def soft(z):
    p = np.exp(z - z.max(-1, keepdims=True))
    return p / p.sum(-1, keepdims=True)


def strict(out, ds, mode):
    x, a, y, g = ds
    z = np.ones(len(a), bool)
    if mode != "D":
        for j, (lo, hi) in enumerate([(0, 6), (6, 8), (8, 10)]):
            z &= (out[g - 4 : g, :, lo:hi].argmax(2) == a[:, j]).all(0)
    if mode != "C":
        p = soft(out[:, :, 10:])
        pred = p.argmax(2)
        mx = p.max(2)
        second = np.partition(p, -2, axis=2)[:, :, -2]
        z &= ((pred == y) & ((y == 6) | ((mx > 0.5) & (mx - second > 0.1)))).all(0)
    return int(z.sum())


def forward(w, x, alpha):
    A, B, U, b, O, o = w
    h = np.zeros((len(x) + 1, x.shape[1], len(b)))
    f = np.empty_like(h[1:])
    pre = x @ U + b
    for i in range(len(x)):
        f[i] = np.tanh((h[i] @ A) @ B + pre[i])
        h[i + 1] = (1 - alpha) * h[i] + alpha * f[i]
    return h, f, h[1:] @ O + o


@lru_cache(None)
def dataset(mode, d):
    ds = data(mode, d)
    x, a, y, g = ds
    T, n = x.shape[:2]
    target = np.eye(7)[y]
    weights = np.where(
        y == 6, 0.55 / max(1, (y == 6).sum()), 1 / max(1, (y != 6).sum())
    )[:, :, None]
    heads = [
        (slice(lo, hi), np.eye(hi - lo)[a[:, j]])
        for j, (lo, hi) in enumerate([(0, 6), (6, 8), (8, 10)])
    ]
    return ds, target, weights, heads


def setup(mode, r, seed, structured=True):
    rng = np.random.default_rng(seed)
    n = 90
    U = rng.normal(0, 0.55, (17, n))
    b = np.zeros(n)
    O = rng.standard_normal((n, 17)) / np.sqrt(n)
    o = np.zeros(17)
    A = rng.standard_normal((n, r)) / np.sqrt(n)
    B = 0.8 * rng.standard_normal((r, n)) / np.sqrt(r)
    Z = np.zeros((4, n))
    angles = np.arange(24) * np.pi / 3
    Z[0, :24] = np.cos(angles)
    Z[1, :24] = np.sin(angles)
    Z[2, 24:36] = 1
    Z[3, 36:48] = 1
    a = np.arange(6) * np.pi / 3
    E = np.zeros((10, 4))
    E[:6, 0] = np.cos(a)
    E[:6, 1] = np.sin(a)
    E[6:8, 2] = [-1, 1]
    E[8:, 3] = [-1, 1]
    codes = np.array([E[l] + E[6 + int(d > 0)] + E[7 + s] for l, d, s in cases])
    T = 1.65 * codes @ Z
    mem = np.tanh(T)
    if structured:
        A[:, :4] = Z.T / np.sqrt(12)
        B[:4] = np.linalg.lstsq(mem @ A[:, :4], T, rcond=None)[0]
        if r > 4:
            A[:48, 4:] = 0
            B[4:] *= 0.65
        U[6:16] = 0.8 * E @ Z
        assert abs(np.tanh(mem @ A @ B) - mem).max() < 1e-9
    if mode == "I":
        mem = np.vstack([mem, mem])
    return [A, B, U, b, O, o], mem


def jacpen(w, H, weight=0.04):
    A, B, U, b, O, o = w
    n, r = H.shape[0], B.shape[0]
    f = np.tanh((H @ A) @ B + b)
    D = 1 - f * f
    K = 0.2 * np.eye(r) + 0.8 * ((B[None] * D[:, None]) @ A)
    powers = [K]
    for i in range(3):
        powers.append(powers[-1] @ powers[-1])
    cost = weight * np.mean(np.log1p(np.sum(powers[-1] ** 2, (1, 2))))
    g = (
        weight
        * 2
        / n
        * powers[-1]
        / (1 + np.sum(powers[-1] ** 2, (1, 2), keepdims=True))
    )
    for M in powers[:-1][::-1]:
        V = M.swapaxes(1, 2)
        g = g @ V + V @ g
    g *= 0.8
    dA = np.einsum("bi,ji,bjk->ik", D, B, g, optimize=True)
    Q = g @ A.T
    dB = np.sum(Q * D[:, None], 0)
    pre = np.sum(Q * B[None], 1) * (-2 * f * D)
    dA += H.T @ (pre @ B.T)
    dB += (H @ A).T @ pre
    return cost, (pre @ B.T) @ A.T, dA, dB, pre.sum(0)


def tr(a):
    return a.swapaxes(-1, -2)


def penalty(w, H, wt):
    # J=aI+AV, J^8=a^8 I+A T V. T=(K+aI)(K^2+a^2 I)(K^4+a^4 I).
    A, B, U, b, O, o = w
    f = np.tanh((H @ A) @ B + b)
    D = 1 - f * f
    V = B * (0.8 * D[:, None, :])
    K = V @ A
    eye = np.eye(len(B))
    K0 = K + 0.2 * eye
    K2 = K0 @ K0
    K4 = K2 @ K2
    X = K0 + 0.2 * eye
    Y = K2 + 0.04 * eye
    Z = K4 + 0.0016 * eye
    T2 = X @ Y
    T = T2 @ Z
    # L=||A T V||^2 + 2 a^8 tr(TVA) + 90 a^16
    eps = 0.2**8
    U0 = A @ T
    VV = V @ tr(V)
    vv = U0 @ VV
    sq = (U0 * vv).sum((1, 2)) + 2 * eps * (U0 * tr(V)).sum((1, 2)) + 90 * eps * eps
    value = wt * np.log1p(sq).mean()
    p = (2 * wt / len(H) / (1 + sq))[:, None, None]
    dU = (vv + eps * tr(V)) * p
    dV = ((tr(U0) @ U0) @ V + eps * tr(U0)) * p
    dA = (dU @ tr(T)).sum(0)
    dT = A.T @ dU
    dz = tr(T2) @ dT
    d2 = dT @ tr(Z)
    dy = tr(X) @ d2 + dz @ tr(K2) + tr(K2) @ dz
    dk = d2 @ tr(Y) + dy @ tr(K0) + tr(K0) @ dy
    dV += dk @ A.T
    dA += (tr(V) @ dk).sum(0)
    dp = (-1.6 * f * D) * (dV * B).sum(1)
    dv = (dV * (0.8 * D[:, None, :])).sum(0)
    dz = dp @ B.T
    return value, dz @ A.T, dA + H.T @ dz, dv + (H @ A).T @ dp, dp.sum(0)


def pack(w):
    return np.concatenate([z.reshape(-1) for z in w])


def initialize(row):
    m, r, s, arm = row["mode"], row["rank"], int(row["seed"]), row["arm"]
    g = float(row["gain"])
    dense = r == "Dense"
    r = 90 if dense else int(r)
    w, mem = setup(m, r, s, arm == "E")
    if row["init"] == "iid_gaussian" or arm == "E":
        return w, mem
    A, B = w[:2]
    scale = g * np.sqrt(90 / r)
    if arm == "F":
        A = np.eye(90)
    elif arm == "B":
        c = float(row["overlap"])
        B = c * A.T + np.sqrt(1 - (c / scale) ** 2) * B
    elif arm in ("C", "D"):
        q, h = np.linalg.qr(np.c_[A, B.T])
        q *= np.sign(np.diag(h))
        A = q[:, :r]
        M = float(row["overlap"]) * np.eye(r)
        if arm == "D":
            cycles = split(row["periods"])
            rho = float(row["rho"])
            for idx, p in enumerate(cycles):
                j = r - 2 * (len(cycles) - idx)
                t = 2 * np.pi / p
                M[j : j + 2, j : j + 2] = (
                    rho * np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
                    - 0.2 * np.eye(2)
                ) / 0.8
        B = M @ A.T + np.linalg.cholesky(scale**2 * np.eye(r) - M @ M.T) @ q[:, r:].T
        if not np.allclose(B @ A, M, atol=1e-11):
            raise ArithmeticError("orthogonal construction")
    elif arm != "A":
        raise ValueError(arm)
    if arm in ("A", "B", "F"):
        B *= g * np.sqrt(90) / np.linalg.norm(A @ B)
    return [A, B] + w[2:], mem


def heads_loss(out, m, d, aux):
    (x, a, y, g), target, mask, heads = dataset(m, d)
    grad = np.zeros_like(out)
    loss = 0.0

    def term(view, tar, wt):
        v = view - view.max(-1, keepdims=True)
        p = np.exp(v)
        den = p.sum(-1, keepdims=True)
        return (wt * tar * (np.log(den) - v)).sum(), wt * (p / den - tar)

    if m != "D" or aux:
        for sl, tar in heads:
            l, grad[g - 4 : g, :, sl] = term(
                out[g - 4 : g, :, sl], tar, 1 / (12 * len(a))
            )
            loss += l
    if m != "C":
        l, grad[:, :, 10:] = term(out[:, :, 10:], target, mask)
        loss += l
    return loss, grad


class Network:
    def __init__(self, row):
        self.row = row
        self.mode = row["mode"]
        self.dense = row["rank"] == "Dense"
        w, self.mem = initialize(row)
        self.A = w[0]
        free = w[int(self.dense) :]
        self.shapes = [a.shape for a in free]
        self.idx = np.cumsum([a.size for a in free])[:-1]
        self.x = pack(free)
        self.jacfn = (
            penalty if row.get("jacobian") == "full" and not self.dense else jacpen
        )

    def decode(self, v):
        w = [x.reshape(sh) for x, sh in zip(np.split(v, self.idx), self.shapes)]
        return ([self.A] + w) if self.dense else w

    def adam_args(self, st, it, n):
        z = self.row
        args = dict(aux=bool(int(z["auxiliary_LDS"])))
        if st == 0:
            delay = int(z["aux_start_step"])
            length = int(z["aux_ramp_steps"])
            gain = 1.0 if not length else min(1.0, max(0.0, (it - delay) / length))
            args.update(
                slow=gain * float(z["slow_weight"]),
                templ=gain
                * int(z["hidden_template"])
                * (0.3 + 1.7 * max(0.0, 1 - 2 * it / n)),
            )
        else:
            args.update(
                var=split(z["variance_weights"])[st],
                jweight=float(z["K8_penalty_adam3"]) if st == 2 else 0.0,
            )
        return args

    def polish(self, v, st):
        z = self.row
        scales = split(z["DI_speed_weights"])
        a, b = self.fg(v, 8)
        c, e = self.fg(
            v,
            24,
            hold=float(z["DI_hold_weight"]),
            speed=scales[st] if scales else 0.0,
            jweight=float(z["DI_K8_penalty"]),
        )
        return a + c, b + e

    def fg(
        self,
        v,
        d,
        aux=False,
        slow=0.0,
        templ=0.0,
        var=0.0,
        jweight=0.0,
        hold=0.0,
        speed=0.0,
    ):
        w = self.decode(v)
        A, B, U, b, O, o = w
        x, a, y, g = dataset(self.mode, d)[0]
        T, n = x.shape[:2]
        h, f, out = forward(w, x, 0.8)
        loss, grad = heads_loss(out, self.mode, d, aux)
        go = grad.reshape(-1, 17)
        dO = h[1:].reshape(-1, 90).T @ go
        dh = (go @ O.T).reshape(T, n, 90)
        dp = np.empty_like(f)
        if slow:
            diff = h[19 : g + 1] - h[18:g]
            loss += slow * np.mean(diff**2)
            q = 2 * slow * diff / diff.size
            dh[18:g] += q
            dh[17 : g - 1] -= q
        if templ:
            diff = h[19 : g + 1] - self.mem
            loss += templ * np.mean(diff**2)
            dh[18:g] += 2 * templ * diff / diff.size
        if var:
            H = h[21 : g + 1]
            diff = H - H.mean(0)
            loss += var * np.mean(diff**2)
            dh[20:g] += 2 * var * diff / diff.size
        for scale, t in [(hold, 23), (speed, g - 1)]:
            if scale:
                diff = h[g] - h[t]
                loss += scale * np.mean(diff**2)
                q = 2 * scale * diff / diff.size
                dh[g - 1] += q
                dh[t - 1] -= q
        qa = qb = qo = 0
        if jweight:
            cost, qh, qa, qb, qo = self.jacfn(w, h[g], jweight)
            loss += cost
            dh[g - 1] += qh
        for t in range(T - 1, -1, -1):
            dp[t] = 0.8 * dh[t] * (1 - f[t] ** 2)
            if t:
                dh[t - 1] += 0.2 * dh[t] + (dp[t] @ B.T) @ A.T
        dq = dp.reshape(-1, 90)
        h0 = h[:-1].reshape(-1, 90)
        grads = [
            (h0 @ A).T @ dq + qb,
            x.reshape(-1, 17).T @ dq,
            dq.sum(0) + qo,
            dO,
            go.sum(0),
        ]
        if not self.dense:
            grads.insert(0, h0.T @ (dq @ B.T) + qa)
        return loss, pack(grads)


def make(row):
    if row["init"] == "structured_ring":
        from compression import Compressor

        return Compressor(row)
    return Network(row)
