"""Model-aware signal checks. No inferred hardware telemetry."""

import cmath
import math
from itertools import pairwise

from ..geometry3d import extent
from ..spatial3d import Vector3 as V
from ..spatial3d import finite
from ..trajectory3d import at
from ..world3d import _advance
from .archive import channels
from .encounters import spans
from .odometry import EPS, angular, marker


def drive(body):
    p = body["physics"]
    a = V.read(body.get("acceleration_mps2", [0] * 3))
    if p["motion_model"] in ("ballistic", "ground_air_hybrid"):
        a = (
            a
            + V.read(p.get("thrust_n", [0] * 3)) * (1 / p["mass_kg"])
            - V(0, 0, p["gravity_mps2"])
        )
    return a


def free(x, k):
    b = x.body(k)
    if (
        b.get("parent_id")
        or "waypoints" in b
        or b["physics"]["motion_model"] == "static"
    ):
        raise ValueError("free body required")
    return b


def derivative(x, k):
    body = x.body(k)
    profile = body["physics"]
    v = x.vel(k)
    out = []
    for i, (s, t) in x.intervals():
        p, q = x.poses[k][i : i + 2]
        if body.get("parent_id"):
            pos = p.position + v[i + 1] * (t - s)
            vel = (q.position - p.position) * (1 / (t - s))
        elif "waypoints" in body:
            pos, vel, _ = at(body["waypoints"], t)
        elif profile["motion_model"] == "static":
            pos, vel = p.position, V()
        else:
            a = drive(body) - v[i] * profile.get("linear_drag_per_s", 0)
            pos, vel, _ = _advance(p.position, v[i], a, t - s, profile)
            model = profile["motion_model"]
            floor = extent(body["geometry"], q).z
            if model == "ground" or (model == "ground_air_hybrid" and pos.z < floor):
                pos = V(pos.x, pos.y, floor)
                vel = V(vel.x, vel.y, 0)
        out.append(
            {
                "position_error_m": (pos - q.position).norm(),
                "velocity_error_mps": (vel - v[i + 1]).norm(),
            }
        )
    return out


def spin(x, k):
    w = V.read(x.body(k).get("angular_velocity_radps", [0] * 3))
    return [
        angular(
            x.poses[k][i].orientation.advance(w, b - a), x.poses[k][i + 1].orientation
        )
        for i, (a, b) in x.intervals()
    ]


def cap(x, k):
    body = free(x, k)
    p = body["physics"]
    v = x.vel(k)
    out = []
    for i, (a, b) in x.intervals():
        acc = drive(body) - v[i] * p.get("linear_drag_per_s", 0)
        _, limited, hit = _advance(V(), v[i], acc, b - a, p)
        if hit:
            out.append(
                {
                    "interval": i,
                    "suppressed_mps": (v[i] + acc * (b - a) - limited).array(),
                }
            )
    return out


def grounding(x, k, noise=1e-8):
    x.body(k)
    band = finite(noise, low=0)
    heights = [r["ground_clearance_m"] for r in x.rows[k]]
    return [
        {
            "frames": [i, j],
            "status": v,
            "duration_s": x.t[j] - x.t[i],
            "return": i > 0 and v == "ground" and heights[i - 1] > band,
        }
        for i, j, v in spans(
            ["air" if h > band else "below" if h < -band else "ground" for h in heights]
        )
    ]


def drag(x, k):
    b = free(x, k)
    speed = x.vel(k)
    bad = {r["interval"] for r in cap(x, k)}
    num = den = 0.0
    supported = []
    for i, (s, t) in x.intervals():
        if i in bad:
            continue
        u = speed[i]
        delta = drive(b) - (speed[i + 1] - u) * (1 / (t - s))
        if (
            b["physics"]["motion_model"] in ("ground", "ground_air_hybrid")
            and x.rows[k][i + 1]["ground_clearance_m"] < EPS
        ):
            u = V(u.x, u.y, 0)
            delta = V(delta.x, delta.y, 0)
        if u.norm() < EPS:
            continue
        num += u.dot(delta)
        den += u.dot(u)
        supported.append(i)
    return {"estimated_per_s": num / den if den else None, "intervals": supported}


def propulsion(x, k):
    p = free(x, k)["physics"]
    if p["motion_model"] not in ("ballistic", "ground_air_hybrid"):
        raise ValueError("thrust model required")
    air = sum(s["duration_s"] for s in grounding(x, k) if s["status"] == "air")
    return {
        "supported_air_s": air,
        "impulse_Ns": (V.read(p.get("thrust_n", [0] * 3)) * air).array(),
    }


def bandwidth(x, k):
    speed = V.read(x.body(k).get("angular_velocity_radps", [0] * 3)).norm()
    return {
        "max_step_s_exclusive": math.pi / speed if speed else None,
        "ambiguous": [i for i, (a, b) in x.intervals() if (b - a) * speed >= math.pi],
    }


def strobe(x, k, offset, start, end):
    a = finite(start, low=0, high=x.t[-1])
    b = finite(end, low=a, high=x.t[-1])
    if a == b:
        raise ValueError("positive exposure required")
    path = marker(x, k, offset)
    mean = V()
    second = 0.0
    for i, (s, t) in x.intervals():
        left, right = max(s, a), min(t, b)
        if right <= left:
            continue
        u, v = [
            path[i] + (path[i + 1] - path[i]) * ((r - s) / (t - s))
            for r in (left, right)
        ]
        # Shift near the origin before accumulating the second moment.
        u = u - path[0]
        v = v - path[0]
        weight = (right - left) / (b - a)
        mean = mean + (u + v) * (0.5 * weight)
        second += weight * (u.dot(u) + v.dot(v) + u.dot(v)) / 3
    return {
        "centroid_m": (mean + path[0]).array(),
        "rms_m": math.sqrt(max(0, second - mean.dot(mean))),
    }


def spectrum(x, k, hz):
    omega = math.tau * finite(hz, low=0)
    total = [0j] * 3
    for (a, b), (u, v) in zip(pairwise(x.t), pairwise(x.path(k))):
        half = omega * (b - a) * 0.5
        coefficient = cmath.exp(-0.5j * omega * (a + b)) * (
            math.sin(half) / half if half else 1
        )
        for j, d in enumerate((v - u).array()):
            total[j] += coefficient * d
    return [abs(c) / x.t[-1] for c in total]


def tangent(x, k):
    result = []
    for v, r in zip(x.vel(k), channels(x, k)["acceleration_mps2"]):
        if r is None or v.norm() < EPS:
            result.append(None)
            continue
        a = V.read(r)
        result.append(
            {
                "speed_rate_mps2": a.dot(v) / v.norm(),
                "normal_mps2": a.cross(v).norm() / v.norm(),
            }
        )
    return result
