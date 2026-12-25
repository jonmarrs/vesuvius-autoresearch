"""Finding 157: do edge-following surfaces read better than our own at the place where PHerc. 211's prize was won?

Registration: docs/preregistration/2026-12-25_first_letters_0211_face_following.md.

The score Z is finding 152's: Pearson r with the winner's map over EVERY cell of the winner's mask, a cell the
surfaces do not reach counting as blank. The reader is Studio, as in finding 124, whose windings and maps are the arm
the new surfaces are measured against. Both arms start from the same four raw windings of finding 119's fit.

    before OUT.json  our own arm and the winner's own surface only: the lines, fixed before the new surfaces are read
    run    OUT.json  the registered comparison, and what is described
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for folder in (
    "pherc0358_winner",
    "pherc343/mesh_step",
    "eligible_band",
    "pherc0211_control",
):
    sys.path.insert(0, str(HERE.parent / folder))

import compare_readers as f120  # noqa: E402
import dense_read as f131  # noqa: E402
import end_to_end as f121  # noqa: E402
import mesh_step_analysis as analysis  # noqa: E402
import studio_e2e as f124  # noqa: E402
import trace_vs_winners as f152  # noqa: E402
import transfer_maps as tm  # noqa: E402
import wrong_hand as f137  # noqa: E402

GAIN = 0.05  # the smallest change in Z called a change: finding 152's SMALL
RATIO = f152.RATIO  # 2
rounded = f152.f118._rounded


def reference(args: argparse.Namespace) -> dict:
    """The winner's map on their own surface: the cells Z runs over, their strokes, and Studio on our render of it."""
    import cv2
    import tifffile

    winner = tm.side(args.winner_mesh, args.winner_maps, args.winner_render, blind_too=False, depth=f121.DEPTH)  # fmt: skip
    canvas = tuple(n * analysis.LATTICE for n in winner["ok"].shape)
    studio = analysis.block_mean(tifffile.imread(args.studio).astype(np.float64))
    mask = cv2.imread(str(args.studio_mask), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        raise SystemExit(f"cannot read {args.studio_mask}")
    in_mask = analysis.block_mean((mask > 0).astype(np.float64)) == 1.0
    top = f124.read_studio(args.ours_render_map, canvas)
    cells = winner["ok"] & in_mask & np.isfinite(studio) & np.isfinite(top)
    return {"winner": winner, "studio": studio, "mask_cells": int(in_mask.sum()), "cells": cells, "top": top,
            "theirs_hp": analysis.highpass(np.where(cells, studio, 0.0), cells)}  # fmt: skip


def z_of(c: dict, values: np.ndarray, reached: np.ndarray) -> float | None:
    return f152.zone_r(c["theirs_hp"], f152.zone_hp(values, reached), c["cells"])


def load_arm(c: dict, spec: list[str]) -> dict:
    """FINALS RENDERS MAPS ORIENT LIST, as finding 137's arms."""
    finals, renders, maps, orient, listing = spec
    windings = Path(listing).read_text().split()
    arm = f137.carry_arm(c["winner"], windings, Path(finals), Path(renders), Path(maps))
    flipped = [f137.flips(orient, windings)[w] for w in windings]
    arm.update({"windings": windings, "reached": c["cells"] & f131.arm_cells(arm),
                "along": f137.sampled_along_the_winner(arm["cosines"], flipped)})  # fmt: skip
    return arm


def share(cells: np.ndarray, c: dict) -> float:
    return round(float(cells.sum() / c["cells"].sum()), 4)


def summary(c: dict, arm: dict) -> dict:
    """What an arm scores, and why: how much it reaches, how near, and how well it reads where it reaches."""
    reached, hp = arm["reached"], f152.zone_hp(arm["carried"], arm["reached"])
    near = reached & (arm["dist"] <= f137.NEAR)
    each = {}
    for k, w in enumerate(arm["windings"]):
        mine = reached & (arm["which"] == k)
        each[w] = {"cells": int(mine.sum()), "r": on(c, hp, mine)}
    return {"Z": z_of(c, arm["carried"], reached), "reached": share(reached, c), "within_2": share(near, c),
            "r_where_it_reaches": on(c, hp, reached), "by_winding": each}  # fmt: skip


def on(c: dict, hp: np.ndarray, cells: np.ndarray) -> float | None:
    """r on some of the cells, or None below finding 121's smallest count."""
    if int(cells.sum()) < f121.MIN_WINDING_CELLS:
        return None
    return rounded(analysis.pearson(c["theirs_hp"][cells], hp[cells]))


def finding_124_again(c: dict, arm: dict) -> bool:
    return f131.scored(c["studio"], arm, arm["reached"])["r"] == f131.F124_R


def before_cmd(args: argparse.Namespace) -> dict:
    c = reference(args)
    ours = load_arm(c, args.ours)
    z0, z1 = z_of(c, ours["carried"], ours["reached"]), z_of(c, c["top"], c["cells"])
    return {"finding": 157, "step": "before", "finding_124_reproduced": finding_124_again(c, ours),
            "cells": int(c["cells"].sum()), "mask_cells": c["mask_cells"], "ours": summary(c, ours),
            "winners_surface_Z": z1, "halfway": round((z0 + z1) / 2, 4)}  # fmt: skip


def verdict(
    z: float | None, ours: float, interval: dict, controls: list[float | None]
) -> str:
    """The registered table."""
    if z is None or None in controls:
        return "DOES_NOT_RUN"
    gain = round(z - ours, 4)
    if gain <= -GAIN and interval["high"] < 0:
        return "FOLLOWING_HURTS"
    if (
        gain >= GAIN
        and interval["low"] > 0
        and all(z >= RATIO * abs(v) for v in controls)
    ):
        return "FOLLOWING_HELPS"
    return "FOLLOWING_NOT_SHOWN"


def run_cmd(args: argparse.Namespace) -> dict:
    before = json.loads(args.before.read_text())
    c = reference(args)
    ours, new = load_arm(c, args.ours), load_arm(c, args.new)
    out: dict = {"finding": 157, "before": before}
    a, b = summary(c, ours), summary(c, new)
    checks = {"finding_124_reproduced": finding_124_again(c, ours), "ours_as_before": a == before["ours"],
              "ours_sampled_along_the_winner": ours["along"], "new_sampled_along_the_winner": new["along"],
              "same_raw_windings": ours["windings"] == new["windings"]}  # fmt: skip
    out["checks"] = checks
    if not all(checks.values()):
        return {**out, "verdict": "DOES_NOT_RUN", "why": "a check failed"}
    ours_hp, new_hp = (f152.zone_hp(s["carried"], s["reached"]) for s in (ours, new))
    t = c["theirs_hp"]
    interval = f120.block_bootstrap(t, ours_hp, new_hp, c["cells"])
    controls = {"slid": rounded(analysis.slid_control(t, new_hp, c["cells"], c["cells"])["largest_absolute"]),
                "reversed_planes": z_of(c, new["other"], new["reached"])}  # fmt: skip
    out["registered"] = {"Z": b["Z"], "ours_Z": a["Z"], "gain": round(b["Z"] - a["Z"], 4), "gain_bootstrap_95": interval,
                         "winners_surface_Z": before["winners_surface_Z"], "halfway": before["halfway"], "controls": controls}  # fmt: skip
    out["verdict"] = verdict(b["Z"], a["Z"], interval, list(controls.values()))
    both = ours["reached"] & new["reached"]
    out["described"] = {
        "ours": a, "new": b,
        "both_reach": {"share": share(both, c), "ours_r": on(c, ours_hp, both), "new_r": on(c, new_hp, both)},
        "only_new": {"share": share(new["reached"] & ~ours["reached"], c), "r": on(c, new_hp, new["reached"] & ~ours["reached"])},
        "only_ours": {"share": share(ours["reached"] & ~new["reached"], c), "r": on(c, ours_hp, ours["reached"] & ~new["reached"])},
    }  # fmt: skip
    if args.images is not None:
        args.images.mkdir(parents=True, exist_ok=True)
        f120.write_image(
            args.images / "ours__new__winner.png", [ours_hp, new_hp, t], c["cells"]
        )
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    arm = ("FINALS", "RENDERS", "MAPS", "ORIENT", "LIST")
    for name in ("before", "run"):
        s = sub.add_parser(name)
        s.add_argument("out", type=Path)
        for flag in ("--winner-mesh", "--winner-maps", "--winner-render", "--studio", "--studio-mask", "--ours-render-map"):  # fmt: skip
            s.add_argument(flag, required=True, type=Path)
        s.add_argument("--ours", nargs=5, required=True, metavar=arm)
        if name == "run":
            s.add_argument("--new", nargs=5, required=True, metavar=arm)
            s.add_argument("--before", required=True, type=Path)
            s.add_argument("--images", type=Path)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists: this is measured once", file=sys.stderr)
        return 2
    result = {"before": before_cmd, "run": run_cmd}[args.command](args)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: result[k] for k in ("finding_124_reproduced", "ours", "winners_surface_Z", "halfway", "checks", "registered", "verdict") if k in result}, indent=1))  # fmt: skip
    return 0 if result.get("verdict") != "DOES_NOT_RUN" else 1


if __name__ == "__main__":
    raise SystemExit(main())
