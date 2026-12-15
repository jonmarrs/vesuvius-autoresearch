"""Does the community `spiralcheck intrinsic` evaluator see what our fits differ by?

Implements `docs/preregistration/2026-09-24_spiralcheck_validation.md`. **Written, with
its tests, before spiralcheck was run on any of the twelve study fits.**

spiralcheck (github.com/Nicodol/spiralcheck, v0.4.0, commit d1b50e29) checks a fitted winding family
without ground truth: along rays from the umbilicus, in 10 z x 48 theta bins, it
measures the radial gap between adjacent windings and counts gaps <= 0 (violations),
gaps < 0.2 x median pitch (collapsed) and gaps > 2.5 x median pitch (inflated). Its
own validation held the fit seed fixed. This study asks three things it could not:

* Q1  how much its numbers move between fit SEEDS of one config (pooled, df 9);
* Q2  whether they separate three configs (one-way ANOVA F(2, 9));
* Q3  whether, within a config, they track the ink the fit reads (df 8), measured
      on the ten windings that are actually rendered and scored (w120-w129).

`collect` runs spiralcheck (twice per input, to gate on determinism) and writes one
JSON; `analyse` applies the registered rule to it. The rule lives in pure
functions below so the tests can exercise every branch without spiralcheck.
"""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repro.spiral_render.artifacts import read_ink_count, read_ink_summary
from scripts.spiral_fit_inputs import is_satisfied_area_fraction, resolve_fit_dirs

SPIRAL_OUT = Path("/home/jon/openclaw-workspace/Neo-VM/spiral_out")
UMBILICUS = Path("/home/jon/openclaw-workspace/Neo-VM/data/spiral_s1/umbilicus.json")
SPIRALCHECK = Path.home() / "tools" / "spiralcheck"
SPIRALCHECK_COMMIT = "d1b50e2957409a870225fb9f5dcc5e25f7a0f9da"

# Unversioned collections predate the per-fit winding ID lists.
COLLECTION_VERSION = 2

# fit tag -> (config, the detfit work dir holding its deterministic ink score)
ARMS: dict[str, tuple[str, str]] = {
    "anchor10cov_pilot": ("anchor10cov", "detfit_an1"),
    "anchor10cov_s2": ("anchor10cov", "detfit_an2"),
    "anchor10cov_s3": ("anchor10cov", "detfit_an3"),
    "nosamecur_s1": ("nosamecur", "detfit_ns1"),
    "nosamecur_s2": ("nosamecur", "detfit_ns2"),
    "nosamecur_s3": ("nosamecur", "detfit_ns3"),
    "curbase_s4": ("curbase", "detfit_s4"),
    "curbase_s5": ("curbase", "detfit_s5"),
    "curbase_s6": ("curbase", "detfit_s6"),
    "curbase_s7": ("curbase", "detfit_s7"),
    "curbase_s8": ("curbase", "detfit_s8"),
    "curbase_s9": ("curbase", "detfit_s9"),
}
GROUP_SIZES = {"anchor10cov": 3, "nosamecur": 3, "curbase": 6}
SCORED_WINDINGS = range(120, 130)  # what the render + ink scorer read

# The validation study registers the whole fitted family and the scored subset.
WINDING_COUNTS = {"all": 120, "scored": len(SCORED_WINDINGS)}

METRICS = (
    "violated_bin_fraction",
    "collapsed_bin_fraction",
    "inflated_bin_fraction",
    "median_pitch",
)
ALPHA = 0.05 / len(METRICS)  # Bonferroni within each question: 0.0125


# ----------------------------------------------------------------- the rule


def check_spiralcheck_commit(data: dict) -> None:
    """Require the same full revision that both collectors check and record."""
    if (
        not isinstance(data, dict)
        or data.get("spiralcheck_commit") != SPIRALCHECK_COMMIT
    ):
        raise ValueError(
            f"spiralcheck_commit must match the registered revision {SPIRALCHECK_COMMIT}"
        )


def check_winding_count(value: object, scope: str, source: str) -> None:
    expected = WINDING_COUNTS[scope]
    if type(value) is not int or value != expected:
        raise ValueError(
            f"{source}: expected the integer {expected} for scope {scope!r}"
        )


def check_winding_ids(
    value: object, scope: str, source: str = "intrinsic.winding_ids"
) -> None:
    """The pinned tool lists sorted IDs. Both scopes include the scored subset."""
    expected = WINDING_COUNTS[scope]
    if (
        not isinstance(value, list)
        or len(value) != expected
        or any(type(w) is not int for w in value)
        or value != sorted(set(value))
    ):
        raise ValueError(
            f"{source} must list {expected} distinct integers in ascending order"
        )
    if not set(SCORED_WINDINGS).issubset(value):
        raise ValueError(
            f"{source} must include w{SCORED_WINDINGS[0]} through w{SCORED_WINDINGS[-1]}"
        )


def check_saved_windings(
    data: dict, scopes: tuple[str, ...], *, legacy_counts_optional: bool = False
) -> None:
    rows = data["fits"]
    if "collection_version" in data:
        version = data["collection_version"]
        if type(version) is not int or version != COLLECTION_VERSION:
            raise ValueError(f"unsupported collection_version {version!r}")
        require_ids = True
    else:
        require_ids = any(
            f"{scope}_winding_ids" in row for row in rows.values() for scope in scopes
        )
    # The first pinned archive omitted even the scored count on every fit.
    if (
        legacy_counts_optional
        and not require_ids
        and not any("scored_n_windings" in row for row in rows.values())
    ):
        return
    for tag, row in rows.items():
        for scope in scopes:
            count = f"{scope}_n_windings"
            check_winding_count(row.get(count), scope, f"{tag}: {count}")
            if require_ids:
                ids = f"{scope}_winding_ids"
                check_winding_ids(row.get(ids), scope, f"{tag}: {ids}")


def check_complete(rows: dict[str, dict]) -> None:
    """Refuse partial samples: all twelve fits, groups 3/3/6, nothing extra."""
    if set(rows) != set(ARMS):
        missing = sorted(set(ARMS) - set(rows))
        extra = sorted(set(rows) - set(ARMS))
        raise ValueError(f"incomplete sample: missing {missing}, unexpected {extra}")
    sizes: dict[str, int] = {}
    for tag in rows:
        sizes[ARMS[tag][0]] = sizes.get(ARMS[tag][0], 0) + 1
    if sizes != GROUP_SIZES:
        raise ValueError(f"group sizes {sizes} != registered {GROUP_SIZES}")


def geometry_number(metric: str, value: object, source: str) -> float:
    """Validate the original JSON value before any numeric coercion."""
    source = f"{source}.{metric}"
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{source} must be a number")
    if metric.endswith("_fraction") and not 0 <= value <= 1:
        raise ValueError(f"{source} must be in [0, 1]")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{source} is too large") from exc
    if not math.isfinite(number):
        raise ValueError(f"{source} must be finite")
    return number


def metric_row(intrinsic: dict) -> dict[str, float]:
    if not isinstance(intrinsic, dict):
        raise ValueError("missing or invalid intrinsic metrics")
    checked = intrinsic.get("n_bins_checked")
    inflated = intrinsic.get("n_inflated")
    if type(checked) is not int or checked <= 0:
        raise ValueError("n_bins_checked must be a positive integer")
    if type(inflated) is not int or not 0 <= inflated <= checked:
        raise ValueError("n_inflated must be an integer between 0 and n_bins_checked")
    values = {**intrinsic, "inflated_bin_fraction": inflated / checked}
    return {
        metric: geometry_number(metric, values.get(metric), "intrinsic")
        for metric in METRICS
    }


def oneway(values: list[float], groups: list[str]) -> dict[str, Any]:
    """One-way ANOVA plus the pooled within-group sd (the seed noise, Q1)."""
    x = np.asarray(values, float)
    labels = sorted(set(groups))
    g = [x[[i for i, k in enumerate(groups) if k == lab]] for lab in labels]
    grand = x.mean()
    ss_b = float(sum(len(v) * (v.mean() - grand) ** 2 for v in g))
    ss_w = float(sum(((v - v.mean()) ** 2).sum() for v in g))
    df_b, df_w = len(g) - 1, len(x) - len(g)
    within_sd = math.sqrt(ss_w / df_w)
    if ss_w == 0.0:
        f, p = (math.inf, 0.0) if ss_b > 0 else (math.nan, math.nan)
    else:
        f = (ss_b / df_b) / (ss_w / df_w)
        p = float(stats.f.sf(f, df_b, df_w))
    return {
        "F": f,
        "p": p,
        "df_between": df_b,
        "df_within": df_w,
        "pooled_within_sd": within_sd,
        "grand_mean": float(grand),
        "group_means": {
            lab: float(v.mean()) for lab, v in zip(labels, g, strict=False)
        },
    }


def within_config_r(
    x: list[float], y: list[float], groups: list[str]
) -> dict[str, float]:
    """Pearson r after removing each config's mean from both x and y (df = n - k - 1)."""
    xa, ya = np.asarray(x, float), np.asarray(y, float)
    xc, yc = xa.copy(), ya.copy()
    for lab in set(groups):
        idx = [i for i, k in enumerate(groups) if k == lab]
        xc[idx] -= xa[idx].mean()
        yc[idx] -= ya[idx].mean()
    df = len(xa) - len(set(groups)) - 1
    if not xc.any() or not yc.any():
        return {"r": math.nan, "p": math.nan, "df": df}
    r = float(np.dot(xc, yc) / math.sqrt(np.dot(xc, xc) * np.dot(yc, yc)))
    r = max(-1.0, min(1.0, r))
    if abs(r) == 1.0:
        return {"r": r, "p": 0.0, "df": df}
    t = r * math.sqrt(df / (1 - r * r))
    return {"r": r, "p": float(2 * stats.t.sf(abs(t), df)), "df": df}


def r_critical(df: int, alpha: float = ALPHA) -> float:
    t = float(stats.t.isf(alpha / 2, df))
    return t / math.sqrt(t * t + df)


def q2_verdict(values: list[float], groups: list[str]) -> tuple[str, dict]:
    if len(set(values)) == 1:
        return "UNINFORMATIVE", {"reason": "identical on all twelve fits"}
    a = oneway(values, groups)
    return ("SEPARATES CONFIGS" if a["p"] < ALPHA else "DOES NOT SEPARATE"), a


def q3_verdict(
    values: list[float], ink: list[float], groups: list[str]
) -> tuple[str, dict]:
    if len(set(values)) == 1:
        return "UNINFORMATIVE", {"reason": "identical on all twelve fits"}
    c = within_config_r(values, ink, groups)
    if math.isnan(c["r"]):
        return "UNINFORMATIVE", {"reason": "no within-config variation", **c}
    if c["p"] < ALPHA:
        return ("TRACKS INK (+)" if c["r"] > 0 else "TRACKS INK (-)"), c
    return "NO DETECTED RELATION", c


def saved_ink(rows: dict[str, dict], tags: list[str]) -> list[float]:
    """Check saved counts before converting them for the correlation."""
    counts = []
    for tag in tags:
        try:
            counts.append(float(read_ink_summary(rows[tag])))
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"{tag}: invalid total_fg_pixels: {exc}") from exc
    return counts


def saved_geometry(
    rows: dict[str, dict], tags: list[str], scope: str
) -> dict[str, list[float]]:
    """Read the registered metrics in the same fit order as the ink counts."""
    columns: dict[str, list[float]] = {metric: [] for metric in METRICS}
    for tag in tags:
        record = rows[tag].get(scope)
        if not isinstance(record, dict):
            raise ValueError(f"{tag}: missing or invalid {scope} metrics")
        for metric in METRICS:
            columns[metric].append(
                geometry_number(metric, record.get(metric), f"{tag}: {scope}")
            )
    return columns


def satisfaction_fraction(row: object, source: str) -> float:
    value = row.get("satisfied_area_fraction") if isinstance(row, dict) else None
    if value is None or not is_satisfied_area_fraction(value):
        raise ValueError(
            f"{source}: satisfied_area_fraction must be a number in [0, 1]"
        )
    return value


def repeatable(tag: str, row: dict) -> bool:
    flags = row.get("deterministic") if isinstance(row, dict) else None
    if (
        not isinstance(flags, dict)
        or set(flags) != {"all", "scored"}
        or not all(isinstance(value, bool) for value in flags.values())
    ):
        raise ValueError(
            f"{tag}: deterministic must contain exactly two boolean flags (all, scored)"
        )
    return all(flags.values())


def decide(data: dict) -> dict:
    """The registered rule. `data` is what `collect` writes."""
    check_spiralcheck_commit(data)
    rows = data["fits"]
    check_complete(rows)
    nondet = sorted(t for t, r in rows.items() if not repeatable(t, r))
    if nondet:
        return {
            "verdict": "INSTRUMENT NONDETERMINISTIC",
            "detail": f"repeat runs differed on {nondet}; no Q1-Q3 verdict is issued",
        }
    check_saved_windings(data, tuple(WINDING_COUNTS))
    tags = sorted(rows)
    groups = [ARMS[t][0] for t in tags]
    ink = saved_ink(rows, tags)
    sat = [satisfaction_fraction(rows[t], t) for t in tags]

    all_metrics = saved_geometry(rows, tags, "all")
    scored = saved_geometry(rows, tags, "scored")
    q2 = {m: q2_verdict(all_metrics[m], groups) for m in METRICS}
    q3 = {m: q3_verdict(scored[m], ink, groups) for m in METRICS}
    # descriptive only: agreement with villa's own geometry score, and seed noise
    # of the scored-region metrics
    q4 = {m: within_config_r(all_metrics[m], sat, groups) for m in METRICS}
    q1_scored = {m: oneway(scored[m], groups) for m in METRICS}

    if any(v[0].startswith("TRACKS INK") for v in q3.values()):
        head = "READING-RELEVANT"
        text = "Within a config, at least one spiralcheck metric tracks the ink the fit reads."
    elif any(v[0] == "SEPARATES CONFIGS" for v in q2.values()):
        head = "GEOMETRY-ONLY"
        text = (
            "spiralcheck separates configs but none of its metrics tracks ink within a config "
            f"(any |r| below {r_critical(8):.2f} is not excluded)."
        )
    else:
        head = "NOT DISCRIMINATING HERE"
        text = "spiralcheck neither separates these three configs nor tracks ink within them."
    return {
        "verdict": head,
        "detail": text,
        "alpha": ALPHA,
        "r_critical_df8": r_critical(8),
        "q2_all": {m: {"verdict": v[0], **v[1]} for m, v in q2.items()},
        "q3_scored": {m: {"verdict": v[0], **v[1]} for m, v in q3.items()},
        "q4_all_vs_satisfaction": q4,
        "q1_scored": q1_scored,
    }


# ------------------------------------------------------------------ collect


def _run_intrinsic(
    meshes: Path, out: Path, scope: str
) -> tuple[dict, dict[str, float]]:
    out.mkdir(parents=True, exist_ok=True)
    cmd = [
        "uv", "run", "--project", str(SPIRALCHECK), "spiralcheck", "intrinsic",
        "--meshes", str(meshes), "--out", str(out), "--umbilicus", str(UMBILICUS),
    ]  # fmt: skip
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    path = out / "report.json"
    try:
        report = json.loads(path.read_text())
        if not isinstance(report, dict):
            raise ValueError("expected a report object")
        meta = report.get("meta")
        count = meta.get("n_windings") if isinstance(meta, dict) else None
        check_winding_count(count, scope, "meta.n_windings")
        metrics = metric_row(report.get("intrinsic"))
        check_winding_ids(report["intrinsic"].get("winding_ids"), scope)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return report, metrics


def _scored_subset(fitted: Path, tag: str, dest: Path) -> Path:
    """Reuse a scored input only if every existing link belongs to this fit."""
    fitted = fitted.absolute()
    missing = {}
    for w in SCORED_WINDINGS:
        src = fitted / f"w{w:03d}_spliced_{tag}"
        if not src.is_dir():
            raise FileNotFoundError(src)
        missing[src.name] = src

    if dest.is_symlink() or (dest.exists() and not dest.is_dir()):
        raise ValueError(f"Expected a directory at {dest}, use a fresh --work")
    dest.mkdir(parents=True, exist_ok=True)
    for link in dest.iterdir():
        expected = missing.pop(link.name, None)
        if not (
            expected is not None
            and link.is_symlink()
            and link.is_dir()
            and link.samefile(expected)
        ):
            raise ValueError(f"Unexpected or stale input {link}, use a fresh --work")
    for name, src in missing.items():
        (dest / name).symlink_to(src)
    return dest


def collect_ink(work: Path) -> int:
    path = work / "ink_metric" / "metrics.json"
    try:
        return read_ink_count(path, allow_summary_only=True)
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def collect_satisfaction(run_dir: Path) -> float:
    path = run_dir / "satisfaction_metrics_fitted.json"
    try:
        summary = json.loads(path.read_text())["summary"]
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"{path}: cannot read satisfied_area_fraction: {exc}") from exc
    return satisfaction_fraction(summary, str(path))


def collect(out_dir: Path) -> dict:
    head = subprocess.run(
        ["git", "-C", str(SPIRALCHECK), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()  # fmt: skip
    if head != SPIRALCHECK_COMMIT:
        raise RuntimeError(f"spiralcheck at {head}, registered {SPIRALCHECK_COMMIT}")
    run_dirs = resolve_fit_dirs(SPIRAL_OUT, ARMS)
    counts = {tag: collect_ink(SPIRAL_OUT / det) for tag, (_, det) in ARMS.items()}
    satisfaction = {tag: collect_satisfaction(path) for tag, path in run_dirs.items()}
    fits: dict[str, dict] = {}
    for tag in ARMS:
        run_dir = run_dirs[tag]
        fitted = run_dir / "meshes" / f"fitted_{tag}"
        inputs = {
            "all": fitted,
            "scored": _scored_subset(fitted, tag, out_dir / tag / "scored_in"),
        }
        row: dict = {"fit_dir": str(fitted), "deterministic": {}}
        for scope, meshes in inputs.items():
            a, metrics = _run_intrinsic(meshes, out_dir / tag / f"{scope}_run1", scope)
            b, _ = _run_intrinsic(meshes, out_dir / tag / f"{scope}_run2", scope)
            row["deterministic"][scope] = a["intrinsic"] == b["intrinsic"]
            row[scope] = metrics
            row[f"{scope}_n_windings"] = a["meta"]["n_windings"]
            row[f"{scope}_winding_ids"] = a["intrinsic"]["winding_ids"]
        row["total_fg_pixels"] = counts[tag]
        row["satisfied_area_fraction"] = satisfaction[tag]
        fits[tag] = row
        print(tag, row["all"], row["scored"], flush=True)
    return {
        "collection_version": COLLECTION_VERSION,
        "spiralcheck_commit": head,
        "umbilicus": str(UMBILICUS),
        "fits": fits,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument(
        "--work", type=Path, required=True, help="spiralcheck outputs go here"
    )
    c.add_argument("--json", type=Path, required=True)
    a = sub.add_parser("analyse")
    a.add_argument("--json", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    try:
        if args.cmd == "collect":
            args.json.write_text(json.dumps(collect(args.work), indent=2) + "\n")
            return 0
        res = decide(json.loads(args.json.read_text()))
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    args.out.write_text(json.dumps(res, indent=2, default=str) + "\n")
    print(res["verdict"], "-", res["detail"])
    for q in ("q2_all", "q3_scored"):
        for m, v in res.get(q, {}).items():
            print(f"  {q:10s} {m:24s} {v['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
