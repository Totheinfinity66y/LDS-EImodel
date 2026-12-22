"""Filesystem protocol shared by the runner and the collector."""

import json, os, hashlib
from datetime import datetime, timezone


def stamp():
    return datetime.now(timezone.utc).isoformat()


def write_json(p, v):
    tmp = p.with_suffix(".json." + str(os.getpid()) + ".tmp")
    tmp.write_text(
        json.dumps(v, ensure_ascii=False, allow_nan=False, default=lambda a: a.item())
        + "\n",
        encoding="utf8",
    )
    tmp.replace(p)


def read_json(p):
    return json.loads(p.read_text(encoding="utf8"))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def status(path, fp, verify=True):
    if not path.is_dir():
        return "missing"
    try:
        meta = path / "meta.json"
        if not meta.exists():
            return "incomplete"
        if read_json(meta)["fingerprint"] != fp:
            return "mismatch"
        if (path / "done.json").exists():
            record = read_json(path / "done.json")
            if record["fingerprint"] != fp:
                return "mismatch"
            for k, h in record["files"].items():
                if not (path / k).exists() or (verify and sha(path / k) != h):
                    return "corrupt"
            return "done"
        if (path / "error.json").exists():
            return "error"
        return "incomplete"
    except (ValueError, KeyError, IOError):
        return "corrupt"
