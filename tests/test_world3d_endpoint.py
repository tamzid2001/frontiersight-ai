import pytest

from engine.demos3d import base, body
from engine.world3d import simulate


@pytest.mark.parametrize(
    "duration,step,count",
    [
        (0.07, 0.01, 8),
        (0.071, 0.01, 9),
        (0.01, 0.25, 2),
        (0.29, 0.01, 30),
        (6, 0.01, 601),
    ],
)
def test_terminal_interval_is_positive_and_ends_exactly(duration, step, count):
    target = body(
        "slider", [0, 0, 1], [1] * 3, "constant_acceleration", velocity_mps=[1, 0, 0]
    )
    scene = base("clock", [target], duration)
    scene["step_s"] = step
    frames = simulate(scene)["frames"]
    assert len(frames) == count
    assert all(b["t_s"] > a["t_s"] for a, b in zip(frames, frames[1:]))
    assert frames[-1]["t_s"] == duration
    assert frames[-1]["objects"][0]["position_m"][0] == pytest.approx(duration)
