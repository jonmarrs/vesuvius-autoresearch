"""look_first.py: windows in the glyph order finding 138 tested, cropped from the reading images at the right columns."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TRIAGE = ROOT / "repro/first_letters/triage"
sys.path.insert(0, str(TRIAGE))
_spec = importlib.util.spec_from_file_location("look_first", TRIAGE / "look_first.py")
assert _spec and _spec.loader
lf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lf)


def _summary(tmp_path: Path) -> Path:
    s = tmp_path / "summary"
    (s / "images_reading").mkdir(parents=True)
    for name, width in (("w010", 6000), ("w011", 4000)):
        # each column's value is its map column modulo 256, so a crop shows which map columns it holds
        cols = np.arange(width) % 256
        img = np.tile(cols, (40, 1)).astype(np.uint8)
        flip = name == "w011"
        Image.fromarray(img[:, ::-1] if flip else img).save(
            s / "images_reading" / f"{name}.png"
        )
    (s / "orientation.json").write_text(
        json.dumps(
            {
                "w010": {"flip_lr": False, "flip_ud": True},
                "w011": {"flip_lr": True, "flip_ud": False},
            }
        )
    )
    return s


RECORD = {
    "windings": {
        "w010": [
            {"x0": 0, "glyph": 10.0},
            {"x0": 1300, "glyph": 12.0},
            {"x0": 3400, "glyph": 11.0},
        ],
        "w011": [
            {"x0": 0, "glyph": 12.0},
            {"x0": 1300, "glyph": None},
            {"x0": 1400, "glyph": 13.0},
        ],
    }
}


def test_the_order_is_glyph_rank_and_unscored_windows_are_left_out(tmp_path):
    out = lf.build(_summary(tmp_path), RECORD, first=2)
    got = [(r["rank"], r["winding"], r["x0"]) for r in out["order"]]
    # 13.0 first; the two 12.0 tie, broken by winding then x0; w011's unscored window is not ranked
    assert got == [
        (1, "w011", 1400),
        (2, "w010", 1300),
        (3, "w011", 0),
        (4, "w010", 3400),
        (5, "w010", 0),
    ]
    assert out["windows"] == 5


def test_crops_hold_the_scored_map_columns_in_reading_orientation(tmp_path):
    s = _summary(tmp_path)
    out = lf.build(s, RECORD, first=2)
    first, second = out["order"][:2]
    # w011 is mirrored: map columns 1400..4000 sit at reading columns 0..2600, in reverse
    assert first["columns_in_reading_image"] == [0, 2600]
    crop = np.asarray(Image.open(s / first["crop"]))
    assert crop.shape == (40, 2600)
    assert crop[0, 0] == (4000 - 1) % 256 and crop[0, -1] == 1400 % 256
    # w010 is not mirrored: map columns 1300..3900
    assert second["columns_in_reading_image"] == [1300, 3900]
    crop = np.asarray(Image.open(s / second["crop"]))
    assert crop[0, 0] == 1300 % 256 and crop[0, -1] == 3899 % 256
    assert out["order"][2]["crop"] is None  # only the first windows are cropped


def test_the_page_and_record_stay_in_the_summary_folder(tmp_path):
    s = _summary(tmp_path)
    lf.build(s, RECORD, first=2)
    made = sorted(
        p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()
    )
    assert made == [
        "summary/images_reading/w010.png",
        "summary/images_reading/w011.png",
        "summary/look_first.html",
        "summary/look_first.json",
        "summary/look_first/001_w011_x1400.png",
        "summary/look_first/002_w010_x1300.png",
        "summary/orientation.json",
    ]
    page = (s / "look_first.html").read_text()
    assert "says nothing about where text is" in page and "href='index.html'" in page
    assert page.count("<figure>") == 2 and page.count("<tr><td>") == 5
    assert "13.0" not in page  # the page orders; scores stay in the record


def test_a_window_at_the_end_is_cut_to_the_image():
    assert lf.reading_columns(3400, 6000, False) == (3400, 6000)
    assert lf.reading_columns(3400, 6000, True) == (0, 2600)
    assert lf.reading_columns(5000, 6000, False) == (5000, 6000)


def test_windings_marked_near_the_estimated_axis_are_marked_on_the_look_first_page(
    tmp_path,
):
    s = _summary(tmp_path)
    (s / "near_axis.json").write_text(json.dumps({"threshold_voxels": 1000.0, "windings": {
        "w010": {"distance_voxels": 400.0, "near": True}, "w011": {"distance_voxels": 1500.0, "near": False}}}))  # fmt: skip
    out = lf.build(s, RECORD, first=2)
    assert {r["winding"]: r["near_axis"] for r in out["order"]} == {
        "w010": True,
        "w011": False,
    }
    page = (s / "look_first.html").read_text()
    marked = "w010</a>" + lf.NEAR_AXIS_NOTE
    assert (
        page.count(marked) == 1 + 3
    )  # the first two include one w010 window; the table has all three
    assert (
        "w011</a>" + lf.NEAR_AXIS_NOTE not in page
        and "This read's scroll axis is estimated" in page
    )


def test_a_read_on_a_published_axis_has_no_mark(tmp_path):
    s = _summary(tmp_path)
    out = lf.build(s, RECORD, first=2)
    assert all("near_axis" not in r for r in out["order"])
    page = (s / "look_first.html").read_text()
    assert lf.NEAR_AXIS_NOTE not in page and "estimated" not in page


# --- review of #568: the command, the record it writes, and run_look_first.sh on stubs ---------------------------


def test_the_command_writes_the_record_it_builds_with_the_first_it_is_given(
    tmp_path, capsys
):
    s = _summary(tmp_path)
    record = tmp_path / "glyph.json"
    record.write_text(json.dumps(RECORD))
    assert lf.main([str(s), str(record), "--first", "1"]) == 0
    written = json.loads((s / "look_first.json").read_text())
    assert written["first"] == 1 and written["windows"] == 5
    assert [r["crop"] for r in written["order"]] == [
        "look_first/001_w011_x1400.png",
        None,
        None,
        None,
        None,
    ]
    assert written["order"][0] == {
        "rank": 1,
        "winding": "w011",
        "x0": 1400,
        "columns_in_reading_image": [0, 2600],
        "glyph": 13.0,
        "crop": "look_first/001_w011_x1400.png",
    }
    assert [r["glyph"] for r in written["order"]] == [13.0, 12.0, 12.0, 11.0, 10.0]
    assert (
        capsys.readouterr().out
        == f"{s / 'look_first.html'}: 5 windows, the first 1 as crops\n"
    )


def test_the_command_crops_the_first_ten_by_default(tmp_path):
    s = _summary(tmp_path)
    record = tmp_path / "glyph.json"
    record.write_text(json.dumps(RECORD))
    lf.main([str(s), str(record)])
    assert json.loads((s / "look_first.json").read_text())["first"] == 10
    assert len(list((s / "look_first").iterdir())) == 5


def test_a_page_built_again_replaces_its_crops_and_record(tmp_path):
    s = _summary(tmp_path)
    first = lf.build(s, RECORD, first=2)
    page = (s / "look_first.html").read_text()
    assert lf.build(s, RECORD, first=2) == first
    assert (s / "look_first.html").read_text() == page
    assert sorted(p.name for p in (s / "look_first").iterdir()) == [
        "001_w011_x1400.png",
        "002_w010_x1300.png",
    ]


def test_the_page_gives_each_window_s_columns_in_the_reading_image(tmp_path):
    import re

    s = _summary(tmp_path)
    lf.build(s, RECORD, first=2)
    page = (s / "look_first.html").read_text()
    assert "w011</a>, columns 0 to 2600</figcaption>" in page
    assert "w010</a>, columns 1300 to 3900</figcaption>" in page
    rows = re.findall(
        r"<tr><td>(\d+)</td><td><a [^>]*>(w\d+)</a></td><td>(\d+) to (\d+)</td></tr>",
        page,
    )
    assert rows == [
        ("1", "w011", "0", "2600"),
        ("2", "w010", "1300", "3900"),
        ("3", "w011", "1400", "4000"),
        ("4", "w010", "3400", "6000"),
        ("5", "w010", "0", "2600"),
    ]
    assert "<h2>The first 2</h2>" in page


_LOOK_PYTHON_STUB = """#!/usr/bin/env bash
echo "python $(basename "$2") ${*:3}" >> "$CALLS"
[ "${FAIL_AT:-}" = "$(basename "$2")" ] && exit 3
exit 0
"""


def _look_first_run(tmp_path, scroll, *args, reading=True, **env):
    """Run a copy of run_look_first.sh beside a copy of the band env.sh, the Python a logging stub."""
    import shutil
    import subprocess

    first = tmp_path / "repo" / "repro" / "first_letters"
    for rel in ("triage/run_look_first.sh", "eligible_band/env.sh"):
        (first / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / "repro/first_letters" / rel, first / rel)
    (first / "pherc343" / "mesh_step").mkdir(
        parents=True, exist_ok=True
    )  # env.sh's TOOLS
    tmp_path.mkdir(exist_ok=True)
    python = tmp_path / "python_stub"
    python.write_text(_LOOK_PYTHON_STUB)
    python.chmod(0o755)
    calls = tmp_path / "calls.log"
    calls.touch()
    fl = tmp_path / "fl"
    r = fl / f"{scroll.lower()}_band"
    if reading:
        (r / "work" / "studio_fulldense" / "summary" / "images_reading").mkdir(
            parents=True
        )
    done = subprocess.run(
        ["bash", str(first / "triage" / "run_look_first.sh"), *args],
        env={
            "PATH": "/usr/bin:/bin",
            "FL_ROOT": str(fl),
            "FL_SCROLL": scroll,
            "PYW": str(python),
            "CALLS": str(calls),
            **env,
        },  # fmt: skip
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    return done, calls.read_text().splitlines(), r


def test_the_run_scores_the_arm_s_windows_then_writes_the_page(tmp_path):
    """PHerc. 0125 runs without a direction (the scoring does not use it); PHerc. 0800 is scored at its own scan's
    resolution."""
    for scroll, um in (("PHerc0125", "9.362"), ("PHerc0800", "8.640")):
        done, calls, r = _look_first_run(tmp_path / scroll, scroll, "fulldense")
        out, fl = r / "work" / "studio_fulldense", tmp_path / scroll / "fl"
        assert done.returncode == 0, done.stderr
        assert calls == [
            f"python glyph.py score {out}/glyph.json {out}/maps {r}/work/render_fulldense "
            f"{r}/work/windings_fulldense.txt --weights {fl}/triage_inputs/gA.pt --um {um}",
            f"python look_first.py {out}/summary {out}/glyph.json",
        ]


def test_the_run_stops_when_the_score_fails(tmp_path):
    done, calls, _ = _look_first_run(
        tmp_path, "PHerc0211", "fulldense", FAIL_AT="glyph.py"
    )
    assert done.returncode == 3
    assert [c.split()[1] for c in calls] == ["glyph.py"]


def test_the_run_needs_the_band_page_s_reading_images_and_an_arm(tmp_path):
    done, calls, _ = _look_first_run(
        tmp_path / "a", "PHerc0211", "fulldense", reading=False
    )
    assert (
        done.returncode == 2
        and "run band_index.py first" in done.stderr
        and calls == []
    )
    done, calls, _ = _look_first_run(tmp_path / "b", "PHerc0211")
    assert (
        done.returncode != 0
        and "usage: FL_SCROLL=PHercNNNN run_look_first.sh ARM" in done.stderr
    )
    assert calls == []
