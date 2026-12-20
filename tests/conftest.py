"""Small native 3D traces for the flight log tests."""

import pytest

from engine import demos3d as demo
from engine import world3d as world
from engine.flightlog.archive import index


@pytest.fixture(scope="module")
def lift_trace():
    s = demo.warehouse()
    s["step_s"] = 0.25
    s["objects"] = s["objects"][:4]
    return index(world.simulate(s))


@pytest.fixture(scope="module")
def air_trace():
    s = demo.flying()
    s["step_s"] = 0.25
    return index(world.simulate(s))
