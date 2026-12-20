from copy import deepcopy

import pytest

from engine.flightlog import narrative as m
from engine.flightlog.archive import index


def test_assembly_clocks(lift_trace):
    x = lift_trace
    assert m.chapters(x, "payload")[1]["state"] == "translate, extend forks"
    assert m.markers(x, "forks")[1]["t_s"] == pytest.approx(4.7)
    assert m.milestones(x, "chassis")[1]["error_m"] == 0
    assert m.elision(x, "chassis", 0.5) == [[0, 4.5]]
    assert m.posture(x, "chassis", 16) == list(range(16))
    assert m.posture(x, "chassis", 19) == []
    assert len(m.blind(x)) == 6
    assert m.footage(x, 1)[0] == [0, 1, 2, 3]
    assert "extend forks" in m.recap(x, "payload")
    with pytest.raises(ValueError):
        m.markers(x, "mast")
    with pytest.raises(ValueError):
        m.posture(x, "mast", -1)


def test_order_and_simultaneity(air_trace):
    ids = list(air_trace.bodies)
    run = deepcopy(air_trace.run)
    run["events"] = [
        dict(objects=ids[i : i + 2], kind="CONTACT", t_s=1, method="sample")
        for i in range(2)
    ]
    x = index(run)
    assert ids[2] not in m.cascade(x, ids[0])
    assert m.watch(x, ids[1]) == run["events"]
    assert "contact between" in m.recap(x, ids[0])
    run["events"][1]["t_s"] = 2
    assert m.cascade(index(run), ids[0])[ids[2]]["path"] == ids
    run["events"][1]["kind"] = "POSSIBLE_CONTACT"
    y = index(run)
    assert any(r["reason"] == "conservative sweep" for r in m.blind(y))
    assert "possible contact" in m.recap(y, ids[1])
    assert m.elision(y, ids[1], 0.6) == [[0.4, 2.6]]
