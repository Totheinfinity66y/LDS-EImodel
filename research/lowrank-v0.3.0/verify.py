"""Zero-update preflight. No scheduler access and no optimizer invocation."""

from train import make, grid, phases, lb_fun, digest, checked, np, BATCHES
from collections import Counter, defaultdict
import argparse


def check_manifest():
    for batch in BATCHES:
        jobs = checked(batch)
        pairs = defaultdict(set)
        cnt = Counter()
        for row in jobs:
            m = row["mode"]
            model = make(row)
            w = model.decode(model.x)
            assert (
                np.isfinite(model.x).all()
                and w[0].shape[0] == 90
                and w[1].shape[1] == 90
            )
            pairs[row["pair"]].add(digest(w))
            cnt[m] += 1
            ph = list(phases(row))
            assert len(ph) == (
                3 if row["init"] == "structured_ring" else (6 if m == "I" else 4)
            )
            if batch == "rank720":
                A, B = w[:2]
                if row["arm"] != "E":
                    np.testing.assert_allclose(
                        np.linalg.norm(A @ B) / np.sqrt(90), 0.8, atol=1e-12
                    )
                if row["arm"] == "D":
                    eig = np.linalg.eigvals(0.2 * np.eye(len(B)) + 0.8 * B @ A)
                    assert np.allclose(np.abs(eig), 0.96, atol=1e-10)
                    assert sum(eig.imag > 1e-7) == len(row["periods"].split("|"))
                if row["arm"] == "F":
                    np.testing.assert_array_equal(A, np.eye(90))
        if batch == "dev80":
            assert cnt == {"C": 16, "D": 32, "I": 32} and all(
                len(v) == 1 for v in pairs.values()
            )
        else:
            assert cnt == {"C": 200, "D": 210, "I": 310} and Counter(
                x["arm"] for x in jobs
            ) == dict(A=140, B=140, C=140, D=140, E=130, F=30)
        print(batch, dict(cnt), len(jobs), "OK")


def numeric():
    rng = np.random.default_rng(406)
    checks = 0
    profiles = set()
    for batch in BATCHES:
        for row in checked(batch):
            m = row["mode"]
            key = (
                batch,
                m,
                row["arm"],
                row["rank"]
                if batch == "dev80"
                else "r3"
                if row["rank"] == "3"
                else "other",
            )
            if key in profiles:
                continue
            profiles.add(key)
            obj = make(row)
            x = obj.x.copy()
            if row["init"] == "structured_ring":
                x[: 90 * int(row["rank"])] *= 0.6
            w = obj.decode(x)
            score, hist = grid(w, m)
            assert np.isfinite(score).all()
            assert len(hist) == 7 and hist[-1]["d"] == 24
            for tag, i, n, rate, lo, hi in phases(row):
                if not rate and i > 0:
                    continue
                if rate:
                    args = obj.adam_args(i, 1800, n)

                    def fn(z):
                        return obj.fg(z, 11, **args)
                else:
                    fn = lb_fun(obj, row, i)
                val, G = fn(x)
                assert np.isfinite(val) and np.isfinite(G).all()
                vec = rng.normal(size=len(x))
                vec /= np.linalg.norm(vec)
                eps = 1e-5
                deriv = (fn(x + eps * vec)[0] - fn(x - eps * vec)[0]) / (2 * eps)
                np.testing.assert_allclose(
                    deriv, G @ vec, rtol=3e-5, atol=2e-6, err_msg=row["id"] + tag
                )
                checks += 1
            if row["arm"] == "delayed":
                assert [
                    obj.adam_args(0, i, 3200)["slow"] for i in (0, 1599, 1800, 2000)
                ] == [0, 0, 1.5, 3]
    print("profiles", len(profiles), "directional derivatives", checks, "OK")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("do not disable assertions")
    p = argparse.ArgumentParser()
    p.add_argument("--numeric", action="store_true")
    z = p.parse_args()
    check_manifest()
    if z.numeric:
        numeric()
