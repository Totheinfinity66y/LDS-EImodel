"""Rebuild the gallery from three local author checkouts. Optional explicit checkout with --fetch."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

base = Path(__file__).resolve().parents[1]
sources = json.loads((base / "examples/sources.json").read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="clone missing public code via git at pinned commits",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="also play remaining Beiran & LowRank examples",
    )
    parser.add_argument(
        "--check", action="store_true", help="validate local source blobs only"
    )
    parser.add_argument(
        "--sources",
        type=Path,
        default=base / "runs" / "sources",
        help="parent of 0,1,2 checkouts",
    )
    args = parser.parse_args()
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        MPLBACKEND="Agg",
    )
    paths = [(args.sources / str(i)).resolve() for i in range(3)]
    from replay import verify

    for p, s in zip(paths, sources):
        if not p.exists() and args.fetch:
            subprocess.run(
                [
                    "git",
                    "-c",
                    "core.autocrlf=false",
                    "clone",
                    "--no-checkout",
                    "https://github.com/" + s["repo"] + ".git",
                    str(p),
                ],
                check=True,
            )
            subprocess.run(
                [
                    "git",
                    "-c",
                    "core.autocrlf=false",
                    "checkout",
                    "--detach",
                    s["commit"],
                ],
                cwd=p,
                check=True,
            )
        for rel, sha in s["files"].items():
            verify(p / rel, sha)
        print("Verified", s["repo"], s["commit"], flush=True)
    if args.check:
        return

    def call(*cmd):
        subprocess.run([sys.executable, *cmd], cwd=base, env=env, check=True)

    def run(task, i, dest, match=""):
        call(
            "examples/replay.py", task, str(paths[i]), "runs/" + dest, "--match", match
        )

    run("beiran", 0, "beiran", "" if args.all else "Fig3")
    run("lowrank", 1, "lowrank", "1_Spontaneous")
    run("lowrank", 1, "drive", "2_InputDriven")
    if args.all:
        for i in range(3, 7):
            run("lowrank", 1, f"task{i}", str(i) + "_")
    run("rdm", 2, "rdm")
    for name in ["r4", "flipflop", "gallery"]:
        call("examples/" + name + ".py")


if __name__ == "__main__":
    main()
