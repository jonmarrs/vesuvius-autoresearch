"""The pooled-floor rule, tested before any arm of the study scored.

Two properties carry the study: positive pooled CVs include intervals, and
the failure branch refuses to pool arms from different instruments. Both are
structural answers to things that went wrong earlier this week.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "analyse_pooled_fit_only_floor.py"
sys.path.insert(0, str(REPO / "scripts"))
from analyse_pooled_fit_only_floor import GROUPS, STOCK, ci, pooled_cv  # noqa: E402

SHA = "be09a85035059fd83471b1632b5898c62f2c65b1"
IMG = "sha256:deadbeef"
MODE = "flatten_deterministic=1"


def _arm(root: Path, name: str, val: int, sha: str = SHA, img: str = IMG) -> None:
    d = root / name / "ink_metric"
    d.mkdir(parents=True, exist_ok=True)
    (d / "metrics.json").write_text(json.dumps({"summary": {"total_fg_pixels": val}}))
    (root / name / "VILLA_SHA").write_text(sha + "\n")
    mode = MODE if name.startswith("detfit_") else "flatten_deterministic=0"
    (root / name / "RENDER_IMAGE").write_text(
        f"image=vc-render:local\nimage_id={img}\n{mode}\n"
    )


def _tree(root: Path, spread: float = 0.05, **over) -> Path:
    base = {"curbase": 3_000_000, "nosamecur": 2_900_000, "anchor10cov": 2_850_000}
    for g, arms in GROUPS.items():
        for k, a in enumerate(arms):
            _arm(
                root,
                a,
                round(base[g] * (1 + spread * (k - len(arms) / 2) / len(arms))),
                **over,
            )
    for g, arms in STOCK.items():
        for k, a in enumerate(arms):
            _arm(root, a, round(base[g] * (1 + 0.06 * (k - len(arms) / 2) / len(arms))))
    return root


def run(root: Path, *args: str):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--spiral-out", str(root), *args],
        capture_output=True,
        text=True,
    )


def test_partial_sample_is_refused(tmp_path):
    _tree(tmp_path)
    (tmp_path / "detfit_an3" / "ink_metric" / "metrics.json").unlink()
    r = run(tmp_path)
    assert r.returncode != 0 and "refused" in (r.stdout + r.stderr)


def test_mixed_villa_sha_refuses_to_pool(tmp_path):
    """THE failure branch: a floor pooled across instruments is not a floor."""
    _tree(tmp_path)
    (tmp_path / "detfit_an1" / "VILLA_SHA").write_text("0123456789abcdef\n")
    r = run(tmp_path)
    assert r.returncode == 1
    assert "NOT POOLED" in r.stdout
    assert "POOLED fit-only CV" not in r.stdout, (
        "voided study must not also emit a figure"
    )


def test_mixed_image_id_refuses_to_pool(tmp_path):
    _tree(tmp_path)
    (tmp_path / "detfit_ns2" / "RENDER_IMAGE").write_text(
        f"image_id=sha256:other\n{MODE}\n"
    )
    r = run(tmp_path)
    assert r.returncode == 1 and "NOT POOLED" in r.stdout
    assert "image_id" in r.stdout and "detfit_ns2" in r.stdout


def test_no_cv_is_printed_without_its_interval(tmp_path):
    r = run(_tree(tmp_path))
    assert r.returncode == 0, r.stderr
    for line in r.stdout.splitlines():
        if "CV" in line and re.search(r"\b0\.\d{4}\b", line) and "table" not in line:
            if line.strip().startswith(
                ("group", "curbase", "nosamecur", "anchor10cov")
            ):
                continue  # the per-group table, labelled as such
            assert "95% CI" in line and "df=" in line, f"bare CV: {line!r}"


def test_thresholds_match_the_registration():
    src = SCRIPT.read_text()
    assert "LO, HI = 0.055, 0.075" in src
    assert "PRED_LO, PRED_HI = 0.040, 0.075" in src


def test_interval_is_chi_square_at_df11():
    interval = ci(0.06, 11)
    assert interval is not None
    lo, hi = interval
    assert 0.041 < lo < 0.043 and 0.099 < hi < 0.104
    assert 2.3 < hi / lo < 2.5


def test_the_twelve_arms_give_df_9_not_11(tmp_path):
    """Twelve arms in three groups leave 12 - 3 = 9 degrees of freedom. The
    registration said df=11 (a 2.4x interval); at df=9 it is 2.65x. The script
    derives df from the groups, so pin what it derives rather than a typed df."""
    assert sum(len(v) for v in GROUPS.values()) - len(GROUPS) == 9
    r = run(_tree(tmp_path))
    pooled = next(ln for ln in r.stdout.splitlines() if "POOLED fit-only CV" in ln)
    assert "df=9" in pooled, pooled
    interval = ci(0.06, 9)
    assert interval is not None
    lo, hi = interval
    assert 2.6 < hi / lo < 2.7


@pytest.mark.parametrize(
    "file,record",
    [
        ("RENDER_IMAGE", "image_id=unknown"),
        ("RENDER_IMAGE", "image_id=UNKNOWN"),
        ("RENDER_IMAGE", "image_id="),
        ("RENDER_IMAGE", "image=vc-render:local"),
        ("RENDER_IMAGE", f"image_id={IMG}\nimage_id=other"),
        ("VILLA_SHA", ""),
        ("VILLA_SHA", "unknown"),
        ("VILLA_SHA", f"{SHA}\nother"),
    ],
)
def test_unverified_instrument_cannot_replace_a_pooled_report(tmp_path, file, record):
    _tree(tmp_path)
    if file == "RENDER_IMAGE":
        record += "\n" + MODE
    for arms in GROUPS.values():
        for arm in arms:
            (tmp_path / arm / file).write_text(record + "\n")
    out = tmp_path / "report.json"
    out.write_text("prior report")
    result = run(tmp_path, "--json", str(out))
    assert result.returncode == 1 and "NOT POOLED" in result.stdout
    assert "detfit_s4" in result.stdout and file in result.stdout
    assert "POOLED fit-only CV" not in result.stdout
    assert out.read_text() == "prior report"


def test_identical_image_records_still_allow_pooling(tmp_path):
    _tree(tmp_path)
    (tmp_path / "detfit_s4/RENDER_IMAGE").write_text(
        f"image_id={IMG}\n{MODE}\nimage_id={IMG}\n{MODE}\n"
    )
    result = run(tmp_path)
    assert result.returncode == 0 and "POOLED fit-only CV" in result.stdout


def _assert_refused(root, *details):
    out = root / "report.json"
    out.write_text("prior report")
    result = run(root, "--json", str(out))
    assert result.returncode == 1 and "NOT POOLED" in result.stdout, result.stderr
    for detail in details:
        assert detail in result.stdout
    assert "Traceback" not in result.stderr
    assert "pooling is legitimate" not in result.stdout
    assert "det CV" not in result.stdout and "POOLED fit-only CV" not in result.stdout
    assert "BAND:" not in result.stdout
    assert out.read_text() == "prior report"


@pytest.mark.parametrize(
    "arm,mode",
    [
        ("detfit_s9", "flatten_deterministic=0"),
        ("detfit_ns3", ""),
        ("detfit_an3", f"{MODE}\nflatten_deterministic=0"),
        ("detfit_an1", "flatten_deterministic=unknown"),
    ],
)
def test_unverified_flatten_mode_refuses_pooling(tmp_path, arm, mode):
    _tree(tmp_path)
    (tmp_path / arm / "RENDER_IMAGE").write_text(f"image_id={IMG}\n{mode}\n")
    _assert_refused(tmp_path, arm, "RENDER_IMAGE", "flatten_deterministic")


def test_shared_but_unregistered_tree_refuses_pooling(tmp_path):
    _tree(tmp_path, sha="a" * 40)
    _assert_refused(tmp_path, "detfit_s4", "VILLA_SHA", SHA)


@pytest.mark.parametrize(
    "series,arms,group",
    [("fit-only", GROUPS, "curbase"), ("stock", STOCK, "anchor10cov")],
)
def test_zero_mean_refuses_entire_comparison(tmp_path, series, arms, group):
    _tree(tmp_path)
    for arm in arms[group]:
        _arm(tmp_path, arm, 0)
    _assert_refused(tmp_path, series, group, "zero mean")


@pytest.mark.parametrize(
    "summary",
    [
        {"total_fg_pixels": -1},
        {"total_fg_pixels": True},
        {"total_fg_pixels": float("nan")},
        {"total_fg_pixels": 0.5},
        {"total_fg_pixels": 5, "total_pixels": 4},
    ],
)
def test_invalid_count_identifies_arm_before_pooling(tmp_path, summary):
    _tree(tmp_path)
    arm = STOCK["nosamecur"][-1]
    (tmp_path / arm / "ink_metric/metrics.json").write_text(
        json.dumps({"summary": summary})
    )
    _assert_refused(tmp_path, arm)


def test_one_zero_count_still_contributes_to_relative_spread(tmp_path):
    _tree(tmp_path, spread=0)
    _arm(tmp_path, GROUPS["curbase"][0], 0)
    out = tmp_path / "report.json"
    result = run(tmp_path, "--json", str(out))
    assert result.returncode == 0, result.stderr
    report = json.loads(out.read_text())
    assert report["df"] == 9 and report["det"]["curbase"][0] == 0
    # One relative deviation of -1 and five of +0.2, with nine pooled df.
    assert report["pooled_cv"] == pytest.approx(((1 + 5 * 0.2**2) / 9) ** 0.5)


@pytest.mark.parametrize("groups", [{}, {"a": []}, {"a": [1]}, {"a": [0, 0]}])
def test_undefined_relative_spread_has_no_estimate(groups):
    with pytest.raises(ValueError, match="fit-only"):
        pooled_cv(groups)


def _floor_report(root):
    out = root / "report.json"
    result = run(root, "--json", str(out))
    assert result.returncode == 0, result.stderr
    return result.stdout, json.loads(out.read_text())


def _ranking(root, **groups):
    _tree(root, spread=0)
    for group, counts in groups.items():
        for arm, count in zip(GROUPS[group], counts, strict=True):
            _arm(root, arm, count)
    stdout, report = _floor_report(root)
    prediction = next(
        line for line in stdout.splitlines() if line.startswith("prediction 2 ")
    )
    return prediction, report


def test_zero_spread_does_not_credit_the_first_group(tmp_path):
    prediction, report = _ranking(tmp_path)
    assert "TIE" in prediction and "MET" not in prediction and "MISS" not in prediction
    assert report["noisiest"] is None
    assert report["tied_noisiest"] == sorted(GROUPS)
    assert report["pooled_cv"] == 0 and report["df"] == 9


def test_curbase_can_share_the_highest_nonzero_cv(tmp_path):
    # Both sample CVs are 0.2 despite different group sizes and means.
    prediction, report = _ranking(
        tmp_path, curbase=[7, 9, 10, 10, 11, 13], nosamecur=[16, 20, 24]
    )
    assert "TIE" in prediction and "curbase, nosamecur" in prediction
    assert report["noisiest"] is None
    assert report["tied_noisiest"] == ["curbase", "nosamecur"]


def test_tied_leaders_above_curbase_still_mean_a_miss(tmp_path):
    # Rescaling preserves CV, even if float stdev / mean differs by one ulp.
    prediction, report = _ranking(tmp_path, nosamecur=[1, 1, 3], anchor10cov=[3, 3, 9])
    assert "MISS" in prediction and "anchor10cov, nosamecur" in prediction
    assert report["noisiest"] is None
    assert report["tied_noisiest"] == ["anchor10cov", "nosamecur"]


def test_same_displayed_cv_does_not_force_a_tie(tmp_path):
    prediction, report = _ranking(
        tmp_path,
        curbase=[700000, 900000, 1000000, 1000000, 1100000, 1300000],
        nosamecur=[800000, 1000000, 1200001],
    )
    assert "MISS" in prediction and "nosamecur" in prediction
    assert report["noisiest"] == "nosamecur" and "tied_noisiest" not in report


def test_zero_fit_spread_withholds_interval_and_design_advice(tmp_path):
    stdout, report = _floor_report(_tree(tmp_path, spread=0))
    assert report["pooled_cv"] == 0 and report["df"] == 9
    assert report["ci"] is None and report["mde_3v3"] is None
    assert report["band"] == "CURBASE WAS UNREPRESENTATIVE"
    assert report["prediction1_met"] is False
    assert stdout.count("95% CI unavailable") == 2  # fit-only and curbase
    assert "MDE at 3v3 unavailable" in stdout and "zero variance" in stdout
    assert "Quote the pooled figure" not in stdout
    assert "20.8%" not in stdout and "95% CI 0.0000, 0.0000" not in stdout
    assert report["stock_pooled_cv"] > 0 and "[95% CI 0." in stdout


def test_zero_stock_spread_preserves_fit_interval(tmp_path):
    _tree(tmp_path)
    for arms in STOCK.values():
        for arm in arms:
            _arm(tmp_path, arm, 100)
    stdout, report = _floor_report(tmp_path)
    stock = next(line for line in stdout.splitlines() if "pooled stock CV" in line)
    assert report["stock_pooled_cv"] == 0
    assert "95% CI unavailable" in stock and "df=9" in stock
    assert report["ci"][0] < report["pooled_cv"] < report["ci"][1]
    assert report["mde_3v3"] > 0
    # Six scores spaced by 25,000 around a mean of 2,987,500.
    assert "curbase alone gave 3.6%" in stdout


def test_one_pixel_of_spread_is_not_printed_as_zero(tmp_path):
    _tree(tmp_path, spread=0)
    _arm(tmp_path, GROUPS["nosamecur"][0], 2_900_001)
    stdout, report = _floor_report(tmp_path)
    assert 0 < report["ci"][0] < report["pooled_cv"] < report["ci"][1]
    assert report["mde_3v3"] > 0
    pooled = next(line for line in stdout.splitlines() if "POOLED fit-only CV" in line)
    assert "0.0000" not in pooled and "unavailable" not in pooled
    assert "MDE at 3v3 from the pooled CV: 0.0%" not in stdout
    assert "20.8%" not in stdout
    curbase = next(line for line in stdout.splitlines() if "curbase alone" in line)
    assert "95% CI unavailable" in curbase and "df=5" in curbase
