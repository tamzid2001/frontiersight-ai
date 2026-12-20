from copy import deepcopy

import pytest

from engine import demos3d as d
from engine import world3d as w
from engine.flightlog import report as m
from engine.flightlog.archive import index


def test_readout(lift_trace, air_trace):
    x = lift_trace
    r = m.review(x, "payload")
    assert r["simulation_only"] and r["travel_m"] == pytest.approx(4.6)
    assert r["joints"][0]["elevation_m"] == pytest.approx(2.6)
    assert "forks brake" in {c["label"] for c in m.navigator(x, "payload")}
    assert any(
        "speed_limit" in a["label"] for a in m.navigator(air_trace, "flying-vehicle")
    )
    assert m.brief(x)["movers"][0][1] == pytest.approx(4.6)
    assert m.find_frame(x, "chassis", speed=(0, 0), clearance=(-0.01, 0.01)) == [
        [0, 0],
        [16, 64],
    ]
    assert m.inspect(x, "chassis", 0.2)["poses"]["mast"]["position_m"] == pytest.approx(
        [0.7, 0, 1.5]
    )
    with pytest.raises(ValueError):
        m.find_frame(x, "forks", weight=(0, 3))
    with pytest.raises(ValueError):
        m.find_frame(x, "forks", height=(1, 0))


def test_rays():
    s = d.base(
        "ray", [d.body(k, [i * 2, 0, 0], [0.5] * 3) for i, k in enumerate("abc")], 0.2
    )
    s["objects"][1]["geometry"] = dict(kind="sphere", radius_m=0.5)
    s["objects"][2]["geometry"] = dict(kind="capsule", radius_m=0.5, half_length_m=0.25)
    x = index(w.simulate(s))
    assert m.locate(x, 0, [-1, 0, 0], [2, 0, 0]) == [(0.5, "a"), (2.5, "b"), (4.5, "c")]
    assert m.locate(x, 0, [4, 0, 1], [0, 0, -1]) == [(0.25, "c")]
    assert m.locate(x, 0, [2, 0, 0], [0, 1, 0]) == [(0, "b")]
    with pytest.raises(ValueError):
        m.locate(x, 0, [0] * 3, [0] * 3)
    with pytest.raises(ValueError):
        m.locate(x, 3, [0] * 3, [1] * 3)


def test_stages(lift_trace):
    x = lift_trace
    goal = dict(
        k="chassis",
        center=[4, 4, 0.65],
        orientation=[1, 0, 0, 0],
        position_tolerance=0,
        angle_tolerance=0,
        dwell_s=1,
    )
    assert m.objective(x, **goal)["completion_s"] == 5
    stages = {
        "loaded": {
            "requires": ["approach"],
            "goal": dict(
                goal, k="payload", center=[5.3, 4, 3.11], position_tolerance=0.001
            ),
        },
        "approach": {"goal": goal},
    }
    assert m.runbook(x, stages)["loaded"]["status"] == "met"
    stages["approach"]["goal"] = dict(goal, dwell_s=13)
    assert m.runbook(x, stages)["loaded"]["status"] == "blocked"
    stages["approach"]["requires"] = ["loaded"]
    with pytest.raises(ValueError):
        m.runbook(x, stages)
    with pytest.raises(ValueError):
        m.runbook(x, {})


def test_audit_and_escape(air_trace):
    scene = deepcopy(air_trace.run["scene"])
    scene["name"] = "</pre><script>"
    comparison = w.compare(
        scene, [dict(object_id="gantry", pose=dict(position_m=[8, 4, 4]))]
    )
    assert not m.conflicts(comparison)
    comparison["changes"][0]["pose"]["position_m"][0] = 3
    assert m.conflicts(comparison) == ["counterfactual"]
    with pytest.raises(ValueError):
        m.conflicts({})
    with pytest.raises(ValueError):
        m.conflicts({"changes": []})
    out = m.capsule(index(comparison["baseline"]), "gantry")
    assert "<script>" not in out and "&lt;script&gt;" in out and out.count("<svg") == 2
