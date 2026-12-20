"""Validated random access to deterministic v2 evidence."""

from bisect import bisect_left
from copy import deepcopy
from dataclasses import dataclass

from .. import world3d as world
from .. import world3d_schema as schema
from ..spatial3d import Pose3D as Pose
from ..spatial3d import Quaternion as Q
from ..spatial3d import Vector3 as V
from ..spatial3d import finite


@dataclass(frozen=True)
class Trace:
    run: dict
    bodies: dict
    t: tuple
    rows: dict
    poses: dict

    def body(self, key):
        if not isinstance(key, str) or key not in self.bodies:
            raise ValueError("unknown object")
        return self.bodies[key]

    def path(self, key):
        self.body(key)
        return [p.position for p in self.poses[key]]

    def vel(self, key):
        self.body(key)
        return [V.read(r["velocity_mps"]) for r in self.rows[key]]

    def chain(self, key):
        result = []
        while key is not None:
            result.append(key)
            key = self.body(key).get("parent_id")
        return result[::-1]

    def subtree(self, key):
        self.body(key)
        return [k for k in self.bodies if key in self.chain(k)]

    def excluded(self, a, b):
        self.body(a)
        self.body(b)
        if a == b:
            raise ValueError("pair requires two objects")
        return any(
            {a, b} == set(p) for p in self.run["scene"].get("excluded_pairs", [])
        )

    def intervals(self):
        return enumerate(zip(self.t, self.t[1:]))


def unpack(envelope):
    if (
        not isinstance(envelope, dict)
        or type(envelope.get("schema_version")) is not int
        or envelope["schema_version"] != 1
        or envelope.get("provenance") != "DETERMINISTIC"
    ):
        raise ValueError("expected workbench evidence v1")
    draft = world.validate_scene(envelope.get("scene"))
    run = envelope.get("simulation")
    comparison = envelope.get("comparison")
    role = "simulation"
    if comparison is not None:
        if not isinstance(comparison, dict) or not isinstance(
            comparison.get("result"), dict
        ):
            raise ValueError("missing comparison")
        result = comparison["result"]
        if (
            result.get("counterfactual") != run
            or not isinstance(result.get("baseline"), dict)
            or result["baseline"].get("scene") != comparison.get("baseline_scene")
        ):
            raise ValueError("stale comparison")
        role = "counterfactual"
    x = index(run)
    return {"role": role, "draft_differs": draft != x.run["scene"], "trace": x}


def index(value):
    run = schema.validate(schema.RESULT, value)
    world._finite_tree(run)
    scene = world.validate_scene(run["scene"])
    bodies = {b["id"]: b for b in scene["objects"]}
    times = tuple(f["t_s"] for f in run["frames"])
    if (
        times[0] != 0
        or times[-1] != scene["duration_s"]
        or any(a >= b for a, b in zip(times, times[1:]))
    ):
        raise ValueError("invalid clock")
    rows = {k: [] for k in bodies}
    poses = {k: [] for k in bodies}
    for frame in run["frames"]:
        actual = {r["id"]: r for r in frame["objects"]}
        if actual.keys() != bodies.keys() or len(actual) != len(frame["objects"]):
            raise ValueError("frame identity mismatch")
        for k, r in actual.items():
            rows[k].append(r)
            poses[k].append(
                Pose(V.read(r["position_m"]), Q.read(r["orientation_wxyz"]))
            )
    for e in run["events"] + run["minimum_clearances"] + run["constraints"]:
        ids = e.get("objects", [e.get("object_id")])
        if (
            len(set(ids)) != len(ids)
            or not set(ids) <= bodies.keys()
            or e.get("t_s", e.get("at_s")) > times[-1]
        ):
            raise ValueError("invalid evidence reference")
    return Trace(run, bodies, times, rows, poses)


def ancestry(x, a, b):
    chain = x.chain(b)
    return next((k for k in reversed(x.chain(a)) if k in chain), None)


def relative(p, ref):
    q = ref.orientation.inverse()
    return Pose(q.rotate(p.position - ref.position), q.compose(p.orientation))


def body_frame(x, k, ref, i):
    x.body(k)
    x.body(ref)
    if type(i) is not int or not 0 <= i < len(x.t):
        raise ValueError("invalid frame")
    return relative(x.poses[k][i], x.poses[ref][i]).document()


def aligned(x, k):
    x.body(k)
    out = []
    for p in x.poses[k]:
        q = p.orientation.array()
        if out and sum(a * b for a, b in zip(out[-1], q)) < 0:
            q = [-v for v in q]
        out.append(q)
    return out


def seek(x, t):
    t = finite(t, low=0, high=x.t[-1])
    j = bisect_left(x.t, t)
    i = j if t == x.t[j] else j - 1
    return {"left": i, "right": j, "age_s": t - x.t[i], "lead_s": x.t[j] - t}


def slice_run(x, start, end):
    a, b = seek(x, start)["right"], seek(x, end)["left"]
    if a > b:
        raise ValueError("no frames")
    return {
        "origin_s": start,
        "source_digest": x.run["source_digest"],
        "samples": [
            {
                "frame": i,
                "offset_s": x.t[i] - start,
                "poses": {k: ps[i].document() for k, ps in x.poses.items()},
            }
            for i in range(a, b + 1)
        ],
        "events": [
            dict(deepcopy(e), offset_s=e["t_s"] - start)
            for e in x.run["events"]
            if start <= e["t_s"] <= end
        ],
    }


def channels(x, k):
    b = x.body(k)
    mode = (
        "backward_difference"
        if b.get("parent_id")
        else "analytic"
        if b.get("waypoints") or b["physics"]["motion_model"] == "static"
        else "interval_mean"
    )
    return {
        "mode": mode,
        "acceleration_mps2": [
            r["acceleration_mps2"] if i or mode == "analytic" else None
            for i, r in enumerate(x.rows[k])
        ],
    }


def ownership(x):
    return [
        dict(objects=list(p), roots=[x.chain(k)[0] for k in p])
        for p in x.run["scene"].get("excluded_pairs", [])
        if ancestry(x, *p) is None
    ]


def integrity(x):
    expected = world.simulate(x.run["scene"])
    frames = x.run["frames"]
    mismatch = next(
        (i for i, (a, b) in enumerate(zip(frames, expected["frames"])) if a != b), None
    )
    if mismatch is None and len(frames) != len(expected["frames"]):
        mismatch = min(len(frames), len(expected["frames"]))
    return {
        "digest_matches": x.run["source_digest"] == expected["source_digest"],
        "first_changed_frame": mismatch,
        "changed_fields": sorted(
            k
            for k in expected
            if k not in {"frames", "source_digest"} and expected[k] != x.run.get(k)
        ),
    }
