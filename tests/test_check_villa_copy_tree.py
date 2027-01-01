"""Exercise the historical provenance CLI with synthetic trees and an offline gh."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_villa_copy_tree.py"


@pytest.fixture
def study(tmp_path, monkeypatch):
    gh = tmp_path / "gh"
    gh.write_text(
        f"#!{sys.executable}\n"
        + r"""
import hashlib, json, os, sys
with open("requests", "a") as out:
    print(sys.argv[2], file=out)
if "/compare/" in sys.argv[2]:
    sha = hashlib.sha1(b"blob 3\0new").hexdigest()
    print(json.dumps({"ahead_by": 16, "files": [
        {"filename": "lasagna/added", "status": "added", "sha": sha},
        {"filename": "lasagna/gone", "status": "removed"},
        {"filename": "vesuvius/src/a b", "status": "modified", "sha": sha},
        {"filename": "other/file", "status": "modified", "sha": sha},
    ]}))
elif os.getenv("LOOKUP_FAILURE") == "null":
    print(json.dumps({"sha": None}))
elif "added" in sys.argv[2] or os.getenv("LOOKUP_FAILURE"):
    sys.exit(1)
else:
    print(json.dumps({"sha": hashlib.sha1(b"blob 3\0old").hexdigest()}))
"""
    )
    gh.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    copy = tmp_path / "fit copy"
    arm = tmp_path / "renders/outer_curbase_s1"
    for root in (copy, arm):
        (root / "lasagna").mkdir(parents=True)
        (root / "vesuvius/src").mkdir(parents=True)
    (copy / "lasagna/gone").write_bytes(b"old")
    (copy / "vesuvius/src/a b").write_bytes(b"old")
    (arm / "lasagna/added").write_bytes(b"new")
    (arm / "vesuvius/src/a b").write_bytes(b"other")
    (arm / "VILLA_SHA").write_text("marker\n")
    (arm.parent / "outer_other").mkdir()
    return ["--copy", str(copy), "--spiral-out", str(arm.parent)]


def run_check(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=10
    )


def test_help_is_offline(study):
    result = run_check("--help")
    assert result.returncode == 0
    assert not Path("requests").exists()
    assert "--spiral-out" in result.stdout


def test_one_snapshot_for_fit_and_render(study):
    result = run_check(*study)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "d8c5f488a..be09a8503: 16 commits, 4 files",
        "OLD      lasagna/added",
        "OLD      lasagna/gone",
        "OLD      vesuvius/src/a b",
        "{'OLD': 3}",
        "outer_curbase_s1             {'NEW': 2, 'NEITHER': 1}  VILLA_SHA=marker",
    ]
    assert Path("requests").read_text().splitlines() == [
        "repos/ScrollPrize/villa/compare/d8c5f488a...be09a8503",
        "repos/ScrollPrize/villa/contents/lasagna/gone?ref=d8c5f488a",
        "repos/ScrollPrize/villa/contents/vesuvius/src/a%20b?ref=d8c5f488a",
    ]


@pytest.mark.parametrize(
    "missing",
    [
        "fit copy",
        "renders",
        "renders/outer_curbase_s1",
        "renders/outer_curbase_s1/lasagna",
    ],
)
def test_missing_tree_is_not_evidence(study, missing):
    Path(missing).rename("unavailable")
    result = run_check(*study)
    assert result.returncode != 0
    assert not result.stdout
    assert not Path("requests").exists()


@pytest.mark.parametrize("failure", ["nonzero", "null"])
def test_failed_lookup_is_not_absence(study, monkeypatch, failure):
    monkeypatch.setenv("LOOKUP_FAILURE", failure)
    result = run_check(*study)
    assert result.returncode != 0
    assert "lasagna/gone" in result.stderr
    assert not result.stdout
