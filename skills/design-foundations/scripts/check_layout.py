#!/usr/bin/env python3
"""Measure declared visual relationships in one rendered coordinate system."""
import argparse
import json
import math
from pathlib import Path

EDGES = {"left": 0, "top": 1, "right": 2, "bottom": 3}


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def measure(spec):
    if not isinstance(spec, dict) or set(spec) != {"boxes", "checks"}:
        raise ValueError("Provide boxes and checks for a single view.")
    boxes, checks = spec["boxes"], spec["checks"]
    if not isinstance(boxes, dict) or not isinstance(checks, list) or not checks:
        raise ValueError("Expected a mapping of boxes and a nonempty list of checks.")
    for name, b in boxes.items():
        if (not isinstance(b, list) or len(b) != 4 or not all(map(number, b))
                or b[2] <= b[0] or b[3] <= b[1]):
            raise ValueError(f"Invalid bounds for {name}")
    results = []
    for check in checks:
        if not isinstance(check, list) or len(check) < 4:
            raise ValueError(f"Invalid check {check}")
        op, tol, *names = check
        if not isinstance(op, str) or not number(tol) or tol < 0:
            raise ValueError(f"Invalid operation or tolerance {check}")
        if any(not isinstance(n, str) or n not in boxes for n in names) or len(names) != len(set(names)):
            raise ValueError(f"Unknown or repeated box in {check}")
        rects = [boxes[n] for n in names]
        if op in EDGES:
            positions = [b[EDGES[op]] for b in rects]
            values = {"spread": max(positions) - min(positions)}
            ok = values["spread"] <= tol
        elif op == "separate" and len(names) == 2:
            a, b = rects
            dx, dy = (min(a[i+2], b[i+2]) - max(a[i], b[i]) for i in (0, 1))
            values = {"overlap": [max(dx, 0), max(dy, 0)]}
            ok = min(dx, dy) <= tol
        elif op in ("group-x", "group-y") and len(names) == 3:
            i = int(op == "group-y")
            a, b, c = rects
            inner, outer = b[i] - a[i+2], c[i] - b[i+2]
            values = {"inner": inner, "outer": outer}
            ok = 0 <= inner and outer > inner and outer - inner >= tol
        elif op in ("gaps-x", "gaps-y") and len(names) >= 3:
            i = int(op == "gaps-y")
            gaps = [b[i] - a[i+2] for a, b in zip(rects, rects[1:])]
            values = {"gaps": gaps}
            ok = min(gaps) >= 0 and max(gaps) - min(gaps) <= tol
        else:
            raise ValueError(f"Invalid operation or number of elements in {check}")
        results.append({"check": check, **values, "ok": ok})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    args = parser.parse_args()
    try:
        result = measure(json.loads(args.spec.read_text(encoding="utf-8")))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if all(item["ok"] for item in result) else 1)
