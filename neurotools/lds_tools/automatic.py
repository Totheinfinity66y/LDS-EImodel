"""Shared execution stages for local Python, MCP and the NeuroLab actor bus."""

import json
import uuid
from dataclasses import asdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from . import planning, review
from .measurements import MEASURES, Missing


def write(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2),
        encoding="utf8",
    )


class Study:
    """One validated source, one immutable plan, per-model numeric artifacts."""

    def __init__(self, source, question, out, seed=17, field_only=False):
        from .api import read_archive

        self.source = Path(source)
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.question = question
        self.seed = seed
        self.field_only = field_only
        self.source_hash = review.digest(self.source)
        self.cases, self.caps = planning.inspect_data(read_archive(self.source))
        self.results = {}
        self.executed = set()
        self.checked = False
        self.rendered = False
        for name, c in self.cases.items():
            c["results"] = {}
            (self.out / name).mkdir()

    def prepare(self):
        if (self.out / "plan.json").exists():
            raise FileExistsError("plan already locked")
        self.plan = planning.plan(self.caps, self.question, self.field_only)
        review.audit_plan(self.caps, self.plan)
        self.plan.update(
            question=self.question,
            source_sha256=self.source_hash,
            seed=self.seed,
            capabilities=asdict(self.caps),
            cases=list(self.cases),
            version="0.4",
        )
        write(self.out / "plan.json", self.plan)
        self.lock = review.digest(self.out / "plan.json")
        for name in self.cases:
            self.results[name] = {
                k: row.copy() for k, row in self.plan["decisions"].items()
            }
        self.roles = [
            r
            for r in planning.ROLES
            if any(
                v["actor"] == r and v["status"] == "planned"
                for v in self.plan["decisions"].values()
            )
        ]
        return [
            k for k, r in self.plan["decisions"].items() if r["status"] == "planned"
        ]

    def _verify(self):
        path = self.out / "plan.json"
        review.require(
            review.digest(path) == self.lock
            and self.plan == json.loads(path.read_text(encoding="utf8")),
            "locked plan changed",
        )
        review.require(review.digest(self.source) == self.source_hash, "source changed")
        review.audit_plan(self.caps, self.plan)
        review.require(
            list(self.cases) == self.plan["cases"]
            and set(self.results) == set(self.cases),
            "model coverage mismatch",
        )

    def run_role(self, role):
        if role not in self.roles or role in self.executed or self.checked:
            raise ValueError("unexpected role")
        self._verify()
        done = []
        with threadpool_limits(limits=1):
            for name, c in self.cases.items():
                for method, row in self.results[name].items():
                    if row["actor"] != role or row["status"] != "planned":
                        continue
                    try:
                        a = MEASURES[method](
                            c["model"], c["data"], c["results"], self.seed
                        )
                        path = self.out / name / (method + ".npz")
                        np.savez_compressed(path, **a)
                        c["results"][method] = a
                        if method == "replay":
                            c["data"].update(a)
                        row.update(status="completed", sha256=review.digest(path))
                        done.append(method)
                    except Missing as exc:
                        row.update(status="missing_data", reason=str(exc))
                    except Exception as exc:
                        row.update(
                            status="failed", reason=type(exc).__name__ + ": " + str(exc)
                        )
        self.executed.add(role)
        return sorted(set(done))

    def audit(self):
        self._verify()
        failed = []
        partial = []
        count = 0
        for name, rows in self.results.items():
            review.require(set(rows) == set(self.plan["decisions"]), "missing receipt")
            for method, row in rows.items():
                wanted = self.plan["decisions"][method]["status"]
                if wanted == "planned" and row["status"] not in (
                    "completed",
                    "missing_data",
                    "failed",
                ):
                    row.update(
                        status="failed", reason="selected method was not executed"
                    )
                if row["status"] == "completed":
                    try:
                        row["checks"] = review.check_saved(
                            self.out / name / (method + ".npz"),
                            row,
                            method,
                            self.cases[name],
                        )
                        count += 1
                    except Exception as exc:
                        row.update(status="failed", reason="review: " + str(exc))
                if row["status"] == "failed":
                    failed.append(name + "/" + method)
                if row["status"] == "missing_data":
                    partial.append(name + "/" + method)
        self.status = (
            "failed" if failed else ("partial" if partial or not count else "ok")
        )
        self.audit_doc = {
            "status": self.status,
            "plan_sha256": self.lock,
            "models": len(self.cases),
            "verified": count,
            "failed": failed,
            "missing": partial,
            "results": self.results,
        }
        write(self.out / "audit.json", self.audit_doc)
        self.audit_lock = review.digest(self.out / "audit.json")
        self.checked = True
        if failed:
            raise ValueError("incomplete evidence: " + ", ".join(failed))
        return self.audit_doc

    def render(self):
        from .atlas import render

        review.require(self.checked and self.status != "failed", "no successful audit")
        self.images = render(self)
        self.rendered = True
        return self.images

    def finish(self):
        from .atlas import publish

        self._verify()
        review.require(
            self.checked and self.rendered and self.status != "failed",
            "unfinished analysis",
        )
        path = self.out / "audit.json"
        review.require(
            review.digest(path) == self.audit_lock
            and self.audit_doc == json.loads(path.read_text(encoding="utf8")),
            "audit changed after review",
        )
        for name, rows in self.results.items():
            for method, row in rows.items():
                if row["status"] == "completed":
                    review.require(
                        review.digest(self.out / name / (method + ".npz"))
                        == row["sha256"],
                        "artifact changed after review",
                    )
        summary = publish(self)
        report = {
            "tool": "vector_field" if self.field_only else "analyze_dynamics",
            "source_sha256": self.source_hash,
            "summary": summary,
            "status": self.status,
        }
        report["files"] = {
            p.relative_to(self.out).as_posix(): review.digest(p)
            for p in sorted(self.out.rglob("*"))
            if p.is_file() and p.name not in ("messages.jsonl", "report.json")
        }
        write(self.out / "report.json", report)
        return summary


def run(checkpoint, question, seed, field_only=False):
    from .api import _lock, root

    p = Path(checkpoint)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("relative input required")
    base = root()
    src = (base / p).resolve(strict=True)
    out = (base / "runs" / "lds-tools" / uuid.uuid4().hex).resolve()
    if (
        not src.is_relative_to(base)
        or src.suffix != ".npz"
        or not out.is_relative_to(base)
    ):
        raise ValueError("outside LDS_ROOT or unsupported input")
    with _lock, threadpool_limits(limits=1):
        out.mkdir(parents=True)
        try:
            s = Study(src, question, out, seed, field_only)
            s.prepare()
            for role in s.roles:
                s.run_role(role)
            s.audit()
            s.render()
            summary = s.finish()
            return {
                "directory": out.relative_to(base).as_posix(),
                "summary": summary,
                "status": s.status,
            }
        except Exception as e:
            write(out / "error.json", {"error": str(e), "type": type(e).__name__})
            raise
