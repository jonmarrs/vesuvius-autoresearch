"""The fit-only floor rule, tested before any arm scored.

The property that matters most: positive CVs include their intervals, and
a partial sample is refused. Both are structural answers to a pattern this
project has repeated three times.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "analyse_fit_only_floor.py"
TREE = "be09a85035059fd83471b1632b5898c62f2c65b1"
IMAGE = "image_id=sha256:common"
MODE = "flatten_deterministic=1"


def _fake(tmp: Path, det: dict, stock: dict) -> Path:
    for tag, v in stock.items():
        d = tmp / f"outer_{tag}" / "ink_metric"
        d.mkdir(parents=True)
        (d / "metrics.json").write_text(json.dumps({"summary": {"total_fg_pixels": v}}))
    for tag, v in det.items():
        i = tag.split("_s")[1]
        d = tmp / f"detfit_s{i}" / "ink_metric"
        d.mkdir(parents=True)
        (d / "metrics.json").write_text(json.dumps({"summary": {"total_fg_pixels": v}}))
        (d.parent / "VILLA_SHA").write_text(TREE + "\n")
        (d.parent / "RENDER_IMAGE").write_text(f"{IMAGE}\n{MODE}\n")
    return tmp


def run(tmp: Path, *args: str):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--spiral-out", str(tmp), *args],
        capture_output=True,
        text=True,
    )


TAGS = [f"curbase_s{i}" for i in range(4, 10)]
BASE = 3_000_000


def test_partial_sample_is_refused(tmp_path):
    stock = {t: BASE for t in TAGS}
    det = {t: BASE for t in TAGS[:5]}  # five of six
    r = run(_fake(tmp_path, det, stock))
    assert r.returncode != 0
    assert "refused" in (r.stdout + r.stderr)


def test_cv_is_never_printed_without_its_interval(tmp_path):
    stock = {t: BASE for t in TAGS}
    det = {t: BASE + 30000 * k for k, t in enumerate(TAGS)}
    r = run(_fake(tmp_path, det, stock))
    assert r.returncode == 0, r.stderr
    for line in r.stdout.splitlines():
        if "CV" in line and re.search(r"\b0\.\d{4}\b", line):
            assert "95% CI" in line and "df=" in line, f"bare CV: {line!r}"


def test_bands_follow_the_registration(tmp_path):
    stock = {t: BASE for t in TAGS}
    tight = {t: BASE + 15000 * k for k, t in enumerate(TAGS)}  # CV ~0.9%
    loose = {t: BASE + 150000 * k for k, t in enumerate(TAGS)}  # CV ~8%
    assert "FLATTEN WAS MOST OF IT" in run(_fake(tmp_path / "a", tight, stock)).stdout
    assert "FIT RNG DOMINATES" in run(_fake(tmp_path / "b", loose, stock)).stdout


def test_thresholds_match_the_registration():
    assert "LO, HI = 0.030, 0.055" in SCRIPT.read_text()


def test_interval_arithmetic_is_chi_square():
    sys.path.insert(0, str(REPO / "scripts"))
    from analyse_fit_only_floor import cv_ci

    interval = cv_ci(0.0742, 5)
    assert interval is not None
    lo, hi = interval
    assert 0.046 < lo < 0.047 and 0.18 < hi < 0.183  # known df=5 values


def _report(tmp_path, det):
    root = _fake(tmp_path, det, {t: BASE + k for k, t in enumerate(TAGS)})
    out = root / "report.json"
    r = run(root, "--json", str(out))
    assert r.returncode == 0, r.stderr
    return r.stdout, json.loads(out.read_text())


def test_constant_positive_scores_keep_observations_without_claiming_precision(
    tmp_path,
):
    counts = dict.fromkeys(TAGS, BASE)
    stdout, report = _report(tmp_path, counts)
    assert report["det"] == counts and report["df"] == 5 and report["cv"] == 0
    assert report["ci"] is None and report["mde_3v3"] is None
    assert report["band"] == "FLATTEN WAS MOST OF IT"
    assert "95% CI unavailable" in stdout and "MDE at 3v3 unavailable" in stdout
    assert "spans a factor" not in stdout and "materially cheaper" not in stdout
    assert report["top"] is None and report["tied_top"] == TAGS
    assert "prediction 2" in stdout and "TIE" in stdout
    assert "mean det-vs-stock shift" in stdout


def test_one_pixel_of_spread_preserves_interval_and_winner(tmp_path):
    stdout, report = _report(
        tmp_path, {**dict.fromkeys(TAGS, BASE), "curbase_s6": BASE + 1}
    )
    assert 0 < report["ci"][0] < report["cv"] < report["ci"][1]
    assert report["mde_3v3"] > 0
    assert report["top"] == "curbase_s6" and "tied_top" not in report
    assert "prediction 2 was curbase_s6 -> MET" in stdout
    assert "95% CI 0.0000, 0.0000" not in stdout
    assert "MDE at 3v3 from this CV: 0.0%" not in stdout


@pytest.mark.parametrize(
    "case", ["zero_mean", "zero_stock", "negative", "missing_stock"]
)
def test_undefined_comparison_preserves_prior_report(tmp_path, case):
    det = dict.fromkeys(TAGS, 0 if case == "zero_mean" else BASE)
    stock = dict.fromkeys(TAGS, BASE)
    if case == "zero_stock":
        stock[TAGS[-1]] = 0
    elif case == "negative":
        det[TAGS[-1]] = -1
    elif case == "missing_stock":
        del stock[TAGS[-1]]
    out = tmp_path / "prior.json"
    out.write_text("previous report")
    r = run(_fake(tmp_path, det, stock), "--json", str(out))
    assert r.returncode != 0 and "Traceback" not in r.stderr
    expected = "zero mean" if case == "zero_mean" else "s9"
    assert expected in r.stderr
    assert "FIT-ONLY NOISE FLOOR" not in r.stdout
    assert out.read_text() == "previous report"


@pytest.mark.parametrize(
    "second,verdict", [("curbase_s6", "TIE"), ("curbase_s7", "MISS")]
)
def test_shared_top_scores_preserve_nonzero_spread(tmp_path, second, verdict):
    det = dict.fromkeys(TAGS, BASE)
    det["curbase_s4"] = det[second] = BASE + 1000
    stdout, report = _report(tmp_path, det)
    assert report["top"] is None and report["tied_top"] == ["curbase_s4", second]
    assert report["cv"] > 0 and report["ci"] is not None
    assert f"prediction 2 was curbase_s6 -> {verdict}" in stdout


@pytest.mark.parametrize(
    "file,record",
    [
        ("VILLA_SHA", None),
        ("VILLA_SHA", TREE + "\nother"),
        ("VILLA_SHA", "a" * 40),
        ("RENDER_IMAGE", None),
        ("RENDER_IMAGE", f"image_id=unknown {MODE}"),
        ("RENDER_IMAGE", f"image_id=sha256:other {MODE}"),
        ("RENDER_IMAGE", f"{IMAGE} image_id=other {MODE}"),
        ("RENDER_IMAGE", IMAGE),
        ("RENDER_IMAGE", f"{IMAGE} flatten_deterministic=0"),
        ("RENDER_IMAGE", f"{IMAGE} flatten_deterministic=0 {MODE}"),
    ],
)
def test_unverified_render_preserves_report(tmp_path, file, record):
    counts = dict.fromkeys(TAGS, BASE)
    root = _fake(tmp_path, counts, counts)
    path = root / "detfit_s9" / file
    if record is None:
        path.unlink()
    else:
        path.write_text(record)
    out = root / "report.json"
    out.write_text("prior report")
    r = run(root, "--json", str(out))
    assert r.returncode != 0 and "Traceback" not in r.stderr
    assert "detfit_s9" in r.stderr and file in r.stderr
    assert not r.stdout and out.read_text() == "prior report"


def test_agreement_on_wrong_tree_is_insufficient(tmp_path):
    counts = dict.fromkeys(TAGS, BASE)
    root = _fake(tmp_path, counts, counts)
    for path in root.glob("detfit_*/VILLA_SHA"):
        path.write_text("a" * 40)
    r = run(root)
    assert r.returncode != 0 and "VILLA_SHA" in r.stderr and not r.stdout


def test_identical_repeated_records_allow_analysis(tmp_path):
    counts = dict.fromkeys(TAGS, BASE)
    root = _fake(tmp_path, counts, counts)
    arm = root / "detfit_s4"
    (arm / "VILLA_SHA").write_text(f"{TREE}\n{TREE}\n")
    (arm / "RENDER_IMAGE").write_text(f"{IMAGE} {MODE}\n{IMAGE} {MODE}\n")
    r = run(root)
    assert r.returncode == 0 and "BAND:" in r.stdout
