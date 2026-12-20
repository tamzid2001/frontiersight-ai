from copy import deepcopy

import pytest

from engine.flightlog import archive as m


def test_access_and_ancestry(lift_trace):
    x = lift_trace
    assert m.ancestry(x, "payload", "mast") == "chassis"
    assert m.body_frame(x, "payload", "forks", 20)["position_m"] == pytest.approx(
        [0, 0, 0.36]
    )
    assert m.channels(x, "forks")["acceleration_mps2"][0] is None
    assert m.channels(x, "chassis")["mode"] == "analytic"
    assert m.ownership(x) == []
    assert m.seek(x, 0.125) == dict(left=0, right=1, age_s=0.125, lead_s=0.125)
    assert m.seek(x, 16)["left"] == 64
    assert m.slice_run(x, 0.2, 0.6)["samples"][0]["offset_s"] == pytest.approx(0.05)
    with pytest.raises(ValueError):
        m.slice_run(x, 0.04, 0.06)
    with pytest.raises(ValueError):
        m.body_frame(x, "payload", "mast", -1)
    with pytest.raises(ValueError):
        m.seek(x, True)
    with pytest.raises(ValueError):
        x.body(None)


def test_validity(air_trace):
    run = deepcopy(air_trace.run)
    assert m.integrity(air_trace) == dict(
        digest_matches=True, first_changed_frame=None, changed_fields=[]
    )
    run["scene"]["excluded_pairs"] = [["gantry", "ground-person"]]
    run["frames"][1]["objects"][0]["orientation_wxyz"] = [-1, 0, 0, 0]
    run["frames"][1]["objects"].reverse()
    copy = m.index(run)
    assert m.aligned(copy, "flying-vehicle")[1] == [1, 0, 0, 0]
    assert m.ownership(copy)[0]["roots"] == ["gantry", "ground-person"]
    report = m.integrity(copy)
    assert report["first_changed_frame"] == 1 and not report["digest_matches"]
    run["frames"][0]["objects"].pop()
    with pytest.raises(ValueError):
        m.index(run)
    run["frames"][1]["t_s"] = 0
    with pytest.raises(ValueError):
        m.index(run)
    with pytest.raises(ValueError):
        m.index(
            dict(
                air_trace.run,
                constraints=[dict(object_id="phantom", code="speed_limit", t_s=0)],
            )
        )
    with pytest.raises(ValueError):
        copy.excluded("gantry", "gantry")


def test_browser(air_trace):
    run = air_trace.run
    v = dict(
        schema_version=1, scene=run["scene"], provenance="DETERMINISTIC", simulation=run
    )
    assert not m.unpack(v)["draft_differs"]
    with pytest.raises(ValueError):
        m.unpack({})
    with pytest.raises(ValueError):
        m.unpack(dict(v, comparison={}))
    with pytest.raises(ValueError):
        m.unpack(dict(v, comparison={"result": {}}))
    v["comparison"] = dict(
        baseline_scene=run["scene"], result=dict(baseline=run, counterfactual=run)
    )
    v["scene"] = dict(run["scene"], name="edited")
    assert m.unpack(v)["draft_differs"] and m.unpack(v)["role"] == "counterfactual"
