import pytest

from engine import demos3d as d
from engine import world3d as w
from engine.flightlog import zones as m
from engine.flightlog.archive import index

bay = [[2, 3, 0], [5, 5, 4]]
gate = dict(axis=0, center=[3, 4, 1], half=[1, 1])


def test_bays(lift_trace):
    x = lift_trace
    assert m.residence(x, "chassis", bay) == [[0, 16]]
    assert m.portal(x, "chassis", **gate)[0]["t_s"] == 2
    assert not m.portal(x, "mast", 1, [1, 4, 2], [5, 5])
    assert not m.portal(x, "chassis", 0, [3, 10, 0], [1, 1])
    fraction, instant = m.deviation(x, "chassis", **gate, depth_m=0.2)
    assert fraction == pytest.approx(.35)
    assert 2 <= instant < 2.25
    assert m.deviation(x, "chassis", 1, [1, 4, 2], [5, 5], 0.2) is None
    route = m.lanes(x, "chassis", {"small": [[3, 0, 0], [5, 5, 4]], "big": bay})
    assert [r["zone"] for r in route] == ["big", "small"] and route[0]["end_s"] == 2
    assert m.overlap(x, {"bay": bay})[0]["bodies"] == list(x.bodies)
    assert m.shell(x, "payload", "forks", [[-1] * 3, [1] * 3]) == 1
    assert m.custody(x, "payload", ["chassis", "forks"], 0) == [
        {"frame": 0, "owner": "forks"}
    ]
    assert m.handover(x, "chassis", "mast", bay, 0.15)[-1][-1] == 16
    with pytest.raises(ValueError):
        m.custody(x, "chassis", [], 0)
    with pytest.raises(ValueError):
        m.portal(x, "chassis", 4, [0] * 3, [1, 1])
    for box in [[], [[1] * 3, [0] * 3]]:
        with pytest.raises(ValueError):
            m.residence(x, "chassis", box)


def test_pass():
    scene = d.base(
        "overtake",
        [
            d.body(
                k, [p, 4, 1], [0.1] * 3, "constant_acceleration", velocity_mps=[v, 0, 0]
            )
            for k, p, v in [
                ("lead", 2.5, 0.5),
                ("chase", 0, 2),
                ("late", 2, 0.25),
                ("extra", 3.5, 1),
            ]
        ],
        4,
    )
    scene["step_s"] = 0.25
    x = index(w.simulate(scene))
    result = m.queue(x, gate, dict(gate, center=[4, 4, 1]))
    assert result["overtakes"] == [dict(object="chase", passed=["lead"], t_s=2)]
    assert result["unpaired"] == [(0.5, "extra")]
    assert abs(sum(m.density(x, "lead", 0.037).values()) - 4) < 1e-12
    assert m.density(x, "chase", 1) == {(i, 4): 0.5 for i in range(8)}
    with pytest.raises(ValueError):
        m.density(x, "lead", 1e-6)
    assert m.handover(x, "lead", "chase", bay, 0) == []
