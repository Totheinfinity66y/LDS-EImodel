"""Offline replay from pinned author checkouts. Never exposed as an MCP tool."""

import argparse, hashlib, json, os, re, runpy, random, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / "sources.json").read_text())
TASKS = {"beiran": 0, "lowrank": 1, "rdm": 2}


def verify(path, sha):
    data = path.read_bytes()
    if (
        hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        != sha
    ):
        raise ValueError(
            f"unexpected upstream bytes for {path}. Check commit and disable Git autocrlf"
        )
    return data


def prepare(task, src, out, match):
    spec = SOURCES[TASKS[task]]
    files = spec["files"]
    selected = [
        p
        for p in files
        if (
            p.startswith("C_Fig")
            and "long" not in p
            or "/main_" in p
            or p.endswith(".ipynb")
        )
        and match in p
    ]
    selected = [
        p
        for p in selected
        if not p.startswith(("3_", "4_", "5_")) or p.endswith("main_simulate.py")
    ]
    if not selected:
        raise ValueError("No matching script")
    outcome = {}
    for name in selected:
        folder = out / Path(name).stem
        if task == "lowrank":
            folder = out / Path(name).parent / Path(name).stem
        folder.mkdir(parents=True, exist_ok=False)
        for p, sha in files.items():
            if task == "lowrank" and Path(p).parent != Path(name).parent:
                continue
            if (
                task == "beiran"
                and p not in (name, "lib_rnns.py")
                and not (p.startswith("DataFig7") and "7_all" in name)
            ):
                continue
            raw = verify(src / p, sha)
            if p == "C_Fig8_DEF.py":
                raw = raw.replace(
                    b"    print(v2)", b"    # diagnostic before assignment omitted"
                )
            if p == "C_Fig9.py":
                raw = raw.replace(b"renderer.M", b"self.axes.get_proj()").replace(
                    b"    def draw(self, renderer):",
                    b"""    def do_3d_projection(self):
        return min(proj3d.proj_transform(*self._verts3d, self.axes.get_proj())[2])

    def draw(self, renderer):""",
                )
            if task == "lowrank":
                code = re.sub(r"(?m)^([ \t]*)print (.*)$", r"\1print(\2)", raw.decode())
                raw = (
                    code.replace("0, 10, 1e3", "0, 10, 1000")
                    .replace("Arial", "DejaVu Sans")
                    .encode()
                )
            dest = folder / p
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(raw)
        wd = folder / Path(name).parent
        (wd / "Data").mkdir(exist_ok=True)
        env = dict(
            os.environ,
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            MPLBACKEND="Agg",
        )
        with (folder / "replay.log").open("w") as stream:
            code = subprocess.call(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "_worker",
                    Path(name).name,
                ],
                cwd=wd,
                stdout=stream,
                stderr=subprocess.STDOUT,
                env=env,
            )
        if not code and name.startswith(("3_", "4_", "5_")):
            for analysis in (
                "main_plot.py",
                "main_PCA_connectivity.py",
                "main_regression.py",
            ):
                if (wd / analysis).exists():
                    with (folder / (analysis + ".log")).open("w") as stream:
                        status = subprocess.call(
                            [
                                sys.executable,
                                str(Path(__file__).resolve()),
                                "_worker",
                                analysis,
                            ],
                            cwd=wd,
                            stdout=stream,
                            stderr=subprocess.STDOUT,
                            env=env,
                        )
                    code = code or status
        outcome[name] = dict(exit=code, pdfs=len(list(folder.rglob("*.pdf"))))
        print(name, outcome[name], flush=True)
        (out / "status.json").write_text(json.dumps(outcome, indent=2))
    if any(v["exit"] for v in outcome.values()):
        raise SystemExit(1)


def worker(name):
    import numpy as np
    import matplotlib.pyplot as plt

    np.random.seed(42)
    random.seed(42)
    sys.path.insert(0, str(Path.cwd()))
    if name.endswith(".ipynb"):
        import torch

        torch.manual_seed(42)
        sys.path.insert(0, str(Path.cwd().parent / "src"))
        ns = {}
        for cell in json.loads(Path(name).read_text())["cells"]:
            if cell["cell_type"] == "code":
                source = (
                    "".join(cell["source"])
                    .replace(
                        "map_location='cpu'", "map_location='cpu',weights_only=True"
                    )
                    .replace("['text.usetex'] = True", "['text.usetex'] = False")
                )
                exec(compile(source, name, "exec"), ns)
        for i in plt.get_fignums():
            plt.figure(i).savefig(f"fig3_{i}.pdf", bbox_inches="tight")
        keys = (
            "acc_orig acc loss_orig loss cohs probs_trained probs_res m n wi wo".split()
        )
        np.savez("rdm.npz", **{k: ns[k] for k in keys})
    else:
        ns = runpy.run_path(name)
        keys = "kaps1 kaps2 ksol Sigma readout readout_A readout_B c_values Sini_values Sin g_values K_s K_c delta0I_s delta0I_c radius outlier K1_sim K2_sim".split()
        np.savez(
            "numeric.npz"
            if name
            not in ("main_plot.py", "main_regression.py", "main_PCA_connectivity.py")
            else name + ".npz",
            **{k: ns[k] for k in keys if k in ns},
        )


if __name__ == "__main__":
    if sys.argv[1:2] == ["_worker"]:
        worker(sys.argv[2])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("task", choices=TASKS)
        parser.add_argument("source", type=Path)
        parser.add_argument("output", type=Path)
        parser.add_argument("--match", default="")
        a = parser.parse_args()
        prepare(a.task, a.source.resolve(), a.output.resolve(), a.match)
