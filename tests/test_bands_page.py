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


def _rows(root: Path, *args: str) -> list[list[str]]:
    out = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), str(root), *args],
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
    assert r257[1:7] == ["not checked", "142", "104", "620", "38", "ON_SHEETS"]
    assert (
        r826[5] == "none (published axis)" and r826[6] == "in the finding&#x27;s report"
    )
    assert (
        "href='pherc0257_band/work/studio_fulldense/summary/look_first.html'" in r257[8]
    )
    assert "href='pherc0826_band/work/studio_outer80/summary/index.html'" in r826[8]
    page = (tmp_path / "look_here.html").read_text()
    assert "was not checked" in page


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


def _eligibility(path: Path, scrolls: list[str], key: str = "first-letters-2027"):
    # the shape of villa's scrollprize.org/src/data/prizeEligibility.json
    path.write_text(
        json.dumps(
            {
                "grand-prize-2027": [
                    {"scroll": "PHerc0358", "volume": "1"},
                    {"scroll": "PHerc0257", "volume": "2"},
                ],
                key: [{"scroll": s, "volume": "0"} for s in scrolls],
            }
        )
    )
    return path


def test_a_scroll_off_the_first_letters_list_is_marked_and_listed_last(tmp_path):
    root = tmp_path / "fl"
    for run in ("pherc0125_band", "pherc0257_band", "pherc0358_band", "pherc0813_band"):
        _band(root, run, "fulldense", 10, 60)
    # PHerc0358 is on the Grand Prize list only, as on villa main after #3041
    elig = _eligibility(tmp_path / "e.json", ["PHerc0125", "PHerc0257", "PHerc0813"])
    rows = _rows(
        root, "--eligibility", str(elig), "--eligibility-source", "villa 728f25be9"
    )
    assert [(r[0], r[1]) for r in rows] == [
        ("PHerc. 0125", "yes"),
        ("PHerc. 0257", "yes"),
        ("PHerc. 0813", "yes"),
        ("PHerc. 0358", "no: skip for First Letters"),
    ]
    page = (root / "look_here.html").read_text()
    assert "First Letters list read from villa 728f25be9." in page


def test_the_eligibility_file_must_hold_one_first_letters_list(tmp_path):
    root = tmp_path / "fl"
    _band(root, "pherc0257_band", "fulldense", 10, 60)
    for elig in (
        _eligibility(tmp_path / "renamed.json", ["PHerc0257"], key="letters"),
        tmp_path / "two.json",
    ):
        if elig.name == "two.json":
            elig.write_text(
                json.dumps({"first-letters-2027": [], "first-letters-2028": []})
            )
        out = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), str(root), "--eligibility", str(elig),
             "--eligibility-source", "x"],
            capture_output=True,
            text=True,
        )  # fmt: skip
        assert out.returncode != 0 and "expected one first-letters list" in out.stderr
        assert not (root / "look_here.html").exists()


def test_eligibility_without_its_source_is_refused(tmp_path):
    root = tmp_path / "fl"
    _band(root, "pherc0257_band", "fulldense", 10, 60)
    elig = _eligibility(tmp_path / "e.json", ["PHerc0257"])
    out = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), str(root), "--eligibility", str(elig)],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 2 and "--eligibility-source" in out.stderr
    assert not (root / "look_here.html").exists()
