import numpy as np
from scipy.optimize._numdiff import approx_derivative
from itertools import product
import pytest
from lds_tools.dynamics import Model, fixed_points, transient, perturb, sweep
from lds_tools.geometry import (
    sequence_geometry,
    fit_weights,
    trajectories,
    harmonic_weights,
)
from lds_tools.structure import reduced, mean_field, spectrum


@pytest.mark.parametrize("kind", ["tanh", "linear", "rate", "ei"])
def test_jacobian(kind):
    m = Model([[1, 0.5], [-0.2, 1]], tau=[1, 2], kind=kind, theta=0.2, gain=2, rho=0.7)
    x = np.array([0.1, 0.2])
    np.testing.assert_allclose(m.jac(x), approx_derivative(m.f, x), atol=1e-8)


def test_cube():
    m = Model(2 * np.eye(3))
    a = fixed_points(m, list(product([-2, 0, 2], repeat=3)))
    assert np.bincount(a["unstable_dim"]).tolist() == [8, 12, 6, 1]
    assert max(a["residual"]) < 1e-9


def test_slow_point_not_stable():
    m = Model([[1.0]], b=[2e-5], kind="linear")
    a = fixed_points(m, [[1.0]])
    assert (
        a["point_type"][0] == "slow_candidate" and a["stability"][0] == "unclassified"
    )
    assert a["drift"][0, 0] > 0
    r = perturb(m, np.ones(1), np.ones(1), [0, 1, 2])
    np.testing.assert_allclose(r["affine"], r["perturbed"])


def test_bifurcation_and_missing():
    r = sweep(Model([[1.0]]), [[-2], [0], [2]], [0.5, 1.5])
    assert [len(x["points"]) for x in r] == [1, 3]
    assert len(fixed_points(Model([[1.0]], b=1.0, kind="linear"), [[0]])["points"]) == 0


def test_transient():
    j = np.array([[-1, 4], [0, -1.0]])
    t = np.sqrt(0.75)
    a = transient(j, [0, t, 3])
    assert a["alpha"] < 0 < a["omega"]
    assert a["peak_gain"] == pytest.approx(
        np.exp(-t) * (np.sqrt(1 + 4 * t * t) + 2 * t)
    )
    assert transient(-np.eye(3), [0, 1])["peak_gain"] == 1


def test_reduction():
    rng = np.random.default_rng(4)
    m, n = rng.normal(size=(2, 8, 2))
    k = np.array([1.0, -2.0])
    b = rng.normal(size=8)
    w = m @ n.T / 8
    np.testing.assert_allclose(m @ reduced(m, n, k, b), Model(w, b).f(m @ k + b))
    a = spectrum(w, 2)
    np.testing.assert_allclose(w, a["M"] @ a["N"].T / 8, atol=1e-12)
    np.testing.assert_allclose(
        mean_field(k, np.eye(2)), mean_field(k, [np.eye(2), np.eye(2)])
    )
    assert np.linalg.norm(mean_field(np.zeros(2), np.eye(2))) == 0


def test_vaf_direction_and_angles():
    c, s = np.cos(np.arange(6) * np.pi / 3), np.sin(np.arange(6) * np.pi / 3)
    w = np.block([[3 * c, c], [s, 0 * s], [0 * s, 2 * s]])
    a = sequence_geometry(w, weights_pool0=np.tile(w[:, :, None, None], (1, 1, 2, 4)))
    np.testing.assert_allclose(a["angles_deg"][0, 1], [0, 90], atol=2e-6)
    np.testing.assert_allclose(a["vaf"], [[1, 0.9], [0.2, 1]])
    np.testing.assert_allclose(a["within"][:, :, 2:], 1)
    np.testing.assert_allclose(a["between"][0, :, :, 2], a["vaf"])


def test_rank_check():
    labels = np.array(list(product(range(6), repeat=2)))
    rng = np.random.default_rng(1)
    x = rng.normal(size=(36, 9))
    assert fit_weights(x, labels).shape == (9, 12)
    assert harmonic_weights(x, labels).shape == (9, 12)
    with pytest.raises(ValueError):
        fit_weights(x, labels[:, [0, 0]])
    with pytest.raises(ValueError):
        sequence_geometry(np.zeros((3, 12)))
    y = trajectories(x.reshape(6, 6, 9), align_at=2)
    assert not y["display"][:, 2].any() and y["scores"][:, 2].any()


def test_ei_gain_exact():
    from lds_tools.linear import two_population_peak

    for w, k in [(0.0, 2.0), (1.5, 0.5), (4.0, 1.0), (7.0, 1.8)]:
        j = w * np.array([[1, -k], [1, -k]])
        t, g = two_population_peak(j.trace(), 0, w * (1 + k) / 2)
        assert transient(j - np.eye(2), [0, t])["peak_gain"] == pytest.approx(g)
    assert np.isnan(two_population_peak(1.0, 0, 2)[1])


def test_mat(tmp_path):
    from scipy.io import savemat
    from examples.convert_mat import convert

    w = np.random.default_rng(0).normal(size=(8, 18))
    savemat(tmp_path / "in.mat", {"weights_pool": w})
    convert(tmp_path / "in.mat", tmp_path / "out.npz")
    assert np.array_equal(np.load(tmp_path / "out.npz")["weights_pool"], w)
