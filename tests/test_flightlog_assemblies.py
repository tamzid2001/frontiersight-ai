from copy import deepcopy

import pytest

from engine import world3d as w
from engine.flightlog import assemblies as m
from engine.flightlog.archive import index


def test_motion(lift_trace):
    x = lift_trace
    assert max(r["error_m"] for r in m.attachments(x, "forks")) < 1e-12
    assert m.entrainment(x, "payload")["joints_m"]["forks"][-1] == pytest.approx(2.6)
    end = m.share(x, "payload", [1, 0, 0])[-1]
    assert end["base_m"] == [2, 0, 0]
    assert end["attachment_m"] == pytest.approx([0, 0, 2.6])
    assert [a["state"] for a in m.profile(x, "payload")] == ["travel", "lift", "rest"]
    assert m.stops(x, "forks")["reserve_m"] == pytest.approx(1.4)
    assert m.bounds(x, "chassis")[-1]["max_m"][0] == pytest.approx(1.95)
    assert m.overhang(x, "payload", "forks")[-1] == pytest.approx([0, 0])
    assert m.overhang(x, "forks", "payload")[0] == pytest.approx([0.05, 0])
    assert m.reach(x, "payload", 1.51, 40) == pytest.approx({"forks": 1})
    assert m.reach(x, "payload", 7) is None
    assert m.exemptions(x, "chassis", "mast")[0]["confirmed"]
    with pytest.raises(ValueError):
        m.stops(x, "payload")
    with pytest.raises(ValueError):
        m.profile(x, "forks")
    with pytest.raises(ValueError):
        m.overhang(x, "forks", "forks")
    with pytest.raises(ValueError):
        m.reach(x, "payload", 0, -1)
    with pytest.raises(ValueError):
        m.exemptions(x, "person", "mast")


def test_nested(lift_trace, air_trace):
    scene = deepcopy(lift_trace.run["scene"])
    forks = scene["objects"][2]
    outer = deepcopy(forks)
    outer.update(id="outer", parent_id="forks")
    outer["joint"].update(initial_m=2.6, target_m=0)
    scene["objects"].append(outer)
    x = index(w.simulate(scene))
    r = m.coupling(x, "chassis")[0]
    assert r["overlap"] == r["cancelling"] and 17 in r["cancelling"]
    assert m.entrainment(x, "outer")["joints_m"]["outer"][-1] == pytest.approx(-2.6)
    assert m.reach(x, "outer", -1) is None
    with pytest.raises(ValueError):
        m.exemptions(air_trace, "gantry", "flying-vehicle")
