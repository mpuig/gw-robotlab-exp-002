"""Synthetic EXP-002 observations. See SENSORS.md for the measurement contract."""

import math
from random import Random


def sample(
    tool: str, view: str, seed: int, index: int, xyz_m: tuple[float, float, float]
) -> dict:
    """Sample the part center using this tool's zero-based call index."""
    if tool not in ("observe", "check_bin") or view not in ("clear", "partial"):
        raise ValueError("unknown tool or view")
    if type(seed) is not int or type(index) is not int or index < 0:
        raise ValueError("expected an integer seed and nonnegative integer index")
    if len(xyz_m) != 3 or not all(math.isfinite(v) for v in xyz_m):
        raise ValueError("expected three finite coordinates in meters")

    # The phase is fixed across calls; noise is specific to one tool and index.
    stream = f"exp002:{tool}:{seed}"
    occluded = view == "partial" and index % 2 == Random(f"{stream}:phase").randrange(2)
    rng = Random(f"{stream}:noise:{index}")
    x, y, z = (round(v * 1000 + rng.uniform(-2, 2)) for v in xyz_m)

    if tool == "observe":
        xmin, xmax = -100, 60
        ymin, ymax = -200, 0
        in_area = xmin <= x <= xmax and ymin <= y <= ymax
        return {
            "pickup_area_mm": {"x": [xmin, xmax], "y": [ymin, ymax]},
            "occluded": occluded,
            "part_xy_mm": [x, y] if in_area and not occluded else None,
        }

    # XML interior site, in world millimeters. This is not a delivery verdict.
    inside = -60 <= x <= 60 and 70 <= y <= 170 and 5 <= z <= 65
    return {"occluded": occluded, "occupied": None if occluded else inside}
