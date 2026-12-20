import pytest

from engine import demos3d as d
from engine import world3d as w
from engine.flightlog import encounters as m
from engine.flightlog.archive import index


def cross():
    return d.base(
        "pass",
        [
            d.body(
                "a",
                [-0.5, 0, 0],
                [0.05] * 3,
                "constant_acceleration",
                velocity_mps=[4, 0, 0],
            ),
            d.body("b", [0, 0, 0], [0.05] * 3),
        ],
        0.5,
    )


def test_contact():
    s = cross()
    x = index(w.simulate(s))
    assert [r["state"] for r in m.epochs(x, "a", "b")] == ["apart", "contact", "apart"]
    assert m.approach(x, "a", "b")[0]["closing_mps"] == 4
    assert m.nearfield(x, "a", "b", 0.3) == pytest.approx(0.01125 + 0.020 + 0.00125)
    assert m.nearest(x, "b")[0]["body"] == "a"
    assert len(m.participation(x, "a")) == 3
    assert m.reconcile(x) == [] and x.run["events"][0]["t_s"] == pytest.approx(.1)
    s["step_s"] = 0.25
    y = index(w.simulate(s))
    assert m.windows(y, ["a"])[0]["alerts"][0]["kind"] == "CONTACT"
    assert not m.reconcile(y)[0]["sample_hit"]
    with pytest.raises(ValueError):
        m.windows(y, [])


def test_boxes(lift_trace):
    assert m.alignment(lift_trace, "forks", "payload", 0.01) == [[0, 64]]
    assert m.nearest(lift_trace, "chassis") == []
    with pytest.raises(ValueError):
        m.epochs(lift_trace, "chassis", "payload")
    s = cross()
    s["objects"][1]["geometry"]["half_extents_m"] = [0.4, 1, 1]
    x = index(w.simulate(s))
    r = m.burial(x, "a", "b")
    assert not r[0]["inside"] and r[0]["wall"] == "-x" and r[1]["inside"]
    with pytest.raises(ValueError):
        m.burial(x, "a", "a")
    s["objects"][0]["geometry"] = {"kind": "sphere", "radius_m": 0.02}
    with pytest.raises(ValueError):
        m.alignment(index(w.simulate(s)), "a", "b", 2)


def test_exchange():
    s = d.base(
        "circle",
        [
            d.body(k, list(p) + [0], [0.01] * 3)
            for k, p in zip("abcd", [(0, 0), (1, 0), (0, 1), (-1, 0)])
        ],
        0.2,
    )
    r = w.simulate(s)
    r["frames"][-1]["objects"][2]["position_m"] = [0, -1, 0]
    x = index(r)
    assert m.bearing(x, "a", "bcd") == [
        {"frame": 2, "before": ["b", "c", "d"], "after": ["b", "d", "c"]}
    ]
    with pytest.raises(ValueError):
        m.bearing(x, "a", "bc")
