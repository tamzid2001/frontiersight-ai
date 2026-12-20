import math

import pytest

from engine import demos3d as d
from engine import world3d as w
from engine.flightlog import odometry as m
from engine.flightlog.archive import index


def test_odometer(lift_trace):
    x = lift_trace
    p = m.distance(x, "chassis", 2)
    assert (p["begin_s"], p["end_s"]) == (4, 16)
    assert m.distance(x, "chassis", 0.6)["position_m"][0] == pytest.approx(2.6)
    assert m.vertical(x, "payload")["rise_m"] == pytest.approx(2.6)
    assert m.vertical(x, "payload", 3)["rise_m"] == 0
    assert m.magnification(x, "chassis", [0, 1, 0])["ratio"] == 1
    assert m.roughness(x, "payload")["total_rad"] == pytest.approx(math.pi / 2)
    assert m.ribbon(x, "chassis", [0, 0, 0], [0, 1, 0]) == pytest.approx(2)
    assert m.screw(x, "chassis", 0) is None
    assert m.apex(x, "chassis")["t_s"] == 0
    assert m.excursion(x, "chassis", 0.2) is None
    with pytest.raises(ValueError):
        m.distance(x, "mast", 2.1)
    with pytest.raises(ValueError):
        m.winding(x, "payload", [])
    with pytest.raises(ValueError):
        m.screw(x, "chassis", 80)


def test_angles():
    scene = d.base(
        "turn",
        [
            d.body(
                "a",
                [3, 0, 1],
                [1] * 3,
                "constant_acceleration",
                angular_velocity_radps=[0, 0, 1],
            )
        ],
        0.3,
    )
    x = index(w.simulate(scene))
    assert m.screw(x, "a", 0)["point_m"] == pytest.approx([3, 0, 0], abs=1e-12)
    assert m.turn(x, "a")["pivot_intervals"] == [0, 1, 2]
    assert m.turn(x, "a")["total_rad"] == pytest.approx(0.3)
    assert m.magnification(x, "a", [1, 0, 0])["marker_m"] > 0.29


def test_path_measures():
    scene = d.base("circle", [d.body("a", [1, 0, 0], [1] * 3)], 0.45)
    run = w.simulate(scene)
    for f, p in zip(run["frames"], [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 0), (2, 0)]):
        f["objects"][0]["position_m"] = [*p, 0]
    x = index(run)
    assert m.winding(x, "a", [0, 0])["turns"] == pytest.approx(1)
    assert m.winding(x, "a", [0.5, 0.5])["undefined"]
    assert m.excursion(x, "a", 0)["duration_s"] == pytest.approx(0.4)
    for f in run["frames"]:
        f["objects"][0]["position_m"][2] = 2 - (f["t_s"] - 0.41) ** 2
    x = index(run)
    assert m.apex(x, "a")["t_s"] == pytest.approx(0.41)
    assert m.vertical(x, "a")["descent_m"] > 0
