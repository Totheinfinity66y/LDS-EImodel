"""Import the state-space arrays from an authorized MATLAB export."""

import argparse
from pathlib import Path
import numpy as np
from scipy.io import loadmat
from lds_tools.geometry import sequence_geometry


def convert(source, dest):
    names = ["weights_pool", "weights_pool0"]
    try:
        data = loadmat(source, variable_names=names)
    except NotImplementedError:
        import h5py

        with h5py.File(source) as h:
            data = {k: h[k][()].T for k in names if k in h}
    if "weights_pool" not in data:
        raise ValueError("missing weights_pool")
    keep = {k: data[k] for k in names if k in data}
    sequence_geometry(**keep)
    with Path(dest).open("xb") as f:
        np.savez_compressed(f, **keep)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("dest")
    a = parser.parse_args()
    convert(a.source, a.dest)
