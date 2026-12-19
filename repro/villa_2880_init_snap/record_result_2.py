"""Collect PROTOCOL_2.md's and PROTOCOL_3.md's runs, checks and comparisons into one record. Reads only files under D.

usage: python3 -I record_result_2.py D OUT.json
"""

import json
import re
import sys
from pathlib import Path

D = Path(sys.argv[1])


def load(rel: str) -> dict:
    return json.loads((D / rel).read_text())


def stages(log: str) -> list[dict]:
    text = (D / log).read_text()
    found = re.findall(r"\[optimizer\] stage(\d+) '(\w+)' complete in (?:(\d+)m)?([\d.]+)s", text)
    return [{"name": n, "seconds": round(int(m or 0) * 60 + float(s), 2)} for _, n, m, s in found]


def last_error(log: str) -> str | None:
    lines = [ln for ln in (D / log).read_text().splitlines() if re.match(r"^\w*(Error|Exception)\b", ln)]
    return lines[-1] if lines else None


def compare(rel: str) -> dict:
    c = load(rel)
    return {"median_distance_vx": round(c["median_distance_vx"], 2), "share_within": c["share_within"],
            "compared_vertices": c["compared_vertices"], "ours_valid_vertices": c["ours_valid_vertices"]}


def step(run: str, name: str) -> dict:
    s = load(f"{run}/logs/{name}.json")
    return {**s, "stages_completed": stages(f"{run}/logs/{name}.log"), "last_error": last_error(f"{run}/logs/{name}.log"),
            "tifxyz_written": (D / run / name / "tifxyz" / "winding_0000.tifxyz" / "x.tif").exists()}


record = {
    "protocols": ["PROTOCOL_2.md", "PROTOCOL_3.md"],
    "villa_fit": "801e4cc82219847d8b44e7860317e9594b74e9c9",
    "villa_before": "578541278d2c9c50145eac49f2dcd7dce21536f8",
    "surface_prediction": "PHerc0211/representations/predictions/surfaces/"
                          "20250821151803-surface-20260413222639-surface-m7-L0-th0.2.zarr (level 0)",
    "pred_dt_builder_line": {"villa": "outer_dt = cnd.distance_transform_edt(~m_gpu)",
                             "fixed": "outer_dt = cnd.distance_transform_edt(m_gpu == 0)",
                             "file": "lasagna/preprocess_cos_omezarr.py", "function": "_compute_pred_dt_slab",
                             "since": "villa #836 (6a671eef6, 2026-04-27)", "fix_commit_local": "a71f4d2aa"},
    "run2": {
        "pred_dt_chunks": {k: (v if isinstance(v, int) else len(v)) for k, v in load("run2/logs/pred_dt_chunks.json").items()},
        "pred_dt_build": load("run2/logs/pred_dt_build.json"),
        "before": step("run2", "before"),
        "after": step("run2", "after"),
        "after_vs_winner": compare("run2/compare_after.json"),
    },
    "run3": {
        "builder_check_a_and_e2e": {"villa": load("check_builder_villa-wt-init-snap/check.json"),
                                    "fixed": load("check_builder_villa-wt-pred-dt-fix/check.json")},
        "builder_check_b": load("run3/logs/check_b.json"),
        "pred_dt_build": load("run3/logs/pred_dt_build.json"),
        "after": step("run3", "after"),
        "after_vs_winner": compare("run3/compare_after.json"),
    },
    "post_hoc": {
        "note": "outside the protocols: each run's opt-stage snapshot exported with villa's fit2tifxyz.py and compared "
                "with compare_winner.py; posthoc2/diag.py",
        "run2_opt_stage_vs_winner": compare("posthoc2/compare_run2_stage1_001000.json"),
        "run3_opt_stage_vs_winner": compare("posthoc2/compare_run3_stage1_001000.json"),
        "diag": load("posthoc2/diag.json"),
    },
}
for d in ("villa", "fixed"):
    for k in ("villa_lasagna",):
        record["run3"]["builder_check_a_and_e2e"][d].pop(k, None)
Path(sys.argv[2]).write_text(json.dumps(record, indent=1) + "\n")
print(json.dumps({r: {k: record[r][k] for k in ("after_vs_winner",)} for r in ("run2", "run3")}))
