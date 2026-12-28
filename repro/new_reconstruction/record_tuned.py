"""Finding 161's record, from what its runs left behind. Written before any of its results existed.

    record_tuned.py DATA OUT.json     after `run_tuned.sh test` and `run_tuned.sh after`

It copies numbers and never scores anything. It stops if a run, a reading or a verdict is missing, or if the runs were
not all made with the settings that were registered.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

REGISTRATION = "docs/preregistration/2026-12-26_tuned_reader.md"
AMENDMENT = "docs/preregistration/2026-12-27_displaced_labels.md"
REGISTERED, AMENDED, CHOSEN = "a12a16fb", "fb8b1d24", "dea475b6"
RATE, STEPS, SEEDS = 1e-4, 10_000, ("1", "2", "3")
EXPECTED = {
    "tuned_on_new_against_v5": {"FIRST_READS_BETTER": 0.40, "NOT_SETTLED": 0.35, "SECOND_READS_BETTER": 0.13, "ABOUT_THE_SAME": 0.12},
    "tuned_on_new_against_tuned_on_old": {"FIRST_READS_BETTER": 0.40, "NOT_SETTLED": 0.45},
}  # fmt: skip
PLACES = ("w058", "w060", "w047")


def last(path: Path) -> dict:
    """The last line of a log, which is what the step found."""
    found = json.loads(path.read_text().strip().splitlines()[-1])
    if "already" in found:
        raise SystemExit(f"{path.name} says the reading existed: its numbers are lost")
    return found


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while part := f.read(1 << 20):
            h.update(part)
    return h.hexdigest()


def runs_of(tuning: Path) -> dict[str, dict]:
    out, crops = {}, set()
    for arm in ("old", "new"):
        for seed in SEEDS:
            folder = tuning / "runs" / f"{arm}_{seed}"
            r = json.loads((folder / "record.json").read_text())
            if (r["arm"], str(r["seed"]), r["rate"], r["steps"]) != (arm, seed, RATE, STEPS):  # fmt: skip
                raise SystemExit(f"{folder.name} was not made with the registered settings")  # fmt: skip
            crops.add((r["surfaces"], r["crops"], r["crops_with_ink"], r["size"], r["batch"]))  # fmt: skip
            out[folder.name] = {"loss_first": r["losses"][0], "loss_last": r["losses"][-1], "seconds": r["seconds"], "weights_sha256": sha256(folder / "reader.pt")}  # fmt: skip
    if len(crops) != 1:
        raise SystemExit(f"the runs did not have the same papyrus: {sorted(crops)}")
    return out


def order_after(logs: Path) -> dict[str, dict]:
    """What V5's own layer-order finder says, in each reader. Every place here is stored the right way round."""
    names = {f"{a}_{s}": f"read_{a}_{s}" for a in ("old", "new") for s in SEEDS}
    names |= {f"{r}_on_{a}": f"after_{r}_{a}" for r in ("new3", "new3_v5") for a in ("old", "new")}  # fmt: skip
    return {n: {w: last(logs / f"{stem}_{w}.log")["layer_order"] for w in PLACES} for n, stem in names.items()}  # fmt: skip


def pilot(logs: Path) -> list[dict]:
    rows = []
    for line in (logs / "pilot_scores.log").read_text().splitlines():
        r = json.loads(line)
        setting = r["map"].split("/")[0]
        rate, steps = (None, None) if setting == "v5" else setting.split(":")
        rows.append({"rate": rate and float(rate), "steps": steps and int(steps), "auc_w035": r["auc"]})  # fmt: skip
    return sorted(rows, key=lambda r: (r["rate"] or 0, r["steps"] or 0))


def checks(tuning: Path) -> dict:
    order = json.loads((tuning / "layer_order_old.json").read_text())
    drawn = [json.loads(line) for line in (tuning / "prep_new.log").read_text().splitlines() if "median_layer_row_col" in line]  # fmt: skip
    return {"layer_order_of_the_training_surfaces": {**order["count"], "median_auc_as_stored": round(float(np.median([s["stored"] for s in order["surfaces"]])), 3),
                                                     "median_auc_turned": round(float(np.median([s["turned"] for s in order["surfaces"]])), 3)},
            "moved_meshes": {"surfaces": len({r["segment"] for r in drawn}), "largest_median_miss_voxels": max(max(r["median_layer_row_col"]) for r in drawn), "limit": 0.5}}  # fmt: skip


def record(data: Path) -> dict:
    t = data / "tuning"
    if (data / "labels").resolve().name != "labels_placed":
        raise SystemExit("these runs did not learn from the labels in their place")
    files = ("run_1447.json", "run_w047.json", "after_1447.json", "after_w047.json")
    if missing := [f for f in files if not (t / f).exists()]:
        raise SystemExit(f"not there yet: {missing}")
    runs = runs_of(t)
    found = {f.removesuffix(".json"): json.loads((t / f).read_text()) for f in files}
    main = found["run_1447"]
    if main["seeds"] != list(SEEDS) or main["where"] != "1447" or main["gain_line"] != 0.01:  # fmt: skip
        raise SystemExit("run_1447.json is not the registered test")
    return {"finding": 161, "registration": REGISTRATION, "registration_commit": REGISTERED, "amendment": AMENDMENT, "amendment_commit": AMENDED, "settings_chosen_in_commit": CHOSEN,
            "verdicts": {q: main[q]["verdict"] for q in EXPECTED}, "expected": EXPECTED,
            "settings": {"rate": RATE, "steps": STEPS, "seeds": list(SEEDS), "pilot": pilot(t / "logs")}, "checks": checks(t), "runs": runs, **found,
            "described_with_blurred_maps": {f.stem.split("_")[1]: json.loads(f.read_text()) for f in sorted(t.glob("blurred_*.json"))},
            "v5_layer_order": order_after(t / "logs"), "files_sha256": {f: sha256(t / f) for f in files}}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("data", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args(argv)
    made = json.dumps(record(args.data), indent=1)
    if "/home/" in made:
        raise SystemExit("a path of this machine is in the record")
    args.out.write_text(made + "\n")
    print(json.dumps(json.loads(made)["verdicts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
