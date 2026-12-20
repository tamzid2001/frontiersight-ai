"""Paired, clock-aligned analysis of counterfactual simulations."""

from copy import deepcopy
from itertools import combinations, zip_longest

from .. import world3d as world
from ..geometry3d import extent
from ..spatial3d import Vector3 as V
from .archive import relative
from .encounters import series
from .odometry import EPS, angular
from .zones import portal


def pair(x, y):
    if (
        x.t != y.t
        or x.bodies.keys() != y.bodies.keys()
        or any(x.chain(k) != y.chain(k) for k in x.bodies)
    ):
        raise ValueError("incompatible timelines or hierarchies")


def changes(before, after):
    a = world.validate_scene(before)
    b = world.validate_scene(after)
    allowed = (
        "physics",
        "pose",
        "geometry",
        "velocity_mps",
        "acceleration_mps2",
        "angular_velocity_radps",
        "waypoints",
        "joint",
    )
    plan = []
    for u, v in zip(a["objects"], b["objects"]):
        fields = {f: deepcopy(v[f]) for f in allowed if f in v and v[f] != u.get(f)}
        if fields:
            plan.append(dict(object_id=u["id"], **fields))
    actual = world.compare(a, plan)["counterfactual"]["scene"] if plan else a
    if actual != b:
        raise ValueError("not representable by a typed intervention")
    return plan


def divergence(x, y, k):
    pair(x, y)
    delta = [p - q for p, q in zip(x.path(k), y.path(k))]
    i = max(range(len(delta)), key=lambda i: delta[i].norm())
    integral = 0.0
    for j, (a, b) in x.intervals():
        u, v = delta[j : j + 2]
        integral += (b - a) * (u.dot(u) + u.dot(v) + v.dot(v)) / 3
    return {"integral_m2s": integral, "peak_s": x.t[i], "peak_m": delta[i].norm()}


def different(p, q):
    return (p.position - q.position).norm() > EPS or angular(
        p.orientation, q.orientation
    ) > EPS


def inheritance(x, y):
    pair(x, y)
    result = {}
    for k in x.bodies:
        parent = x.body(k).get("parent_id")
        if not any(different(a, b) for a, b in zip(x.poses[k], y.poses[k])):
            result[k] = "unchanged"
        elif parent and all(
            not different(relative(a, c), relative(b, d))
            for a, b, c, d in zip(
                x.poses[k], y.poses[k], x.poses[parent], y.poses[parent]
            )
        ):
            result[k] = "inherited"
        else:
            result[k] = "local"
    return result


def arrival(x, y, k, gate):
    pair(x, y)
    result = []
    for sign in (1, -1):
        a, b = (
            [r["t_s"] for r in portal(z, k, **gate) if r["direction"] == sign]
            for z in (x, y)
        )
        for u, v in zip_longest(a, b):
            result.append(
                {
                    "direction": sign,
                    "before_s": u,
                    "after_s": v,
                    "shift_s": v - u if u is not None and v is not None else None,
                }
            )
    return result


def contacts(x):
    return {
        tuple(sorted(r["objects"])): r["t_s"]
        for r in x.run["events"]
        if r["kind"] == "CONTACT"
    }


def reorder(x, y):
    pair(x, y)
    a, b = contacts(x), contacts(y)
    results = []
    for u, v in combinations(sorted(a.keys() & b.keys()), 2):
        d, e = a[u] - a[v], b[u] - b[v]
        if d * e < 0 or d == 0 or e == 0:
            results.append(
                {"pairs": [u, v], "before_s": d, "after_s": e, "reversal": d * e < 0}
            )
    return results


def transitions(x, y):
    pair(x, y)

    def states(z):
        rows = {}
        for r in z.run["events"]:
            key = tuple(sorted(r["objects"]))
            if key not in rows or r["kind"] == "CONTACT":
                rows[key] = (r["kind"], r["method"])
        return rows

    a, b = states(x), states(y)
    return [
        {"objects": p, "from": a.get(p), "to": b.get(p)}
        for p in sorted(a.keys() | b.keys())
        if a.get(p) != b.get(p)
    ]


def burden(x, y):
    pair(x, y)
    a, b = ({(r["object_id"], r["code"]) for r in z.run["constraints"]} for z in (x, y))
    cleared = sorted(a - b)
    new = sorted(b - a)
    return {
        "cleared": cleared,
        "new": new,
        "shifted": [
            [u, v] for u in cleared for v in new if u[0] != v[0] and u[1] == v[1]
        ],
    }


def offset(x, y, k):
    pair(x, y)

    def path(z):
        z.body(k)
        initial = z.poses[k][0]
        return [relative(p, initial).position for p in z.poses[k]]

    return [(u - v).norm() for u, v in zip(path(x), path(y))]


def response(x, y):
    classes = inheritance(x, y)
    result = {}
    for k, state in classes.items():
        if state != "unchanged" or x.body(k)["geometry"] == y.body(k)["geometry"]:
            continue
        deltas = [
            (
                extent(y.body(k)["geometry"], q) - extent(x.body(k)["geometry"], p)
            ).array()
            for p, q in zip(x.poses[k], y.poses[k])
        ]
        if any(any(abs(c) > EPS for c in r) for r in deltas):
            result[k] = deltas
    return result


def trade(traces, k, reference, goal):
    if not 1 <= len(traces) <= 64:
        raise ValueError("one to 64 traces")
    target = V.read(goal)
    values = {}
    for name, x in traces.items():
        pair(next(iter(traces.values())), x)
        clearance = min(g for g, _, _ in series(x, k, reference))
        error = (x.path(k)[-1] - target).norm()
        values[name] = (clearance, error)
    return {
        a: {
            "min_gap_m": gap,
            "goal_error_m": error,
            "dominated_by": [
                b
                for b, (g, e) in values.items()
                if g >= gap and e <= error and (g > gap or e < error)
            ],
        }
        for a, (gap, error) in values.items()
    }
