"""Immutable experiment definition. No scheduler or fitting side effects."""

import csv, hashlib, os, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BATCHES = ("dev80", "rank720")
RANKS = {"C": [3, 4, 5, 8], "D": [8, 12, 16, 20], "I": [7, 8, 12, 14, 16, 20]}
CONDS = {
    "A": "iid_normalized",
    "B": "correlated",
    "C": "orthogonal",
    "D": "oscillatory",
    "E": "lds_structured",
    "F": "dense",
}


def read(batch):
    if batch not in BATCHES:
        raise ValueError(batch)
    with (ROOT / "plans" / (batch + ".csv")).open(
        newline="", encoding="utf-8-sig"
    ) as f:
        return list(csv.DictReader(f))


def generate():
    dev = read("dev80")
    ref = {a["arm"]: a for a in dev}
    rows = []
    for m, rr in RANKS.items():
        for r in rr + ["Dense"]:
            for s in range(201, 211):
                for arm in "F" if r == "Dense" else ("ABCD" if r == 3 else "ABCDE"):
                    base = "aux_stability" if m == "D" else "early"
                    z = ref[base].copy()
                    z.update(
                        id=f"{m}{r}_{s}_{arm}",
                        pair=f"{m}{r}_{s}",
                        array_id=len(rows),
                        mode=m,
                        rank=r,
                        seed=s,
                        arm=arm,
                        init=CONDS[arm],
                        budget_proxy_seconds="",
                        hidden_template=0,
                        overlap={"B": 0.2, "C": 0.95, "D": 0.95}.get(arm, ""),
                        periods=("20" if r == 3 else "20|10") if arm == "D" else "",
                        rho=0.96 if arm == "D" else "",
                        normalization="native" if arm == "E" else "fro",
                        jacobian="full",
                        readout="free",
                    )
                    if m == "C":
                        z.update(
                            adam_steps=2000,
                            adam_lr=0.0035,
                            adam_delay="6-14",
                            variance_weights="",
                            K8_penalty_adam3=0,
                        )
                    rows.append({k: str(v) for k, v in z.items()})
    return rows


def build():
    rows = generate()
    with (ROOT / "plans/rank720.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def fingerprint(row):
    h = hashlib.sha256(json.dumps(row, sort_keys=True).encode())
    for p in ("model.py", "compression.py", "metrics.py", "train.py", "plans.py"):
        h.update((ROOT / p).read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def checked(batch):
    d = read("dev80")
    if (
        hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()
        != "5e172222624053767fa71fb4fd9e0fdef318afcd33bd8f9a1f7d8ea0441378c5"
    ):
        raise ValueError("dev80.csv differs from source")
    a = read(batch)
    if batch == "rank720" and a != generate():
        raise ValueError("rank720.csv mismatch. Regenerate with python plans.py")
    if len(a) != (80 if batch == "dev80" else 720) or len({x["id"] for x in a}) != len(
        a
    ):
        raise ValueError("bad row count or duplicate id")
    if any(int(x["array_id"]) != i for i, x in enumerate(a)):
        raise ValueError("bad array_id")
    return a


def results():
    return Path(os.environ.get("LDS_OUT", ROOT / "results")).expanduser().resolve()


def split(z, kind=float):
    return [kind(a) for a in z.split("|")] if z else []


if __name__ == "__main__":
    build()
    for b in BATCHES:
        print(b, len(checked(b)))
