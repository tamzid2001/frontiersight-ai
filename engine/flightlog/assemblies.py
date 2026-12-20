"""Parent-relative analysis of recorded rigid and prismatic components."""

from itertools import combinations, pairwise

from ..geometry3d import extent, separation
from ..spatial3d import Vector3 as V
from ..spatial3d import finite
from ..world3d import joint_at
from .archive import body_frame, relative
from .odometry import EPS


def joint(x, k):
    j = x.body(k).get("joint")
    if j is None:
        raise ValueError("prismatic joint required")
    return j


def attachments(x, k):
    j = joint(x, k)
    b = x.body(k)
    ref = b["parent_id"]
    base = V.read(b["pose"]["position_m"])
    result = []
    for i, t in enumerate(x.t):
        offset = V.read(body_frame(x, k, ref, i)["position_m"]) - base
        expected = joint_at(j, t)[0]
        result.append(
            {
                "t_s": t,
                "stroke_m": offset.z,
                "command_m": expected,
                "error_m": (offset - V(0, 0, expected)).norm(),
            }
        )
    return result


def entrainment(x, k):
    root = x.chain(k)[0]
    base = x.path(root)
    joints = {}
    for ancestor in x.chain(k)[1:]:
        if "joint" not in x.body(ancestor):
            continue
        parent = x.body(ancestor)["parent_id"]
        h = [u.z - v.z for u, v in zip(x.path(ancestor), x.path(parent))]
        joints[ancestor] = [v - h[0] for v in h]
    return {"carrier_m": [p.z - base[0].z for p in base], "joints_m": joints}


def share(x, k, offset):
    own = x.path(k)
    base = x.path(x.chain(k)[0])
    v = V.read(offset)
    local = [p.orientation.rotate(v) for p in x.poses[k]]
    return [
        {
            "base_m": (root - base[0]).array(),
            "attachment_m": (p - own[0] - (root - base[0])).array(),
            "rotation_m": (u - local[0]).array(),
        }
        for p, root, u in zip(own, base, local)
    ]


def profile(x, k):
    chain = x.chain(k)
    lifts = [attachments(x, key) for key in chain if x.body(key).get("joint")]
    if not lifts or not x.body(k).get("load_bearing_payload"):
        raise ValueError("expected joint-carried payload")
    phases = []
    for i, (a, b) in enumerate(pairwise(x.path(chain[0]))):
        travel = (b - a).norm() > EPS
        lifting = any(abs(r[i]["stroke_m"] - r[i + 1]["stroke_m"]) > EPS for r in lifts)
        state = (
            ("combined" if travel else "lift")
            if lifting
            else ("travel" if travel else "rest")
        )
        if not phases or phases[-1]["state"] != state:
            phases.append({"state": state, "start_s": x.t[i]})
        phases[-1]["end_s"] = x.t[i + 1]
    return phases


def stops(x, k):
    limit = joint(x, k)["max_travel_m"]
    z = [r["stroke_m"] for r in attachments(x, k)]
    return {
        "reserve_m": limit - max(z),
        "low_visits": [
            i for i, h in enumerate(z) if h <= EPS and (not i or z[i - 1] > EPS)
        ],
        "high_visits": [
            i
            for i, h in enumerate(z)
            if h >= limit - EPS and (not i or z[i - 1] < limit - EPS)
        ],
    }


def bounds(x, k):
    parts = x.subtree(k)
    result = []
    for i, ref in enumerate(x.poses[k]):
        corners = []
        for key in parts:
            pose = relative(x.poses[key][i], ref)
            e = extent(x.bodies[key]["geometry"], pose)
            corners.extend([(pose.position - e).array(), (pose.position + e).array()])
        result.append(
            {
                "min_m": list(map(min, zip(*corners))),
                "max_m": list(map(max, zip(*corners))),
            }
        )
    return result


def coupling(x, k):
    tracks = {
        a: [r["stroke_m"] for r in attachments(x, a)]
        for a in x.subtree(k)
        if "joint" in x.bodies[a]
    }
    results = []
    for a, b in combinations(tracks, 2):
        overlap = []
        cancel = []
        for i, _ in x.intervals():
            u, v = (tracks[j][i + 1] - tracks[j][i] for j in (a, b))
            if min(abs(u), abs(v)) <= EPS:
                continue
            overlap.append(i)
            if a in x.chain(b) and abs(u + v) <= EPS:
                cancel.append(i)
        if overlap:
            results.append({"joints": [a, b], "overlap": overlap, "cancelling": cancel})
    return results


def overhang(x, k, deck):
    carrier = x.body(deck)["geometry"]
    payload = x.body(k)["geometry"]
    if carrier["kind"] != "box" or payload["kind"] != "box" or k == deck:
        raise ValueError("two boxes required")
    size = carrier["half_extents_m"]
    result = []
    for pose, ref in zip(x.poses[k], x.poses[deck]):
        local = relative(pose, ref)
        e = extent(payload, local)
        result.append(
            [
                max(0.0, abs(c) + r - h)
                for c, r, h in zip(local.position.array()[:2], e.array(), size)
            ]
        )
    return result


def reach(x, k, height_m, i=0):
    """Construct one feasible stroke allocation at a fixed root posture, root first."""
    height = finite(height_m)
    chain = x.chain(k)
    if type(i) is not int or not 0 <= i < len(x.t):
        raise ValueError("invalid frame")
    remaining = height - x.path(k)[i].z
    levers = {}
    for key in chain:
        b = x.body(key)
        if "joint" in b:
            z = x.poses[b["parent_id"]][i].orientation.rotate(V(0, 0, 1)).z
            remaining += attachments(x, key)[i]["stroke_m"] * z
            levers[key] = z
    result = {}
    for key, z in levers.items():
        stroke = max(0.0, min(joint(x, key)["max_travel_m"], remaining / z))
        remaining -= stroke * z
        result[key] = stroke
    return result if abs(remaining) <= EPS else None


def exemptions(x, a, b):
    if not x.excluded(a, b):
        raise ValueError("expected explicitly excluded pair")
    result = []
    for i, (p, q) in enumerate(zip(x.poses[a], x.poses[b])):
        gap, hit, method = separation(
            x.bodies[a]["geometry"], p, x.bodies[b]["geometry"], q
        )
        if gap <= 0 or hit:
            result.append(
                {"frame": i, "gap_m": gap, "confirmed": hit, "method": method}
            )
    return result
