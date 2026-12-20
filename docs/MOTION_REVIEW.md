# Reading a simulated run

Use **Physical Intelligence → Warehouse → Component → Payload → Review motion**. On the normal synthetic lift you should see 4.600 m of travel. The chassis carries the load 2 m horizontally, then the forks raise it 2.6 m. The root does not rise. In the cue table, select **forks start** to pause at 4 s. A cue has an event time and a separate sample time because braking or contact can start between frames. The summary reads in document order, even without WebGL. Use Tab and Enter to reach and activate the jumps.

Changing components, computing a new trajectory or leaving a workspace clears the review. Apply edits before requesting it. **Download motion review** saves the concise result. **Download run evidence** keeps the full trajectory for replay. A comparison reviews the edited simulation. Always retain the input assumptions when sharing results. A possible contact is a conservative alert. This workflow cannot authorize machinery or certify safety.

## Local run

In a checkout with Python 3.12 and the project dependencies installed, start the app with the matching local origin.

```sh
APP_BASE_URL=http://127.0.0.1:8799 python -m services.api.server --port 8799
```

Open [the local workbench](http://127.0.0.1:8799/physical-intelligence). No model call or account is required for this review. Alternatively save the warehouse scene as `scene.json` and run the following in the project environment.

```sh
python -m engine.flightlog scene.json payload
python -m engine.flightlog scene.json payload --exhibit > review.html
```

The command accepts a scene, native run or workbench export up to 8 MiB. It verifies simulation provenance by recomputation before writing to standard output. The exhibit contains all scene data, including any notes or references. Only share it with intended recipients. Inconsistent or edited evidence exits with an error. Regenerate evidence after changing numerical inputs or using a different simulator version. The source digest is format-sensitive, including the difference between integer and floating-point JSON numbers. It is not proof of authorship.

## Python

```python
from engine import demos3d, world3d
from engine.flightlog import archive, comparisons, interchange, report, zones

scene = demos3d.warehouse()
trace = archive.index(world3d.simulate(scene))
review = report.review(trace, "payload")
assert round(review["travel_m"], 3) == 4.600
assert review["simulation_only"]
print(zones.residence(trace, "payload", [[5, 3, 2], [6, 5, 4]]))

joint = dict(trace.body("forks")["joint"], target_m=1.6)
runs = world3d.compare(scene, [{"object_id": "forks", "joint": joint}])
edited = archive.index(runs["counterfactual"])
assert comparisons.inheritance(trace, edited)["payload"] == "inherited"
assert round(comparisons.divergence(trace, edited, "payload")["peak_m"], 3) == 1
assert interchange.usd(edited).startswith("#usda")
```

Use `interchange.usd(trace)` for a Z-up text stage with geometry and local transforms, `interchange.to_gltf(trace)` for a Y-up transform animation without meshes, and `interchange.trail(trace, "payload")` for a PLY path. The SVG functions `plate` and `ink` return standalone drawings. See the [requirements index](analysis/REQUIREMENTS.md) for the remaining API functions and tested call examples.

## Integration and checks

Send a JSON object with `scene` and `object_id` to `POST /api/v2/evidence/motion`, or use the read-only MCP tool `review_motion_3d` with the same fields. Use a version 2.0 scene. The [OpenAPI contract](../apps/web/openapi.json) defines the output. The review is calculated on request with no workspace writes. It obeys the existing origin and body-size checks. An unsupported scene, invalid component or extra field returns HTTP 400.

For unit and integration checks run `python -m pytest -q tests/test_flightlog_*.py tests/test_motion*.py tests/test_world3d_endpoint.py tests/test_physical_api.py` with the dev extra installed. For an optional browser regression, keep the local service running, install `playwright-core` in a disposable directory and point `NODE_PATH` to its `node_modules` and `CHROME_PATH` to a local Chromium executable. Run `node tests/browser/motion-review.cjs`. The test accepts only a loopback URL. See [system design](analysis/SYSTEM.md), [models](analysis/MODELS.md) and [sampling rules](analysis/DICTIONARY.md).
