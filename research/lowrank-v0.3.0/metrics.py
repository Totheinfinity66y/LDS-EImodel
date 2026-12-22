"""Public scoring functions independent of checkpoint selection."""

from model import np, data, dataset, soft, strict, heads_loss, forward, cases, itertools
from collections import defaultdict
from scipy.optimize import root
import csv


def dump(f, a):
    if a:
        with open(f, "w", newline="") as s:
            p = csv.DictWriter(s, fieldnames=a[0])
            p.writeheader()
            p.writerows(a)


def step(w, h, stim=0.0):
    A, B, U, b, O, o = w
    return 0.2 * h + 0.8 * np.tanh((h @ A) @ B + b + stim)


def jac(w, h):
    A, B, U, b, O, o = w
    return (
        0.2 * np.eye(B.shape[0])
        + 0.8 * (B * (1 - np.tanh((h @ A) @ B + b) ** 2)[..., None, :]) @ A
    )


def fp(w, hs):
    A, B, U, b, O, o = w

    def f(z):
        return np.tanh(z @ B + b) @ A - z

    def j(z):
        return ((B * (1 - np.tanh(z @ B + b) ** 2)) @ A - np.eye(B.shape[0])).T

    pts = []
    ev = []
    rec = []
    assign = []
    for i, h0 in enumerate(hs):
        for t in [8, 512]:
            h = h0[t]
            z0 = h @ A
            z = root(f, z0, jac=j, options={"xtol": 1.0e-11, "maxfev": 120}).x
            eq = np.tanh(z @ B + b)
            res = np.max(np.abs(step(w, eq) - eq))
            if res > 1e-8 or not np.isfinite(res):
                assign.append((i, t, -1, np.nan))
                continue
            id = next(
                (k for k, v in enumerate(pts) if np.max(abs(v - eq)) < 1.0e-5), len(pts)
            )
            if id == len(pts):
                pts.append(eq)
                e = np.linalg.eigvals(jac(w, eq))
                ev.append(e)
                rho = np.max(abs(e))
                rec.append(
                    dict(fp=id, rho=rho, residual=res, stable=int(rho < 1 - 1e-7))
                )
            assign.append((i, t, id, np.sqrt(np.mean((eq - h) ** 2))))
    return rec, assign, np.array(pts), np.array(ev)


def check(o, y):
    p = soft(o[..., 10:])
    v = p.argmax(-1)
    mx = p.max(-1)
    u = np.where((mx > 0.5) & (mx - np.partition(p, -2, axis=-1)[..., -2] > 0.1), v, 6)
    return (v == y) & (u == y), u


def evaluate(w, m, d, ds=None):
    x, a, y, g = data(m, d) if ds is None else ds
    h, f, o = forward(w, x, 0.8)
    n = len(a)
    mem = np.ones(n, bool)
    fac = []
    if m != "D":
        for i, (l, b) in enumerate([(0, 6), (6, 8), (8, 10)]):
            correct = (o[g - 4 : g, :, l:b].argmax(2) == a[:, i]).all(0)
            fac.append(int(correct.sum()))
            mem &= correct
    else:
        fac = [-1] * 3
    quiet = np.ones(n, bool)
    post = quiet.copy()
    event = quiet.copy()
    if m != "C":
        hit, pred = check(o, y)
        quiet = hit[:g].all(0)
        post = hit[g:].all(0)
        for i, v in enumerate(pred.T):
            event[i] = np.array_equal(
                v[(v != 6) & (v != np.r_[6, v[:-1]])], y[g + 2 : g + 18 : 5, i]
            )
    joint = mem & quiet & post
    assert int(joint.sum()) == strict(o, (x, a, y, g), m)
    return (
        dict(
            d=d,
            n=n,
            strict=int(joint.sum()),
            L=fac[0],
            D=fac[1],
            S=fac[2],
            memory=int(mem.sum()) if m != "D" else -1,
            quiet=int(quiet.sum()) if m != "C" else -1,
            post=int(post.sum()) if m != "C" else -1,
            events=int(event.sum()) if m != "C" else -1,
        ),
        h,
        o,
    )


def rms(x):
    return float(np.sqrt(np.mean(x * x)))


def factor(X, labels):
    means = []
    m = X.mean(0)
    var = np.sum((X - m) ** 2)
    v = []
    for a in labels.T:
        M = np.array([X[a == i].mean(0) - m for i in range(a.max() + 1)])
        means.append(M)
        v.append(float(np.sum(M[a] ** 2) / max(var, 1e-25)))
    F = np.vstack(means)
    _, s, V = np.linalg.svd(F, full_matrices=False)
    return m, means, np.array(v), V[s > max(1e-8, s.max() * 1e-6)].T


def subspace(ref, X, labels):
    m, means, _, Q = factor(ref, labels)
    u, _, v, P = factor(X, labels)
    yy = []
    pred = []
    for a, M in zip(labels.T, means):
        c = ((X[:, None, :] - m - M[None]) ** 2).sum(-1).argmin(1)
        yy.append((c == a).mean())
        pred.append(c == a)
    return dict(
        var_rms=rms(X - u),
        state_shift=rms(X - ref),
        center_shift=rms(u - m),
        Lvar=v[0],
        Dvar=v[1],
        Svar=v[2],
        main=v.sum(),
        probeL=yy[0],
        probeD=yy[1],
        probeS=yy[2],
        probe_joint=np.all(pred, 0).mean(),
        overlap=np.sum((Q.T @ P) ** 2) / max(1, Q.shape[1]),
        ref_dim=Q.shape[1],
        curr_dim=P.shape[1],
    )


def noisecheck(n, m, w):
    U, b, O, o = w[2:]
    seeds = range(501, 506)
    x, a, y, g = data(m, 8)
    N = len(a)
    zs = []
    early = []
    for typ in ["input", "state"]:
        for s in seeds:
            rng = np.random.default_rng(s)
            stim = x[:15].copy()
            if typ == "input":
                stim[:, :, :16] += rng.uniform(0, 0.025, (15, N, 16))
            hh, _, oo = forward(w, stim, 0.8)
            if typ == "state":
                hh[-1] += rng.normal(0, 0.025, hh[-1].shape)
            zs.append(hh[-1])
            early.append((oo[:, :, 10:].argmax(2) == 6).all(0))
    H = np.concatenate(zs)
    quiet = np.concatenate(early)
    records = []
    hlist = []
    for d in range(1, 401):
        H = step(w, H)
        out = H @ O + o
        quiet &= out[:, 10:].argmax(1) == 6
        hlist.append(out)
        if d not in (8, 400):
            continue
        M = np.ones(len(H), bool)
        post = M.copy()
        if m != "D":
            for j, (l, r) in enumerate(((0, 6), (6, 8), (8, 10))):
                M &= np.all(
                    np.stack(hlist[-4:])[:, :, l:r].argmax(-1) == np.tile(a[:, j], 10),
                    axis=0,
                )
        if m != "C":
            V = H
            for i in range(25):
                V = step(w, V, U[-1] if i < 3 else 0.0)
                post &= check(V @ O + o, np.tile(y[g + i], 10))[0]
        good = M & post
        if m != "C":
            good &= quiet
        for j, (typ, s) in enumerate(itertools.product(["input", "state"], seeds)):
            z = good[j * N : (j + 1) * N]
            records.append(
                dict(
                    name=n,
                    d=d,
                    perturbation=typ,
                    seed=s,
                    n=N,
                    strict=int(z.sum()),
                    seq=int(z[:24].sum()) if m != "D" else "",
                    direct=int(z[-24:].sum()) if m != "C" else "",
                )
            )
    return records


def test_delays(w, m, n, path, full=True):
    A, B, U, b, O, o = w
    x, a, y, g = data(m, 8)
    N = len(a)
    _, _, out = forward(w, x[:15], 0.8)
    H = np.empty((1001, N, 90))
    H[0] = forward(w, x[:15], 0.8)[0][-1]
    for k in range(1000):
        H[k + 1] = step(w, H[k])
    ds = np.arange(6, 1001)
    ok = np.ones((len(ds), N), bool)
    mem = ok.copy()
    quiet = ok.copy()
    post = ok.copy()
    if m != "D":
        for i, (l, h) in enumerate([(0, 6), (6, 8), (8, 10)]):
            good = (H @ O[:, l:h] + o[l:h]).argmax(2) == a[:, i]
            for j in range(4):
                mem &= good[ds - j]
        ok &= mem
    if m != "C":
        pre, _ = check(np.concatenate((out, H[1:] @ O + o)), np.full((1015, N), 6))
        quiet = np.logical_and.accumulate(pre, axis=0)[14 + ds]
        for st in range(0, len(ds), 32):
            ix = slice(st, st + 32)
            z = H[ds[ix]].copy()
            for j in range(25):
                z = step(w, z, U[-1] if j < 3 else 0.0)
                post[ix] &= check(z @ O + o, y[g + j])[0]
        ok &= quiet & post
    scores = ok.sum(1)

    rows = [
        dict(
            name=n,
            d=int(d),
            n=N,
            strict=int(scores[i]),
            mem=int(mem[i].sum()) if m != "D" else "",
            quiet=int(quiet[i].sum()) if m != "C" else "",
            post=int(post[i].sum()) if m != "C" else "",
            seq=int(ok[i, :24].sum()) if m != "D" else "",
            direct=int(ok[i, -24:].sum()) if m != "C" else "",
        )
        for i, d in enumerate(ds)
    ]
    fails = ds[(scores != N) & (ds >= 8)]
    first = int(fails[0]) if len(fails) else None
    if not full:
        return dict(
            last_pass8=int(scores[2] == N),
            last_all_pass=int(first is None),
            last_accuracy8_1000=float(ok[2:].mean()),
            last_d1000=int(scores[-1]),
        )
    details = []
    metrics = []
    for d in sorted(
        set(
            [6, 7, 8, 9, 12, 16, 24, 25, 32, 64, 80, 160, 400, 512, 1000]
            + ([first] if first else [])
        )
    ):
        v, h, oo = evaluate(w, m, d)
        assert v["strict"] == scores[d - 6]
        met = dict(name=n, **v)
        x, a, y, g = data(m, d)
        if m != "C":
            hit, pred = check(oo, y)
            arg = oo[..., 10:].argmax(-1)
            met.update(
                post_arg=int((arg[g:] == y[g:]).all(0).sum()),
                post_threshold=int((pred[g:] == y[g:]).all(0).sum()),
                quiet_threshold=int((pred[:g] == 6).all(0).sum()),
            )
        else:
            met.update(post_arg=-1, post_threshold=-1, quiet_threshold=-1)
        metrics.append(met)
        for i in np.where(~ok[d - 6])[0]:
            errors = []
            if not mem[d - 6, i]:
                for j, (lo, hi) in enumerate([(0, 6), (6, 8), (8, 10)]):
                    if (oo[g - 4 : g, i, lo:hi].argmax(1) != a[i, j]).any():
                        errors.append("LDS"[j])
            if not quiet[d - 6, i]:
                errors.append("pre")
            if not post[d - 6, i]:
                errors.append("post")
            if m != "C":
                t = np.where(~hit[:, i])[0]
                if len(t):
                    t = int(t[0])
                    P = soft(oo[t, i, 10:])
                    desc = [
                        t - g,
                        int(y[t, i]),
                        int(arg[t, i]),
                        int(pred[t, i]),
                        round(float(P.max()), 5),
                        round(float(P.max() - np.partition(P, -2)[-2]), 5),
                    ]
                else:
                    desc = [""] * 6
            else:
                desc = [""] * 6
            L, di, s = cases[i % 24]
            details.append(
                dict(
                    name=n,
                    d=d,
                    trial=int(i),
                    route="direct" if m == "D" or i >= 24 else "seq",
                    L=L,
                    D=di,
                    S=s,
                    failed="+".join(errors),
                    first_bad_frame_from_go=desc[0],
                    target=desc[1],
                    argmax=desc[2],
                    threshold=desc[3],
                    pmax=desc[4],
                    gap=desc[5],
                )
            )
    rec, ass, pts, ev = fp(w, H.transpose(1, 0, 2))
    groups = defaultdict(set)
    roots = []
    ids = {}
    for i, t, k, dist in ass:
        if t != 512:
            continue
        reached = k >= 0 and rec[k]["stable"] and dist < 1e-5
        if reached:
            groups[k].add(i % 24)
            ids[i] = k
        roots.append(
            dict(
                name=n,
                trial=i,
                code=i % 24,
                root=k,
                dist=dist if k >= 0 else "",
                rho=rec[k]["rho"] if k >= 0 else "",
                reached=int(reached),
                hit512=int(ok[512 - 6, i]),
                hit1000=int(ok[-1, i]),
            )
        )
    for z in roots:
        z["collision"] = int(z["reached"] and len(groups[z["root"]]) > 1)
    rho = np.max(abs(np.linalg.eigvals(jac(w, H[8]))), axis=1)
    speed = float(np.sqrt(np.mean((H[9] - H[8]) ** 2)))
    proj = [
        dict(
            name=n,
            d=d,
            route="direct" if m == "D" or i == 24 else "seq",
            **subspace(H[8, i : i + 24], H[d, i : i + 24], a[i : i + 24]),
        )
        for d in (8, 24, 400, 1000)
        for i in range(0, N, 24)
    ]
    S = {}
    S.update(
        n=N,
        **{
            "d" + str(k): int(scores[k - 6])
            for k in [6, 7, 8, 9, 12, 16, 24, 25, 32, 64, 80, 160, 400, 512, 1000]
        },
        full8_1000=int((scores[2:] == N).sum()),
        full25_1000=int((scores[19:] == N).sum()),
        first_failure=first or "",
        min8_1000=int(scores[2:].min()),
        accuracy8_1000=float(ok[2:].mean()),
        speed8=speed,
        rho8=np.median(rho),
        maxrho8=max(rho),
        reached=len(ids),
        occupied=len(groups),
        collisions=sum(len(v) > 1 for v in groups.values()),
        merged_trials=sum(z["collision"] for z in roots),
        shared_roots=sum(i in ids and ids.get(i + 24) == ids[i] for i in range(24))
        if m == "I"
        else "",
        drift400=float(np.sqrt(np.mean((H[400] - H[8]) ** 2))),
    )
    diff = H[-1, :, None, :] - H[-1, None, :, :]
    codes = np.arange(N) % 24
    merged = ((np.mean(diff**2, 2) < 1e-12) & (codes[:, None] != codes[None])).any(1)
    k = (first or 1000) - 6
    reason = [
        label
        for label, v in [("memory", mem), ("pre", quiet), ("post", post)]
        if not v[k].all()
    ]
    noise = noisecheck(n, m, w)
    for typ in ("input", "state"):
        for d in (8, 400):
            S[typ + str(d)] = sum(
                z["strict"] for z in noise if z["d"] == d and z["perturbation"] == typ
            )
    S.update(
        pass8=int(scores[2] == N),
        all_pass=int(first is None),
        ood_pass=int((scores[19:] == N).all()),
        failed1000=N - int(scores[-1]),
        errors_merged=int((~ok[-1] & merged).sum()),
        failure="+".join(reason) or "pass",
    )
    for label, rows_ in [
        ("delays", rows),
        ("metrics", metrics),
        ("roots", roots),
        ("noise", noise),
        ("subspaces", proj),
    ]:
        dump(path / (label + ".csv"), rows_)
    if details:
        dump(path / "errors.csv", details)
    else:
        (path / "errors.csv").write_text(
            "name,d,trial,route,L,D,S,failed,first_bad_frame_from_go,target,argmax,threshold,pmax,gap\n"
        )
    np.savez_compressed(path / "fixed.npz", states=pts, eigenvalues=ev)
    return S


def grid(w, m, long=True):
    """Only delays <=24. Policy compares strict counts, then component score and loss."""
    hist = []
    for d in (6, 8, 10, 12, 14, 18, 24) if long else (6, 8, 10, 12, 14):
        ds = dataset(m, d)[0]
        x, a, y, g = ds
        r, h, o = evaluate(w, m, d, ds)
        loss, _ = heads_loss(o, m, d, False)
        components = []
        if m != "D":
            components.append((r["L"] + r["D"] + r["S"]) / (3 * len(a)))
        if m != "C":
            hit, _ = check(o, y)
            r["position"] = float(hit[y != 6].mean())
            r["blank"] = float(hit[y == 6].mean())
            components.append((r["position"] + r["blank"] + r["events"] / len(a)) / 3)
        r.update(
            loss=float(loss),
            behavior=float(np.mean(components)),
            speed=rms(h[g] - h[g - 1]),
        )
        if d == 8:
            rho = abs(np.linalg.eigvals(jac(w, h[g]))).max(-1)
            r.update(rho_max=float(rho.max()), rho_median=float(np.median(rho)))
        hist.append(r)
    return (
        hist[1]["strict"],
        sum(v["strict"] for v in hist),
        float(np.mean([v["behavior"] for v in hist])),
        -float(np.mean([v["loss"] for v in hist])),
    ), hist
