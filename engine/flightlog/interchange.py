"""Passive scene exports. No loaders, file operations or remote references."""

import math
import struct
from base64 import b64encode
from html import escape
from itertools import pairwise

from ..geometry3d import extent
from ..spatial3d import Vector3 as V
from ..spatial3d import finite
from .archive import aligned, relative, seek
from .odometry import EPS, angular, marker


def usd(x):
    """Animated local transforms in a metric Z-up stage with primitive geometry."""
    lines = [
        "#usda 1.0",
        "(",
        '    defaultPrim = "Review"',
        '    upAxis = "Z"',
        "    metersPerUnit = 1",
        "    startTimeCode = 0",
        f"    endTimeCode = {x.t[-1]}",
        "    timeCodesPerSecond = 1",
        ")",
        'def Xform "Review"',
        "{",
    ]

    def emit(k, indent):
        body = x.body(k)
        name = "part_" + k.encode().hex()
        lines.extend([f'{indent}def Xform "{name}"', indent + "{"])
        pad = indent + "    "
        parent = body.get("parent_id")
        poses = x.poses[k]
        if parent:
            poses = [relative(a, b) for a, b in zip(poses, x.poses[parent])]
        for op, values in [
            ("double3 xformOp:translate", [p.position.array() for p in poses]),
            ("quatd xformOp:orient", [p.orientation.array() for p in poses]),
        ]:
            lines.append(pad + op + ".timeSamples = {")
            lines.extend(f"{pad}    {t}: {tuple(v)}," for t, v in zip(x.t, values))
            lines.append(pad + "}")
        lines.append(
            pad
            + 'uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:orient"]'
        )
        g = body["geometry"]
        kind = {"sphere": "Sphere", "box": "Cube", "capsule": "Capsule"}[g["kind"]]
        lines.extend([pad + "def " + kind + ' "Shape"', pad + "{"])
        if kind == "Cube":
            lines.extend(
                [
                    pad + "    double size = 2",
                    pad
                    + "    double3 xformOp:scale = "
                    + str(tuple(g["half_extents_m"])),
                    pad + '    uniform token[] xformOpOrder = ["xformOp:scale"]',
                ]
            )
        else:
            lines.append(pad + "    double radius = " + str(g["radius_m"]))
            if kind == "Capsule":
                lines.extend(
                    [
                        pad + '    uniform token axis = "Z"',
                        pad + "    double height = " + str(2 * g["half_length_m"]),
                    ]
                )
        lines.append(pad + "}")
        for child, b in x.bodies.items():
            if b.get("parent_id") == k:
                emit(child, pad)
        lines.append(indent + "}")

    for k, b in x.bodies.items():
        if "parent_id" not in b:
            emit(k, "    ")
    return "\n".join(lines + ["}", ""])


def trail(x, k):
    v = [u.norm() for u in x.vel(k)]
    scale = max(v) or 1
    lines = [
        "ply",
        "format ascii 1.0",
        "element vertex " + str(len(v)),
        *["property double " + s for s in ("x", "y", "z", "speed")],
        "property uchar red",
        "property uchar green",
        "property uchar blue",
        "element edge " + str(len(v) - 1),
        "property int vertex1",
        "property int vertex2",
        "end_header",
    ]
    for p, s in zip(x.path(k), v):
        n = round(255 * s / scale)
        lines.append(" ".join(map(str, [*p.array(), s, n, 80, 255 - n])))
    lines.extend(f"{i} {i + 1}" for i, _ in x.intervals())
    return "\n".join(lines) + "\n"


def rail(x, k, eye, focus, tau_s):
    tau = finite(tau_s, low=1e-6)
    positions, targets = marker(x, k, eye), marker(x, k, focus)
    p, q = positions[0], targets[0]
    out = []
    for i, t in enumerate(x.t):
        if i:
            alpha = -math.expm1(-(t - x.t[i - 1]) / tau)
            p = p + (positions[i] - p) * alpha
            q = q + (targets[i] - q) * alpha
        if (p - q).norm() < EPS:
            raise ValueError("coincident eye and target")
        out.append({"t_s": t, "camera_m": p.array(), "target_m": q.array()})
    return out


def survey(x, k, source, ties):
    """Two pairs of point correspondences define translation and yaw."""

    def baseline(points):
        if len(points) != 2:
            raise ValueError("two points required")
        a, b = map(V.read, points)
        v = b - a
        if abs(v.z) > EPS or v.norm() < EPS:
            raise ValueError("horizontal, distinct ties required")
        return a, v.norm(), math.atan2(v.y, v.x)

    a, d, u = baseline(source)
    b, e, v = baseline(ties)
    if not math.isclose(d, e, abs_tol=EPS):
        raise ValueError("scale mismatch")
    c, s = math.cos(v - u), math.sin(v - u)
    return [
        (b + V(c * p.x - s * p.y, s * p.x + c * p.y, p.z)).array()
        for p in (p - a for p in x.path(k))
    ]


def to_gltf(x):
    raw = bytearray()
    views = []
    accessors = []

    def add(rows, kind):
        offset = len(raw)
        for row in rows:
            raw.extend(struct.pack("<" + "f" * len(row), *row))
        views.append(
            {"buffer": 0, "byteOffset": offset, "byteLength": len(raw) - offset}
        )
        item = {
            "bufferView": len(views) - 1,
            "componentType": 5126,
            "count": len(rows),
            "type": kind,
        }
        if kind == "SCALAR":
            times = [v for (v,) in struct.iter_unpack("<f", raw)]
            if any(a >= b for a, b in pairwise(times)):
                raise ValueError("clock not representable as float32")
            item.update(min=[times[0]], max=[times[-1]])
        accessors.append(item)
        return len(accessors) - 1

    clock = add([[t] for t in x.t], "SCALAR")
    h = math.sqrt(0.5)
    nodes = [
        {
            "name": "ENU",
            "rotation": [-h, 0, 0, h],
            "children": list(range(1, len(x.bodies) + 1)),
        }
    ]
    samplers = []
    channels = []
    for i, k in enumerate(x.bodies, 1):
        nodes.append({"name": k})
        for field, ref in [
            ("translation", add([v.array() for v in x.path(k)], "VEC3")),
            ("rotation", add([q[1:] + q[:1] for q in aligned(x, k)], "VEC4")),
        ]:
            channels.append(
                {"sampler": len(samplers), "target": {"node": i, "path": field}}
            )
            samplers.append({"input": clock, "output": ref, "interpolation": "LINEAR"})
    return {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": nodes,
        "animations": [{"channels": channels, "samplers": samplers}],
        "buffers": [
            {
                "byteLength": len(raw),
                "uri": "data:application/octet-stream;base64,"
                + b64encode(raw).decode("ascii"),
            }
        ],
        "bufferViews": views,
        "accessors": accessors,
    }


def plate(x, k):
    z = [p.z for p in x.path(k)]
    bottom = min(z)
    span = max(z) - bottom or 1
    pts = " ".join(
        f"{50 + 400 * t / x.t[-1]},{165 - 130 * (v - bottom) / span}"
        for t, v in zip(x.t, z)
    )
    alerts = []
    for e in x.run["events"]:
        if k in e["objects"]:
            u = 50 + 400 * e["t_s"] / x.t[-1]
            alerts.append(
                f'<path d="M {u} 35 V165" stroke="#ac421a"><title>{escape(e["kind"])} at {e["t_s"]} s</title></path>'
            )
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 205" role="img"><title>{escape(k)} elevation and events</title><rect width="500" height="205" fill="white"/><text x="12" y="20">Height {bottom:.4g} to {max(z):.4g} m</text><path d="M50 35 V165 H450" fill="none" stroke="black"/><polyline points="{pts}" stroke="#155763" fill="none"/>{"".join(alerts)}<text x="45" y="190">0</text><text x="405" y="190">{x.t[-1]:g} s</text></svg>'


def ink(x, k, stride=10):
    if type(stride) is not int or stride < 1:
        raise ValueError("positive stride")
    g = x.body(k)["geometry"]
    samples = x.poses[k]
    path = x.path(k)
    radius = max(extent(g, p).norm() for p in samples)
    low = min(p.x for p in path) - radius
    top = max(p.y for p in path) + radius
    span = max(
        max(p.x for p in path) + radius - low, top - min(p.y for p in path) + radius
    )
    scale = 400 / span
    bar = 10 ** math.floor(math.log10(span / 3))

    def xy(p):
        return 25 + (p.x - low) * scale, 25 + (top - p.y) * scale

    pts = " ".join(f"{u},{v}" for u, v in map(xy, path))
    marks = []
    for i in sorted({*range(0, len(samples), stride), len(samples) - 1}):
        p = samples[i]
        u, v = xy(p.position)
        e = extent(g, p)
        w, h = e.x * scale, e.y * scale
        d = p.orientation.rotate(V(radius * 0.7, 0, 0))
        marks.append(
            f'<rect x="{u - w}" y="{v - h}" width="{2 * w}" height="{2 * h}" stroke="#277484" fill="none"/><path stroke="#af4914" d="M{u} {v} l{d.x * scale} {-d.y * scale}"/>'
        )
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 450 475" role="img"><title>{escape(k)} plan, bounding rectangles and local X axes</title><rect width="450" height="475" fill="white"/><polyline points="{pts}" stroke="#173448" fill="none"/>{"".join(marks)}<path d="M25 443 h{bar * scale}" stroke="black"/><text x="25" y="463">{bar:g} m</text></svg>'


def interpolate(x, k, t):
    b = seek(x, t)
    p = x.poses[k][b["left"]].position
    q = x.poses[k][b["right"]].position
    return (
        p if not b["age_s"] else p + (q - p) * (b["age_s"] / (b["age_s"] + b["lead_s"]))
    )


def cloud(x):
    witnesses = []
    for e in x.run["events"]:
        a, b = e["objects"]
        t = e["t_s"]
        g, h = [x.body(k)["geometry"] for k in (a, b)]
        if e["kind"] != "CONTACT" or g["kind"] != "sphere" or h["kind"] != "sphere":
            continue
        p, q = interpolate(x, a, t), interpolate(x, b, t)
        delta = q - p
        if delta.norm() < EPS:
            continue
        n = delta * (1 / delta.norm())
        for k, v in [(a, p + n * g["radius_m"]), (b, q - n * h["radius_m"])]:
            witnesses.append(
                {"body": k, "pair": [a, b], "t_s": t, "surface_m": v.array()}
            )
    return witnesses


def frameset(x, k, parent):
    if k in x.chain(parent):
        raise ValueError("cyclic mount")
    x.body(k)
    poses = [relative(p, q) for p, q in zip(x.poses[k], x.poses[parent])]
    fixed = all(
        (p.position - poses[0].position).norm() < EPS
        and angular(p.orientation, poses[0].orientation) < EPS
        for p in poses
    )
    return {
        "static": fixed,
        "parent": parent,
        "samples": [dict(t_s=t, **p.document()) for t, p in zip(x.t, poses)],
    }


def track_join(x, k, anchors, measurements):
    x.body(k)
    if len(anchors) != 2:
        raise ValueError("clock anchors")
    (s, a), (t, b) = [tuple(map(finite, p)) for p in anchors]
    if t <= s or b <= a:
        raise ValueError("clock must increase")
    result = []
    for stamp, position in measurements:
        clock = a + (finite(stamp) - s) * (b - a) / (t - s)
        error = V.read(position) - interpolate(x, k, clock)
        result.append(
            {"t_s": clock, "residual_m": error.array(), "distance_m": error.norm()}
        )
    return result
