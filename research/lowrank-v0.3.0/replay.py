"""Re-score six-array NPZ checkpoints with the same evaluation path. No fitting."""

import argparse
from pathlib import Path
import train
from common import write_json, sha
from metrics import test_delays


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["C", "D", "I"])
    p.add_argument("weights", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with train.np.load(a.weights, allow_pickle=False) as f:
        w = [f["arr_" + str(i)] for i in range(6)]
    r = len(w[1])
    expected = [(90, r), (r, 90), (17, 90), (90,), (90, 17), (17,)]
    if [z.shape for z in w] != expected or not all(
        train.np.isfinite(z).all() for z in w
    ):
        p.error("unexpected model shape or nonfinite values")
    a.out.mkdir(exist_ok=False, parents=True)
    summary = test_delays(w, a.mode, a.weights.stem, a.out)
    write_json(
        a.out / "replay.json",
        dict(summary=summary, mode=a.mode, weights_sha256=sha(a.weights)),
    )
    print(summary)


if __name__ == "__main__":
    main()
