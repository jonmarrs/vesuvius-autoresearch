"""Finding 138's rules: the glyph triage's windows and scores, the place on our windings, and the registered table."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


glyph = _load("glyph", "repro/first_letters/triage/glyph.py")
bt = _load("band_triage", "repro/first_letters/pherc0211_control/band_triage.py")


def test_constants_are_the_registered_ones():
    assert (glyph.WIN, glyph.STEP, glyph.MIN_ON, glyph.GWIN, glyph.GSTEP, glyph.ONSHEET, glyph.UM50) == (
        2600, 1300, 0.3, 128, 16, 0.7, 50.0,
    )  # fmt: skip
    assert glyph.COMMIT == "feabff6c54f95bd8e52a90e0a7a76881ee67d4cc"
    assert (
        glyph.WEIGHTS_SHA
        == "36ae0d6d9fdaac9d8681af75ec9be17e9317f7f77aa9422ea8ff8d09dd6f19ad"
    )
    assert (bt.MIN_PLACE_CELLS, bt.FIRST, bt.HIGH_SHARE) == (1000, 10, 0.05)


@pytest.mark.parametrize(
    "width, expected",
    [
        (2000, [0]),  # narrower than a window: one window, as theirs
        (2600, [0]),
        (3900, [0, 1300]),  # the second window ends at the winding's end
        (
            4580,
            [0, 1300, 1980],
        ),  # ours: a last window ending at the end, which theirs leaves unscored
        (5200, [0, 1300, 2600]),
    ],
)
def test_window_starts(width, expected):
    assert glyph.starts(width) == expected


@pytest.mark.parametrize(
    "rank, windows, places, expected",
    [
        (1, 600, 3, "TRIAGE_FINDS_THE_TEXT"),
        (10, 600, 3, "TRIAGE_FINDS_THE_TEXT"),
        (11, 600, 3, "TRIAGE_RANKS_THE_TEXT_HIGH"),
        (30, 600, 3, "TRIAGE_RANKS_THE_TEXT_HIGH"),  # 5% of 600
        (31, 600, 3, "TRIAGE_MISSES_THE_TEXT"),
        (
            11,
            100,
            3,
            "TRIAGE_MISSES_THE_TEXT",
        ),  # 5% of 100 is under ten: the line is ten
        (None, 600, 0, "BAND_READ_MISSES_THE_PLACE"),
        (None, 600, 2, "DOES_NOT_RUN"),  # place windows with no score
    ],
)
def test_the_registered_table(rank, windows, places, expected):
    assert bt.verdict(rank, windows, places) == expected


def test_a_window_holds_the_place_by_the_cells_in_its_columns():
    # winding 0's lattice is 10 cells wide: its cells 3 and 7 are lattice columns 3 and 7, render pixels 14 and 30;
    # the cell winding 1 gives and the point no winding reaches are not winding 0's
    which = np.array([[0, 0, 1, -1]])
    cell = np.array([[3, 7, 5, 0]])
    inside = np.array([[True, True, True, True]])
    columns = bt.place_cells(which, cell, inside, 0, 10)
    assert sorted(columns.tolist()) == [3 * 4 + 2, 7 * 4 + 2]
    counts = bt.window_counts(np.array([10] * 1500 + [3000] * 999), 4600)
    assert counts == [
        {"x0": 0, "place_cells": 1500},
        {"x0": 1300, "place_cells": 999},
        {"x0": 2000, "place_cells": 999},
    ]
    place = {"windows": {"w035": {"by_window": counts}}}
    assert bt.holds_place(place) == {("w035", 0)}  # 999 cells is under the 1,000 line


def test_the_rank_of_the_best_place_window():
    record = {"windings": {
        "w010": [{"x0": 0, "glyph": 15.0, "rows": 1.0}, {"x0": 1300, "glyph": None, "rows": None}],
        "w035": [{"x0": 0, "glyph": 14.0, "rows": 9.0}, {"x0": 1300, "glyph": 13.0, "rows": 2.0}],
        "w050": [{"x0": 0, "glyph": 14.0, "rows": 0.5}],
    }}  # fmt: skip
    order = bt.ranked(record)
    assert [(x["winding"], x["x0"]) for x in order] == [
        ("w010", 0),
        ("w035", 0),
        ("w050", 0),
        ("w035", 1300),
    ]
    assert bt.best_rank(order, {("w035", 1300)}) == 4
    assert bt.best_rank(order, {("w099", 0)}) is None


def test_the_verdict_record(tmp_path):
    record = {
        "windings": {
            f"w{n:03d}": [{"x0": 0, "glyph": float(n), "rows": 0.0}]
            for n in range(10, 40)
        }
    }
    place = {
        "windows": {
            "w035": {"place_cells": 5000, "by_window": [{"x0": 0, "place_cells": 5000}]}
        }
    }
    (tmp_path / "g.json").write_text(json.dumps(record))
    (tmp_path / "p.json").write_text(json.dumps(place))
    assert (
        bt.main(
            [
                "verdict",
                str(tmp_path / "t.json"),
                str(tmp_path / "g.json"),
                str(tmp_path / "p.json"),
            ]
        )
        == 0
    )
    out = json.loads((tmp_path / "t.json").read_text())
    assert out["registered"]["best_place_rank"] == 5  # w039..w035
    assert out["verdict"] == "TRIAGE_FINDS_THE_TEXT"
    assert out["described"]["place_windings_rank_by_best_window"] == {"w035": 5}


def test_a_winding_far_from_the_winner_is_not_carried():
    xyz = np.zeros((2, 2, 3))
    xyz[..., 0] = 500.0
    valid = np.ones((2, 2), bool)
    assert not bt.near_box(
        xyz, valid, np.array([0.0, 0, 0]), np.array([100.0, 100, 100])
    )
    xyz[0, 0] = [50, 50, 50]
    assert bt.near_box(xyz, valid, np.array([0.0, 0, 0]), np.array([100.0, 100, 100]))


def test_the_overlay_and_sub_windows():
    prob = np.zeros((900, 1300), np.float32)
    sheet = np.zeros(prob.shape, bool)
    sheet[:, :800] = True
    prob[sheet] = np.random.default_rng(0).random(sheet.sum())
    z = glyph.zscore(prob, sheet)
    assert abs(z[sheet].mean()) < 1e-4 and (z[~sheet] == 0).all()
    a, m = glyph.overlay(z, sheet, 9.362)
    assert a.shape == m.shape and ((a >= 0) & (a <= 1)).all() and not a[~m].any()
    ws = glyph.sub_windows(m)
    assert ws and all(m[y : y + 128, x : x + 128].mean() >= 0.7 for y, x in ws)


def test_the_row_score_needs_tiles():
    assert glyph.row_score(np.zeros((300, 300), np.float32), 9.362) == 0.0  # no sheet
    rows = np.zeros((1200, 2600), np.float32)
    rows[(np.arange(1200) // 25) % 20 < 4] = (
        3.0  # bands about 4.7 mm apart: rows of "ink"
    )
    rows += np.random.default_rng(1).normal(0, 0.3, rows.shape).astype(np.float32)
    assert glyph.row_score(rows, 9.362) > 3.0


def test_the_weights_are_checked(tmp_path):
    bad = tmp_path / "gA.pt"
    bad.write_bytes(b"not the weights")
    with pytest.raises(SystemExit, match="is not gA.pt"):
        glyph.load_model(bad)


def test_the_network_scores_every_sub_window_with_its_augmentation():
    torch = pytest.importorskip("torch")
    torch.manual_seed(0)
    net = glyph.glyph_net().eval()
    a = np.random.default_rng(2).random((140, 300)).astype(np.float32)
    m = np.ones(a.shape, bool)
    ws = glyph.sub_windows(m)
    s = glyph.logits(net, a, m, ws, bs=7)
    assert s.shape == (len(ws),) and np.isfinite(s).all()
    with torch.no_grad():  # the first sub-window by hand: the mean of five views
        A = torch.from_numpy(a[None, None, :128, :128].copy())
        M = torch.ones_like(A)
        views = [net(A, M)] + [
            net(torch.rot90(A, k, (2, 3)), torch.rot90(M, k, (2, 3))) for k in (1, 2, 3)
        ]
        views.append(net(A.flip(3), M.flip(3)))
        assert abs(float(sum(views) / 5) - float(s[ws.index((0, 0))])) < 1e-4


# --- review of #566: band_triage.py's edges, one rule at a time ---------------------------------------------------


def test_a_node_on_the_box_counts_and_an_invalid_node_does_not():
    """The box is closed at both ends, and only valid nodes of a winding can carry it near the winner."""
    lo, hi = np.array([0.0, 0, 0]), np.array([100.0, 100, 100])
    xyz = np.full((2, 2, 3), 500.0)
    valid = np.ones((2, 2), bool)
    xyz[0, 0] = [50, 50, 50]
    valid[0, 0] = False
    assert not bt.near_box(xyz, valid, lo, hi)
    for corner in (lo, hi):
        xyz[1, 1] = corner
        assert bt.near_box(xyz, valid, lo, hi)


def test_only_cells_inside_the_winners_mask_hold_the_place():
    which = np.array([[0, 0, 0]])
    cell = np.array([[1, 2, 3]])
    inside = np.array([[True, False, True]])
    columns = bt.place_cells(which, cell, inside, 0, 10)
    assert sorted(columns.tolist()) == [1 * 4 + 2, 3 * 4 + 2]


def test_a_window_counts_its_first_column_not_the_one_past_its_end():
    """glyph.py's windows are [x0, x0 + WIN): a cell at x0 is the window's, a cell at x0 + WIN is the next one's."""
    assert glyph.starts(5200) == [0, 1300, 2600]
    counts = bt.window_counts(np.array([0, 1300, 2600]), 5200)
    assert counts == [
        {"x0": 0, "place_cells": 2},
        {"x0": 1300, "place_cells": 2},
        {"x0": 2600, "place_cells": 1},
    ]
    place = {"windows": {"w035": {"by_window": [{"x0": 0, "place_cells": 1000}]}}}
    assert bt.holds_place(place) == {("w035", 0)}  # exactly the line holds the place


@pytest.mark.parametrize(
    ("rank", "expected"),
    [(31, "TRIAGE_RANKS_THE_TEXT_HIGH"), (32, "TRIAGE_MISSES_THE_TEXT")],
)
def test_the_high_line_rounds_five_percent_up(rank, expected):
    """5% of 610 windows is 30.5: the line is the 31st window."""
    assert bt.verdict(rank, 610, 1) == expected


def test_the_verdict_record_describes_what_it_does_not_register(tmp_path):
    """A place window with no glyph score is a place window but not a scored one; windings tie by number; the share
    above their p99 counts windows strictly above 9.06; the rows ranking is the rows score's."""
    record = {"windings": {
        "w010": [{"x0": 0, "glyph": 9.06, "rows": 1.0}],
        "w011": [{"x0": 0, "glyph": 9.07, "rows": 2.0}],
        "w012": [{"x0": 0, "glyph": 20.0, "rows": 0.5}, {"x0": 1300, "glyph": None, "rows": None}],
        "w013": [{"x0": 0, "glyph": 19.0, "rows": 3.0}],
        "w014": [{"x0": 0, "glyph": 20.0, "rows": 0.25}],
    }}  # fmt: skip
    by_window = [{"x0": 0, "place_cells": 5000}, {"x0": 1300, "place_cells": 5000}]
    place = {"windows": {
        "w012": {"place_cells": 5000, "by_window": by_window[1:]},
        "w013": {"place_cells": 5000, "by_window": by_window[:1]},
    }}  # fmt: skip
    (tmp_path / "g.json").write_text(json.dumps(record))
    (tmp_path / "p.json").write_text(json.dumps(place))
    assert (
        bt.main(
            [
                "verdict",
                str(tmp_path / "t.json"),
                str(tmp_path / "g.json"),
                str(tmp_path / "p.json"),
            ]
        )
        == 0
    )
    out = json.loads((tmp_path / "t.json").read_text())
    registered, described = out["registered"], out["described"]
    assert (
        registered["windows"],
        registered["place_windows"],
        registered["place_windows_scored"],
    ) == (5, 2, 1)
    assert registered["best_place_rank"] == 3  # w012 and w014 at 20, then w013
    assert described["best_place_rank_by_rows"] == 1
    assert described["windings_by_best_window"] == [
        "w012",
        "w014",
        "w013",
        "w011",
        "w010",
    ]
    assert described["share_of_windows_above_their_p99"] == 0.8


def test_the_verdict_record_s_lines_and_top_twenty(tmp_path):
    """210 windows: 5% is 10.5, so the high line is 11; the record keeps the first twenty windows."""
    record = {
        "windings": {
            f"w{n:03d}": [{"x0": 0, "glyph": float(n), "rows": 0.0}] for n in range(210)
        }
    }
    (tmp_path / "g.json").write_text(json.dumps(record))
    (tmp_path / "p.json").write_text(json.dumps({"windows": {}}))
    assert (
        bt.main(
            [
                "verdict",
                str(tmp_path / "t.json"),
                str(tmp_path / "g.json"),
                str(tmp_path / "p.json"),
            ]
        )
        == 0
    )
    out = json.loads((tmp_path / "t.json").read_text())
    assert out["registered"]["lines"] == {"first": 10, "high": 11}
    assert out["verdict"] == "BAND_READ_MISSES_THE_PLACE"
    assert [x["rank"] for x in out["described"]["top"]] == list(range(1, 21))


def test_the_command_does_not_replace_an_existing_record(tmp_path):
    out = tmp_path / "t.json"
    out.write_text("an earlier verdict")
    with pytest.raises(SystemExit, match="exists"):
        bt.main(
            ["verdict", str(out), str(tmp_path / "g.json"), str(tmp_path / "p.json")]
        )
    assert out.read_text() == "an earlier verdict"


# --- review of #566: glyph.py's lines and lattices, one rule at a time ---------------------------------------------


def test_the_z_score_needs_a_hundred_sheet_pixels():
    prob = np.random.default_rng(3).random((20, 20)).astype(np.float32)
    for count, normalized in ((99, False), (100, True)):
        sheet = np.zeros(prob.shape, bool)
        sheet.flat[:count] = True
        z = glyph.zscore(prob, sheet)
        assert bool(z.any()) is normalized
        if normalized:
            assert abs(z[sheet].mean()) < 1e-4 and abs(z[sheet].std() - 1) < 1e-3


def test_the_overlay_maps_z_and_keeps_only_cells_mostly_on_the_sheet():
    """At 50/3 um a pixel, a 3-pixel block is one 50 um cell. On the left, a full sheet at z 1.8 gives
    (1.8 - 0.9) / 1.8 = 0.5. On the right, five of each block's nine pixels are on the sheet: 5/9 is above the
    overlay's half but not the mask's 0.6, so those cells are masked and zero."""
    z = np.zeros((300, 300), np.float32)
    sheet = np.zeros(z.shape, bool)
    sheet[:, :150] = True
    rows = np.arange(300)[:, None] % 3
    cols = np.arange(300)[None, :] % 3
    sheet[:, 150:] = ((rows == 0) | ((rows == 1) & (cols < 2)))[:, 150:]
    z[:, :150], z[:, 150:] = 1.8, 3.6
    a, m = glyph.overlay(z, sheet, 50 / 3)
    assert a.shape == m.shape == (100, 100)
    assert m[:, :50].all() and not m[:, 50:].any()
    np.testing.assert_allclose(a[:, :50], 0.5, atol=1e-6)
    assert not a[:, 50:].any()


def test_a_cell_exactly_half_on_the_sheet_counts_toward_the_mask_but_not_the_values():
    """At 25/3 um a pixel the overlay is drawn at half the 3x-reduced grid. Of the four reduced cells, three are on
    the sheet and one is exactly half on it: the mask, 0.875, keeps the drawn cell, but the half cell's value is
    left out, so the drawn value is 3/4, not 1."""
    z = np.full((8, 8), 3.6, np.float32)
    z[4:6, 4:8] = 7.2
    sheet = np.ones(z.shape, bool)
    sheet[6:8, 4:8] = False
    a, m = glyph.overlay(z, sheet, 25 / 3)
    assert m.tolist() == [[True]]
    np.testing.assert_allclose(a, [[0.75]], atol=1e-6)


def test_the_sub_windows_include_the_last_row_and_column():
    ws = glyph.sub_windows(np.ones((140, 300), bool))
    assert {(0, 0), (12, 0), (0, 172), (12, 172)} <= set(ws)
    assert max(y for y, _ in ws) == 12 and max(x for _, x in ws) == 172


def _mean_net():
    pytest.importorskip("torch")
    import torch

    class MeanNet(torch.nn.Module):
        """A stand-in for the glyph network: each sub-window's score is its overlay's mean, whatever its turn."""

        def __init__(self):
            super().__init__()
            self.scale = torch.nn.Parameter(torch.ones(1))

        def forward(self, a, m):
            return (a * m).mean(dim=(1, 2, 3)) * self.scale

    return MeanNet()


def test_a_window_on_the_sheet_by_exactly_the_line_is_scored_with_its_best_sub_window():
    """A window with exactly 30% of its pixels on the sheet is still scored (glyph_win.py skips less). Its glyph
    score is its best sub-window's, here the one on a bright stripe, and no row score is computed when rows are
    off."""
    prob = np.zeros((140, 2600), np.float32)
    prob[:, 100:200] = 1.0
    sheet = np.zeros(prob.shape, bool)
    sheet[:, :780] = True
    (window,) = glyph.winding_windows(_mean_net(), prob, sheet, 50.0, rows=False)
    assert window["x0"] == 0 and window["on_sheet"] == 0.3 and window["rows"] is None
    a, m = glyph.overlay(glyph.zscore(prob, sheet), sheet, 50.0)
    means = [float(a[y : y + 128, x : x + 128].mean()) for y, x in glyph.sub_windows(m)]
    assert window["glyph"] == pytest.approx(max(means), abs=1e-3)
    assert max(means) > 0.5 > 2 * float(np.mean(means))


def test_a_window_with_no_score_is_left_out_but_a_score_of_zero_is_ranked():
    windows = [
        {"winding": "w010", "x0": 0, "glyph": 0.0},
        {"winding": "w011", "x0": 0, "glyph": None},
        {"winding": "w009", "x0": 1300, "glyph": -1.0},
    ]
    order = glyph.rank(windows, "glyph")
    assert [(w["winding"], w["glyph"]) for w in order] == [
        ("w010", 0.0),
        ("w009", -1.0),
    ]


@pytest.mark.parametrize(("width", "scored"), [(336, False), (384, True)])
def test_the_row_score_needs_eight_tiles(width, scored):
    """At 50 um a pixel, a tile is 2.5 mm: 12 cells of the 4x-reduced map, 48 pixels. A 48-pixel strip 336 pixels
    long holds seven tiles; 384 pixels, eight."""
    z = np.random.default_rng(5).normal(2.0, 0.5, (48, width)).astype(np.float32)
    score = glyph.row_score(z, 50.0)
    assert (score is not None) is scored


def test_the_row_score_reads_a_sheet_of_exactly_fifteen_percent():
    """A sheet covering exactly 15% of the reduced map is not "no sheet" (0.0); with no full tile it has no score."""
    z = np.zeros((80, 80), np.float32)
    z[:12] = 1.0
    assert glyph.row_score(z, 50.0) is None


def test_the_sheet_is_the_middle_layer_above_zero(tmp_path):
    import zarr

    store = tmp_path / "render.zarr"
    level = zarr.open_group(str(store), mode="w").create_dataset(
        "0", shape=(3, 2, 2), dtype="i2"
    )
    level[0] = 5
    level[1] = [[0, 7], [3, 0]]
    level[2] = 0
    assert glyph.sheet_of(store, (2, 2)).tolist() == [[False, True], [True, False]]
    with pytest.raises(SystemExit, match="the map is"):
        glyph.sheet_of(store, (2, 3))


# --- review of #566: fetch_glyph.sh and run_band_triage.sh, run on stubs -----------------------------------------

_LOG_STUB = """#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "$CALLS"
"""

_CURL_STUB = """#!/usr/bin/env bash
echo "curl $*" >> "$CALLS"
[ -n "${CURL_FAILS:-}" ] && exit 22
while [ "$#" -gt 0 ]; do [ "$1" = -o ] && { printf 'weights' > "$2"; shift; }; shift; done
"""

_SHA_STUB = """#!/usr/bin/env bash
echo "sha256sum $* $(cat)" >> "$CALLS"
"""


def _fetch(tmp_path, dest, *stubs, **env):
    """Run fetch_glyph.sh with curl, and optionally sha256sum, as logging stubs first on PATH."""
    import subprocess

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    for name, text in (("curl", _CURL_STUB), *stubs):
        (bin_dir / name).write_text(text)
        (bin_dir / name).chmod(0o755)
    calls = tmp_path / "calls.log"
    calls.touch()
    args = [] if dest is None else [str(dest)]
    done = subprocess.run(
        ["bash", str(ROOT / "repro/first_letters/triage/fetch_glyph.sh"), *args],
        env={"PATH": f"{bin_dir}:/usr/bin:/bin", "CALLS": str(calls), **env},
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    return done, calls.read_text().splitlines()


def test_the_fetch_reads_glyph_py_s_file_at_its_commit_and_checks_glyph_py_s_hash(
    tmp_path,
):
    dest = tmp_path / "weights"
    done, calls = _fetch(tmp_path, dest, ("sha256sum", _SHA_STUB))
    url = f"https://raw.githubusercontent.com/{glyph.REPO}/{glyph.COMMIT}/{glyph.WEIGHTS_PATH}"
    assert done.returncode == 0
    assert calls == [
        f"curl -fsSL -o {dest}/gA.pt.part {url}",
        f"sha256sum -c {glyph.WEIGHTS_SHA}  {dest}/gA.pt",
    ]
    assert sorted(p.name for p in dest.iterdir()) == ["gA.pt"]
    assert (dest / "gA.pt").read_text() == "weights"


def test_a_failed_download_is_never_checked_or_kept_as_the_weights(tmp_path):
    dest = tmp_path / "weights"
    done, calls = _fetch(tmp_path, dest, ("sha256sum", _SHA_STUB), CURL_FAILS="1")
    assert done.returncode == 22
    assert [c.split()[0] for c in calls] == ["curl"]
    assert not (dest / "gA.pt").exists()


def test_weights_on_disk_are_not_fetched_again_and_must_match_the_hash(tmp_path):
    dest = tmp_path / "weights"
    dest.mkdir()
    (dest / "gA.pt").write_bytes(b"not the weights")
    done, calls = _fetch(tmp_path, dest)
    assert done.returncode == 1 and "FAILED" in done.stdout
    assert calls == []
    assert (dest / "gA.pt").read_bytes() == b"not the weights"


def test_the_fetch_needs_a_destination(tmp_path):
    done, calls = _fetch(tmp_path, None)
    assert done.returncode != 0 and "usage: fetch_glyph.sh DEST_DIR" in done.stderr
    assert calls == []


_TRIAGE_PYTHON_STUB = """#!/usr/bin/env bash
echo "python $(basename "$2") ${*:3}" >> "$CALLS"
case "$(basename "$2") ${3:-}" in
  "studio_band.py select") printf 'w010\\nw012\\n' > "$5" ;;
  "densify_winding.py "*) [ "${FAIL_DENSIFY:-}" = "$(basename "$3")" ] && exit 4 ;;
  "band_triage.py verdict") echo "the verdict" ;;
esac
[ "${FAIL_AT:-}" = "$(basename "$2")" ] && exit 3
exit 0
"""

_TRIAGE_STEP_STUB = """#!/usr/bin/env bash
echo "$(basename "$0") $* overlap=${FL_OVERLAP:-} windings=${STUDIO_WINDINGS:-}" >> "$CALLS"
"""

_CONTROLS = {"STUDIO_SKIP_EMPTY": "1", "FL_DENSIFY": "2", "FL_SNAP_PASSES": "3"}


def _triage(tmp_path, quality=True, fit=True, **env):
    """Run a copy of run_band_triage.sh beside copies of both env.sh files; the Python and the read and fetch
    scripts are logging stubs. Returns the exit, the calls, the gates, stdout and stderr, and the run's folders."""
    import shutil
    import subprocess

    first = tmp_path / "repo" / "repro" / "first_letters"
    control, band, triage = (
        first / "pherc0211_control",
        first / "eligible_band",
        first / "triage",
    )
    for folder in (control, band, triage):
        folder.mkdir(parents=True)
    for rel in (
        "pherc0211_control/run_band_triage.sh",
        "pherc0211_control/env.sh",
        "eligible_band/env.sh",
    ):
        shutil.copy(ROOT / "repro/first_letters" / rel, first / rel)
    for stub in (band / "run_studio_band.sh", triage / "fetch_glyph.sh"):
        stub.write_text(_TRIAGE_STEP_STUB)
    python = tmp_path / "python_stub"
    python.write_text(_TRIAGE_PYTHON_STUB)
    python.chmod(0o755)
    calls = tmp_path / "calls.log"
    calls.touch()
    fl = tmp_path / "fl"
    r, c = fl / "pherc0211_band_z7650", fl / "pherc0211_control"
    if quality:
        (r / "work").mkdir(parents=True, exist_ok=True)
        (r / "work" / "quality_full.json").write_text("{}\n")
    if fit:
        (r / "work" / "fit_full" / "run" / "meshes" / "fitted").mkdir(parents=True)
    full_env = {"PATH": "/usr/bin:/bin", "FL_ROOT": str(fl), "PYW": str(python), "CALLS": str(calls),
                **_CONTROLS, **env}  # fmt: skip
    for key, value in env.items():
        if value is None:
            del full_env[key]
    done = subprocess.run(
        ["bash", str(control / "run_band_triage.sh")],
        env=full_env,
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    out = c / "work" / "band_triage"
    gates = {
        p.stem: json.loads(p.read_text())["exit"]
        for p in sorted((out / "gate").glob("*.json"))
    }
    return done, calls.read_text().splitlines(), gates, r, c, out


def test_the_triage_runs_each_registered_step_once_in_order(tmp_path):
    done, calls, gates, r, c, out = _triage(tmp_path)
    fl, w = tmp_path / "fl", r / "work"
    base, dense = (
        w / "fit_full/run/meshes/fitted",
        w / "fit_fulldense/densified/meshes/fitted",
    )
    winner = c / "inputs/winner"
    assert done.returncode == 0
    assert calls == [
        f"fetch_glyph.sh {fl}/triage_inputs overlap= windings=",
        f"python studio_band.py select {w}/quality_full.json {out}/selected.txt",
        f"python densify_winding.py {base}/w010 {dense}/w010 --factor 2",
        f"python densify_winding.py {base}/w012 {dense}/w012 --factor 2",
        f"run_studio_band.sh fulldense overlap=1 windings={out}/selected.txt",
        f"python glyph.py score {out}/glyph.json {w}/studio_fulldense/maps {w}/render_fulldense "
        f"{w}/windings_fulldense.txt --weights {fl}/triage_inputs/gA.pt --um 9.362",
        f"python band_triage.py place {out}/place.json --winner-mesh {winner}/v9/normalized-tifxyz "
        f"--winner-maps {c}/work/maps/v9 --winner-render {c}/work/render/v9_66.zarr "
        f"--studio-mask {winner}/v9/studiosoft-mask.png --finals {w}/final_fulldense --renders {w}/render_fulldense "
        f"--list {w}/windings_fulldense.txt",
        f"python band_triage.py verdict {out}/triage.json {out}/glyph.json {out}/place.json",
    ]
    assert gates == dict.fromkeys(
        ["check", "densify", "glyph", "place", "read", "select", "verdict"], 0
    )
    assert (out / "logs" / "verdict.log").read_text() == "the verdict\n"
    assert done.stdout.endswith("the verdict\n")
    assert [
        line.split()[:2]
        for line in done.stdout.splitlines()
        if line.startswith("STEP_EXIT")
    ] == [
        ["STEP_EXIT", name]
        for name in ("check", "select", "densify", "read", "glyph", "place", "verdict")
    ]


@pytest.mark.parametrize(
    ("env", "last", "failed", "rc"),
    [
        ({"FAIL_AT": "glyph.py"}, "python glyph.py", "glyph", 3),
        ({"FAIL_DENSIFY": "w010"}, "python densify_winding.py", "densify", 1),
    ],
)
def test_the_triage_stops_at_the_first_failing_step_with_its_exit(
    tmp_path, env, last, failed, rc
):
    done, calls, gates, *_ = _triage(tmp_path, **env)
    order = ["check", "select", "densify", "read", "glyph", "place", "verdict"]
    assert done.returncode == rc and calls[-1].startswith(last)
    assert gates == {**dict.fromkeys(order[: order.index(failed)], 0), failed: rc}


@pytest.mark.parametrize(
    "existing", ["band_triage", "fit_fulldense", "snap_fulldense", "final_fulldense", "render_fulldense",
                 "studio_fulldense"],
)  # fmt: skip
def test_the_triage_runs_once_and_never_over_an_arm_already_read(tmp_path, existing):
    fl = tmp_path / "fl"
    if existing == "band_triage":
        (fl / "pherc0211_control" / "work" / "band_triage").mkdir(parents=True)
        message = "finding 138 runs once"
    else:
        (fl / "pherc0211_band_z7650" / "work" / existing).mkdir(parents=True)
        message = f"work/{existing} exists"
    done, calls, gates, *_ = _triage(tmp_path)
    assert done.returncode == 2 and message in done.stderr
    assert calls == [] and gates == {}


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"quality": False}, "finding 119's quality record is missing"),
        ({"fit": False}, "expected one mesh folder"),
        ({"STUDIO_SKIP_EMPTY": None}, "not finding 133's choices"),
        ({"FL_DENSIFY": "3"}, "not finding 133's choices"),
        ({"FL_SNAP_PASSES": "2"}, "not finding 133's choices"),
    ],
)
def test_the_check_needs_finding_119s_fit_and_finding_133s_choices(
    tmp_path, kwargs, message
):
    done, calls, gates, _, _, out = _triage(tmp_path, **kwargs)
    assert done.returncode == 1 and gates == {"check": 1}
    assert calls == []
    assert message in (out / "logs" / "check.log").read_text()
