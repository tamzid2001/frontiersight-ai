"""Regression tests for replay evidence under representation and sampling limits."""

import json
import runpy
import sys
from copy import deepcopy

import pytest

from engine import demos3d as d
from engine import world3d as w
from engine.flightlog import archive, encounters, interchange, narrative, signals, zones


def test_invalid_measurements(air_trace, tmp_path, monkeypatch, capsys):
    run = deepcopy(air_trace.run)
    file = tmp_path / "scene.json"
    file.write_text(json.dumps(run["scene"]))
    monkeypatch.setattr(sys, "argv", ["flightlog", str(file), "gantry"])
    saved = sys.modules.pop("engine.flightlog.__main__", None)
    try:
        runpy.run_module("engine.flightlog", run_name="__main__")
    finally:
        if saved is not None:
            sys.modules["engine.flightlog.__main__"] = saved
    assert json.loads(capsys.readouterr().out)["object_id"] == "gantry"
    run["frames"][1]["objects"][0]["velocity_mps"][2] = float("nan")
    with pytest.raises(ValueError):
        archive.index(run)
    run = deepcopy(air_trace.run)
    run["frames"][-2]["t_s"] = run["frames"][-1]["t_s"] - 1e-10
    with pytest.raises(ValueError, match="float32"):
        interchange.to_gltf(archive.index(run))
    run["frames"].pop(-2)
    assert (
        archive.integrity(archive.index(run))["first_changed_frame"]
        == len(run["frames"]) - 1
    )
    # A complete but shorter emitted clock can also be internally consistent.
    from dataclasses import replace

    converted = replace(
        air_trace, run=dict(air_trace.run, frames=air_trace.run["frames"][:-1])
    )
    assert archive.integrity(converted)["first_changed_frame"] == len(
        converted.run["frames"]
    )


def test_occurrence_and_unknown(lift_trace, air_trace):
    run = deepcopy(lift_trace.run)
    run["scene"]["objects"][2]["joint"]["target_m"] = 0
    assert narrative.markers(archive.index(run), "forks") == []
    assert not encounters.bearing(lift_trace, "chassis", ["mast", "payload", "forks"])
    run = deepcopy(air_trace.run)
    run["events"] = [
        dict(
            objects=["ground-person", "gantry"], kind="CONTACT", t_s=0, method="sample"
        ),
        dict(
            objects=["flying-vehicle", "gantry"],
            kind="POSSIBLE_CONTACT",
            t_s=0,
            method="bound",
        ),
    ]
    assert narrative.cascade(archive.index(run), "gantry")["ground-person"]["path"] == [
        "gantry",
        "ground-person",
    ]
    run.update(
        events=[],
        minimum_clearances=[
            dict(
                objects=["ground-person", "gantry"],
                clearance_m=-0.1,
                at_s=0,
                method="bound",
            )
        ],
    )
    assert {r["reason"] for r in narrative.blind(archive.index(run))} == {
        "lower bound only",
        "missing separation",
    }
    assert encounters.alignment(air_trace, "ground-person", "gantry", 3) == []


def test_degenerate_motion():
    bodies = [
        d.body(
            k,
            [0, 0, 0],
            [1] * 3,
            "constant_acceleration",
            geometry=dict(kind="sphere", radius_m=0.5),
            angular_velocity_radps=[0, 0, 0.1],
        )
        for k in ("a", "b")
    ]
    x = archive.index(w.simulate(d.base("spin", bodies, 0.2)))
    assert signals.drag(x, "a")["estimated_per_s"] is None
    assert encounters.approach(x, "a", "b") == [None] * 3
    assert not interchange.cloud(x)
    assert narrative.chapters(x, "a")[0]["state"] == "rotate"


def test_multiple_visits():
    s = d.base("zones", [d.body("a", [0] * 3, [1] * 3)], 0.5)
    r = w.simulate(s)
    for f, n in zip(r["frames"], [-2, -0.1, -2, 2, 3, 4]):
        f["objects"][0]["position_m"][0] = n
    x = archive.index(r)
    assert zones.deviation(x, "a", 0, [0, 0, 0], [1, 1], 0.5)[0] == 0
    result = zones.lanes(
        x,
        "a",
        {
            "early": [[-2, -1, -1], [0, 1, 1]],
            "nested": [[-1, -1, -1], [0, 1, 1]],
            "late": [[2, -1, -1], [4, 1, 1]],
        },
    )
    assert [v["zone"] for v in result] == ["early", "late"]
