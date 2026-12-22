"""One CPU process per manifest row. Imported functions do not train."""

import os

for v in [
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
]:
    os.environ[v] = "1"
import platform, time, argparse, fcntl, traceback, hashlib, socket
import scipy
from scipy.optimize import minimize
from model import np, make
from metrics import grid, test_delays
from common import stamp, sha, read_json, write_json, status
from plans import split, checked, fingerprint, results, BATCHES


def arrays(path, *a):
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, *a)
    tmp.replace(path)


def digest(w):
    return hashlib.sha256(b"".join(a.tobytes() for a in w)).hexdigest()


def phases(row):
    for i, (n, rate, ds) in enumerate(
        zip(
            split(row["adam_steps"], int),
            split(row["adam_lr"]),
            split(row["adam_delay"], str),
        )
    ):
        lo, hi = map(int, ds.split("-"))
        yield ("adam" + str(i + 1), i, n, rate, lo, hi)
    for i, n in enumerate(split(row["lbfgsb_maxiter"], int)):
        yield ("lb" + str(i + 1), i, n, 0, 0, 0)


def lb_fun(net, row, i):
    if row["init"] == "structured_ring":
        mu = split(row["C_fp_weights"])[i]
        lam = split(row["C_K_weights"])[i]
        return lambda z: net.fg(z, mu, lam)
    return lambda z: net.polish(z, i)


def phase(net, row, x, path, phase_info):
    name, i, n, rate, lo, hi = phase_info
    started = time.monotonic()
    tic = time.process_time()
    hist = []
    best = None
    bx = None
    bi = None

    def observe(it, vec):
        nonlocal best, bx, bi
        if hist and it == hist[-1]["step"]:
            return
        if not np.isfinite(vec).all():
            raise FloatingPointError(name)
        key, scores = grid(net.decode(vec), row["mode"], hi != 14)
        if not np.isfinite(key).all():
            raise FloatingPointError("invalid dev score")
        if best is None or key > best:
            best = key
            bx = vec.copy()
            bi = it
        hist.append(dict(step=it, key=key, grid=scores))
        print(stamp(), row["id"], name, it, key, flush=True)

    observe(0, x)
    if rate:
        rng = np.random.default_rng(7250 + int(row["seed"]))
        m = np.zeros_like(x)
        q = np.zeros_like(x)
        for it in range(n):
            d = int(rng.integers(lo, hi + 1))
            val, G = net.fg(x, d, **net.adam_args(i, it, n))
            if not np.isfinite(val) or not np.isfinite(G).all():
                raise FloatingPointError("nonfinite Adam gradient")
            lr = rate * (0.55 + 0.45 * np.cos(np.pi * it / n))
            m *= 0.9
            m += 0.1 * G
            q *= 0.999
            q += 0.001 * G * G
            x -= (
                lr
                / (1 - 0.9 ** (it + 1))
                * m
                / (np.sqrt(q / (1 - 0.999 ** (it + 1))) + 1e-8)
            )
            if (it + 1) % 100 == 0:
                observe(it + 1, x)
        nit = n
        nfev = n
        msg = "fixed budget"
        flag = 0
    else:
        steps = 0

        def callback(xk):
            nonlocal steps
            steps += 1
            if steps % 100 == 0:
                observe(steps, xk)

        opt = minimize(
            lb_fun(net, row, i),
            x,
            jac=True,
            callback=callback,
            method="L-BFGS-B",
            options=dict(maxiter=n, maxcor=20, ftol=1e-13, gtol=1e-10),
        )
        nit = int(opt.nit)
        nfev = int(opt.nfev)
        x = opt.x
        msg = str(opt.message)
        flag = int(opt.status)
        if not np.isfinite(opt.fun) or not np.isfinite(opt.jac).all():
            raise FloatingPointError(msg)
    observe(nit, x)
    arr = path / (name + ".npz")
    arrays(arr, bx, x)
    info = dict(
        stage=name,
        selected=bi,
        key=best,
        last_key=hist[-1]["key"],
        iterations=nit,
        nfev=nfev,
        stop=msg,
        flag=flag,
        history=hist,
        sha=sha(arr),
        cpu=time.process_time() - tic,
        wall=time.monotonic() - started,
    )
    write_json(path / (name + ".json"), info)
    return bx, x, info


def run(row, path, fp):
    start = time.monotonic()
    cpu = time.process_time()
    net = make(row)
    x = net.x.copy()
    init = net.decode(x)
    sig = digest(init)
    meta = path / "meta.json"
    if not meta.exists():
        arrays(path / "initial.npz", *init)
        write_json(
            meta,
            dict(
                fingerprint=fp,
                row=row,
                init_hash=sig,
                started=stamp(),
                host=socket.gethostname(),
                python=platform.python_version(),
                numpy=np.__version__,
                scipy=scipy.__version__,
                job=os.getenv("SLURM_JOB_ID"),
                threads=1,
            ),
        )
    elif read_json(meta)["init_hash"] != sig:
        raise ValueError("Initialization changed. Use a different LDS_OUT.")
    history = []
    for spec in phases(row):
        tag = spec[0]
        resume = path / (tag + ".json")
        arr = path / (tag + ".npz")
        if resume.exists():
            rec = read_json(resume)
            if rec["sha"] != sha(arr):
                raise ValueError("corrupt stage " + tag)
            with np.load(arr, allow_pickle=False) as f:
                bx, last = f["arr_0"], f["arr_1"]
            print("restored", tag, flush=True)
        else:
            bx, last, rec = phase(net, row, x.copy(), path, spec)
        history.append(rec)
        # Adam promotes its best candidate. L-BFGS continuation follows the last iterate.
        x = bx if tag.startswith("adam") else last
    # Every LB stage uses the same dev grid. Include its parent in the eligible set.
    chosen = max(
        (h for h in history if h["stage"].startswith("lb")),
        key=lambda h: tuple(h["key"]),
    )
    with np.load(path / (chosen["stage"] + ".npz"), allow_pickle=False) as a:
        w = net.decode(a["arr_0"])
    final = net.decode(last)
    arrays(path / "weights.npz", *w)
    arrays(path / "last.npz", *final)
    summary = dict(
        id=row["id"],
        mode=row["mode"],
        rank=row["rank"],
        arm=row["arm"],
        seed=int(row["seed"]),
        init_hash=sig,
        selected_stage=chosen["stage"],
        selected_step=chosen["selected"],
        n_parameters=len(x),
        gain0=float(np.linalg.norm(init[0] @ init[1]) / np.sqrt(90)),
        train_s=sum(h["wall"] for h in history),
        train_cpu_s=sum(h["cpu"] for h in history),
        lb_limit=sum(h["flag"] == 1 for h in history),
        lb_warning=sum(h["flag"] > 1 for h in history),
        sha=digest(w),
    )
    summary.update(test_delays(w, row["mode"], row["id"], path))
    if summary["sha"] != digest(final):
        summary.update(test_delays(final, row["mode"], row["id"], path, False))
    else:
        summary.update(
            {
                "last_" + k: summary[k]
                for k in ("pass8", "all_pass", "accuracy8_1000", "d1000")
            }
        )
    summary.update(
        attempt_s=time.monotonic() - start, attempt_cpu_s=time.process_time() - cpu
    )
    files = {
        p.name: sha(p)
        for p in path.iterdir()
        if p.suffix in (".npz", ".csv", ".json")
        and p.name not in ("done.json", "error.json")
        and ".tmp." not in p.name
        and ".tmp.npz" not in p.name
    }
    write_json(
        path / "done.json",
        dict(fingerprint=fp, finished=stamp(), summary=summary, files=files),
    )
    print("done", summary, flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("batch", choices=BATCHES)
    p.add_argument("index", type=int)
    p.add_argument(
        "--check-only",
        action="store_true",
        help="read plan and validate the initialized model without fitting",
    )
    args = p.parse_args()
    rows = checked(args.batch)
    if args.index < 0 or args.index >= len(rows):
        p.error("array index out of range")
    row = rows[args.index]
    fp = fingerprint(row)
    if args.check_only:
        model = make(row)
        print(row["id"], len(model.x), fp, list(phases(row)))
        return
    path = results() / args.batch / row["id"]
    path.mkdir(exist_ok=True, parents=True)
    with (path / "job.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = status(path, fp)
        if state == "done":
            print("verified, skipping", row["id"])
            return
        if state in ["mismatch", "corrupt"]:
            raise RuntimeError("existing run " + state + "; choose a fresh LDS_OUT")
        error = path / "error.json"
        if error.exists():
            error.rename(path / ("error-" + str(time.time_ns()) + ".json"))
        try:
            run(row, path, fp)
        except BaseException as exc:
            write_json(
                error,
                dict(when=stamp(), error=repr(exc), traceback=traceback.format_exc()),
            )
            raise


if __name__ == "__main__":
    main()
