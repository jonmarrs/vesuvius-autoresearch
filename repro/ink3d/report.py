"""Finding 143's record: numbers only, assembled from the pilot's outputs under $INK3D.

usage: python repro/ink3d/report.py INK3D_DIR OUT.json

Reads what run_pilot.sh wrote (boxes, label summaries, teacher timings, chunk plans and fetch records, smoke runs,
budget, training log and GPU samples, benchmark scores, held-out agreement, the pilot log) and the stos harness
score, and applies the registered verdict (docs/preregistration/2026-12-06_ink3d_v3_student.md). Nothing here reads
a teacher map, a label point or a prediction; the record carries counts, scores and times. Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REGISTRATION = "docs/preregistration/2026-12-06_ink3d_v3_student.md"
REGISTERED_AT = "feff7e31"
AMENDMENT_1 = "c51c0415"
KILL_LINE = 0.65
STOS_REGISTERED = 0.550
SCAN = "9.366um"
AT_POINT = f"{SCAN} at point"
BAND_MAX = f"{SCAN} band max"


def verdict(student_at_point: float) -> str:
    """The registered verdict on the mean over the three segments of AUC at the mesh point (9.366 um scan)."""
    return "STUDENT_CLEARS" if student_at_point >= KILL_LINE else "STUDENT_BELOW"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def bench_summary(bench: dict) -> dict:
    segs = {
        name: {
            "points": s["points"],
            "ink_fraction": round(s["ink_fraction"], 4),
            "at_point": round(s[AT_POINT], 4),
            "band_max": round(s[BAND_MAX], 4),
            "per_offset": {k: round(v, 4) for k, v in s["per_offset"][SCAN].items()},
        }
        for name, s in bench["segments"].items()
    }
    return {
        "checkpoint_sha256": bench["checkpoint"]["sha256"],
        "weights": bench["checkpoint"]["weights"],
        "mean_at_point": round(bench["mean_over_segments"][AT_POINT], 4),
        "mean_band_max": round(bench["mean_over_segments"][BAND_MAX], 4),
        "segments": segs,
    }


def loss_curve(log: list[dict], every: int = 1000) -> list[dict]:
    keep = [
        r for r in log if r["update"] % every == 0 or r["update"] == log[-1]["update"]
    ]
    return [
        {
            "update": r["update"],
            "loss": round(r["loss"], 4),
            "lr": r["lr"],
            "seconds": r["seconds"],
        }
        for r in keep
    ]


def gpu_peaks(tsv: Path) -> dict:
    rows = [line.split("\t") for line in tsv.read_text().splitlines() if line.strip()]
    return {
        "samples": len(rows),
        "own_peak_mib": max((int(r[1]) for r in rows), default=0),
        "others_peak_mib": max((int(r[2]) for r in rows), default=0),
    }


def pilot_events(log_text: str) -> dict:
    """Every launch's steps, and the loop pause and full training run, from the whole pilot log.

    A launch starts at each "STEP boxes". The pause, the end and the training run are each taken as their last
    occurrence in the whole log, so a relaunch that skips finished steps does not drop them.
    """
    starts = [m.start() for m in re.finditer(r"^STEP boxes ", log_text, re.M)] or [0]
    launches = []
    for a, b in zip(starts, starts[1:] + [len(log_text)], strict=True):
        text = log_text[a:b]
        launch: dict[str, object] = {}
        for m in re.finditer(r"^STEP (\w+) (\S+)$", text, re.M):
            launch.setdefault(f"step_{m.group(1)}", m.group(2))
        launch["teacher_exits"] = [
            {"rc": int(m.group(1)), "seconds": int(m.group(2))}
            for m in re.finditer(r"^TEACHER_EXIT (\d+) (\d+)s", text, re.M)
        ]
        launch["failed"] = re.findall(r"^FAILED (.*?) \S+$", text, re.M)
        launches.append(launch)
    ev: dict[str, object] = {"launches": launches}
    for key in ("LOOP_PAUSED", "LOOP_PAUSE_LIFTED", "PILOT_DONE"):
        found = re.findall(rf"^{key} (\S+)", log_text, re.M)
        if found:
            ev[key.lower()] = found[-1]
    runs = re.findall(
        r"^TRAIN_START \S+ mode=full .*$\n(?:.*\n)*?^TRAIN_EXIT (\d+) (\d+)s",
        log_text,
        re.M,
    )
    if runs:
        ev["train_exit"], ev["train_seconds"] = (int(v) for v in runs[-1])
    return ev


def teacher_summary(teacher: Path) -> dict:
    timings = [
        line.split("\t")
        for line in (teacher / "logs" / "timings.tsv").read_text().splitlines()
        if line.strip()
    ]
    oom = teacher / "logs" / "oom.log"
    retries: dict[str, int] = {}
    if oom.exists():
        for line in oom.read_text().splitlines():
            w = line.split(":", 1)[0]
            retries[w] = retries.get(w, 0) + 1
    # timings.tsv times each winding from before its retry loop: wall time, including the out-of-memory waits.
    return {
        "windings": len(timings),
        "maps_written": len(list(teacher.glob("*__reader_v3_reverse.tif"))),
        "wall_seconds_summed": sum(int(t[1]) for t in timings),
        "slowest_wall_seconds": max(int(t[1]) for t in timings),
        "out_of_memory_retries": retries,
    }


def build(ink3d: Path) -> dict:
    p = ink3d / "pilot"
    budget = json.loads((p / "budget.json").read_text())
    u = budget["updates"]
    ckpt = p / "run" / f"checkpoint-{u}.pt"
    student_bench = json.loads((p / "student_9366.json").read_text())
    # The verdict reads the benchmark's own mean; the rounded copy is for display.
    raw_at_point = float(student_bench["mean_over_segments"][AT_POINT])
    student = bench_summary(student_bench)
    stos = bench_summary(json.loads((ink3d / "bench" / "stos_9366.json").read_text()))
    log = [
        json.loads(line)
        for line in (p / "run" / "log.jsonl").read_text().splitlines()
        if line.strip()
    ]
    fetch = json.loads(
        (ink3d / "volumes" / "PHerc0125_9.362um.zarr" / "fetch_record.json").read_text()
    )
    smokes = {}
    for d in sorted(p.glob("smoke_b*")):
        if (d / "smoke.json").exists():
            s = json.loads((d / "smoke.json").read_text())
            smokes[d.name] = {k: v for k, v in s.items() if k != "log"}
    labels = {}
    for part in ("train", "heldout"):
        s = json.loads((p / f"labels_{part}.json").read_text())
        labels[part] = {
            k: s[k] for k in ("points", "per_box", "ink_ge_0.5", "ink_mean")
        }
        labels[part]["windings"] = len(s["per_winding"])
    at_point = student["mean_at_point"]
    return {
        "finding": 143,
        "registration": REGISTRATION,
        "registered_at": REGISTERED_AT,
        "amendment_1": AMENDMENT_1,
        "verdict": verdict(raw_at_point),
        "kill_line": KILL_LINE,
        "student_mean_at_point": at_point,
        "student_mean_at_point_unrounded": raw_at_point,
        "stos_mean_at_point": stos["mean_at_point"],
        "student_minus_stos_at_point": round(at_point - stos["mean_at_point"], 4),
        "student_at_or_below_stos_registered": raw_at_point <= STOS_REGISTERED,
        "student": {
            **student,
            "checkpoint": f"pilot/run/checkpoint-{u}.pt",
            "file_sha256": sha256(ckpt),
        },
        "stos": stos,
        "heldout_agreement": {
            "student": {
                k: v
                for k, v in json.loads((p / "agree_student.json").read_text()).items()
                if k != "checkpoint"
            },
            "stos": {
                k: v
                for k, v in json.loads((p / "agree_stos.json").read_text()).items()
                if k != "checkpoint"
            },
        },
        "boxes": {
            "all": json.loads((p / "boxes.json").read_text()),
            "train": 5,
            "heldout": 1,
        },
        "teacher": teacher_summary(p / "teacher"),
        "labels": labels,
        "ct": {
            "plan_train_chunks": len(json.loads((p / "plan_train.json").read_text())),
            "plan_heldout_chunks": len(
                json.loads((p / "plan_heldout.json").read_text())
            ),
            # Every fetch into the local copy, in order: the geometry check's chunks, then the plans.
            "fetch": [
                {k: v for k, v in r.items() if k not in ("url", "absent_keys")}
                for r in fetch
            ],
        },
        "smoke": smokes,
        "budget": {k: v for k, v in budget.items() if k != "smoke"},
        "training": {
            "settings": json.loads((p / "run" / "settings.json").read_text()),
            "updates_logged": log[-1]["update"],
            "loss_curve": loss_curve(log),
            "gpu": gpu_peaks(p / "run" / "gpu.tsv"),
        },
        "events": pilot_events((ink3d / "logs" / "pilot.log").read_text()),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("ink3d", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args(argv)
    rec = build(args.ink3d)
    args.out.write_text(json.dumps(rec, indent=1) + "\n")
    print(
        rec["verdict"], rec["student_mean_at_point"], "stos", rec["stos_mean_at_point"]
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
