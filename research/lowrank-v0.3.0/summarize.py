"""Checksums, completion ledger, seed-level paired comparisons and batch summaries."""

import csv, sys, argparse, os, statistics as stat, math, tempfile
from collections import defaultdict, Counter
from plans import BATCHES, checked, results, fingerprint
from common import read_json, status


def write(p, data, columns):
    with tempfile.NamedTemporaryFile(
        mode="w", dir=p.parent, delete=False, newline="", encoding="utf-8"
    ) as f:
        cols = list(dict.fromkeys(columns + [k for x in data for k in x]))
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(data)
    os.replace(f.name, p)


def wilson(k, n):
    if not n:
        return "", ""
    z = 1.95996398454
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    e = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - e), min(1.0, c + e)


def inspect(batch, verify=True):
    for x in checked(batch):
        folder = results() / batch / x["id"]
        st = status(folder, fingerprint(x), verify)
        yield x, folder, st


def summarize(batch, verify=True):
    root = results() / batch
    out = root / "summary"
    out.mkdir(parents=True, exist_ok=True)
    ledger = []
    runs = []
    stages = []
    plan = Counter()
    groups = defaultdict(list)
    pairs = defaultdict(dict)
    failures = Counter()
    for x, p, st in inspect(batch, verify):
        key = x["mode"], x["rank"], x["arm"]
        plan[key] += 1
        rec = {
            k: x[k]
            for k in ("array_id", "id", "mode", "rank", "arm", "seed", "pair", "init")
        }
        rec["status"] = st
        if st == "error":
            rec["error"] = read_json(p / "error.json")["error"]
        ledger.append(rec)
        if st != "done":
            continue
        r = {**rec, **read_json(p / "done.json")["summary"]}
        if r["id"] != x["id"]:
            raise ValueError("result id mismatch")
        runs.append(r)
        groups[key].append(r)
        pairs[x["pair"]][x["arm"]] = r
        first = int(r["first_failure"] or 0)
        category = (
            "pass"
            if not first
            else "standard"
            if first == 8
            else "short"
            if first <= 24
            else "long"
        )
        failures[key + (category, r["failure"])] += 1
        for path in sorted([*p.glob("adam?.json"), *p.glob("lb?.json")]):
            entry = read_json(path)
            entry.pop("history", None)
            stages.append(dict(id=x["id"], **entry))
    table = []
    for key, n in plan.items():
        group = groups[key]
        k = len(group)
        p = sum(r["all_pass"] for r in group)
        lo, hi = wilson(p, k)
        row = dict(
            mode=key[0],
            rank=key[1],
            arm=key[2],
            planned=n,
            done=k,
            missing_or_failed=n - k,
            pass8=sum(r["pass8"] for r in group),
            all_pass=p,
            ood_pass=sum(r["ood_pass"] for r in group),
            all_rate=p / k if k else "",
            lo95=lo,
            hi95=hi,
        )
        if k:
            for metric in [
                "train_s",
                "train_cpu_s",
                "accuracy8_1000",
                "last_all_pass",
                "occupied",
                "lb_warning",
            ]:
                row["mean_" + metric] = stat.mean(v[metric] for v in group)
            row["median_train_s"] = stat.median(v["train_s"] for v in group)
            for z in ["input400", "state400"]:
                row[z + "_rate"] = sum(v[z] for v in group) / (
                    5 * sum(v["n"] for v in group)
                )
        if batch == "dev80":
            row["gate"] = (
                "pending"
                if k < n
                else ("pass" if row["pass8"] >= 3 and p >= 2 else "review")
            )
        table.append(row)
    contrasts = []
    compare = defaultdict(list)
    for pair, arms in pairs.items():
        if batch == "dev80" and len({a["init_hash"] for a in arms.values()}) != 1:
            raise ValueError("pair initialization differs " + pair)
        ref = (
            "A"
            if batch == "rank720"
            else {"C": "base_multiframe", "D": "task", "I": "early"}[pair[0]]
        )
        if ref not in arms:
            continue
        for arm, x in arms.items():
            if arm == ref:
                continue
            for score in ["pass8", "all_pass"]:
                compare[(x["mode"], x["rank"], ref, arm, score)].append(
                    x[score] - arms[ref][score]
                )
    for (m, r, ref, test, score), v in compare.items():
        contrasts.append(
            dict(
                mode=m,
                rank=r,
                reference=ref,
                test=test,
                metric=score,
                paired=len(v),
                improved=v.count(1),
                worse=v.count(-1),
                tie=v.count(0),
                delta=stat.mean(v),
            )
        )
    write(out / "ledger.csv", ledger, ["array_id", "id", "status"])
    write(
        out / "runs.csv", runs, ["array_id", "id", "all_pass", "pass8", "first_failure"]
    )
    write(out / "groups.csv", table, ["mode", "rank", "arm"])
    write(
        out / "paired.csv", contrasts, ["mode", "rank", "reference", "test", "metric"]
    )
    write(out / "stages.csv", stages, ["id", "stage"])
    write(
        out / "failures.csv",
        [
            dict(mode=m, rank=r, arm=a, category=cat, symptom=c, n=n)
            for (m, r, a, cat, c), n in failures.items()
        ],
        ["mode", "rank", "arm", "category", "symptom", "n"],
    )
    retry = [r for r in ledger if r["status"] in ("missing", "error", "incomplete")]
    write(out / "retry.csv", retry, ["array_id", "id", "status"])
    print(
        batch,
        dict(Counter(x["status"] for x in ledger)),
        "all_pass",
        sum(x["all_pass"] for x in runs),
        "/",
        len(runs),
        "CPU hours",
        round(sum(x["train_cpu_s"] for x in runs) / 3600, 3),
        "->",
        out,
    )
    return len(runs) == len(ledger)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("batch", choices=BATCHES + ("all",))
    p.add_argument("--require-complete", action="store_true")
    p.add_argument("--quick", action="store_true")
    args = p.parse_args()
    complete = [
        summarize(b, not args.quick)
        for b in (BATCHES if args.batch == "all" else [args.batch])
    ]
    if args.require_complete and not all(complete):
        sys.exit(2)
