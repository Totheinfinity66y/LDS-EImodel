"""Check method coverage independently of the jobs actually scheduled."""

import hashlib

import numpy as np
from scipy.spatial.distance import cdist

from .wm17 import Frozen


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def audit_plan(caps, plan):
    # Separate invariants catch a planner regression even if its own list is consistent.
    expected = set()
    intent = plan["intent"]
    if caps.replay:
        expected.add("replay")
    if caps.trajectories and intent in ("full", "geometry"):
        expected.add("trajectory_pca")
        if caps.conditions:
            expected.add("condition_geometry")
        if caps.factors:
            expected.add("factor_geometry")
    if caps.equation and caps.dimensions <= 512:
        if intent in ("full", "field") and caps.dimensions >= 2:
            expected.add("vector_field")
        if intent in ("full", "equilibria"):
            expected.update(["fixed_points", "linearization", "perturbation"])
    if caps.cue and intent == "full":
        expected.add("cue_response")
    if caps.weights and intent in ("full", "structure"):
        expected.add("connectivity")
    selected = {k for k, v in plan["decisions"].items() if v["status"] == "planned"}
    require(
        expected == selected,
        "required method mismatch: " + str(sorted(expected ^ selected)),
    )
    require(plan["group_summary"] == caps.multiple, "replication audit missing")


def check_arrays(method, a, case):
    """No dependence on a plot or a method's own success flag."""
    m, d, z = case["model"], case["data"], case["results"]
    require(
        a
        and all(
            x.dtype.kind in "Ubiufc" and (x.dtype.kind == "U" or np.isfinite(x).all())
            for x in a.values()
        ),
        "empty or nonfinite evidence",
    )
    checks = {}
    if method == "replay":
        require(
            a["cue"].shape == (3, 24, 121, 17) and a["states"].shape == (24, 11, 17),
            "replay dimensions",
        )
        ix = np.searchsorted(a["time"], a["delays"])
        np.testing.assert_allclose(
            a["cue"][:, :, 0], a["states"][:, ix].transpose(1, 0, 2), atol=1e-12
        )
        require(
            np.array_equal(a["strict"], a["quiet"] & a["order"]),
            "inconsistent event scoring",
        )
        checks["successes"] = a["strict"].sum(1).tolist()
    elif method in ("trajectory_pca", "condition_geometry"):
        if method == "trajectory_pca":
            x = d["states"]
        else:
            x = a["condition_means"]
            x = x - x.mean(0)
        q = a["basis"]
        flat = x.reshape(-1, x.shape[-1])
        mu = flat.mean(0)
        gram = (flat - mu).T @ (flat - mu)
        eig = np.linalg.eigvalsh(gram)[::-1]
        np.testing.assert_allclose(
            a["explained"], eig[: len(a["explained"])] / eig.sum(), atol=1e-9
        )
        np.testing.assert_allclose(a["center"], mu, atol=1e-10)
        np.testing.assert_allclose(q.T @ q, np.eye(2), atol=1e-9)
        np.testing.assert_allclose(a["scores"], (x - mu) @ q, atol=1e-9)
        np.testing.assert_allclose(
            q.T @ gram @ q, np.diag(eig[:2]), atol=max(1, eig[0]) * 1e-8
        )
        checks["pc12"] = float(a["explained"][:2].sum())
    elif method == "factor_geometry":
        for name in "LDS":
            q = a[name + "_basis"]
            require(q.shape[0] == d["states"].shape[-1], "bad marginal basis")
            if q.size:
                np.testing.assert_allclose(q.T @ q, np.eye(q.shape[1]), atol=1e-9)
            checks[name + "_rank"] = q.shape[1]
            for b in "LDS":
                v = a[name + b + "_vaf"]
                require(
                    v.size == int(bool(q.size and a[b + "_basis"].size)),
                    "undefined marginal comparison",
                )
                require(np.all((v >= 0) & (v <= 1 + 1e-8)), "VAF outside [0,1]")
    elif method == "connectivity":
        if isinstance(m, Frozen):
            x = d["cue"][0, :, 0]
            v = np.linspace(-0.5, 0.5, m.n)
            fd = (m.current(x + 1e-6 * v) - m.current(x - 1e-6 * v)) / 2e-6
            np.testing.assert_allclose(a["matrix"] @ v, fd, atol=1e-6)
        else:
            np.testing.assert_allclose(a["matrix"], d["W"])
        np.testing.assert_allclose(
            (a["singular_values"] ** 2).sum(-1), (a["matrix"] ** 2).sum((-1, -2))
        )
        checks["quantity"] = str(a["quantity"])
    elif method == "vector_field":
        ij = a["axes"]
        grid = a["grid"]
        require(len(set(ij)) == 2 and grid.shape == (21, 21, 2), "invalid coordinates")
        mapped = (
            str(d.get("kind", "")) == "leaky_map"
            and {"states", "stimuli", "U", "go"} <= d.keys()
        )
        require(
            len(a["inputs"]) == (3 if isinstance(m, Frozen) else (2 if mapped else 1)),
            "missing phase",
        )
        if mapped:
            g = int(d["go"])
            np.testing.assert_allclose(
                a["inputs"], d["stimuli"][0, [g - 1, g]] @ d["U"]
            )
        full = a["full"]
        require(
            full.shape == (len(a["inputs"]), 21, 21, len(m.W)),
            "wrong full field dimensions",
        )
        require(np.all((ij >= 0) & (ij < len(m.W))), "invalid slice indices")
        require(
            np.all(np.diff(grid[0, :, 0]) > 0) and np.all(np.diff(grid[:, 0, 1]) > 0),
            "collapsed grid",
        )
        np.testing.assert_allclose(
            grid, np.stack(np.meshgrid(grid[0, :, 0], grid[:, 0, 1]), axis=-1)
        )
        np.testing.assert_allclose(a["flow"], full[..., ij], atol=1e-12)
        residual = np.delete(full, ij, axis=-1)
        bulk = np.sqrt(np.sum(full**2, axis=(1, 2, 3)))
        ratio = np.sqrt(np.sum(residual**2, axis=(1, 2, 3))) / np.maximum(bulk, 1e-15)
        np.testing.assert_allclose(a["offplane"], ratio, atol=1e-10)
        require(a["flow"].shape == (len(a["inputs"]), 21, 21, 2), "truncated grid")
        if isinstance(m, Frozen):
            np.testing.assert_array_equal(a["inputs"], [0, 1, 0])
            np.testing.assert_allclose(a["anchors"], d["cue"][0, 0, [0, 0, 16]])
            np.testing.assert_array_equal(ij, m.pair)
            np.testing.assert_allclose(grid[[0, -1], [0, -1]], m.bounds[ij].T)
            # Rebuild the slice as rows instead of reusing the measurement grid tensor.
            for phase, u in enumerate(a["inputs"]):
                rows = np.repeat(a["anchors"][phase, None], 441, axis=0)
                rows[:, ij] = grid.reshape(441, 2)
                np.testing.assert_allclose(
                    full[phase].reshape(441, m.n), m.step(rows, float(u))[0], atol=1e-10
                )
            checks["grid_rhs_checks"] = int(len(a["inputs"]) * 441)
        for k, u in enumerate(a["inputs"]):
            for i, j in ((0, 0), (3, 11), (10, 10), (17, 8), (20, 20)):
                y = a["anchors"][k].copy()
                y[ij] = grid[i, j]
                rhs = m.step(y, float(u))[0] if isinstance(m, Frozen) else m.f(y)
                if mapped:
                    rhs = float(d["alpha"]) * (np.tanh(d["W"] @ y + m.b + u) - y)
                np.testing.assert_allclose(
                    a["full"][k, i, j], rhs, atol=1e-10, rtol=1e-8
                )
        checks.update(
            scalar_checks=5 * len(a["inputs"]), offplane=a["offplane"].tolist()
        )
    elif method == "fixed_points":
        pts = a["points"]
        for p, r, tag in zip(pts, a["residual"], a["point_type"]):
            np.testing.assert_allclose(np.linalg.norm(m.f(p)), r, atol=1e-12)
            if tag == "fixed":
                require(r <= 1e-8, "large root residual")
        if "reached" in a:
            ids = a["reached"]
            require(
                np.all(ids >= 0) and np.all(a["stability"][ids] == "stable"),
                "unresolved endpoint",
            )
            require(
                np.all(np.linalg.norm(a["terminal"] - pts[ids], axis=-1) < 1e-5),
                "unverified root",
            )
            unique = np.unique(ids)
            checks["reached"] = len(unique)
            if "projected" in a:
                xy = a["projected"][unique]
                mask = cdist(xy, xy) < 1e-5
                checks["projected_sites"] = len(np.unique(mask, axis=0))
    elif method == "linearization":
        x = z["fixed_points"]["points"]
        require(len(x) == len(a["jacobian"]), "missing Jacobians")
        v = np.random.default_rng(882).normal(size=x.shape[-1])
        v /= np.linalg.norm(v)
        errors = []
        for p, j in zip(x, a["jacobian"]):
            fd = (m.f(p + 1e-6 * v) - m.f(p - 1e-6 * v)) / 2e-6
            if a["discrete"]:
                fd = fd + v
            errors.append(np.linalg.norm(j @ v - fd) / max(1.0, np.linalg.norm(fd)))
        require(max(errors) < 1e-5, "Jacobian finite difference failed")
        checks["max_fd"] = float(max(errors))
    elif method == "perturbation":
        roots = z["fixed_points"]["points"][a["indices"]]
        np.testing.assert_allclose(np.linalg.norm(a["delta"], axis=-1), 0.01)
        np.testing.assert_allclose(
            a["distance"], np.linalg.norm(a["terminal"] - roots[:, None], axis=-1)
        )
        np.testing.assert_array_equal(a["returned"], a["distance"] < 1e-5)
        checks["returns"] = int(a["returned"].sum())
        checks["trials"] = a["returned"].size
    elif method == "cue_response":
        if isinstance(m, Frozen):
            disp = np.diff(d["cue"][:, :, :61], axis=2)
            np.testing.assert_allclose(a["velocity"], disp, atol=1e-10)
            np.testing.assert_allclose(
                np.diff(a["scores"], axis=2), a["projected_velocity"], atol=1e-10
            )
            # Independent directional derivative of the actual cued rollout.
            direction = np.random.default_rng(72).normal(size=m.n)
            direction /= np.linalg.norm(direction)
            y = d["cue"][0, 0, 0]
            pair = y + np.array([[-1.0], [1.0]]) * 1e-6 * direction
            prop = np.eye(m.n)
            errors = []
            for t in range(24):
                u = float(t < int(a["off"]))
                prop = (np.eye(m.n) + m.jac(d["cue"][0, 0, t], u)) @ prop
                pair += m.step(pair, u)[0]
                approx = (pair[1] - pair[0]) / 2e-6
                errors.append(
                    np.linalg.norm(approx - prop @ direction)
                    / max(1.0, np.linalg.norm(approx))
                )
                np.testing.assert_allclose(
                    a["gain"][t + 1, 0], np.linalg.norm(prop, 2), atol=1e-8
                )
            checks["cue_fd"] = float(max(errors))
            require(checks["cue_fd"] < 1e-5, "cue derivative mismatch")
        elif "fd_error" in a:
            require(a["replay_error"] <= 1e-5, "stimulus misalignment")
    else:
        raise ValueError("no reviewer for " + method)
    return checks


def check_saved(path, receipt, method, case):
    require(digest(path) == receipt["sha256"], "artifact checksum mismatch")
    with np.load(path, allow_pickle=False) as f:
        return check_arrays(method, dict(f), case)
