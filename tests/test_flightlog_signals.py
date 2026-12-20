import math

import pytest

from engine import demos3d as d
from engine import world3d as w
from engine.flightlog import signals as m
from engine.flightlog.archive import index


def test_native(lift_trace, air_trace):
    for x in (lift_trace, air_trace):
        for k in x.bodies:
            assert max(max(r.values()) for r in m.derivative(x, k)) < 1e-10
            assert max(m.spin(x, k)) < 1e-10
    k = "flying-vehicle"
    x = air_trace
    assert len(m.cap(x, k)) == 20
    assert m.grounding(x, k)[0]["status"] == "air"
    assert m.drag(x, k)["estimated_per_s"] == pytest.approx(0, abs=1e-12)
    assert m.propulsion(x, k)["impulse_Ns"] == pytest.approx([0, 0, 1600 * 9.80665 * 8])
    assert m.tangent(x, k)[0] is None and m.tangent(x, k)[1]["normal_mps2"] > 0
    assert m.bandwidth(x, k)["max_step_s_exclusive"] is None
    with pytest.raises(ValueError):
        m.cap(x, "gantry")
    with pytest.raises(ValueError):
        m.strobe(x, k, [0] * 3, 1, 1)


def test_analytic_signal():
    a = d.body("a", [0, 0, 1], [1] * 3, "constant_acceleration", velocity_mps=[1, 0, 0])
    s = d.base("line", [a], 1)
    x = index(w.simulate(s))
    assert m.spectrum(x, "a", 0) == pytest.approx([1, 0, 0])
    assert m.spectrum(x, "a", 1) == pytest.approx([0, 0, 0], abs=1e-12)
    assert m.strobe(x, "a", [0] * 3, 0.4, 1)["rms_m"] == pytest.approx(
        0.6 / math.sqrt(12)
    )
    with pytest.raises(ValueError):
        m.propulsion(x, "a")
    a["physics"].update(linear_drag_per_s=0.3, max_angular_speed_radps=18)
    a["angular_velocity_radps"] = [0, 0, 15]
    s["step_s"] = 0.25
    x = index(w.simulate(s))
    assert m.bandwidth(x, "a")["ambiguous"] == [0, 1, 2, 3]
    assert m.drag(x, "a")["estimated_per_s"] == pytest.approx(0.3)
    a["physics"]["motion_model"] = "ground"
    a.pop("angular_velocity_radps")
    x = index(w.simulate(s))
    assert max(r["position_error_m"] for r in m.derivative(x, "a")) == 0
    assert m.drag(x, "a")["estimated_per_s"] == pytest.approx(0.3)
