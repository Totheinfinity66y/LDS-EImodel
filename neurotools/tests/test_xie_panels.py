"""Regression tests for the unaggregated display of VAF ratios."""

import csv
from pathlib import Path
import numpy as np
import unittest
import tempfile

from lds_tools import xie_panels as x


def tab(path):
    with Path(path).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_nine_histograms(tmp_path):
    # Two observations per group. Distinct controls, directions, endpoints.
    v = np.array(
        [
            [[0.702, 0.001, 0.002], [0.054, 0.811, 0.003], [0.074, 0.042, 1.0]],
            [[0.709, 0.006, 0.102], [0.054, 0.809, 0.002], [0.078, 0.044, 0.985]],
        ]
    )
    a = np.array(
        [
            [[10, 72, 87], [72, 25, 60], [87, 60, 34]],
            [[14, 80, 89], [80, 21, 66], [89, 66, 30]],
        ]
    )
    assert not x.draw_bc(v, a, tmp_path)
    rows = tab(tmp_path / "Fig2C.csv")
    assert len(rows) == 1800
    for i, j in np.ndindex(3, 3):
        r = [entry for entry in rows if entry["pair"] == f"{i + 1}-{j + 1}"]
        assert len(r) == 200
        f = np.array([float(t["proportion"]) for t in r])
        reference = np.zeros(200)
        for k in v[:, i, j]:
            reference[min(199, int(k * 200))] += 0.5
        np.testing.assert_allclose(f, reference)
    angle = tab(tmp_path / "Fig2B.csv")
    np.testing.assert_allclose(
        [float(t["angle_deg"]) for t in angle], [76, 63, 88, 12, 23, 32]
    )
    np.testing.assert_allclose(
        [float(t["sd_deg"]) for t in angle], np.sqrt(2) * np.array([4, 3, 1, 2, 2, 2])
    )


def test_occupied_break_prevented(tmp_path):
    v = np.zeros((2, 3, 3)) + 0.05
    for i in range(3):
        v[:, i, i] = 0.81
    a = v * 50
    assert x.draw_bc(v, a, tmp_path)
    v[0, 2, 1] = 0.35
    assert not x.draw_bc(v, a, tmp_path)
    rows = tab(tmp_path / "Fig2C.csv")
    assert (
        sum(
            float(e["proportion"])
            for e in rows
            if e["pair"] == "3-2" and 0.3 <= float(e["left"]) <= 0.4
        )
        == 0.5
    )


def test_bad_splits_rejected(tmp_path):
    for v in [
        np.ones((1, 3, 3)),
        np.ones((2, 3, 3)) * np.nan,
        np.ones((2, 3, 3)) * 1.1,
    ]:
        with unittest.TestCase().assertRaises(ValueError):
            x.draw_bc(v, np.ones_like(v), tmp_path)


def test_index(tmp_path):
    x.draw_d(
        np.array([[2.0, 1.0, 0.5], [1.0, 1.0, 0.5]]),
        np.arange(12).reshape(6, 2),
        tmp_path,
    )
    rows = tab(tmp_path / "Fig2D_index.csv")
    np.testing.assert_allclose([float(r["index"]) for r in rows], [1.0, 2 / 3, 1 / 3])
    assert float(rows[0]["sd"]) > 0


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            with tempfile.TemporaryDirectory() as t:
                v(Path(t))
            print("pass", k)


def test_coincident_last_bin(tmp_path, monkeypatch):
    from matplotlib.colors import to_hex

    seen = []

    def capture(fig, out, name):
        if name == "Fig2C_VAF":
            seen.extend(
                (p.get_x(), p.get_width(), to_hex(p.get_facecolor()))
                for p in fig.axes[0].patches
                if p.get_height() == 1
            )
        x.plt.close(fig)

    monkeypatch.setattr(x, "_save", capture)
    v = np.ones((100, 3, 3))
    assert not x.draw_bc(v, v * 0, tmp_path)
    assert len(set(p[0] for p in seen)) == 9
    assert set(c for _, _, c in seen) == set(x.COLORS)
    assert all(
        left >= 0.995 - 1e-10 and left + width <= 1 + 1e-10 for left, width, _ in seen
    )
