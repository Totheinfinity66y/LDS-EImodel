"""No optimizer steps or real scheduler calls. All result fixtures are temporary."""

import unittest, os, sys, tempfile, subprocess, csv, contextlib, io
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import train, metrics, summarize, schedule
from common import sha, write_json, read_json, status
from plans import fingerprint, checked
import numpy as np


class OfflineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        e = patch.dict(
            os.environ, {"LDS_OUT": temp.name, "LDS_CHUNK": "96", "LDS_PARALLEL": "64"}
        )
        e.start()
        self.addCleanup(e.stop)

    def test_chunk_mapping(self):
        for size in [1, 16, 96, 720]:
            for ids in [list(range(720)), [0, 2, 4, 95, 97, 200, 719]]:
                observed = []
                for off, spec, n in schedule.plan_chunks(ids, size):
                    if "-" in spec:
                        a, b = map(int, spec.split("-"))
                        local = list(range(a, b + 1))
                    else:
                        local = list(map(int, spec.split(",")))
                    self.assertEqual(len(local), n)
                    self.assertLess(max(local), size)
                    observed.extend(x + off for x in local)
                self.assertEqual(observed, ids)

    def test_slurm_render(self):
        with (
            patch.object(sys, "argv", ["schedule.py", "dry", "all"]),
            patch.object(
                schedule.subprocess, "check_output", side_effect=AssertionError
            ),
            contextlib.redirect_stdout(io.StringIO()) as capture,
        ):
            schedule.main()
        z = capture.getvalue()
        self.assertEqual(z.count("task.sbatch"), 9)
        self.assertEqual(z.count("collect.sbatch"), 2)
        self.assertEqual(z.count("afterany:"), 10)
        env = dict(
            os.environ,
            SLURM_SUBMIT_DIR=str(ROOT),
            SLURM_JOB_ID="FAKE",
            SLURM_ARRAY_TASK_ID="47",
            LDS_PYTHON="/bin/echo",
        )
        text = subprocess.check_output(
            ["bash", str(ROOT / "slurm/task.sbatch"), "rank720", "672"],
            env=env,
            text=True,
        )
        self.assertIn("train.py rank720 719", text)

    def test_result_contract(self):
        for row in checked("dev80")[:2]:
            p = self.base / "dev80" / row["id"]
            p.mkdir(parents=True)
            fp = fingerprint(row)
            write_json(p / "meta.json", dict(fingerprint=fp))
            self.assertEqual(status(p, fp), "incomplete")
            write_json(p / "error.json", dict(error="synthetic"))
            self.assertEqual(status(p, fp), "error")
            (p / "error.json").unlink()
            arrays = [np.zeros(3), np.ones(2)]
            train.arrays(p / "weights.npz", *arrays)
            good = int(row["arm"] == "early")
            fake = dict(
                id=row["id"],
                init_hash="test",
                pass8=1,
                all_pass=good,
                ood_pass=good,
                n=48,
                first_failure="" if good else 1000,
                failure="pass" if good else "post",
                train_s=1,
                train_cpu_s=1,
                accuracy8_1000=0.8,
                last_all_pass=good,
                occupied=22,
                lb_warning=0,
                input400=31,
                state400=110,
            )
            write_json(
                p / "done.json",
                dict(
                    summary=fake,
                    files={"weights.npz": sha(p / "weights.npz")},
                    fingerprint=fp,
                ),
            )
            self.assertEqual(status(p, fp), "done")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(summarize.summarize("dev80"))
        out = p.parent / "summary"
        with open(out / "retry.csv") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 78)
        with open(out / "paired.csv") as f:
            self.assertEqual(list(csv.DictReader(f))[-1]["worse"], "1")
        (p / "weights.npz").write_bytes(b"corrupt")
        self.assertEqual(status(p, fp), "corrupt")

    def test_eval(self):
        for m in ["I", "D", "C"]:
            row = next(x for x in checked("dev80") if x["mode"] == m)
            model = train.make(row)
            w = model.decode(model.x)
            key, h = metrics.grid(w, m)
            write_json(self.base / "hist.json", dict(key=key, grid=h))
            self.assertEqual(read_json(self.base / "hist.json")["grid"][-1]["d"], 24)
            self.assertEqual([r["d"] for r in h], [6, 8, 10, 12, 14, 18, 24])
            self.assertEqual(len(w), 6)
            train.arrays(self.base / "a.npz", *w)
            with np.load(self.base / "a.npz") as a:
                self.assertEqual(train.digest(w), train.digest(a.values()))

    def test_pass_criterion(self):
        ds = metrics.data("I", 8)
        x, a, y, g = ds
        out = np.zeros_like(x)
        for j, lo in enumerate((0, 6, 8)):
            out[g - 4 : g, np.arange(48), lo + a[:, j]] = 10
        out[:, :, 10:] = np.eye(7)[y] * 10
        self.assertEqual(metrics.strict(out, ds, "I"), 48)
        out[g + 2, 0, 10:] = np.eye(7)[y[g + 2, 0]] * 0.1
        self.assertEqual(metrics.strict(out, ds, "I"), 47)
        out[g - 1, 1, 10] = 20
        self.assertEqual(metrics.strict(out, ds, "I"), 46)


if __name__ == "__main__":
    unittest.main()
