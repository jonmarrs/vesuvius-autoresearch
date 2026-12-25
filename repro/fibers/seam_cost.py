"""Rebuild the matched cost table for finding 140, addendum 10 (stdlib only)."""

import hashlib
import json
from decimal import Decimal
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "reports/afv_generator_join_line.json"
SHA256 = "e0ed2abd846b872bbc9a606aced924b2786578fce023a7abc7e1153c5c6124a1"


def cost(seconds: Decimal, gain: int) -> str:
    return f"{seconds / gain:.2f}" if gain > 0 else "undefined"


def summary(cubes: list[dict]) -> str:
    def total(arm, field):
        return sum(c["rows"][arm]["crossings"][field] for c in cubes)

    times = [sum(c["seconds"][arm] for c in cubes) for arm in ("main", "line")]
    whole = [total(arm, "whole") for arm in ("main", "line")]
    lost = [total(arm, "lost") for arm in ("main", "line")]
    switches = [
        sum(c["rows"][arm]["switches"] for c in cubes) for arm in ("main", "line")
    ]
    extra, gain = times[1] - times[0], whole[1] - whole[0]
    improved = no_more_switches = 0
    ratios = []
    for cube in cubes:
        main, line = cube["rows"]["main"], cube["rows"]["line"]
        delta = line["crossings"]["whole"] - main["crossings"]["whole"]
        if delta > 0:
            improved += 1
            no_more_switches += line["switches"] <= main["switches"]
        if gain > delta:
            omitted = cube["seconds"]["line"] - cube["seconds"]["main"]
            ratios.append((extra - omitted) / (gain - delta))
    span = f"{min(ratios):.2f}–{max(ratios):.2f}" if ratios else "—"
    pairs = " | ".join(f"{a} → {b}" for a, b in (times, whole, lost, switches))
    return (
        f"{pairs} | {improved}/{len(cubes)} | {no_more_switches}/{len(cubes)} | "
        f"{cost(extra, gain)} | {span} | {len(cubes) - len(ratios)}"
    )


def table() -> str:
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("expected the registered addendum 10 record")
    data = json.loads(raw, parse_float=Decimal)
    if data["problems"] or data["missing"]:
        raise ValueError("incomplete study")
    lines = [
        "| Scrolls, size | Seconds | Whole | Lost | Switches | More whole | Also no more switches | s/net gain | Drop one (s) | Undefined drops |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for group, label, size, count in (
        ("scroll3", "3", 512, 8),
        ("confirm", "1 and 5", 512, 4),
        ("confirm", "1 and 5", 256, 6),
    ):
        cubes = [c for c in data["cubes"][group].values() if c["size"] == size]
        if len(cubes) != count:
            raise ValueError(f"unexpected cube count for {group} at {size}")
        for c in cubes:
            if not c["reproduced"] or not c["checks"]["line"]["main_identical"]:
                raise ValueError(f"unmatched baseline in {c['cube']}")
            main, line = c["rows"]["main"], c["rows"]["line"]
            if sum(main["crossings"].values()) != sum(line["crossings"].values()):
                raise ValueError(f"crossing count changed in {c['cube']}")
            if min(c["seconds"]["main"], c["seconds"]["line"]) <= 0:
                raise ValueError(f"invalid timing in {c['cube']}")
        lines.append(f"| {label}, {size}³ | {summary(cubes)} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(table())
