"""Regenerate R4 traces without mutating repository checkpoints."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np
from handcrafted_ei import teacher as t
from lds_tools.dynamics import Model, fixed_points, perturb, transient
from lds_tools.geometry import fit_weights, sequence_geometry


def example():
    time, x = t.simulate()
    events, idx = t.decode(x)
    m = Model(t.W, tau=t.tau, kind="ei", theta=t.theta, gain=t.gain, rho=t.rho)
    r = fixed_points(m, x[:, -1])
    assert (r["group"] >= 0).all() and (r["stability"] == "stable").all()
    roots = r["points"][r["group"]]
    assert np.allclose(roots, [t.solve(z)[0] for z in x[:, -1]], atol=1e-8, rtol=0)
    recovery = []
    gains = []
    for z in roots:
        # Remove ten percent of every active rate at once, staying inside bounds.
        pair = perturb(m, z, -0.1 * z, np.linspace(0, 100, 51), np.zeros_like(t.W))
        recovery.append(pair["distance"])
        gains.append(transient(m.jac(z), np.linspace(0, 20, 21))["gain"])
    data = dict(
        W=t.W,
        tau=t.tau,
        kind="ei",
        theta=t.theta,
        gain=t.gain,
        rho=t.rho,
        states=x,
        time=time,
        starts=x[:, -1],
        roots=roots,
        events=events,
        indices=idx,
        labels=t.expected,
        delta=-0.1 * roots[0],
        activity=x[:, time >= 120].mean(1),
        control_output=x @ t.C.T,
        correct=(events == t.expected).all(1),
        terminal=t.terminal(roots),
        residual=r["residual"][r["group"]],
        alpha=r["spectral_abscissa"][r["group"]],
        recovery=recovery,
        gains=gains,
    )
    # Test the additive model for identifiability before reporting a plane.
    try:
        w = fit_weights(data["activity"], t.expected)
        geom = sequence_geometry(w)
        print("PC2/3 tie", geom["ambiguous_plane"])
        data["weights_pool"] = w
    except ValueError as error:
        print(error)
    print(
        "sequence / terminal / recovery (<1e-4 at 100)",
        data["correct"].sum(),
        data["terminal"].sum(),
        sum(row[-1] < 1e-4 for row in recovery),
    )
    print(
        "max residual, max alpha, max gain",
        max(data["residual"]),
        max(data["alpha"]),
        np.max(gains),
    )
    return data


if __name__ == "__main__":
    Path("runs").mkdir(exist_ok=True)
    np.savez_compressed("runs/r4.npz", **example())
