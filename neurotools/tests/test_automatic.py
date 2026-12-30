"""Capability controls and adversarial tests for the final review."""

import json

import numpy as np
import pytest
from lds_tools import planning, review
from lds_tools.api import analyze_dynamics, vector_field
from lds_tools.automatic import Study
from lds_tools.wm17 import CONDITIONS

QUESTION = "为什么延长等待时间会影响回忆？"


def fixture(tmp_path, **data):
    path = tmp_path / "unrelated.npz"
    np.savez(path, **data)
    return Study(path, QUESTION, tmp_path / "out")


def run(s):
    methods = s.prepare()
    for r in s.roles:
        s.run_role(r)
    return methods, s.audit()


def observations():
    return np.random.default_rng(6).normal(size=(4, 6, 3))


def system():
    return {"states": observations(), "kind": "linear", "W": np.diag([0.3, 0.4, 0.5])}


def test_no_method_or_filename_hint(tmp_path):
    s = fixture(tmp_path, **system())
    methods, reviewed = run(s)
    assert {
        "trajectory_pca",
        "vector_field",
        "fixed_points",
        "linearization",
        "perturbation",
    } <= set(methods)
    assert reviewed["status"] == "ok"
    with np.load(s.out / "network" / "vector_field.npz") as f:
        assert f["quantity"] == "time derivative"
        pts = np.broadcast_to(f["anchors"][0], (21, 21, 3)).copy()
        pts[..., f["axes"]] = f["grid"]
        np.testing.assert_allclose(f["full"][0], pts * [-0.7, -0.6, -0.5], atol=1e-10)


def test_observations_only(tmp_path):
    s = fixture(tmp_path, states=observations())
    methods, a = run(s)
    assert methods == ["trajectory_pca"] and a["status"] == "partial"
    assert "network/vector_field" in a["missing"]
    assert not (s.out / "network" / "vector_field.npz").exists()


def test_legacy_axes(tmp_path):
    s = fixture(
        tmp_path,
        x=np.ones((11, 17, 24)),
        delay=np.arange(11),
        **{f"x{n}": np.zeros((121, 17, 24)) for n in (40, 80, 1000)},
    )
    assert s.cases["network"]["data"]["states"].shape == (24, 11, 17)
    _, a = run(s)
    assert a["status"] == "partial"
    assert "rank-deficient" in a["results"]["network"]["trajectory_pca"]["reason"]


def test_connectivity_only(tmp_path):
    s = fixture(tmp_path, W=np.eye(3))
    methods, a = run(s)
    assert methods == ["connectivity"] and a["status"] == "partial"
    assert "network/trajectory_pca" in a["missing"]


def test_question_restricts_same_input(tmp_path):
    s = fixture(tmp_path, **system())
    s.question = "只看连接结构"
    methods, a = run(s)
    assert methods == ["connectivity"] and a["status"] == "ok"


def test_condition_semantics(tmp_path):
    x = np.random.default_rng(4).normal(size=(24, 5, 4))
    _, caps = planning.inspect_data({"states": x, "condition": CONDITIONS})
    assert not caps.factors and caps.conditions
    assert planning.inspect_data({"states": x, "lds": CONDITIONS[::-1]})[1].factors
    bad = CONDITIONS.copy()
    bad[0] = bad[1]
    assert not planning.inspect_data({"states": x, "lds": bad})[1].factors
    s = fixture(tmp_path, states=x, condition=CONDITIONS, condition_axes="L,D,S")
    assert "factor_geometry" in run(s)[0]


def test_equation_without_recordings(tmp_path):
    m, a = run(fixture(tmp_path, W=np.eye(2) * 0.3, kind="rate"))
    assert "vector_field" in m and "trajectory_pca" not in m
    assert "network/trajectory_pca" in a["missing"]


def test_bad_axes(tmp_path):
    with pytest.raises(ValueError, match="axes"):
        fixture(tmp_path, x=observations())


@pytest.mark.parametrize("method", ["trajectory_pca", "vector_field"])
def test_omitted_plan_method_is_not_allowed(tmp_path, method, monkeypatch):
    fn = planning.plan

    def damaged(*a):
        p = fn(*a)
        p["decisions"].pop(method)
        return p

    monkeypatch.setattr(planning, "plan", damaged)
    with pytest.raises(ValueError, match="method mismatch"):
        fixture(tmp_path, **system()).prepare()


def test_tamper_plan(tmp_path):
    s = fixture(tmp_path, **system())
    s.prepare()
    (s.out / "plan.json").write_text("{}")
    with pytest.raises(ValueError, match="plan changed"):
        s.run_role(s.roles[0])


def test_unexecuted(tmp_path):
    s = fixture(tmp_path, **system())
    s.prepare()
    with pytest.raises(ValueError, match="not executed|incomplete evidence"):
        s.audit()
    assert json.loads((s.out / "audit.json").read_text())["status"] == "failed"


@pytest.mark.parametrize("method", ["trajectory_pca", "vector_field"])
@pytest.mark.parametrize("damage", ["delete", "digest", "forged"])
def test_damaged_measurement(tmp_path, method, damage):
    s = fixture(tmp_path, **system())
    s.prepare()
    for r in s.roles:
        s.run_role(r)
    path = s.out / "network" / (method + ".npz")
    if damage == "delete":
        path.unlink()
    else:
        with np.load(path) as f:
            a = dict(f)
        a["scores" if method == "trajectory_pca" else "flow"] *= 0
        np.savez(path, **a)
        if damage == "forged":
            s.results["network"][method]["sha256"] = review.digest(path)
    with pytest.raises(ValueError, match=method):
        s.audit()
    with pytest.raises(ValueError):
        s.render()
    assert not (s.out / "report.html").exists()


def test_map_increment_and_switch(tmp_path):
    u = np.zeros((4, 12, 2))
    u[:, 5:8, 0] = 1
    W = np.eye(2) * 0.4
    x = np.zeros((4, 13, 2))
    x[:, 0] = np.arange(8).reshape(4, 2) / 9
    for i in range(12):
        x[:, i + 1] = 0.7 * x[:, i] + 0.3 * np.tanh(x[:, i] @ W + u[:, i])
    s = fixture(
        tmp_path,
        states=x,
        stimuli=u,
        U=np.eye(2),
        W=W,
        go=5,
        alpha=0.3,
        kind="leaky_map",
    )
    _, a = run(s)
    assert a["status"] == "ok"
    f = s.cases["network"]["results"]["vector_field"]
    assert f["quantity"] == "one-step increment" and len(f["inputs"]) == 2
    assert not np.allclose(*f["flow"])


@pytest.mark.parametrize("func", [analyze_dynamics, vector_field])
def test_root_guards(tmp_path, monkeypatch, func):
    monkeypatch.setenv("LDS_ROOT", str(tmp_path))
    with pytest.raises(ValueError):
        func("../model.npz")
    np.savez(tmp_path / "unsafe.npz", states=np.array([{}], dtype=object))
    with pytest.raises(ValueError):
        func("unsafe.npz")


def test_changed_audit_before_publish(tmp_path):
    s = fixture(tmp_path, **system())
    run(s)
    s.render()
    (s.out / "audit.json").write_text("{}")
    with pytest.raises(ValueError, match="audit changed"):
        s.finish()
    assert not (s.out / "report.html").exists()


def test_offplane_audit(tmp_path):
    s = fixture(tmp_path, **system())
    s.prepare()
    for role in s.roles:
        s.run_role(role)
    path = s.out / "network/vector_field.npz"
    with np.load(path) as f:
        a = dict(f)
    a["offplane"] += 0.1
    np.savez(path, **a)
    s.results["network"]["vector_field"]["sha256"] = review.digest(path)
    with pytest.raises(ValueError, match="vector_field"):
        s.audit()
