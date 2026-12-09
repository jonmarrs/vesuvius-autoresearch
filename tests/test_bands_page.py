"""bands_page.py: one local entry page linking every eligible band's pages, from the JSON beside them, no image."""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "repro/first_letters/triage/bands_page.py"


def _band(
    root: Path, run: str, arm: str, windings: int, windows: int, near=None, verdict=None
):
    s = root / run / "work" / f"studio_{arm}" / "summary"
    s.mkdir(parents=True)
    (s / "look_first.html").write_text("<p>page</p>")
    (s / "index.html").write_text("<p>page</p>")
    (s / "summary.json").write_text(
        json.dumps({"windings": {f"w{i:03d}": {} for i in range(windings)}})
    )
    (s / "look_first.json").write_text(
        json.dumps({"first": 10, "windows": windows, "order": []})
    )
    if near is not None:
        marks = {
            f"w{i:03d}": {"distance_voxels": 100.0 * i, "near": i < near}
            for i in range(windings)
        }
        (s / "near_axis.json").write_text(
            json.dumps({"threshold_voxels": 1000.0, "windings": marks})
        )
    if verdict is not None:
        (root / run / "work" / "fit_verdict.json").write_text(
            json.dumps({"verdict": verdict})
        )


def _rows(root: Path) -> list[list[str]]:
    out = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), str(root)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "look_here.html" in out.stdout
    page = (root / "look_here.html").read_text()
    rows = re.findall(r"<tr>(.*?)</tr>", page)[1:]
    return [re.findall(r"<td>(.*?)</td>", r) for r in rows]


def test_one_row_per_band_with_its_numbers_and_relative_links(tmp_path):
    _band(
        tmp_path, "pherc0257_band", "fulldense", 104, 620, near=38, verdict="ON_SHEETS"
    )
    _band(tmp_path, "pherc0826_band", "outer80", 70, 428)
    rows = _rows(tmp_path)
    assert [r[0] for r in rows] == [
        "PHerc. 0257",
        "PHerc. 0826",
    ]  # listed by scroll, not ranked
    r257, r826 = rows
    assert r257[1:6] == ["142", "104", "620", "38", "ON_SHEETS"]
    assert (
        r826[4] == "none (published axis)" and r826[5] == "in the finding&#x27;s report"
    )
    assert (
        "href='pherc0257_band/work/studio_fulldense/summary/look_first.html'" in r257[7]
    )
    assert "href='pherc0826_band/work/studio_outer80/summary/index.html'" in r826[7]


def test_a_band_without_pages_is_left_out_and_no_image_is_referenced(tmp_path):
    _band(
        tmp_path, "pherc0191_band", "fulldense", 115, 700, near=40, verdict="ON_SHEETS"
    )
    (tmp_path / "pherc0125_band" / "work").mkdir(
        parents=True
    )  # a band whose read has not made its pages
    rows = _rows(tmp_path)
    assert [r[0] for r in rows] == ["PHerc. 0191"]
    page = (tmp_path / "look_here.html").read_text()
    assert not re.search(r"\.(png|jpe?g|tif)", page) and "<img" not in page
    assert "the images stay on this machine" in page


def test_the_bands_listed_are_the_eligible_reads_and_their_findings():
    sys.path.insert(0, str(SCRIPT.parent))
    import bands_page

    assert {run: finding for run, _, finding in bands_page.BANDS} == {
        "pherc0125_band": 139,
        "pherc0191_band": 144,
        "pherc0257_band": 142,
        "pherc0358_band": 126,
        "pherc0800_band": 133,
        "pherc0813_band": 129,
        "pherc0826_band": 125,
    }
