"""Capability-based decisions. Model IDs, parameter values and results stay outside the planner."""

import re
from dataclasses import dataclass

import numpy as np

from . import wm17


@dataclass(frozen=True)
class Capabilities:
    replay: bool = False
    trajectories: bool = False
    conditions: bool = False
    factors: bool = False
    weights: bool = False
    equation: bool = False
    cue: bool = False
    multiple: bool = False
    dimensions: int = 0


def balanced(labels):
    if labels is None or labels.shape != (24, 3) or labels.dtype.kind not in "iuf":
        return False
    return set(map(tuple, labels)) == set(map(tuple, wm17.CONDITIONS))


def inspect_data(d):
    """Return validated datasets. Never guess a transpose from lengths alone."""
    keys = [k for k in sorted(d) if wm17.KEY.fullmatch(k)]
    if keys:
        if len(keys) > 64:
            raise ValueError("split archives with more than 64 networks")
        cases = {}
        for key in keys:
            arm, seed = wm17.KEY.fullmatch(key).groups()
            cases[arm + seed] = {
                "model": wm17.Frozen(arm, d[key]),
                "data": {},
                "seed": int(seed),
                "group": arm,
            }
        return cases, Capabilities(
            replay=True,
            trajectories=True,
            conditions=True,
            factors=True,
            weights=True,
            equation=True,
            cue=True,
            multiple=len(keys) > 1,
            dimensions=17,
        )
    from .api import _model

    d = d.copy()
    if "states" not in d:
        legacy = {"x", "delay", "x40", "x80", "x1000"} <= d.keys()
        if legacy:
            if d["x"].shape != (len(d["delay"]), 17, 24) or any(
                d[k].shape != (121, 17, 24) for k in ("x40", "x80", "x1000")
            ):
                raise ValueError("ambiguous legacy timing or axes")
            d.update(states=d["x"].transpose(2, 0, 1), time=d["delay"])
        else:
            aliases = [
                k
                for k in ("state", "hidden", "activity", "rates", "x")
                if k in d and d[k].ndim == 3
            ]
            if len(aliases) > 1 or (aliases and "axes" not in d):
                raise ValueError("give one trajectory array and explicit axes")
            if aliases:
                d["states"] = d[aliases[0]]
    x = d.get("states")
    n = 0
    if x is not None:
        axes = str(d.get("axes", "trial,time,unit")).replace(" ", "").split(",")
        if (
            sorted(axes) != ["time", "trial", "unit"]
            or x.ndim != 3
            or x.dtype.kind not in "iuf"
        ):
            raise ValueError("need numeric trial,time,unit")
        x = x.transpose(*(axes.index(k) for k in ("trial", "time", "unit"))).astype(
            float
        )
        if min(x.shape) < 1 or x.size > 20_000_000:
            raise ValueError("empty or oversized states")
        d["states"] = x
        n = x.shape[-1]
        if "time" in d and (
            d["time"].shape != (x.shape[1],)
            or not np.all(np.diff(d["time"].astype(float)) > 0)
        ):
            raise ValueError("time must be strictly increasing and match states")
    W = d.get("W")
    if W is not None:
        if (
            W.ndim != 2
            or W.shape[0] != W.shape[1]
            or W.dtype.kind not in "iuf"
            or (n and n != len(W))
        ):
            raise ValueError("inconsistent W and state dimensions")
        n = len(W)
    if not n or n > 2048:
        raise ValueError("need states or W with 1..2048 units")
    equation = W is not None and ("kind" in d or "rho" in d)
    model = _model(d) if equation else None
    labels = d.get("condition", d.get("lds"))
    if labels is not None:
        if x is None or labels.ndim not in (1, 2) or len(labels) != len(x):
            raise ValueError("misaligned conditions")
        d["condition"] = labels
    trials = x is not None and min(x.shape) >= 2
    return {"network": {"model": model, "data": d}}, Capabilities(
        trajectories=trials,
        conditions=trials and labels is not None and len(np.unique(labels, axis=0)) > 1,
        factors=trials
        and balanced(labels)
        and ("lds" in d or str(d.get("condition_axes", "")) == "L,D,S"),
        equation=equation,
        cue="go" in d and x is not None,
        weights=W is not None,
        dimensions=n,
    )


# A closed method list, prerequisites, and an actor responsible for execution.
CATALOG = {
    "replay": (
        "dynamics",
        "replay",
        "known frozen forward model and stimulus schedule",
    ),
    "trajectory_pca": (
        "representation",
        "trajectories",
        "repeated states on a common time axis",
    ),
    "condition_geometry": (
        "representation",
        "conditions",
        "aligned condition identities",
    ),
    "factor_geometry": ("representation", "factors", "verified full L,D,S design"),
    "connectivity": ("representation", "weights", "explicit recurrent W"),
    "vector_field": (
        "intervention",
        "equation",
        "executable state equation and two coordinates",
    ),
    "fixed_points": ("intervention", "equation", "equation at fixed input"),
    "linearization": ("intervention", "equation", "fixed or slow candidates"),
    "perturbation": (
        "intervention",
        "equation",
        "stable equilibrium and admissible displacements",
    ),
    "cue_response": ("intervention", "cue", "observed input switch"),
}
ROLES = tuple(dict.fromkeys(v[0] for v in CATALOG.values()))


def scope(question):
    q = question.strip().lower()
    # Broad questions include all applicable evidence. Narrow requests are opt-in.
    if re.search(r"只(?:看|做|分析|研究|需要)|\bonly\b", q):
        if re.search("连接|权重|connect|weight", q):
            return "structure"
        if re.search("几何|表征|representation|geometry", q):
            return "geometry"
        if re.search("稳态|固定点|不动点|equilibri|fixed point", q):
            return "equilibria"
    return "full"


def plan(caps, question, field_only=False):
    intent = "field" if field_only else scope(question)
    restrictions = {
        "field": {"vector_field", "replay"},
        "structure": {"connectivity", "replay"},
        "geometry": {
            "replay",
            "trajectory_pca",
            "factor_geometry",
            "condition_geometry",
        },
        "equilibria": {"replay", "fixed_points", "linearization", "perturbation"},
    }
    allow = restrictions.get(intent, set(CATALOG))
    recall = bool(
        re.search("记忆|回忆|复述|延迟|等待|memory|recall|delay", question.lower())
    )
    rows = {}
    for name, (actor, cap, reason) in CATALOG.items():
        if name == "connectivity" and caps.replay:
            reason = "recurrent current derivative at reference delay, separately per condition"
        enabled = getattr(caps, cap)
        state = "planned"
        if name not in allow:
            state, reason = "not_applicable", "outside requested scope"
        elif not enabled:
            needed = (
                cap == "equation"
                and (name == "vector_field" or name == "fixed_points")
                and (
                    intent in ("field", "equilibria")
                    or (
                        intent == "full"
                        and (
                            recall
                            or caps.trajectories
                            or not caps.weights
                            or re.search(
                                "记忆|机制|动力学|memory|dynamics", question.lower()
                            )
                        )
                    )
                )
            )
            if intent == "structure" and name == "connectivity":
                needed = True
            if (
                intent == "full"
                and name == "trajectory_pca"
                and (recall or re.search("轨迹|trajectory", question.lower()))
            ):
                needed = True
            if intent == "geometry" and name == "trajectory_pca":
                needed = True
            state = "missing_data" if needed else "not_applicable"
            reason = "requires " + reason
        elif name == "vector_field" and caps.dimensions < 2:
            state, reason = "not_applicable", "one-dimensional state"
        elif cap == "equation" and caps.dimensions > 512:
            state, reason = "missing_data", "dense dynamics limited to 512 units"
        rows[name] = {"actor": actor, "status": state, "reason": reason}
    return {"intent": intent, "decisions": rows, "group_summary": caps.multiple}
