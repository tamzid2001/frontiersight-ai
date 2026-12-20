"""Discrete motion measurements from recorded SI poses."""

import math
from bisect import bisect_left, bisect_right
from itertools import accumulate, pairwise

from ..spatial3d import Vector3 as V
from ..spatial3d import finite

EPS = 1e-10


def angular(a, b):
    q = b.compose(a.inverse())
    return 2 * math.atan2(math.hypot(q.x, q.y, q.z), abs(q.w))


def marker(x, k, offset):
    x.body(k)
    v = V.read(offset)
    return [p.position + p.orientation.rotate(v) for p in x.poses[k]]


def travel(points):
    return list(accumulate(((b - a).norm() for a, b in pairwise(points)), initial=0.0))


def distance(x, k, at_m=None):
    points = x.path(k)
    d = travel(points)
    result = {"m": d, "total_m": d[-1]}
    if at_m is not None:
        at = finite(at_m, low=0, high=d[-1])
        j = bisect_left(d, at)
        if d[j] == at:
            first, last = x.t[j], x.t[bisect_right(d, at) - 1]
            v = points[j]
        else:
            u = (at - d[j - 1]) / (d[j] - d[j - 1])
            first = last = x.t[j - 1] + u * (x.t[j] - x.t[j - 1])
            v = points[j - 1] + (points[j] - points[j - 1]) * u
        result.update(begin_s=first, end_s=last, position_m=v.array())
    return result


def vertical(x, k, deadband=0.0):
    dz = finite(deadband, low=0)
    z = [p.z for p in x.path(k)]
    pivots = [0]
    sign = 0
    for i, h in enumerate(z[1:], 1):
        delta = h - z[pivots[-1]]
        if sign * delta > 0:
            pivots[-1] = i
        elif abs(delta) > dz:
            sign = 1 if delta > 0 else -1
            pivots.append(i)
    steps = [z[j] - z[i] for i, j in pairwise(pivots)]
    return {
        "pivots": pivots,
        "rise_m": sum(max(0, d) for d in steps),
        "descent_m": sum(max(0, -d) for d in steps),
        "net_m": z[-1] - z[0],
    }


def turn(x, k):
    x.body(k)
    pivot = []
    angles = []
    for i, (a, b) in enumerate(pairwise(x.poses[k])):
        theta = angular(a.orientation, b.orientation)
        angles.append(theta)
        if theta > EPS and (b.position - a.position).norm() < EPS:
            pivot.append(i)
    return {"total_rad": math.fsum(angles), "pivot_intervals": pivot}


def magnification(x, k, offset):
    center = distance(x, k)["total_m"]
    length = travel(marker(x, k, offset))[-1]
    return {
        "marker_m": length,
        "extra_m": length - center,
        "ratio": length / center if center else None,
    }


def screw(x, k, i):
    x.body(k)
    if type(i) is not int or not 0 <= i < len(x.t) - 1:
        raise ValueError("interval index")
    a, b = x.poses[k][i : i + 2]
    q = b.orientation.compose(a.orientation.inverse())
    v = V(q.x, q.y, q.z)
    n = v.norm()
    if n < EPS:
        return None
    axis = v * ((-1 if q.w < 0 else 1) / n)
    shift = b.position - q.rotate(a.position)
    advance = shift.dot(axis)
    normal = shift - axis * advance
    origin = (normal + axis.cross(normal) * (abs(q.w) / n)) * 0.5
    return {
        "axis": axis.array(),
        "point_m": origin.array(),
        "advance_m": advance,
        "angle_rad": 2 * math.atan2(n, abs(q.w)),
    }


def winding(x, k, xy):
    if not isinstance(xy, (list, tuple)) or len(xy) != 2:
        raise ValueError("floor landmark")
    cx, cy = map(finite, xy)
    delta = 0.0
    for a, b in pairwise(x.path(k)):
        u, v = V(a.x - cx, a.y - cy), V(b.x - cx, b.y - cy)
        area = u.cross(v).z
        dot = u.dot(v)
        if min(u.norm(), v.norm()) < EPS or (
            dot <= 0 and abs(area) < EPS * u.norm() * v.norm()
        ):
            return {"undefined": True, "turns": None}
        delta += math.atan2(area, dot)
    return {"undefined": False, "turns": delta / math.tau}


def ribbon(x, k, a, b):
    points = list(zip(marker(x, k, a), marker(x, k, b)))
    return 0.5 * math.fsum(
        (v - u).cross(z - u).norm() + (z - u).cross(w - u).norm()
        for (u, v), (w, z) in pairwise(points)
    )


def roughness(x, k):
    segments = [
        (i, b - a)
        for i, (a, b) in enumerate(pairwise(x.path(k)))
        if (b - a).norm() > EPS
    ]
    corners = []
    for (i, a), (j, b) in pairwise(segments):
        theta = math.atan2(a.cross(b).norm(), a.dot(b))
        if theta > EPS:
            corners.append(
                {"frame": j, "bend_rad": theta, "held_s": x.t[j] - x.t[i + 1]}
            )
    return {"total_rad": sum(d["bend_rad"] for d in corners), "corners": corners}


def apex(x, k):
    z = [p.z for p in x.path(k)]
    i = max(range(len(z)), key=z.__getitem__)
    sampled = {"t_s": x.t[i], "z_m": z[i], "frames": [i]}
    if i == 0 or i == len(z) - 1 or z[i] in {z[i - 1], z[i + 1]}:
        return sampled
    left = x.t[i] - x.t[i - 1]
    right = x.t[i + 1] - x.t[i]
    dl = (z[i] - z[i - 1]) / left
    dr = (z[i + 1] - z[i]) / right
    a = (dr - dl) / (left + right)
    b = dl + a * left
    dt = -b / (2 * a)
    return {
        "t_s": x.t[i] + dt,
        "z_m": z[i] + dt * (b + a * dt),
        "frames": [i - 1, i, i + 1],
    }


def excursion(x, k, radius_m):
    r = finite(radius_m, low=0)
    p = x.path(k)
    start = None
    best = None
    for i, v in enumerate(p):
        if (v - p[0]).norm() > r:
            if start is None:
                start = i - 1
        elif start is not None:
            span = x.t[i] - x.t[start]
            if best is None or span > best["duration_s"]:
                best = {"frames": [start, i], "duration_s": span}
            start = None
    return best
