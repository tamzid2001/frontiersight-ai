"""Clock-linked motion chapters and evidence queries."""

import math
from itertools import combinations

from ..spatial3d import Vector3 as V
from ..spatial3d import finite
from .archive import relative, seek
from .assemblies import attachments
from .encounters import spans
from .odometry import EPS, angular


def closest(x, t):
    bracket = seek(x, t)
    return bracket["left" if bracket["age_s"] <= bracket["lead_s"] else "right"]


def chapters(x, k):
    chain = x.chain(k)
    slides = {a: attachments(x, a) for a in chain if x.body(a).get("joint")}
    states = []
    for i, _ in x.intervals():
        p, q = x.poses[k][i : i + 2]
        state = []
        if (q.position - p.position).norm() > EPS:
            state.append("translate")
        if angular(p.orientation, q.orientation) > EPS:
            state.append("rotate")
        for a, rows in slides.items():
            delta = rows[i + 1]["stroke_m"] - rows[i]["stroke_m"]
            if abs(delta) > EPS:
                state.append(("extend " if delta > 0 else "retract ") + a)
        states.append(", ".join(state) or "hold")
    return [
        {"first": i, "last": j + 1, "start_s": x.t[i], "end_s": x.t[j + 1], "state": s}
        for i, j, s in spans(states)
    ]


def watch(x, k):
    members = set(x.subtree(k))
    hits = [dict(r) for r in x.run["events"] if members.intersection(r["objects"])]
    hits.extend(dict(r) for r in x.run["constraints"] if r["object_id"] in members)
    return sorted(hits, key=lambda r: r["t_s"])


def markers(x, k):
    j = x.body(k).get("joint")
    if j is None:
        raise ValueError("joint required")
    d = abs(j["target_m"] - j["initial_m"])
    if not d:
        return []
    acc = j["acceleration_mps2"]
    ramp = min(j["speed_mps"] / acc, math.sqrt(d / acc))
    coast = max(0.0, d / (acc * ramp) - ramp)
    start = j["start_s"]
    tags = [("start", start)]
    if coast > EPS:
        tags.append(("cruise", start + ramp))
    tags.extend([("brake", start + ramp + coast), ("stop", start + 2 * ramp + coast)])
    return [
        {"phase": tag, "t_s": t, "frame": closest(x, t) if t <= x.t[-1] else None}
        for tag, t in tags
    ]


def milestones(x, k):
    result = []
    for n, w in enumerate(x.body(k).get("waypoints", [])):
        t = w["t_s"]
        i = closest(x, t) if t <= x.t[-1] else None
        result.append(
            {
                "waypoint": n,
                "t_s": t,
                "frame": i,
                "observed": i is not None and t == x.t[i],
                "error_m": None
                if i is None
                else (x.poses[k][i].position - V.read(w["position_m"])).norm(),
            }
        )
    return result


def elision(x, k, context_s):
    context = finite(context_s, low=0)
    activity = [
        (r["start_s"], r["end_s"]) for r in chapters(x, k) if r["state"] != "hold"
    ]
    activity.extend((e["t_s"], e["t_s"]) for e in watch(x, k))
    keep = []
    for a, b in sorted(activity):
        start, end = max(0, a - context), min(x.t[-1], b + context)
        if not keep or start > keep[-1][1]:
            keep.append([start, end])
        else:
            keep[-1][1] = max(end, keep[-1][1])
    return keep


def posture(x, k, frame, metres=1e-6, radians=1e-6):
    members = x.subtree(k)
    if type(frame) is not int or not 0 <= frame < len(x.t):
        raise ValueError("pose frame")
    pos = finite(metres, low=0)
    angle = finite(radians, low=0, high=math.pi)

    def config(i):
        return [relative(x.poses[a][i], x.poses[k][i]) for a in members]

    target = config(frame)
    return [
        i
        for i in range(frame)
        if all(
            (a.position - b.position).norm() <= pos
            and angular(a.orientation, b.orientation) <= angle
            for a, b in zip(target, config(i))
        )
    ]


def cascade(x, k):
    """Equal-time events cannot establish successive steps in a relay."""
    x.body(k)
    result = {k: {"t_s": -1, "path": [k]}}
    for e in sorted(x.run["events"], key=lambda e: e["t_s"]):
        if e["kind"] != "CONTACT":
            continue
        a, b = e["objects"]
        if b in result:
            a, b = b, a
        if b not in result and a in result and result[a]["t_s"] < e["t_s"]:
            result[b] = {"t_s": e["t_s"], "path": result[a]["path"] + [b]}
    del result[k]
    return result


def blind(x):
    evidence = {frozenset(r["objects"]): r for r in x.run["minimum_clearances"]}
    events = {}
    for r in x.run["events"]:
        events.setdefault(frozenset(r["objects"]), set()).add(r["kind"])
    result = []
    for a, b in combinations(x.bodies, 2):
        pair = frozenset((a, b))
        kinds = events.get(pair, set())
        if "CONTACT" in kinds:
            continue
        if x.excluded(a, b):
            reason = "excluded"
        elif pair not in evidence:
            reason = "missing separation"
        elif kinds:
            reason = "conservative sweep"
        elif evidence[pair]["clearance_m"] <= 0:
            reason = "lower bound only"
        else:
            continue
        result.append({"objects": [a, b], "reason": reason})
    return result


def footage(x, fps):
    rate = finite(fps, low=0.001, high=10000)
    origin = x.run["scene"].get("source_time_s", 0)
    result = {}
    for i, t in enumerate(x.t):
        clock = (origin + t) * rate
        number = round(clock) if abs(clock - round(clock)) < 1e-9 else math.floor(clock)
        result.setdefault(number, []).append(i)
    return result


def recap(x, k):
    lines = [f"{k}. Simulation only. No actuation or contact response."]
    for row in chapters(x, k):
        lines.append(
            f"{row['start_s']:.3f} to {row['end_s']:.3f} seconds, {row['state']}."
        )
    for e in watch(x, k):
        label = (
            (
                e["kind"].lower().replace("_", " ")
                + " between "
                + " and ".join(e["objects"])
            )
            if "kind" in e
            else e["code"].replace("_", " ") + " on " + e["object_id"]
        )
        lines.append(f"{e['t_s']:.3f} seconds, {label}.")
    lines.append(
        "Only the first recorded event of each kind per pair is listed. Absence does not certify clearance."
    )
    return " ".join(lines)
