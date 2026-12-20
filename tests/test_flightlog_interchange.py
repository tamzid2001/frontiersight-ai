import xml.etree.ElementTree as ET
from base64 import b64decode

import pytest

from engine import demos3d as d
from engine import world3d as w
from engine.flightlog import interchange as m
from engine.flightlog.archive import index


def test_animation(lift_trace):
    x = lift_trace
    out = m.usd(x)
    assert out.count("def Cube") == 4 and "0.36" in out
    doc = m.to_gltf(x)
    buf = doc["buffers"][0]
    assert len(b64decode(buf["uri"].split(",")[1])) == buf["byteLength"]
    assert len(doc["animations"][0]["channels"]) == 8
    assert "element edge 64" in m.trail(x, "forks")
    assert m.frameset(x, "payload", "forks")["static"]
    assert not m.frameset(x, "payload", "chassis")["static"]
    with pytest.raises(ValueError):
        m.frameset(x, "chassis", "payload")
    assert m.rail(x, "payload", [-1, -1, 1], [0, 0, 0], 0.2)[16]["target_m"][0] < 5.3
    with pytest.raises(ValueError):
        m.rail(x, "mast", [0] * 3, [0] * 3, 1)
    for f in [m.plate, m.ink]:
        assert ET.fromstring(f(x, "payload")).tag.endswith("svg")
    with pytest.raises(ValueError):
        m.ink(x, "payload", 0)


def test_alignment(lift_trace):
    x = lift_trace
    path = m.survey(x, "chassis", [[2, 4, 0], [4, 4, 0]], [[10, 10, 0], [10, 12, 0]])
    assert path[-1] == pytest.approx([10, 12, 0.65])
    for ties in [[], [[1] * 3, [1] * 3], [[1] * 3, [2, 1, 1]]]:
        with pytest.raises(ValueError):
            m.survey(x, "mast", [[2, 4, 0], [4, 4, 0]], ties)
    assert (
        m.track_join(x, "chassis", [(10, 0), (12, 4)], [(11, [3, 4, 0.65])])[0][
            "distance_m"
        ]
        == 0
    )
    for anchors in [[], [(1, 0), (0, 1)]]:
        with pytest.raises(ValueError):
            m.track_join(x, "chassis", anchors, [])


def test_witnesses():
    s = d.base(
        "points",
        [
            d.body(
                k,
                [i * 0.7, 0, 0],
                [1] * 3,
                "constant_acceleration",
                velocity_mps=[4 * (1 - i), 0, 0],
                geometry={"kind": "sphere", "radius_m": 0.1},
            )
            for i, k in enumerate("ab")
        ],
        0.5,
    )
    s["step_s"] = 0.25
    x = index(w.simulate(s))
    assert m.cloud(x)[0]["surface_m"] == pytest.approx([0.6, 0, 0])
    assert "CONTACT" in m.plate(x, "a")
    assert "Sphere" in m.usd(x)
    s["objects"][0]["geometry"].update(kind="capsule", half_length_m=0.1)
    y = index(w.simulate(s))
    assert m.cloud(y) == [] and "Capsule" in m.usd(y)
