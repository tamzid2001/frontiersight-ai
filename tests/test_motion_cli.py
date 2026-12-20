import json

import pytest

from engine import world3d
from engine.flightlog.__main__ import main


def test_local_review(tmp_path, air_trace, capsys):
    run = air_trace.run
    file = tmp_path / "run.json"
    for value in [
        run["scene"],
        run,
        dict(
            schema_version=1,
            provenance="DETERMINISTIC",
            scene=run["scene"],
            simulation=run,
        ),
    ]:
        file.write_text(json.dumps(value))
        main([str(file), "gantry"])
        assert json.loads(capsys.readouterr().out)["travel_m"] == 0
    main([str(file), "gantry", "--exhibit"])
    assert "Simulation inputs" in capsys.readouterr().out
    comparison = world3d.compare(
        run["scene"], [dict(object_id="gantry", pose={"position_m": [0, 0, 4]})]
    )
    comparison["changes"][0]["pose"]["position_m"] = [9, 0, 4]
    stale = dict(
        schema_version=1,
        provenance="DETERMINISTIC",
        scene=run["scene"],
        simulation=comparison["counterfactual"],
        comparison=dict(baseline_scene=run["scene"], result=comparison),
    )
    for value in [
        stale,
        None,
        dict(run, source_digest="0" * 64),
        dict(run, constraints=[]),
        "a" * 8388608,
    ]:
        file.write_text(json.dumps(value))
        with pytest.raises(SystemExit):
            main([str(file), "gantry"])
