"""Collect attempt 3 of PROTOCOL.md (run/) into one record: each step's exit, time and last error line, the after
run's completed stages, the shells written, and the post-hoc comparisons (posthoc/, outside the protocol).

usage: python -I record_result.py RUN_DIR POSTHOC_DIR OUT.json
"""

import json
import re
import sys
import urllib.request
from pathlib import Path


BUCKET = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com"
# villa's published lasagna manifests of three scrolls that are not First Letters-eligible (anonymous HTTPS GET)
MANIFESTS = (
    "PHerc0211/representations/predictions/lasagna/20250821151803-lasagna-20260419180421/PHerc0211.lasagna.json",
    "PHerc0343/representations/predictions/lasagna/20250521140437-lasagna-20260419180421/PHerc0343.lasagna.json",
    "PHercParis4/representations/predictions/lasagna/20260411134726-lasagna-20260419180421-L2/"
    "PHercParis4-20260411134726-las-sd2-5b17ff6c.lasagna.json",
)


def manifest_channels(key: str) -> dict:
    with urllib.request.urlopen(f"{BUCKET}/{key}", timeout=60) as fh:
        d = json.load(fh)
    channels = sorted(c for g in d.get("groups", {}).values() for c in g.get("channels", []))
    return {"version": d.get("version"), "channels": channels, "has_init_shell_dir": "init_shell_dir" in d}


def last_error(log: str) -> str | None:
    lines = [ln.strip() for ln in log.splitlines() if re.match(r"^\s*\w*(Error|Exception)\b.*:", ln)]
    return lines[-1] if lines else None


def main(run: str, posthoc: str, out: str) -> None:
    r, p = Path(run), Path(posthoc)
    steps = {}
    for name in ("shells", "before", "after"):
        rec = json.loads((r / "logs" / f"{name}.json").read_text())
        log = (r / "logs" / f"{name}.log").read_text()
        rec["last_error"] = last_error(log)
        rec["stages_completed"] = [
            {"stage": m.group(1), "name": m.group(2), "seconds": float(m.group(3))}
            for m in re.finditer(r"\[optimizer\] (stage\d+) '([^']+)' complete in ([0-9.]+)s", log)
        ]
        rec["command"] = next((ln.split('"')[1] for ln in log.splitlines() if "Command being timed" in ln), None)
        steps[name] = rec
    seed_line = re.search(r"shell-dir-crop selected (\S+): .*?dist=([0-9.]+)", (r / "logs/after.log").read_text())
    record = {
        "protocol": "PROTOCOL.md (written before any fit; amendment 1 before any fit)",
        "attempt": 3,
        "villa_before": "578541278d2c9c50145eac49f2dcd7dce21536f8",
        "villa_after": "801e4cc82219847d8b44e7860317e9594b74e9c9",
        "data": "PHerc0211 lasagna 20250821151803-lasagna-20260419180421 (nx, ny, grad_mag; z 7650-9150 + margin), "
        "umbilicus 20260808112626",
        "seed": [3139, 4020, 8499],
        "steps": steps,
        "shells_written": sorted(x.name for x in (r / "shells").glob("shell_*.tifxyz")),
        "after_crop": {"shell": seed_line.group(1), "seed_distance_vx": float(seed_line.group(2))} if seed_line else None,
        "after_snapshots": sorted(x.name for x in (r / "after" / "model_snapshots").glob("*.pt")),
        "after_tifxyz_written": any((r / "after").rglob("x.tif")),
        "published_lasagna_manifests": {key: manifest_channels(key) for key in MANIFESTS},
        "post_hoc_outside_protocol": {
            name: json.loads((p / f"compare_{name}.json").read_text())
            for name in ("stage0_000000", "stage1_001000")
            if (p / f"compare_{name}.json").exists()
        },
    }
    with open(out, "w") as fh:
        json.dump(record, fh, indent=2)
        fh.write("\n")
    print(json.dumps({k: record[k] for k in ("shells_written", "after_crop", "after_tifxyz_written")}, indent=1))
    for name, s in steps.items():
        print(name, s["exit"], s["seconds"], s["last_error"], [x["name"] for x in s["stages_completed"]])


if __name__ == "__main__":
    main(*sys.argv[1:])
