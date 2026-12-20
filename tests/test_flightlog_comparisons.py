from copy import deepcopy

import pytest

from engine import demos3d as d
from engine import world3d as w
from engine.flightlog import comparisons as m
from engine.flightlog.archive import index


def test_counterfactual(lift_trace):
    x = lift_trace
    base = x.run["scene"]
    j = deepcopy(x.body("forks")["joint"])
    j["target_m"] = 2
    edits = [dict(object_id="forks", joint=j)]
    y = index(w.compare(base, edits)["counterfactual"])
    assert m.changes(base, y.run["scene"]) == edits
    assert m.inheritance(x, y) == dict(
        payload="inherited", forks="local", chassis="unchanged", mast="unchanged"
    )
    assert m.divergence(x, y, "payload")["peak_m"] == pytest.approx(0.6)
    assert max(m.offset(x, y, "payload")) == pytest.approx(0.6)
    assert (
        m.arrival(x, y, "payload", dict(axis=2, center=[5.3, 4, 3], half=[1, 1]))[0][
            "after_s"
        ]
        is None
    )
    with pytest.raises(ValueError):
        m.changes(base, dict(base, name="new"))
    with pytest.raises(ValueError):
        m.trade({}, "a", "b", [0] * 3)


def test_edits(air_trace, lift_trace):
    x = air_trace
    s = x.run["scene"]
    y = index(
        w.compare(
            s, [{"object_id": "gantry", "geometry": {"kind": "sphere", "radius_m": 1}}]
        )["counterfactual"]
    )
    assert m.response(x, y)["gantry"][0] == pytest.approx([0.6, -0.5, -1])
    with pytest.raises(ValueError):
        m.reorder(x, lift_trace)
    v = deepcopy(x.run)
    k = "flying-vehicle"
    v["constraints"] = [dict(object_id="gantry", code="speed_limit", t_s=0)]
    assert m.burden(x, index(v))["shifted"] == [
        [(k, "speed_limit"), ("gantry", "speed_limit")]
    ]
    v["events"] = [
        dict(objects=[k, b], kind="CONTACT", method="A", t_s=i)
        for i, b in enumerate(["ground-person", "gantry"])
    ]
    a = index(v)
    v["events"][0]["t_s"] = 2
    assert m.reorder(a, index(v))[0]["reversal"]
    v["events"][0]["kind"] = "POSSIBLE_CONTACT"
    assert m.transitions(index(v), a)[0]["to"] == ("CONTACT", "A")


def test_trade():
    s = d.base(
        "line",
        [
            d.body("a", [0] * 3, [1] * 3, "constant_acceleration"),
            d.body("b", [-5, 0, 0], [1] * 3),
        ],
        1,
    )
    x = index(w.simulate(s))
    y = index(
        w.compare(s, [dict(object_id="a", velocity_mps=[1, 0, 0])])["counterfactual"]
    )
    assert m.trade({"first": x, "next": y}, "a", "b", [1, 0, 0])["first"][
        "dominated_by"
    ] == ["next"]
    assert m.divergence(x, y, "a")["integral_m2s"] == pytest.approx(1 / 3)
