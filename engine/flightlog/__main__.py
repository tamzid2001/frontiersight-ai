"""Print a review for a v2 scene, v2 run or v1 workbench export."""

import argparse
import json
from pathlib import Path

from .. import world3d as world
from . import archive, report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("object_id")
    parser.add_argument(
        "--exhibit", action="store_true", help="emit self-contained HTML to stdout"
    )
    args = parser.parse_args(argv)
    try:
        with args.input.open("rb") as f:
            payload = f.read(8 * 1024 * 1024 + 1)
        if len(payload) > 8 * 1024 * 1024:
            raise ValueError("input exceeds eight MiB")
        value = json.loads(payload)
        if not isinstance(value, dict):
            raise ValueError("object required")
        if value.get("schema_version") == 1:
            x = archive.unpack(value)["trace"]
            if value.get("comparison") and report.conflicts(
                value["comparison"]["result"]
            ):
                raise ValueError("comparison mismatch")
        elif "frames" in value:
            x = archive.index(value)
        else:
            x = archive.index(world.simulate(value))
        audit = archive.integrity(x)
        if audit["first_changed_frame"] is not None or audit["changed_fields"]:
            raise ValueError("replay mismatch")
        if not audit["digest_matches"]:
            raise ValueError("source digest mismatch")
        if args.exhibit:
            print(report.capsule(x, args.object_id))
        else:
            print(
                json.dumps(report.review(x, args.object_id), indent=2, allow_nan=False)
            )
    except (
        OSError,
        TypeError,
        ValueError,
        KeyError,
        RecursionError,
        OverflowError,
    ) as error:
        parser.error(
            "invalid or inconsistent motion evidence (" + type(error).__name__ + ")"
        )


if __name__ == "__main__":
    main()
