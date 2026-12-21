"""v3_vs_winners.py (finding 150): Reader V3's maps in Studio's place, on finding 149's synthetic planes."""

import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "repro/first_letters/pherc0358_winner"
sys.path.insert(0, str(HERE))

import v3_vs_winners as v3m  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "f149_fixtures", ROOT / "tests/test_first_letters_0358_studio_vs_winners.py"
)
f149 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(f149)
WIDE = 26  # our winding's columns: wider than f149's 21, so cells lie outside the zone's box widened by 64 voxels


def _v3_raw(values: np.ndarray) -> np.ndarray:
    """An 8-bit V3 map whose recipe scaling ((raw - 64) / 128) gives back values."""
    return np.clip(np.rint(64 + 128 * values), 0, 255).astype(np.uint8)


def _setup(tmp: Path, reading: str = "reverse", studio_noise: float = 2.0) -> Path:
    import cv2

    f149._setup(tmp)
    field, other, third = f149._field(1), f149._field(2), f149._field(3)
    finals, renders, maps = tmp / "finals", tmp / "renders", tmp / "maps"
    for name in ("w001.tifxyz",):
        for f in (finals / name).iterdir():
            f.unlink()
        (finals / name).rmdir()
    f149._write_tifxyz(
        finals / "w001.tifxyz",
        f149._grid(f149.OUR_ROWS, WIDE, 20.0, 1960, 2960, 9001.0),
    )
    import shutil

    shutil.rmtree(renders / "w001_18.zarr")
    f149._write_render(renders / "w001_18.zarr", (f149.OUR_ROWS * 20, WIDE * 20))
    truth = f149._studio_map(field, 1960, 2960, f149.OUR_ROWS, WIDE)
    rng = np.random.default_rng(7)
    from scipy import ndimage

    noise = ndimage.gaussian_filter(rng.standard_normal(truth.shape), 6.0)
    noise = 0.15 * noise / noise.std()
    np.save(maps / "w001.npy", (truth + studio_noise * noise).astype(np.float32))
    v3 = tmp / "v3"
    v3.mkdir()
    wrong = f149._studio_map(third, 1960, 2960, f149.OUR_ROWS, WIDE)
    for d in v3m.DEPTHS:
        for order in ("reverse", "forward"):
            values = truth if order == reading else wrong
            cv2.imwrite(
                str(v3m.v3_path(v3, "w001", d, order)), _v3_raw(values + 0.01 * d)
            )
        other_map = f149._studio_map(other, 1960, 2960, f149.OUR_ROWS, f149.OUR_COLS)
        for order in ("reverse", "forward"):
            cv2.imwrite(str(v3m.v3_path(v3, "w002", d, order)), _v3_raw(other_map))
    summary = tmp / "summary"
    (summary / "images_reading").mkdir(parents=True)
    for w, cols in (("w001", WIDE), ("w002", f149.OUR_COLS)):
        image = (255 * np.clip(np.load(maps / f"{w}.npy"), 0, 1)).astype(np.uint8)
        image[image == 0] = 1  # all on the surface
        cv2.imwrite(str(summary / "images_reading" / f"{w}.png"), image)
    (summary / "orientation.json").write_text(
        json.dumps({w: {"flip_ud": False, "flip_lr": False} for w in ("w001", "w002")})
    )
    order = [{"rank": 1, "winding": "w002", "x0": 0, "columns_in_reading_image": [0, f149.OUR_COLS * 20]},
             {"rank": 2, "winding": "w001", "x0": 0, "columns_in_reading_image": [0, WIDE * 20]}]  # fmt: skip
    (summary / "look_first.json").write_text(
        json.dumps({"first": 10, "windows": 2, "order": order})
    )
    return tmp


def _common(tmp: Path) -> list[str]:
    return [*f149._args(tmp), "--v3", str(tmp / "v3")]


def _order(tmp: Path, monkeypatch) -> dict:
    monkeypatch.setattr(v3m.sv.wc, "X5C_VALID_NODES", f149.ROWS * f149.COLS)
    assert v3m.main(["order", str(tmp / "order.json"), *_common(tmp)]) == 0
    return json.loads((tmp / "order.json").read_text())


def _run(tmp: Path, monkeypatch, studio_r: float | None = None) -> dict:
    monkeypatch.setattr(v3m.sv.wc, "X5C_VALID_NODES", f149.ROWS * f149.COLS)
    if studio_r is not None:
        monkeypatch.setattr(v3m, "STUDIO_R", studio_r)
    rc = v3m.main(["run", str(tmp / "out" / "run.json"), *_common(tmp), "--order", str(tmp / "order.json"),
                   "--theirs", str(tmp / "maps.npz"), "--signs", str(tmp / "signs.json"),
                   "--summary", str(tmp / "summary"), "--glyph", str(tmp / "glyph.json")])  # fmt: skip
    assert rc == 0
    return json.loads((tmp / "out" / "run.json").read_text())


@pytest.mark.parametrize("reading", ["reverse", "forward"])
def test_the_order_is_the_one_that_agrees_with_studio_outside_the_zone(
    tmp_path, monkeypatch, reading
):
    got = _order(_setup(tmp_path, reading=reading, studio_noise=0.5), monkeypatch)
    assert got["order"] == reading and got["cells_by_winding"]["w001"] > 0
    assert (
        got["r_with_studio"][reading]
        > got["r_with_studio"]["forward" if reading == "reverse" else "reverse"]
    )


def test_the_order_reads_only_the_cells_outside_the_zones_widened_box(
    tmp_path, monkeypatch
):
    tmp = _setup(tmp_path, reading="reverse", studio_noise=0.5)
    studio = np.load(tmp / "maps" / "w001.npy")
    wrong = f149._studio_map(f149._field(3), 1960, 2960, f149.OUR_ROWS, WIDE)
    inside = (1960 + np.arange(studio.shape[1])) <= 2000 + (
        f149.COLS - 1
    ) * 4 + v3m.OUTSIDE_VOXELS
    studio[:, inside] = wrong[
        :, inside
    ]  # inside the box Studio agrees with the other order
    np.save(tmp / "maps" / "w001.npy", studio)
    assert _order(tmp, monkeypatch)["order"] == "reverse"


def test_a_point_beyond_any_one_side_of_the_box_is_outside():
    lo, hi = np.zeros(3), np.full(3, 10.0)
    points = np.array(
        [[5, 5, 5], [0, 10, 5], [-1, 5, 5], [5, 5, -1], [5, 11, 5], [np.nan, 5, 5]]
    )
    ok = np.array([True, True, True, True, True, False])
    got = v3m.outside_box(points, ok, lo, hi)
    assert got.tolist() == [False, False, True, True, True, False]


def test_v3_drawing_their_map_beside_a_noisy_studio_is_closer(tmp_path, monkeypatch):
    tmp = _setup(tmp_path)
    (tmp / "out").mkdir()
    _order(tmp, monkeypatch)
    first = _run(tmp, monkeypatch)
    q1 = first["question_1"]
    assert (
        q1["same_cells_as_studio"] and q1["verdict"] == "DOES_NOT_RUN"
    )  # Studio's r is not finding 149's 0.5478
    (tmp / "out" / "run.json").unlink()
    q1 = _run(tmp, monkeypatch, studio_r=q1["registered"]["studio_r_same_cells"])[
        "question_1"
    ]
    reg = q1["registered"]
    assert q1["studio_reproduces"] and q1["verdict"] == "V3_CLOSER", reg
    assert (
        reg["r"] >= reg["studio_r_same_cells"] + 0.10
        and abs(reg["control_other_order"]) < 0.2
    )


def test_the_look_is_measured_on_each_window_and_needs_three(tmp_path, monkeypatch):
    tmp = _setup(tmp_path)
    (tmp / "out").mkdir()
    _order(tmp, monkeypatch)
    q2 = _run(tmp, monkeypatch)["question_2"]
    assert [w["winding"] for w in q2["windows"]] == ["w001"] and q2[
        "verdict"
    ] == "DOES_NOT_RUN"
    w = q2["windows"][0]
    assert (
        0
        < w["v3"]["place_share_of_surface"]
        == w["studio"]["place_share_of_surface"]
        < 1
    )
    assert (tmp / "out" / "images" / "002_w001_x0_v3.png").exists()


@pytest.mark.parametrize(
    "v3, studio_r, expected",
    [
        ({"r": 0.70, "slid": 0.10, "rev": 0.02, "other": 0.01}, 0.55, "V3_CLOSER"),
        ({"r": 0.64, "slid": 0.10, "rev": 0.02, "other": 0.01}, 0.55, "V3_LIKE_STUDIO"),
        ({"r": 0.70, "slid": 0.10, "rev": 0.02, "other": 0.40}, 0.55, "V3_NOT_CLEAR"),
        ({"r": 0.45, "slid": 0.10, "rev": 0.02, "other": 0.01}, 0.55, "V3_FARTHER"),
        ({"r": None, "slid": 0.10, "rev": 0.02, "other": 0.01}, 0.55, "DOES_NOT_RUN"),
        # a control counts by its size, whatever its sign
        ({"r": 0.70, "slid": 0.10, "rev": -0.40, "other": 0.01}, 0.55, "V3_NOT_CLEAR"),
        ({"r": 0.50, "slid": 0.10, "rev": 0.02, "other": 0.01}, 0.55, "V3_LIKE_STUDIO"),
        ({"r": 0.70, "slid": 0.10, "rev": None, "other": 0.01}, 0.55, "DOES_NOT_RUN"),
        # on the lines themselves
        ({"r": 0.60, "slid": 0.10, "rev": 0.02, "other": 0.01}, 0.50, "V3_CLOSER"),
        ({"r": 0.40, "slid": 0.10, "rev": 0.02, "other": 0.01}, 0.50, "V3_FARTHER"),
    ],
)
def test_the_registered_table(v3, studio_r, expected):
    numbers = {"r": v3["r"], "control_slid": {"largest_absolute": v3["slid"]}, "control_reversed_depth": v3["rev"],
               "control_other_order": v3["other"]}  # fmt: skip
    assert v3m.q1_verdict(numbers, studio_r) == expected


def test_the_order_rule_falls_back_to_the_convention_within_the_margin():
    assert v3m.choose_order({"reverse": 0.20, "forward": 0.21})[0] == "reverse"
    assert v3m.choose_order({"reverse": 0.10, "forward": 0.13})[0] == "forward"
    assert v3m.choose_order({"reverse": 0.13, "forward": 0.10})[0] == "reverse"


PLACE_ROWS = (
    40,
    100,
)  # the part of the synthetic place question 2's tests keep, in map pixels
PAGE_COLUMNS = (
    (40, 140),
    (140, 240),
    (240, 360),
)  # three windows' worth of its columns, in map pixels


def _three_windows(tmp: Path, monkeypatch, turn: dict, bright: int) -> dict:
    """look() on three windows of w001 that hold the place, with V3 bright on it in the first BRIGHT of them only.
    The page is the map turned by TURN; the third window's place lies half off the surface."""
    import argparse

    import cv2

    monkeypatch.setattr(v3m.sv.wc, "X5C_VALID_NODES", f149.ROWS * f149.COLS)
    p = v3m.sv.place(
        tmp / "X5c.tifxyz",
        tmp / "zone.json",
        tmp / "finals",
        tmp / "renders",
        tmp / "maps",
    )
    rows, cols = v3m.ex.cell_pixels(p["cell"], p["sides"][0]["ok"].shape[1])
    p["carried"] = p["carried"] & (rows >= PLACE_ROWS[0]) & (rows < PLACE_ROWS[1])
    h, w = p["sides"][0]["canvas"]
    place = np.zeros((h, w), bool)
    for r, c in zip(rows[p["carried"]], cols[p["carried"]], strict=True):
        place[r : r + 4, c : c + 4] = True
    values = np.random.default_rng(0).integers(0, 60, (h, w)).astype(np.uint8)
    for k, (a, b) in enumerate(PAGE_COLUMNS):
        inside = place.copy()
        inside[:, :a] = inside[:, b:] = False
        values[inside] = 200 if k < bright else 0
    surface = np.ones((h, w), bool)
    surface[: sum(PLACE_ROWS) // 2, PAGE_COLUMNS[2][0] :] = False

    def turned(a: np.ndarray) -> np.ndarray:
        a = a[::-1] if turn["flip_ud"] else a
        return a[:, ::-1] if turn["flip_lr"] else a

    for d in v3m.DEPTHS:
        cv2.imwrite(str(v3m.v3_path(tmp / "v3", "w001", d, "reverse")), values)
    summary = tmp / "summary"
    grey = np.where(turned(surface), 128, 0).astype(np.uint8)
    cv2.imwrite(str(summary / "images_reading" / "w001.png"), grey)
    (summary / "orientation.json").write_text(json.dumps({"w001": turn}))
    columns = [[w - b, w - a] if turn["flip_lr"] else [a, b] for a, b in PAGE_COLUMNS]
    order = [
        {"rank": k + 1, "winding": "w001", "x0": k, "columns_in_reading_image": c}
        for k, c in enumerate(columns)
    ]
    (summary / "look_first.json").write_text(
        json.dumps({"first": 10, "windows": 3, "order": order})
    )
    held = [{"winding": "w001", "x0": k} for k in range(3)]
    monkeypatch.setattr(
        v3m.sv, "place_summary", lambda p: {"windows_holding_the_place": held}
    )
    out = tmp / "look"
    out.mkdir(exist_ok=True)
    got = v3m.look(
        p,
        argparse.Namespace(summary=summary, v3=tmp / "v3", out=out / "run.json"),
        "reverse",
    )
    got["expected_shares"] = [
        round(float((place & surface)[:, a:b].sum() / surface[:, a:b].sum()), 4)
        for a, b in PAGE_COLUMNS
    ]
    return got


@pytest.mark.parametrize("flip_ud", [False, True])
@pytest.mark.parametrize("flip_lr", [False, True])
def test_the_look_finds_the_place_on_a_turned_page(
    tmp_path, monkeypatch, flip_ud, flip_lr
):
    turn = {"flip_ud": flip_ud, "flip_lr": flip_lr}
    got = _three_windows(_setup(tmp_path), monkeypatch, turn, bright=3)
    for w, share in zip(got["windows"], got["expected_shares"], strict=True):
        assert w["v3"]["place_share_of_surface"] == share  # only its surface counts
        assert w["v3"]["place_share_of_brightest"] == 1.0  # to the pixel
    assert got["v3_windows_at_or_above"] == 3


@pytest.mark.parametrize(
    "bright, expected",
    [
        (1, "V3_PLACE_DOES_NOT_STAND_OUT"),
        (2, "V3_PLACE_STANDS_OUT"),
        (3, "V3_PLACE_STANDS_OUT"),
    ],
)
def test_the_place_stands_out_in_two_of_three_windows(
    tmp_path, monkeypatch, bright, expected
):
    turn = {"flip_ud": False, "flip_lr": True}
    tmp = _setup(tmp_path)
    got = _three_windows(tmp, monkeypatch, turn, bright)
    assert (got["v3_windows_at_or_above"], got["verdict"]) == (bright, expected)
    # a window exactly on the line counts
    monkeypatch.setattr(
        v3m, "STANDS_OUT", min(w["v3"]["ratio"] for w in got["windows"][:bright])
    )
    again = _three_windows(tmp, monkeypatch, turn, bright)
    assert again["v3_windows_at_or_above"] == bright


def test_map_names_and_layer_windows_match_the_run_script():
    script = (HERE / "run_reader_v3_band.sh").read_text()
    assert (
        "S=$(( d + 25 ))" in script
        and '--layer-start "$(( d + 1 ))" --layer-end "$(( d + 18 ))"' in script
    )
    assert (
        "${NAME}__reader_v3__L66s${S}.tif" in script
        and "${NAME}__reader_v3__L66s${S}_reverse.tif" in script
    )
    assert re.search(r'DEPTHS="-1 0"', script) and v3m.DEPTHS == (-1, 0)
    for d in v3m.DEPTHS:  # frame layers 25 + d .. 41 + d within the render's 24 .. 41
        start, end = d + 1, d + 18
        assert start >= 0 and end <= 18 and end - start == 17 and start + 24 == 25 + d
    assert v3m.v3_path(Path("m"), "w053", -1, "reverse") == Path(
        "m/w053_18__reader_v3__L66s24_reverse.tif"
    )
    assert v3m.v3_path(Path("m"), "w053", 0, "forward") == Path(
        "m/w053_18__reader_v3__L66s25.tif"
    )


def test_stands_out_uses_the_given_surface_not_the_values():
    values = np.zeros((100, 100))  # a clean ground of zeros
    surface = np.ones(values.shape, bool)
    surface[:, :5] = False
    mask = np.zeros(values.shape, bool)
    mask[30:60, 30:60] = True
    values[35:45, 35:45] = 1.0  # ink only in the place
    got = v3m.stands_out(values, surface, mask)
    assert got["place_share_of_surface"] == pytest.approx(900 / 9500, abs=1e-4)
    assert (
        got["brightest_share_selected"] == 1.0
    )  # every pixel ties at the threshold: reported, not hidden
    values = 0.01 * np.random.default_rng(0).random(
        values.shape
    )  # a ground of faint, untied noise
    values[35:45, 35:45] = 1.0
    values[:, :5] = 0.5  # off the surface and brighter than the ground: never counted
    lifted = v3m.stands_out(values, surface, mask)
    assert lifted["ratio"] > 2.5 and lifted[
        "brightest_share_selected"
    ] == pytest.approx(0.05, abs=1e-3)


def test_glyph_ranks_count_only_the_windings_v3_read():
    held = {("w001", 0), ("w001", 1300)}
    v3 = {
        "w001": [{"x0": 0, "glyph": 9.0}, {"x0": 1300, "glyph": 14.0}],
        "w002": [{"x0": 0, "glyph": 12.0}],
    }
    studio = {
        **v3,
        "w001": [{"x0": 0, "glyph": 13.0}, {"x0": 1300, "glyph": 8.0}],
        "w009": [{"x0": 0, "glyph": 20.0}],
    }
    got = v3m.glyph_ranks(held, v3, studio)
    assert got["v3"] == {
        "windows": 3,
        "place_windows": 2,
        "best_place_rank": 1,
        "place_ranks": [1, 3],
    }
    assert got["studio"] == {
        "windows": 3,
        "place_windows": 2,
        "best_place_rank": 1,
        "place_ranks": [1, 3],
    }


def test_the_full_map_is_the_mean_of_the_depths_and_the_lattice_map_uses_the_recipe_scaling(
    tmp_path,
):
    import cv2

    for d, value in zip(v3m.DEPTHS, (100, 140), strict=True):
        for order in ("reverse", "forward"):
            cv2.imwrite(
                str(v3m.v3_path(tmp_path, "w001", d, order)),
                np.full((8, 12), value, np.uint8),
            )
    full = v3m.full_map(tmp_path, "w001", "reverse", (8, 12))
    assert full == pytest.approx(np.full((8, 12), 120 / 255))
    lattice = v3m.lattice_map(tmp_path, "w001", "reverse", (8, 12))
    assert lattice.shape == (2, 3) and lattice == pytest.approx(
        np.full((2, 3), ((100 - 64) / 128 + (140 - 64) / 128) / 2)
    )
