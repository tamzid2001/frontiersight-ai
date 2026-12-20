"""Response shared by HTTP, MCP and generated OpenAPI."""

from ..world3d_schema import IDENTITY, num, obj


def record(**fields):
    return obj(fields, list(fields))


REVIEW = record(
    source_digest={"type": "string", "pattern": "^[a-f0-9]{64}$"},
    object_id=IDENTITY,
    simulation_only={"const": True},
    travel_m=num(0, 1e9),
    rise_m=num(0, 1e9),
    net_m=num(-1e9, 1e9),
    rotation_rad=num(0, 1e5),
    carrier_elevation_m=num(-1e9, 1e9),
    joints={
        "type": "array",
        "maxItems": 16,
        "items": record(joint=IDENTITY, elevation_m=num(-1e9, 1e9)),
    },
    cues={
        "type": "array",
        "maxItems": 1000,
        "items": record(
            label={"type": "string", "maxLength": 1500, "minLength": 1},
            t_s=num(0, 30),
            frame={"type": "integer", "minimum": 0, "maximum": 600},
            sample_s=num(0, 30),
        ),
    },
    summary={"type": "string", "minLength": 1, "maxLength": 1000000},
)
