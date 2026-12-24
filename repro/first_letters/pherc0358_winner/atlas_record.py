"""Finding 154's record: what was grown at the letters, the registered comparison, and where the winners' zone lies about
all the surfaces together (that last part is not registered).

    atlas_record.py OUT.json STUDY_DIR --registration-commit SHA --freeze-commit SHA

Written before any surface was compared with the winners'.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import corrected_trace as ct  # noqa: E402
import trace_vs_winners as tw  # noqa: E402

analysis, wc = tw.analysis, tw.wc
SCRIPTS = ("atlas_seeds.py", "atlas_grow.py", "run_atlas_traces.sh", "with_loop_paused.sh", "trace_pages.py", "trace_vs_winners.py",
           "run_render_page.sh", "run_reader_v3_band.sh", "atlas_record.py")  # fmt: skip


def growth(study: Path) -> dict:
    """Every start in order: grown, with its size and cost, or skipped, with the surface that already held its sheet."""
    skipped = {}
    for line in (study / "grow.log").read_text().splitlines():
        if line.startswith('{"skipped"'):
            row = json.loads(line)
            skipped[row["skipped"]] = row["already_on"]
    out = {}
    for s in json.loads((study / "seeds.json").read_text())["seeds"]:
        note = study / "grown" / f"{s['name']}.json"
        if note.exists():
            n = json.loads(note.read_text())
            assert n["seed"]["xyz"] == s["xyz"]
            out[s["name"]] = {k: n[k] for k in ("area_vx2", "seconds", "accepted", "attempted", "guards")}  # fmt: skip
        else:
            out[s["name"]] = {"skipped_on": skipped[s["name"]]}
    return out


def frozen_files_unchanged(study: Path) -> bool:
    listed = json.loads((study / "frozen.json").read_text())
    return all(hashlib.sha256((study / "grown" / f).read_bytes()).hexdigest() == h for f, h in listed.items())  # fmt: skip


def about(ref: np.ndarray, cells: np.ndarray, surfaces: dict[str, tuple[np.ndarray, np.ndarray]]) -> dict:  # fmt: skip
    """Of the zone's nodes: on some surface, beside one but on none, beside none; and how many surfaces each is on."""
    parallel = np.cos(np.radians(wc.PARALLEL_DEG))
    on, beside = np.zeros(int(cells.sum()), int), np.zeros(int(cells.sum()), bool)
    each = {}
    for name, (xyz, valid) in surfaces.items():
        d, cosine = wc.per_node(ref, cells, xyz, valid)
        here = (d <= analysis.ACCEPT) & (cosine >= parallel)
        near = np.isfinite(d)
        on += here
        beside |= near
        each[name] = {"beside": round(float(near.mean()), 4), "on": round(float(here.mean()), 4)}  # fmt: skip
    return {"on_some_surface": round(float((on > 0).mean()), 4), "beside_one_but_on_none": round(float((beside & (on == 0)).mean()), 4),
            "beside_none": round(float((~beside).mean()), 4), "on_two_or_more": round(float((on > 1).mean()), 4), "each": each}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("study", type=Path)
    ap.add_argument("--registration-commit", required=True)
    ap.add_argument("--freeze-commit", required=True)
    a = ap.parse_args(argv)
    if not frozen_files_unchanged(a.study):
        print("a surface is not as it was frozen", file=sys.stderr)
        return 3
    inputs = ct.FL / "pherc0358_winner_f148/inputs"
    c = tw.reference(argparse.Namespace(
        winner=inputs / "PHerc0358_siteB_X5c.tifxyz", zone=inputs / "PHerc0358_siteB_X5_signs_zone.json",
        theirs=ct.FL / "pherc0358_winner_f149/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz"))  # fmt: skip
    run = json.loads((a.study / "run/trace_vs_winners.json").read_text())
    reach = json.loads((a.study / "reach.json").read_text())
    grown = growth(a.study)
    surfaces = {n: analysis.load_tifxyz(a.study / "grown/thinned" / n) for n, g in grown.items() if "skipped_on" not in g}  # fmt: skip
    ours = {n: analysis.load_tifxyz(ct.FL / f"pherc0358_band/work/final_fulldense/{n}.tifxyz") for n in run["before"]["reached_by_one_winding_alone"]}  # fmt: skip
    out = {"finding": 154, "registration": "docs/preregistration/2026-12-23_first_letters_0358_winding_surface.md",
           "registration_commit": a.registration_commit, "freeze_commit": a.freeze_commit,
           "frozen_json_sha256": hashlib.sha256((a.study / "frozen.json").read_bytes()).hexdigest(),
           "verdict": run["verdict"], "chosen": run["chosen"], "registered": run.get("registered"), "described": run.get("described"),
           "checks": run["before"]["checks"], "our_windings": run["before"]["our_windings"], "reach": reach["traces"],
           "growth": grown,
           "not_registered": {"zone_about_all_surfaces": about(c["ref"], c["cells"], surfaces),
                              "zone_about_our_windings": about(c["ref"], c["cells"], ours)},
           "scripts_sha256": {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in SCRIPTS}}  # fmt: skip
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(a.out, out["verdict"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
