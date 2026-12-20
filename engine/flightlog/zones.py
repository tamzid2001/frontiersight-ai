"""Work volumes use closed boxes. Durations ignore isolated touches."""

import math
from itertools import pairwise

from ..spatial3d import Vector3 as V
from ..spatial3d import finite
from .archive import relative


def volume(box):
    if not isinstance(box, (tuple, list)) or len(box) != 2:
        raise ValueError("box needs lower and upper corners")
    lo, hi = [V.read(p).array() for p in box]
    if any(a >= b for a, b in zip(lo, hi)):
        raise ValueError("empty volume")
    return lo, hi


def clip(points, times, box):
    lo, hi = volume(box)
    spans = []
    for (p, q), (a, b) in zip(pairwise(points), pairwise(times)):
        start, end = 0.0, 1.0
        for c, d, left, right in zip(p.array(), q.array(), lo, hi):
            if c == d:
                if not left <= c <= right:
                    end = -1
                continue
            u, v = sorted(((left - c) / (d - c), (right - c) / (d - c)))
            start = max(start, u)
            end = min(end, v)
        if end <= start:
            continue
        t0 = a + start * (b - a)
        t1 = b if end == 1 else a + end * (b - a)
        if spans and spans[-1][1] == t0:
            spans[-1][1] = t1
        else:
            spans.append([t0, t1])
    return spans


def residence(x, k, box):
    return clip(x.path(k), x.t, box)


def portal(x, k, axis, center, half):
    """Ignore paths beginning/ending on the plane. A dwell crossing uses first arrival."""
    if type(axis) is not int or axis not in range(3) or len(half) != 2:
        raise ValueError("gate axis or shape")
    c = V.read(center)
    half = [finite(h, low=1e-9) for h in half]
    points = [(p - c).array() for p in x.path(k)]
    result = []
    for i, j in pairwise(n for n, v in enumerate(points) if v[axis] != 0):
        a, b = points[i][axis], points[j][axis]
        if a * b >= 0:
            continue
        f = 1 if j > i + 1 else a / (a - b)
        shift = [
            u + f * (v - u)
            for n, (u, v) in enumerate(zip(points[i], points[i + 1]))
            if n != axis
        ]
        if all(abs(z) <= h for z, h in zip(shift, half)):
            result.append(
                {
                    "t_s": x.t[i] + f * (x.t[i + 1] - x.t[i]),
                    "direction": 1 if b > 0 else -1,
                    "offset_m": shift,
                }
            )
    return result


def partition(sequences):
    events = {}
    for name, spans in sequences.items():
        for a, b in spans:
            events.setdefault(a, []).append((name, True))
            events.setdefault(b, []).append((name, False))
    active = set()
    for a, b in pairwise(sorted(events)):
        for k, enter in events[a]:
            if enter:
                active.add(k)
            else:
                active.discard(k)
        yield a, b, [k for k in sequences if k in active]


def lanes(x, k, zones):
    route = []
    for a, b, owners in partition({z: residence(x, k, v) for z, v in zones.items()}):
        if not owners:
            continue
        if route and route[-1]["zone"] == owners[0] and route[-1]["end_s"] == a:
            route[-1]["end_s"] = b
        else:
            route.append({"zone": owners[0], "start_s": a, "end_s": b})
    return route


def density(x, k, size_m):
    size = finite(size_m, low=1e-6)
    cells = {}
    budget = 100000
    for i, (a, b) in enumerate(pairwise(x.path(k))):
        cuts = {0.0, 1.0}
        for left, right in [(a.x / size, b.x / size), (a.y / size, b.y / size)]:
            lower, upper = sorted((left, right))
            planes = range(math.floor(lower) + 1, math.ceil(upper))
            budget -= len(planes)
            if budget < 0:
                raise ValueError("grid budget exceeded")
            cuts.update((v - left) / (right - left) for v in planes)
        for u, v in pairwise(sorted(cuts)):
            p = a + (b - a) * ((u + v) / 2)
            cell = math.floor(p.x / size), math.floor(p.y / size)
            cells[cell] = cells.get(cell, 0) + (v - u) * (x.t[i + 1] - x.t[i])
    return cells


def overlap(x, zones):
    return [
        {"zone": name, "start_s": a, "end_s": b, "bodies": ids}
        for name, box in zones.items()
        for a, b, ids in partition({k: residence(x, k, box) for k in x.bodies})
        if len(ids) > 1
    ]


def custody(x, k, refs, margin_m):
    margin = finite(margin_m, low=0)
    if not refs or k in refs:
        raise ValueError("staging references required")
    paths = {r: x.path(r) for r in refs}
    history = []
    owner = None
    for i, p in enumerate(x.path(k)):
        d = {r: (track[i] - p).norm() for r, track in paths.items()}
        best = min(d, key=d.get)
        if owner is None or d[best] + margin < d[owner]:
            owner = best
            history.append({"frame": i, "owner": owner})
    return history


def shell(x, k, ref, box):
    x.body(k)
    x.body(ref)
    samples = [relative(a, b).position for a, b in zip(x.poses[k], x.poses[ref])]
    return sum(b - a for a, b in clip(samples, x.t, box)) / x.t[-1]


def deviation(x, k, axis, center, half, depth_m):
    depth = finite(depth_m, low=1e-9)
    spans = portal(x, k, axis, center, half)
    if not spans:
        return None
    c = V.read(center)
    sizes = list(half)
    sizes.insert(axis, depth)
    region = clip(
        x.path(k), x.t, [(c - V.read(sizes)).array(), (c + V.read(sizes)).array()]
    )
    candidates = []
    for a, b in region:
        if not any(a <= s["t_s"] <= b for s in spans):
            continue
        for i, (u, v) in x.intervals():
            if v < a or u > b:
                continue
            p, q = x.poses[k][i : i + 2]
            for t in (max(a, u), min(b, v)):
                at = p.position + (q.position - p.position) * ((t - u) / (v - u)) - c
                candidates.append(
                    (
                        max(
                            abs(r / sizes[n])
                            for n, r in enumerate(at.array())
                            if n != axis
                        ),
                        t,
                    )
                )
    return max(candidates, default=None)


def handover(x, a, b, box, tolerance):
    x.excluded(a, b)
    tol = finite(tolerance, low=0)
    speeds = [(p - q).norm() for p, q in zip(x.vel(a), x.vel(b))]
    eligible = [[s, t] for i, (s, t) in x.intervals() if max(speeds[i : i + 2]) <= tol]
    result = []
    for start, end, names in partition(
        {"a": residence(x, a, box), "b": residence(x, b, box), "speed": eligible}
    ):
        if len(names) != 3:
            continue
        if result and result[-1][1] == start:
            result[-1][1] = end
        else:
            result.append([start, end])
    return result


def queue(x, entry, exit_gate):
    actions = sorted(
        (r["t_s"], n, k)
        for k in x.bodies
        for n, g in enumerate((entry, exit_gate))
        for r in portal(x, k, **g)
        if r["direction"] > 0
    )
    active = {}
    overtakes = []
    anomalies = []
    for t, out, k in actions:
        if not out and k not in active:
            active[k] = t
        elif out and k in active:
            earlier = [
                other
                for other, clock in active.items()
                if clock < active[k] and (t, 1, other) not in actions
            ]
            if earlier:
                overtakes.append({"object": k, "passed": earlier, "t_s": t})
            del active[k]
        else:
            anomalies.append((t, k))
    return {"active": active, "overtakes": overtakes, "unpaired": anomalies}
