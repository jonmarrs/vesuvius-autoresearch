"""Compare ink and coverage for the six baseline and six gap133 fits.

Run measure_winding_overlap.py with 4 first in --quant and --dump-windings
and --out for each fit. Use wNNN_spliced_<tag> meshes for each arm.
Older summaries without mesh tags must identify the fitted_<tag> directory.
Keep the rendered arm's w120-w129 mesh copies in outer_<tag>/meshes.
For arms with outer_score.json, retain the full record, slices and JPEGs.
The legacy option cannot bypass that record.
For older summaries without coordinate hashes, regenerate the summary
or use --allow-legacy-windings to accept unverified historical inputs.
Relative changes use the baseline mean. Welch p-values compare the raw
measurements. An unavailable statistic is N/A in the table and null in JSON.

For the original data and interpretation see
reports/the_gap_fix_does_not_remove_duplicated_coverage.md.
"""

import argparse
import hashlib
import io
import json
import math
import statistics as st
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from repro.spiral_render.artifacts import verify_score_record  # noqa: E402

BASE = ("baseline01", "seed02", "seed03", "seed04", "seed05", "seed06")
GAP = ("gap133", "gap133s2", "gap133s3", "gap133s4", "gap133s5", "gap133s6")
OUTER_FROM = 120  # the scored ROI is w120-w129


def _finite_number(value: object) -> bool:
    """True for an int or float math.isfinite can classify.

    math.isfinite() raises OverflowError on an int beyond about 1.8e308, and
    JSON parses a 400-digit integer literal as exactly that. A corrupt
    measurement must be refused by name, not crash the table.
    """
    if type(value) not in (float, int):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def compare(b: list[float], g: list[float]) -> tuple[float | None, float | None]:
    baseline = st.mean(b)
    rel = (st.mean(g) - baseline) / baseline if baseline else None
    if min(b) == max(b) and min(g) == max(g):
        return rel, None
    _, p = stats.ttest_ind(b, g, equal_var=False)
    return rel, float(p) if math.isfinite(p) else None


def check_mesh_fit(summary: dict, tag: str) -> None:
    """Check recorded source names without requiring the original host or meshes."""
    source = summary.get("meshes_dir")
    if not isinstance(source, str) or not source:
        raise ValueError(f"{tag}: missing mesh source directory")
    directory = Path(source)
    if "mesh_tags" in summary and summary["mesh_tags"] != [tag]:
        raise ValueError(f"{tag}: conflicting mesh tags {summary['mesh_tags']!r}")

    # Older summaries have only the path. Check standard paths in new ones too.
    if "mesh_tags" not in summary or directory.name.startswith("fitted_"):
        if directory.name != f"fitted_{tag}":
            raise ValueError(
                f"{tag}: expected mesh directory fitted_{tag}, got {source}"
            )
    run = directory.parent.parent.name
    if (
        directory.parent.name == "meshes"
        and "-patch_" in run
        and not run.endswith(f"-patch_{tag}")
    ):
        raise ValueError(f"{tag}: conflicting mesh run {source}")


def check_render_meshes(
    summary: dict, meshes: Path, tag: str, *, allow_legacy: bool
) -> dict[str, str] | None:
    """Compare the scored subset of the full fit with the render work directory."""
    if "mesh_sha256" not in summary:
        if not allow_legacy:
            raise ValueError(
                f"{tag}: missing mesh hashes. Regenerate the overlap summary "
                "or use --allow-legacy-windings for historical inputs."
            )
        print(f"Warning: {tag} render meshes are unverified", file=sys.stderr)
        return None

    hashes = summary["mesh_sha256"]
    if not isinstance(hashes, dict):
        raise ValueError(f"{tag}: invalid mesh hashes")
    expected = {f"w{w}_spliced_{tag}" for w in range(OUTER_FROM, 130)}
    actual = {p.name for p in meshes.iterdir() if "_spliced" in p.name and p.is_dir()}
    if actual != expected:
        raise ValueError(
            f"{tag}: unexpected or missing render meshes: {sorted(actual ^ expected)}"
        )
    verified = {}
    for name in sorted(expected):
        for axis in "xyz":
            key = f"{name}/{axis}.tif"
            with (meshes / key).open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            if hashes.get(key) != digest:
                raise ValueError(f"{tag}: missing or mismatched mesh hash for {key}")
            verified[key] = digest
    return verified


def measurements(
    spiral: Path, overlap: Path, tag: str, *, allow_legacy: bool = False
) -> dict[str, float]:
    arm = spiral / f"outer_{tag}"
    path = arm / "ink_metric" / "metrics.json"
    raw_metrics = path.read_bytes()
    ink = json.loads(raw_metrics)["summary"]
    summary = json.loads((overlap / f"ovw_{tag}.json").read_text())
    check_mesh_fit(summary, tag)
    if "4" not in summary["quant"]:
        raise ValueError(f"{tag}: missing overlap summary at quant 4")
    cells = summary["quant"]["4"]
    raw = (overlap / f"w_{tag}.npy").read_bytes()
    if "winding_dump" not in summary:
        if not allow_legacy:
            raise ValueError(
                f"{tag}: missing winding dump metadata. Regenerate the overlap summary "
                "and dump together or use --allow-legacy-windings for historical inputs."
            )
        print(f"Warning: {tag} winding dump is unverified", file=sys.stderr)
    else:
        dump = summary["winding_dump"]
        if not isinstance(dump, dict) or dump.get("quant") != 4:
            raise ValueError(f"{tag}: expected winding dump at quant 4")
        if dump.get("sha256") != hashlib.sha256(raw).hexdigest():
            raise ValueError(
                f"{tag}: winding dump SHA-256 does not match overlap summary"
            )
    verified = check_render_meshes(
        summary, arm / "meshes", tag, allow_legacy=allow_legacy
    )
    verify_score_record(arm, verified, raw_metrics)
    w = np.load(io.BytesIO(raw))
    if w.shape == (0,):  # measure_winding_overlap saves np.array([]) for no duplicates
        w = w.reshape(0, 3)
    if w.shape != (cells["far_gap2"], 3) or not np.issubdtype(w.dtype, np.integer):
        raise ValueError(
            f"{tag}: expected one integer winding triple per gap>=2 cell at quant 4"
        )
    values = {
        "ink  total_fg_pixels": ink["total_fg_pixels"],
        "ink density  fg_fraction": ink["overall_fg_fraction"],
        "2D strip area": ink["total_pixels"],
        "3D occupied cells": cells["occupied"],
        "duplicated cells (all w)": cells["far_gap2"],
        f"duplicated cells (w>={OUTER_FROM})": float(
            ((w[:, 1] >= OUTER_FROM) | (w[:, 2] >= OUTER_FROM)).sum()
        ),
    }
    for label, value in values.items():
        if not _finite_number(value):
            raise ValueError(f"{tag}: expected a finite number for {label}")
    return values


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    ap.add_argument(
        "--overlap-dir",
        required=True,
        help="dir holding ovw_<arm>.json and w_<arm>.npy from measure_winding_overlap.py",
    )
    ap.add_argument(
        "--allow-legacy-windings",
        action="store_true",
        help="warn and accept older summaries missing winding dump metadata or mesh hashes",
    )
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    fits = {
        tag: measurements(
            Path(a.spiral_out),
            Path(a.overlap_dir),
            tag,
            allow_legacy=a.allow_legacy_windings,
        )
        for tag in BASE + GAP
    }

    print("GAP-EXPANDER FIX: what moved, baseline(6) vs gap133(6)\n")
    print(f"{'quantity':<34}{'baseline':>16}{'gap133':>16}{'rel':>9}{'p':>10}")
    out = {}
    for label in fits[BASE[0]]:
        b = [fits[t][label] for t in BASE]
        g = [fits[t][label] for t in GAP]
        rel, p = compare(b, g)
        base_mean, gap_mean = st.mean(b), st.mean(g)
        out[label] = {"baseline": base_mean, "gap133": gap_mean, "rel": rel, "p": p}
        change = f"{rel:+.2%}" if rel is not None else "N/A"
        significance = f"{p:.4g}" if p is not None else "N/A"
        print(
            f"{label:<34}{base_mean:>16,.4g}{gap_mean:>16,.4g} {change:>8} {significance:>9}"
        )

    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, allow_nan=False) + "\n")
        print(f"\nwrote {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
