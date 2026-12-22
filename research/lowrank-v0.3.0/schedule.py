"""Render or submit sequential Slurm array chunks, then collect afterany."""

import argparse, os, shlex, subprocess
from plans import ROOT, BATCHES, results
from summarize import inspect


def options():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["dry", "submit", "retry", "dry-retry"])
    p.add_argument("batch", choices=BATCHES + ("all",))
    p.add_argument("--ids", help="comma-separated zero-based IDs, one batch only")
    a = p.parse_args()
    if a.ids and a.batch == "all":
        p.error("--ids requires one batch")
    return a


def plan_chunks(ids, size):
    buckets = {}
    for i in sorted(set(ids)):
        offset = i // size * size
        buckets.setdefault(offset, []).append(i - offset)
    for offset, l in buckets.items():
        spec = (
            str(l[0])
            if len(l) == 1
            else f"{l[0]}-{l[-1]}"
            if len(l) == l[-1] - l[0] + 1
            else ",".join(map(str, l))
        )
        yield offset, spec, len(l)


def main():
    a = options()
    dry = a.action.startswith("dry")
    retry = a.action.endswith("retry")
    cap = int(os.getenv("LDS_PARALLEL", "64"))
    size = int(os.getenv("LDS_CHUNK", "96"))
    if min(size, cap) < 1:
        raise ValueError("chunk size and parallelism must both be positive")
    os.chdir(ROOT)
    base = ["sbatch", "--parsable", "--export=ALL"]
    for key, flag in [
        ("LDS_PARTITION", "partition"),
        ("LDS_ACCOUNT", "account"),
        ("LDS_QOS", "qos"),
        ("LDS_CONSTRAINT", "constraint"),
    ]:
        if os.environ.get(key):
            base.append("--" + flag + "=" + os.environ[key])
    log = results() / "slurm"
    if not dry:
        log.mkdir(parents=True, exist_ok=True)
    n = 0

    def queue(args, dep):
        nonlocal n
        cmd = base + (["--dependency=afterany:" + dep] if dep else []) + args
        print(shlex.join(cmd), flush=True)
        n += 1
        if dry:
            return f"DRY{n}"
        res = subprocess.check_output(cmd, text=True).strip()
        job = res.split(";")[0]
        if not job.isdigit():
            raise RuntimeError("unexpected sbatch response " + res)
        print("Submitted", res, flush=True)
        return job

    dep = ""
    for batch in BATCHES if a.batch == "all" else (a.batch,):
        items = list(inspect(batch, verify=True))
        requested = set(map(int, a.ids.split(","))) if a.ids else set(range(len(items)))
        if not requested or not requested.issubset(range(len(items))):
            raise ValueError("ID out of range")
        ids = []
        blocked = []
        for i in sorted(requested):
            state = items[i][2]
            if state == "missing" or (retry and state in ("incomplete", "error")):
                ids.append(i)
            elif state != "done":
                blocked.append((i, state))
        if blocked:
            raise RuntimeError(
                f"{blocked[:8]} existing partial tasks need retry, corrupt/mismatched outputs need a fresh LDS_OUT"
            )
        print(batch, len(ids), "pending of", len(requested), flush=True)
        if not ids:
            continue
        for offset, spec, count in plan_chunks(ids, size):
            dep = queue(
                [
                    "--job-name=lds-" + batch,
                    "--time=" + os.getenv("LDS_TIME", "03:00:00"),
                    "--mem=" + os.getenv("LDS_MEM", "2G"),
                    "--output=" + str(log / (batch + "-%A_%a.log")),
                    "--array=" + spec + "%" + str(min(cap, count)),
                    "slurm/task.sbatch",
                    batch,
                    str(offset),
                ],
                dep,
            )
        dep = queue(
            [
                "--job-name=sum-" + batch,
                "--time=00:30:00",
                "--mem=2G",
                "--output=" + str(log / (batch + "-summary-%j.log")),
                "slurm/collect.sbatch",
                batch,
                "subset" if a.ids else "all",
            ],
            dep,
        )


if __name__ == "__main__":
    main()
