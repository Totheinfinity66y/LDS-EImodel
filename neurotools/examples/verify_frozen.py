"""Post-run acceptance for the twelve archived students. Never imported by the planner."""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

import numpy as np

WEIGHTS = "ecbbe7efc74b1430c622ddb2301e2e07f0cc03c7357ea569c8d68fe794642158"
MODELS = [g + str(i) for g in "ABCD" for i in (43001, 43002, 43003)]
TASKS = set(
    [
        "replay",
        "trajectory_pca",
        "condition_geometry",
        "factor_geometry",
        "connectivity",
        "vector_field",
        "fixed_points",
        "linearization",
        "perturbation",
        "cue_response",
    ]
)
ORDER = [
    "request",
    "inspect",
    "ready",
    "nt_plan",
    "nt_references",
    "protocol",
    "nt_dynamics",
    "nt_done",
    "nt_representation",
    "nt_done",
    "nt_intervention",
    "nt_done",
    "review",
    "accepted",
    "render",
    "inspect_images",
    "publish",
    "synthesize",
    "report",
]
QUESTIONS = {
    "为什么有些网络长时间等待后还能按提示复述，而另一些会失败？",
    "长时间等待后哪些网络仍能正确复述，原因是什么？",
    "自动分析",
}


def check(condition, desc):
    if not condition:
        raise ValueError(desc)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(root, name):
    return json.loads((root / name).read_text(encoding="utf-8"))


def verify_events(root, question, lock, plan):
    events = [
        json.loads(x)
        for x in (root / "messages.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    check([e["action"] for e in events] == ORDER, "unexpected dispatch order")
    check(
        len({e["run_id"] for e in events}) == 1
        and all(e["status"] == "ok" and e["seq"] == i for i, e in enumerate(events, 1)),
        "inconsistent events",
    )
    check(events[0]["detail"] == {"message": question}, "extra request fields")
    check(
        events[3]["detail"] == {"sha256": lock, "selected": list(plan)},
        "invalid plan record",
    )
    for i in (6, 8, 10):
        role = events[i]["receiver"]
        selected = {m for m in TASKS if plan[m]["actor"] == role}
        check(
            set(events[i]["detail"]["selected"]) == selected
            and events[i + 1]["sender"] == role
            and set(events[i + 1]["detail"]["computed"]) == selected,
            "incorrect role coverage",
        )
    check(events[-1]["detail"]["result"] == "ok", "unsuccessful review")
    for line in (root / "SHA256SUMS").read_text(encoding="utf8").splitlines():
        value, path = line.split("  ", 1)
        check(
            (root / path).resolve().is_relative_to(root.resolve())
            and sha(root / path) == value,
            path,
        )
    return len(events)


def verify(root, bus=False):
    p = read(root, "plan.json")
    a = read(root, "audit.json")
    r = read(root, "report.json")
    lock = sha(root / "plan.json")
    check(
        p["question"] in QUESTIONS
        and not re.search(
            "PCA|主成分|向量场|vector.?field", p["question"], re.IGNORECASE
        ),
        "unexpected prompt",
    )
    check(r["tool"] == "analyze_dynamics" and p["intent"] == "full", "wrong entry")
    check(p["source_sha256"] == r["source_sha256"] == WEIGHTS, "wrong source")
    check(lock == a["plan_sha256"] == r["summary"]["plan_sha256"], "plan mismatch")
    check(
        p["cases"] == MODELS and sorted(a["results"]) == MODELS,
        "missing or additional models",
    )
    check(
        set(p["decisions"]) == TASKS
        and all(x["status"] == "planned" for x in p["decisions"].values()),
        "incomplete plan",
    )
    check(
        a["status"] == r["status"] == "ok"
        and not a["failed"]
        and not a["missing"]
        and a["verified"] == 120,
        "incomplete review",
    )
    for path, value in r["files"].items():
        check(
            (root / path).resolve().is_relative_to(root.resolve())
            and sha(root / path) == value,
            path,
        )
    events = verify_events(root, p["question"], lock, p["decisions"]) if bus else None
    with (root / "models.csv").open(encoding="utf-8", newline="") as s:
        rows = list(csv.DictReader(s))
    check([r["model"] for r in rows] == MODELS, "wrong seed coverage")
    for row in rows:
        label = row["model"]
        case = root / label
        results = a["results"][label]
        check(set(results) == TASKS, label)
        for m, x in results.items():
            check(
                x["status"] == "completed"
                and x["sha256"] == sha(case / (m + ".npz"))
                and x["checks"]
                and x["actor"] == p["decisions"][m]["actor"],
                label + "/" + m,
            )
        for suffix in ("png", "pdf", "svg"):
            check(
                (root / "figures" / (label + "." + suffix)).stat().st_size > 1024,
                label + " figure",
            )
        with (
            np.load(case / "replay.npz", allow_pickle=False) as d,
            np.load(case / "trajectory_pca.npz", allow_pickle=False) as pc,
        ):
            x = d["states"]
            check(
                x.shape == (24, 11, 17) and pc["scores"].shape == (24, 11, 2),
                label + " trajectory",
            )
            np.testing.assert_array_equal(d["delays"], [40, 80, 1000])
            scores = (d["quiet"] & d["order"]).sum(axis=1)
            np.testing.assert_array_equal(
                scores, [24, 0, 0] if label[0] in "AB" else [24, 24, 24]
            )
            np.testing.assert_array_equal(
                scores, [int(row["delay_" + str(i)]) for i in d["delays"]]
            )
            flat = x.reshape(-1, 17)
            mu = flat.mean(axis=0)
            energy = np.linalg.svd(flat - mu, compute_uv=False) ** 2
            np.testing.assert_allclose(
                pc["explained"], energy / energy.sum(), atol=1e-10
            )
            np.testing.assert_allclose(pc["scores"], (x - mu) @ pc["basis"], atol=1e-10)
            np.testing.assert_allclose(
                np.sum(pc["scores"] ** 2, axis=(0, 1)), energy[:2], atol=1e-9
            )
            np.testing.assert_allclose(
                float(row["pc12"]), energy[:2].sum() / energy.sum(), atol=1e-9
            )
            with np.load(case / "vector_field.npz", allow_pickle=False) as f:
                full = f["full"]
                ij = f["axes"]
                check(
                    full.shape == (3, 21, 21, 17)
                    and np.isfinite(full).all()
                    and len(set(ij)) == 2,
                    label + " incomplete fields",
                )
                np.testing.assert_array_equal(f["inputs"], [0, 1, 0])
                np.testing.assert_allclose(f["anchors"], d["cue"][0, 0, [0, 0, 16]])
                np.testing.assert_allclose(full[..., ij], f["flow"], atol=1e-12)
                cut = np.delete(full, ij, axis=-1)
                norm = np.linalg.norm
                np.testing.assert_allclose(
                    f["offplane"],
                    norm(cut.reshape(3, -1), axis=1)
                    / norm(full.reshape(3, -1), axis=1),
                    atol=1e-10,
                )
            with np.load(case / "fixed_points.npz", allow_pickle=False) as fp:
                hit = np.unique(fp["reached"])
                check(
                    len(hit) == int(row["reached"]) == (1 if label[0] in "AB" else 24)
                    and all(hit >= 0),
                    label + " reached roots",
                )
                check(
                    (fp["stability"][hit] == "stable").all()
                    and max(fp["residual"][hit]) <= 1e-8,
                    label + " root stability",
                )
                err = np.linalg.norm(
                    fp["terminal"] - fp["points"][fp["reached"]], axis=-1
                )
                check(max(err) < 1e-5, label + " endpoint error")
                xy = (fp["points"][hit] - mu) @ pc["basis"]
                neighborhoods = np.linalg.norm(xy[:, None] - xy[None], axis=-1) < 1e-5
                check(
                    len(np.unique(neighborhoods, axis=0))
                    == int(row["projected_sites"])
                    == (1 if label[0] in "AB" else 6),
                    label + " projected sites",
                )
    return {
        "status": "ok",
        "question": p["question"],
        "models": len(rows),
        "methods_per_model": len(TASKS),
        "verified": a["verified"],
        "trajectory_pca": len(rows),
        "sections": 3 * len(rows),
        "grid_samples": 3 * 21 * 21 * len(rows),
        "bus_events": events,
        "plan_sha256": lock,
        "models_csv_sha256": sha(root / "models.csv"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument(
        "--bus",
        action="store_true",
        help="Also check the NeuroLab event log and final manifest",
    )
    args = parser.parse_args()
    print(json.dumps(verify(args.result, args.bus), ensure_ascii=False, indent=2))
