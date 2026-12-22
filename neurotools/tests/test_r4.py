from pathlib import Path
import sys
import numpy as np
import pytest
from threadpoolctl import threadpool_limits
from lds_tools.dynamics import Model, fixed_points, transient
from lds_tools.geometry import fit_weights, harmonic_weights


def test_r4():
    repo = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(repo))
    from handcrafted_ei import teacher as t

    with threadpool_limits(limits=1):
        time, x = t.simulate()
        assert np.array_equal(t.decode(x)[0], t.expected)
        model = Model(t.W, tau=t.tau, kind="ei", theta=t.theta, gain=t.gain, rho=t.rho)
        results = fixed_points(model, x[:, -1])
        assert len(results["points"]) == 24 and np.all(results["stability"] == "stable")
        ordered = results["points"][results["group"]]
        assert t.terminal(ordered).all()
        for z in ordered:
            np.testing.assert_allclose(model.jac(z), t.jac(z), atol=1e-12)
        assert transient(model.jac(ordered[0]), [0, 6, 20])[
            "peak_gain"
        ] == pytest.approx(3.35365919333)
        y = x[:, time >= 120].mean(1)
        with pytest.raises(ValueError, match="rank 18"):
            fit_weights(y, t.expected)
        assert harmonic_weights(y, t.expected).shape == (136, 24)
