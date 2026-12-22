from model import np, setup, cases, dataset, pack


class Compressor:
    def __init__(self, row):
        r = int(row["rank"])
        s = int(row["seed"])
        sep = float(row["C_separation_weight"])
        w, _ = setup("C", r, s, True)
        A, B, U, b, O, o = w
        A[:48, 4:] = np.random.default_rng(542 + s).normal(0, 0.02, (48, r - 4))
        B[4:] *= 2.0
        self.r = r
        self.w = w
        self.sep = sep
        self.x = pack([A, B, U[:6], b])
        self.code = np.pad(
            3
            * np.array(
                [
                    [np.cos(l * np.pi / 3), np.sin(l * np.pi / 3), d, 2 * st - 3]
                    for l, d, st in cases
                ]
            ),
            ((0, 0), (0, r - 4)),
        )
        angles = np.arange(6) * np.pi / 3
        H = np.zeros((r, 17))
        H[0, :6] = np.cos(angles)
        H[1, :6] = np.sin(angles)
        H[2, 6:8] = [-1, 1]
        H[3, 8:10] = [-1, 1]
        self.H = H
        self.stim = dataset("C", 24)[0][0][:, :, :6]
        self.heads = dataset("C", 24)[3]
        self.i, self.j = np.triu_indices(24, 1)
        self.margin = float(row["C_margin_ratio"]) * np.sqrt(
            np.mean((self.code[self.i] - self.code[self.j]) ** 2, 1)
        )

    def params(self, v):
        r = self.r
        return (
            v[: 90 * r].reshape(90, r),
            v[90 * r : 180 * r].reshape(r, 90),
            v[180 * r : 180 * r + 540].reshape(6, 90),
            v[180 * r + 540 :],
        )

    def decode(self, v):
        A, B, u, b = self.params(v)
        U = self.w[2].copy()
        U[:6] = u
        return [A, B, U, b, A @ self.H, self.w[-1]]

    def fg(self, v, mu, lam):
        A, B, U, b = self.params(v)
        r = self.r
        code = self.code
        z = np.zeros((40, 24, r))
        f = np.empty((39, 24, 90))
        stim = self.stim @ U + b
        for t in range(39):
            f[t] = np.tanh(z[t] @ B + stim[t])
            z[t + 1] = 0.2 * z[t] + 0.8 * (f[t] @ A)
        val = z[18] - code
        loss = np.mean(val**2)
        gz = np.zeros_like(z)
        gz[18] = 2 * val / val.size
        for t in [23, 39]:
            for sl, tar in self.heads:
                P = self.H[:, sl]
                logit = z[t - 3 : t + 1] @ P
                logit -= logit.max(-1, keepdims=True)
                p = np.exp(logit)
                a = p.sum(-1, keepdims=True)
                loss += np.sum(tar * (np.log(a) - logit)) / 576
                gz[t - 3 : t + 1] += ((p / a - tar) @ P.T) / 576
            if self.sep:
                diff = z[t, self.i] - z[t, self.j]
                norm = np.sqrt((diff**2).mean(1) + 1e-20)
                gap = np.maximum(0, self.margin - norm)
                loss += self.sep * 0.5 * np.mean(gap**2)
                grad = (-self.sep * gap / norm / (len(gap) * r))[:, None] * diff
                np.add.at(gz[t], self.i, grad)
                np.add.at(gz[t], self.j, -grad)
        dp = np.empty_like(f)
        for t in reversed(range(39)):
            u = gz[t + 1]
            dp[t] = 0.8 * (u @ A.T) * (1 - f[t] ** 2)
            gz[t] += 0.2 * u + dp[t] @ B.T
        dA = 0.8 * f.reshape(-1, 90).T @ gz[1:].reshape(-1, r)
        dp = dp.reshape(-1, 90)
        dB = z[:-1].reshape(-1, r).T @ dp
        db = dp.sum(0)
        dU = self.stim.reshape(-1, 6).T @ dp
        F = np.tanh(code @ B + b)
        D = 1 - F * F
        e = F @ A - code
        loss += mu * np.mean(e**2)
        g = 2 * mu * e / e.size
        dA += F.T @ g
        dd = (g @ A.T) * D
        K = 0.2 * np.eye(r) + 0.8 * (B * D[:, None]) @ A
        loss += lam * np.mean(K * K)
        g = 0.8 * 2 * lam * K / K.size
        dA += np.einsum("bi,ji,bjk->ik", D, B, g, optimize=True)
        Q = g @ A.T
        dB += np.sum(Q * D[:, None], 0)
        dd += np.sum(Q * B[None], 1) * (-2 * F * D)
        dB += code.T @ dd
        db += dd.sum(0)
        return loss, pack([dA, dB, dU, db])
