"""Inspect sampled separation evidence without interpreting it as contact response."""

import math
from itertools import combinations, groupby, pairwise

from ..geometry3d import axes, extent, separation
from ..spatial3d import finite
from .archive import relative, seek


def series(x, a, b):
    if x.excluded(a, b):
        raise ValueError("excluded pair")
    return [
        separation(x.bodies[a]["geometry"], p, x.bodies[b]["geometry"], q)
        for p, q in zip(x.poses[a], x.poses[b])
    ]


def spans(values):
    for value, group in groupby(enumerate(values), key=lambda row: row[1]):
        items = list(group)
        yield items[0][0], items[-1][0], value


def epochs(x, a, b):
    rows = series(x, a, b)
    states = [
        "contact" if hit else "unresolved" if gap <= 0 else "apart"
        for gap, hit, _ in rows
    ]
    return [
        {"first": i, "last": j, "state": v, "method": rows[i][2]}
        for i, j, v in spans(states)
    ]


def reconcile(x):
    result = []
    for e in x.run["events"]:
        if "clearance_m" in e:
            continue
        support = seek(x, e["t_s"])
        i, j = support["left"], support["right"]
        hits = series(x, *e["objects"])
        result.append(
            {
                "event": dict(e),
                "bracket": support,
                "sample_hit": hits[i][1] or hits[j][1],
            }
        )
    return result


def approach(x, a, b):
    x.excluded(a, b)
    result = []
    for p, q, u, v in zip(x.path(a), x.path(b), x.vel(a), x.vel(b)):
        d = q - p
        rate = v - u
        if not d.norm():
            result.append(None)
            continue
        result.append(
            {
                "closing_mps": -rate.dot(d) / d.norm(),
                "transverse_mps": rate.cross(d).norm() / d.norm(),
            }
        )
    return result


def nearest(x, k):
    x.body(k)
    records = {
        other: series(x, k, other)
        for other in x.bodies
        if other != k and not x.excluded(k, other)
    }
    if not records:
        return []
    result = []
    for i in range(len(x.t)):
        key = min(records, key=lambda a: (records[a][i][0], a))
        if not result or key != result[-1]["body"]:
            result.append(
                {
                    "frame": i,
                    "body": key,
                    "method": records[key][i][2],
                    "gap_m": records[key][i][0],
                }
            )
    return result


def burial(x, k, container):
    g = x.body(container)["geometry"]
    if k == container or g["kind"] != "box":
        raise ValueError("distinct enclosing box required")
    geom = x.body(k)["geometry"]
    result = []
    for p, q in zip(x.poses[k], x.poses[container]):
        pose = relative(p, q)
        e = extent(geom, pose)
        gap, wall = min(
            (h - r - sign * c, side + axis)
            for axis, h, c, r in zip(
                "xyz", g["half_extents_m"], pose.position.array(), e.array()
            )
            for side, sign in [("-", -1), ("+", 1)]
        )
        result.append({"inside": gap >= 0, "margin_m": gap, "wall": wall})
    return result


def nearfield(x, a, b, reference):
    h = finite(reference, low=0)
    deficit = [h - g for g, _, _ in series(x, a, b)]
    total = 0.0
    for (s, t), (u, v) in zip(pairwise(x.t), pairwise(deficit)):
        if max(u, v) <= 0:
            continue
        total += (
            (t - s) * 0.5 * ((u + v) if min(u, v) >= 0 else max(u, v) ** 2 / abs(u - v))
        )
    return total


def bearing(x, k, others):
    x.body(k)
    if k in others or len(set(others)) != len(others) or len(others) < 3:
        raise ValueError("three distinct neighbors required")
    for a in others:
        x.body(a)
    result = []
    prev = None
    for i, ref in enumerate(x.poses[k]):
        vectors = {a: relative(x.poses[a][i], ref).position for a in others}
        angles = sorted(
            (math.atan2(v.y, v.x) % math.tau, a) for a, v in vectors.items()
        )
        if any(math.hypot(v.x, v.y) < 1e-9 for v in vectors.values()) or any(
            abs((v[0] - u[0]) % math.tau) < 1e-10
            for u, v in zip(angles, angles[1:] + angles[:1])
        ):
            continue
        ids = [a for _, a in angles]
        cut = ids.index(min(ids))
        order = ids[cut:] + ids[:cut]
        if prev is not None and prev != order:
            result.append({"frame": i, "before": prev, "after": order})
        prev = order
    return result


def participation(x, k):
    members = set(x.subtree(k))
    pairs = {
        p: series(x, *p)
        for p in combinations(x.bodies, 2)
        if members.intersection(p) and not x.excluded(*p)
    }
    result = []
    for i in range(len(x.t)):
        state = {"internal": [], "external": []}
        for pair, records in pairs.items():
            if records[i][1]:
                state["internal" if members.issuperset(pair) else "external"].append(
                    pair
                )
        if not result or result[-1]["contacts"] != state:
            result.append({"frame": i, "contacts": state})
    return result


def alignment(x, a, b, max_gap):
    h = finite(max_gap, low=0)
    x.excluded(a, b)
    if any(x.body(k)["geometry"]["kind"] != "box" for k in (a, b)):
        raise ValueError("boxes required")
    u, v = [x.body(k)["geometry"]["half_extents_m"] for k in (a, b)]
    mask = []
    for p, q in zip(x.poses[a], x.poses[b]):
        aa, bb = axes(p), axes(q)
        delta = q.position - p.position
        gap = abs(delta.dot(aa[2])) - u[2] - v[2]
        valid = abs(aa[2].dot(bb[2])) >= 1 - 1e-10 and -1e-10 <= gap <= h + 1e-10
        for d in aa[:2] + bb[:2]:
            reach = sum(
                size * abs(d.dot(axis))
                for size, axis in zip(u[:2] + v[:2], aa[:2] + bb[:2])
            )
            if abs(delta.dot(d)) > reach + 1e-10:
                valid = False
        mask.append(valid)
    return [[i, j] for i, j, state in spans(mask) if state]


def windows(x, group):
    if not group:
        raise ValueError("inspection targets required")
    for k in group:
        x.body(k)
    pairs = {
        p: series(x, *p)
        for p in combinations(x.bodies, 2)
        if set(group).intersection(p) and not x.excluded(*p)
    }
    clear = [
        all(r[i][0] > 0 and not r[i][1] for r in pairs.values())
        for i in range(len(x.t))
    ]
    return [
        {
            "frames": [i, j],
            "eligible_pairs": len(pairs),
            "alerts": [
                e
                for e in x.run["events"]
                if set(e["objects"]).intersection(group)
                and x.t[i] <= e["t_s"] <= x.t[j]
            ],
        }
        for i, j, v in spans(clear)
        if v
    ]
