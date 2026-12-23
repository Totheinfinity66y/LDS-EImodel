"""Regression cases that can produce plausible but misleading graphics."""

import numpy as np
import pytest
from scipy.linalg import expm
from lds_tools.diagnostics import (
    leaky,
    task_gain,
    gain_paths,
    direct,
    classify,
    spectrum_map,
)
from lds_tools.dynamics import fixed_points
from lds_tools.enhance import equilibria, geometry, compare_fields
from lds_tools.geometry import sequence_geometry, harmonic_weights, fit_weights


def data():
    u = np.array([[1.0, 0], [0, 1.0], [0.1, 0.2], [0.0, 0.0]])
    W = np.array([[0.5, 1.3], [0.1, -0.6]])
    h = [np.array([0.1, 0.2])]
    for x in u:
        h.append(0.2 * h[-1] + 0.8 * np.tanh(W @ h[-1] + x))
    return dict(
        W=W,
        alpha=0.8,
        kind="leaky_map",
        U=np.eye(2),
        states=np.array([h]),
        stimuli=u[None],
    )


def test_negative_multiplier_is_unstable():
    d = dict(kind="leaky_map", W=np.diag([-1.6, 0.1]), alpha=1.0)
    m = leaky(d)
    a = fixed_points(m, [[0, 0]])
    assert a["stability"][0] == "stable"
    classify(a, d)
    assert a["stability"][0] == "unstable" and a["unstable_dim"][0] == 1
    assert a["spectral_radius"][0] == pytest.approx(1.6)


def test_tangent():
    d = data()
    u = d["stimuli"][0]
    h = d["states"][0]
    a = task_gain(d, 0, 0, len(u))
    G = np.eye(2)
    for x, v in zip(h, u):
        J = 0.2 * np.eye(2) + 0.8 * np.diag(1 / np.cosh(d["W"] @ x + v) ** 2) @ d["W"]
        G = J @ G
    assert a["gain"][-1] == pytest.approx(np.linalg.norm(G, 2))
    assert a["fd_error"] < 1e-8
    assert not np.allclose(a["frozen"], a["gain"])
    assert np.all(a["actual"] <= a["gain"] + 1e-10)


@pytest.mark.parametrize("case", ["shift", "axis", "horizon", "leak"])
def test_reject_misalignment(case):
    d = data()
    if case == "shift":
        d["stimuli"] = np.roll(d["stimuli"], 1, axis=1)
    if case == "axis":
        d["U"] = np.eye(3)
    if case == "leak":
        d["alpha"] = -0.1
    with pytest.raises(ValueError):
        task_gain(d, 0, 0, 5 if case == "horizon" else 4)


@pytest.mark.parametrize("discrete", [False, True])
def test_fixed_vs_reoptimized(discrete):
    J = (
        np.array([[0.5, 2], [0.0, 0.5]])
        if discrete
        else np.array([[-1.0, 5], [0.0, -1.0]])
    )
    t = np.arange(11) if discrete else np.linspace(0, 5, 51)
    a = gain_paths(J, t, discrete)
    for i, dt in enumerate(t):
        G = np.linalg.matrix_power(J, i) if discrete else expm(J * dt)
        assert a["gain"][i] == pytest.approx(np.linalg.norm(G, 2))
        assert np.allclose(a["fixed_response"][i], G @ a["input_direction"])
    assert a["fixed_norm"].max() == pytest.approx(a["peak_gain"])


def test_direct():
    m = leaky(data())
    x = np.array([0.1, 0.2])
    z = np.array([1.0, -0.4]) * 1e-6
    a = direct(m, x, z, 4)
    assert np.allclose(a["control"][1], 0.2 * x + 0.8 * np.tanh(m.W @ x))
    assert (
        np.linalg.norm(
            (a["perturbed"][1] - a["control"][1]) - spectrum_map(m, x)["jacobian"] @ z
        )
        < 1e-11
    )


def test_numerical_roots():
    r = equilibria(lambda x: np.array([x[0] - x[0] ** 3, -x[1]]), 1.5)
    assert sorted(r["tags"]) == ["saddle", "stable", "stable"]
    assert max(r["speed_at_roots"]) < 1e-8


def test_covariance_convention():
    k = np.stack(np.meshgrid(*[np.linspace(-1, 1, 5)] * 2), -1)
    with pytest.raises(ValueError, match="overlap"):
        compare_fields(
            dict(m=np.eye(2), n=np.eye(2), sigma=np.diag([0.2, 0.5])),
            dict(grid=k, flow=-k),
            {},
        )


def test_harmonic_prior_is_flagged():
    labels = np.array(
        [
            [l, (l + d) % 6, (l + d + d * s) % 6, (l + 2 * d + d * s) % 6]
            for l in range(6)
            for d in [-1, 1]
            for s in [1, 2]
        ]
    )
    x = np.random.default_rng(0).normal(size=(24, 15))
    with pytest.raises(ValueError, match="confounded"):
        fit_weights(x, labels)
    a = sequence_geometry(harmonic_weights(x, labels))
    s = {}
    geometry(dict(labels=labels, activity=x), a, s, True, 6)
    assert s["design_rank"] == 18 and s["required"] == 20 and not s["split_halves"]
    assert np.allclose(a["explained"][:, :2].sum(1), 1.0)
    assert max(a["observed_fraction"]) < 0.95


def test_3d_and_mcp_chain(tmp_path, monkeypatch):
    from lds_tools.api import analyze_fixed_points, local_linearization

    monkeypatch.setenv("LDS_ROOT", str(tmp_path))
    states = np.random.default_rng(4).normal(size=(3, 9, 4))
    np.savez(
        tmp_path / "net.npz",
        kind="leaky_map",
        W=np.diag([-2.0, 0.3, 0.5, 0.8]),
        alpha=0.8,
        starts=np.zeros((1, 4)),
        states=states,
    )
    r = analyze_fixed_points("net.npz", 1)
    assert r["summary"]["unstable_rollouts"] == 2
    file = r["directory"] + "/arrays.npz"
    q = local_linearization(file)
    assert q["summary"]["spectral_radius"] == pytest.approx(1.4)


def test_without_task_trajectories(tmp_path, monkeypatch):
    from lds_tools.api import analyze_fixed_points, transient_gain

    monkeypatch.setenv("LDS_ROOT", str(tmp_path))
    np.savez(
        tmp_path / "map.npz",
        kind="leaky_map",
        W=np.diag([-0.5, 0.5]),
        alpha=1.0,
        starts=np.zeros((1, 2)),
    )
    r = analyze_fixed_points("map.npz", 1)
    assert r["summary"]["stable"] == 1
    f = transient_gain(r["directory"] + "/arrays.npz", horizon=4, samples=3)
    with np.load(tmp_path / f["directory"] / "arrays.npz", allow_pickle=False) as z:
        assert np.allclose(z["gain"], 0.5 ** np.arange(5))
    with pytest.raises(ValueError):
        transient_gain("map.npz", horizon=2.5)
