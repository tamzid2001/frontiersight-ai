"""The public single-object report and local-only evidence queries."""

import json
import math
from html import escape

from .. import world3d as world
from ..spatial3d import Quaternion as Q
from ..spatial3d import Vector3 as V
from ..spatial3d import finite
from . import archive, assemblies, encounters, interchange, narrative, odometry


def navigator(x, k):
    cues = []

    def add(label, t):
        i = narrative.closest(x, t)
        cues.append({"label": label, "t_s": t, "frame": i, "sample_s": x.t[i]})

    for r in narrative.chapters(x, k):
        add(r["state"], r["start_s"])
    for a in x.chain(k):
        if x.body(a).get("joint"):
            for r in narrative.markers(x, a):
                if r["frame"] is not None:
                    add(a + " " + r["phase"], r["t_s"])
    for e in narrative.watch(x, k):
        label = (
            e["kind"] + " " + " / ".join(e["objects"])
            if "kind" in e
            else e["code"] + " " + e["object_id"]
        )
        add(label, e["t_s"])
    return sorted(cues, key=lambda c: c["t_s"])


def review(x, k):
    distance = odometry.distance(x, k)
    z = odometry.vertical(x, k)
    lift = assemblies.entrainment(x, k)
    return {
        "source_digest": x.run["source_digest"],
        "object_id": k,
        "simulation_only": True,
        "travel_m": distance["total_m"],
        "rise_m": z["rise_m"],
        "net_m": z["net_m"],
        "rotation_rad": odometry.turn(x, k)["total_rad"],
        "carrier_elevation_m": lift["carrier_m"][-1],
        "joints": [
            {"joint": a, "elevation_m": d[-1]} for a, d in lift["joints_m"].items()
        ],
        "cues": navigator(x, k),
        "summary": narrative.recap(x, k),
    }


def brief(x):
    totals = {k: odometry.distance(x, k)["total_m"] for k in x.bodies}
    return {
        "movers": sorted(totals.items(), key=lambda r: -r[1]),
        "changing_neighbors": {
            k: history
            for k, d in totals.items()
            if d == 0
            and odometry.turn(x, k)["total_rad"] == 0
            and len(history := encounters.nearest(x, k)) > 1
        },
    }


def ray_entry(o, d, g):
    if g["kind"] == "box":
        near, far = 0.0, math.inf
        for v, u, h in zip(o.array(), d.array(), g["half_extents_m"]):
            if u == 0:
                if abs(v) > h:
                    return None
                continue
            a, b = sorted(((-h - v) / u, (h - v) / u))
            near = max(a, near)
            far = min(b, far)
        return near if far >= near else None
    h = g.get("half_length_m", 0)
    r = g["radius_m"]
    if math.hypot(o.x, o.y, max(0, abs(o.z) - h)) <= r:
        return 0.0
    roots = []

    def test(v, u, cylinder=False):
        a = u.dot(u)
        b = v.dot(u)
        c = v.dot(v) - r * r
        disc = b * b - a * c
        if not a or disc < 0:
            return
        for sign in [-1, 1]:
            hit = (-b + sign * math.sqrt(disc)) / a
            if hit >= 0 and (not cylinder or abs(o.z + hit * d.z) <= h):
                roots.append(hit)

    test(o - V(0, 0, h), d)
    if h:
        test(o + V(0, 0, h), d)
        test(V(o.x, o.y), V(d.x, d.y), True)
    return min(roots, default=None)


def locate(x, frame, eye, direction):
    if type(frame) is not int or not 0 <= frame < len(x.t):
        raise ValueError("invalid frame")
    origin = V.read(eye)
    d = V.read(direction)
    if d.norm() < 1e-10:
        raise ValueError("zero ray")
    d = d * (1 / d.norm())
    hits = []
    for k, path in x.poses.items():
        p = path[frame]
        q = p.orientation.inverse()
        distance = ray_entry(
            q.rotate(origin - p.position), q.rotate(d), x.body(k)["geometry"]
        )
        if distance is not None:
            hits.append((distance, k))
    return sorted(hits)


def find_frame(x, k, **limits):
    x.body(k)
    if not limits or set(limits) - {"height", "speed", "clearance"}:
        raise ValueError("expected bounds for height, speed or clearance")
    for a, b in limits.values():
        if finite(a) > finite(b):
            raise ValueError("reversed bounds")

    def accepted(r, v):
        values = {
            "height": r["position_m"][2],
            "speed": v.norm(),
            "clearance": r["ground_clearance_m"],
        }
        return all(a <= values[name] <= b for name, (a, b) in limits.items())

    return [
        [i, j]
        for i, j, ok in encounters.spans(
            [accepted(r, v) for r, v in zip(x.rows[k], x.vel(k))]
        )
        if ok
    ]


def inspect(x, ref, t):
    i = narrative.closest(x, t)
    events = x.run["events"] + x.run["constraints"]
    return {
        "frame": i,
        "sample_s": x.t[i],
        "reference": ref,
        "poses": {k: archive.body_frame(x, k, ref, i) for k in x.bodies},
        "evidence": [dict(e) for e in events if narrative.closest(x, e["t_s"]) == i],
    }


def conflicts(value):
    if not isinstance(value, dict) or not isinstance(value.get("changes"), list):
        raise ValueError("comparison required")
    if not isinstance(value.get("baseline"), dict):
        raise ValueError("baseline required")
    original = value["baseline"].get("scene")
    expected = world.compare(original, value["changes"])
    return [k for k, v in expected.items() if value.get(k) != v]


def capsule(x, k):
    title = escape("Motion review · " + k)
    data = escape(json.dumps(x.run, indent=2, allow_nan=False))
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'">
<title>{title}</title><main><h1>{title}</h1>
<p>{escape(narrative.recap(x, k))}</p>
<figure>{interchange.plate(x, k)}<figcaption>Sampled altitude and first event times.</figcaption></figure>
<figure>{interchange.ink(x, k)}<figcaption>Overhead bounds and local X axes. North is up.</figcaption></figure>
<details><summary>Simulation inputs and evidence</summary><pre>{data}</pre></details></main></html>"""


def objective(
    x, k, center, orientation, position_tolerance, angle_tolerance, dwell_s, after=0.0
):
    x.body(k)
    p, q = V.read(center), Q.read(orientation)
    metres = finite(position_tolerance, low=0)
    radians = finite(angle_tolerance, low=0, high=math.pi)
    dwell = finite(dwell_s, low=0)
    earliest = finite(after, low=0)
    start = None
    for i, v in enumerate(x.poses[k]):
        if (
            x.t[i] < earliest
            or (v.position - p).norm() > metres
            or odometry.angular(v.orientation, q) > radians
        ):
            start = None
            continue
        if start is None:
            start = i
        if x.t[i] - x.t[start] + 1e-12 >= dwell:
            return {"start": start, "finish": i, "completion_s": x.t[i]}
    return None


def runbook(x, stages):
    if not isinstance(stages, dict) or not 1 <= len(stages) <= 128:
        raise ValueError("one to 128 named stages")
    complete = {}
    while len(complete) < len(stages):
        before = len(complete)
        for label, spec in stages.items():
            deps = spec.get("requires", [])
            if label in complete or not all(d in complete for d in deps):
                continue
            failed = [d for d in deps if complete[d]["status"] != "met"]
            if failed:
                complete[label] = {"status": "blocked", "prerequisites": failed}
                continue
            earliest = max((complete[d]["completion_s"] for d in deps), default=0.0)
            result = objective(x, after=earliest, **spec["goal"])
            complete[label] = (
                dict(status="met", **result)
                if result
                else {"status": "insufficient dwell", "earliest_s": earliest}
            )
        if before == len(complete):
            raise ValueError("cyclic or missing prerequisite")
    return complete
