"""Finding 155's ray tool and its check before a refit, on cases whose answer is known."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "repro/first_letters/pherc0358_winner"))

import winding_rays as wr  # noqa: E402
import winding_zone_check as zc  # noqa: E402


@pytest.mark.parametrize("step", [(0.0, 0.6, 0.8), (-0.6, 0.0, 0.8), (0.48, -0.6, 0.64)])  # fmt: skip
def test_the_slab_s_decoded_line_is_the_ray(step):
    mid = np.array([9000.0, 3000.0, 4000.0])
    origin, axes = wr.frame(mid, np.array(step))
    assert np.allclose(axes @ axes.T, np.eye(3), atol=1e-12)
    assert np.allclose(axes[2], step)

    def line(t):  # villa's sample (64, 64, t)
        return origin + wr.CENTRE * (axes[0] + axes[1]) + t * axes[2]

    assert np.allclose(line(0.5 * (wr.LENGTH - 1)), mid)
    assert np.allclose(line(10.0), mid + (10.0 - zc.MIDDLE) * np.array(step))


def test_the_slab_s_box_holds_every_sample_and_stays_in_the_volume():
    shape = (500, 500, 500)
    origin, axes = wr.frame(np.array([250.0, 250.0, 60.0]), np.array([0.0, 0.6, 0.8]))
    lo, hi = wr.box(origin, axes, shape)
    assert (lo >= 0).all() and (hi <= shape).all()
    far = origin + np.array([[i, j, k] for i in (0, 127) for j in (0, 127) for k in (0, 383)]) @ axes  # fmt: skip
    inside = np.clip(far, 0, np.array(shape) - 1)
    assert (inside.min(0) >= lo).all() and (inside.max(0) <= hi).all()


@pytest.mark.parametrize("axis", [0, 1, 2])
def test_the_slab_samples_the_volume_where_it_says(axis):
    """A volume that holds half of one coordinate gives that coordinate back: each axis is read as itself."""
    torch = pytest.importorskip("torch")
    shape = (420, 430, 440)
    along = [1, 1, 1]
    along[axis] = shape[axis]
    volume = np.broadcast_to((np.arange(shape[axis]) // 2).astype(np.uint8).reshape(along), shape)  # fmt: skip
    origin, axes = wr.frame(np.array([210.0, 215.0, 220.0]), np.array([0.96, 0.0, 0.28]))  # fmt: skip
    lo, hi = wr.box(origin, axes, shape)
    part = np.ascontiguousarray(volume[tuple(slice(a, b) for a, b in zip(lo, hi, strict=True))])  # fmt: skip
    image, inside = wr.slab(torch, part, lo, origin, axes, shape, "cpu")
    assert image.shape == (wr.ACROSS, wr.ACROSS, wr.LENGTH) and bool(inside.all())
    for i, j, k in ((5, 7, 11), (100, 20, 300), (64, 64, 192)):
        p = origin + i * axes[0] + j * axes[1] + k * axes[2]
        assert abs(float(image[i, j, k]) - p[axis] / 2) <= 0.55


def test_the_known_answer_counts_what_matches(tmp_path):
    np.save(tmp_path / "crossing_t.npy", np.array([10.0, 20.0, 30.0, 5.0], np.float32))
    np.save(tmp_path / "crossing_level.npy", np.array([-1, 0, 1, 2], np.int16))
    np.save(tmp_path / "crossing_offsets.npy", np.array([0, 3, 4], np.int64))
    ours = [(np.array([10.5, 20.0]), np.array([-1, 0])), (np.array([7.0]), np.array([2]))]  # fmt: skip
    got = wr.known_answer(tmp_path, np.array([0, 1]), ours)
    assert got["their_crossings"] == 4 and got["matched_by_level"] == 0.75
    assert got["rays_with_the_same_number"] == 1
    assert got["apart_vx"]["max"] == 2.0 and got["within_1_vx"] == round(2 / 3, 4)


def test_the_rays_point_away_from_the_axis():
    xyz = np.zeros((16, 16, 3))
    xyz[..., 0], xyz[..., 1] = 100.0, np.arange(16)[:, None]
    xyz[..., 2] = np.arange(16)[None]
    normals = np.zeros_like(xyz)
    normals[..., 0] = np.where(np.arange(16)[:, None] < 8, 1.0, -1.0)
    usable = np.ones((16, 16), bool)
    usable[8, 8] = False
    r = zc.zone_rays(xyz, normals, usable, lambda z: np.zeros((len(z), 2)))
    assert sorted(zip(r["row"].tolist(), r["col"].tolist(), strict=True)) == [(0, 0), (0, 8), (8, 0)]  # fmt: skip
    assert (r["step_zyx"][:, 2] == 1.0).all()  # x, the last axis, grows away from it


def test_a_winding_number_is_one_number_along_a_winding_across_the_zero_angle():
    theta = np.array([6.0, 6.2, 0.1, 0.3])
    turn = np.array([6.0, 6.2, 0.1 + 2 * np.pi, 0.3 + 2 * np.pi]) / (2 * np.pi)
    radius = 40.0 + turn
    about = float(np.angle(np.exp(1j * theta).mean()))
    w = zc.winding_number(theta, radius, about)
    assert np.ptp(w) < 1e-9


def spiral(count_right: bool, n: int = 400) -> dict:
    """A zone whose fit is wrong on the sheet (off by -3 to 3 windings) and right 6 or more sheets outward."""
    rng = np.random.default_rng(0)
    wrong = rng.uniform(-3, 3, n)
    levels = np.array([k for k in range(-12, 13) if k])
    ray, level = np.repeat(np.arange(n), len(levels)), np.tile(levels, n)
    fade = np.clip(1 - np.maximum(level, 0) / 6, 0, 1)
    miscount = (
        np.zeros(len(ray)) if count_right else np.repeat(rng.integers(-6, 7, n), 24)
    )
    return {"on_sheet_theta": np.full(n, 1.0), "on_sheet_radius": 50 + wrong, "theta": np.full(len(ray), 1.0),
            "radius": 50 + level + miscount + wrong[ray] * fade, "level": level, "ray": ray,
            "z": np.full(len(ray), 9000.0), "band": np.array([8872, 10372])}  # fmt: skip


def test_a_right_count_through_a_wrong_fit_is_a_go_and_a_wrong_count_is_not():
    good = zc.shares(spiral(True), 400)
    assert (
        good["0"]["share"] < 0.3
        and good["8"]["share"] == 1.0
        and zc.decide(good) == "GO"
    )
    assert good["-8"]["share"] < 0.3  # inward the fit stays wrong
    assert good["8"]["winding"] == good["12"]["winding"]  # the level is taken off
    assert abs(good["8"]["winding"] - 50) <= 0.5
    bad = zc.shares(spiral(False), 400)
    assert zc.decide(bad) == "NO_GO"


def test_a_ray_without_the_level_and_one_outside_the_band_count_as_misses():
    p = spiral(True)
    p["z"] = np.where(p["ray"] < 100, 100.0, p["z"])
    keep = p["ray"] < 300
    p = {k: (v[keep] if len(v) == len(keep) else v) for k, v in p.items()}
    assert zc.shares(p, 400)["8"]["share"] == 0.5


@pytest.mark.parametrize("zero,far,near,expected", [(0.2, 0.5, 0.2, "GO"), (0.4, 0.55, 0.4, "BETWEEN"),
    (0.2, 0.29, 0.29, "NO_GO"), (0.2, 0.2, 0.31, "BETWEEN"), (0.2, 0.49, 0.2, "BETWEEN")])  # fmt: skip
def test_the_decision_is_the_plan_s_rule(zero, far, near, expected):
    s = {str(k): {"share": 0.0} for k in range(-12, 13)}
    s["0"], s["-9"], s["3"] = {"share": zero}, {"share": far}, {"share": near}
    assert zc.decide(s) == expected


def test_turning_a_ray_mends_a_count_of_the_wrong_sign():
    """Rays whose levels run the wrong way: as run they miss, turned by our fit they agree."""
    n = 300
    levels = np.array([k for k in range(-12, 13) if k])
    ray, level = np.repeat(np.arange(n), 24), np.tile(levels, n)
    flipped = np.arange(n) < 90
    psi = {"on_sheet_theta": np.full(n, 1.0), "on_sheet_radius": np.full(n, 50.0), "theta": np.full(n * 24, 1.0),
           "radius": 50.0 + np.where(flipped[ray], -level, level), "level": level, "ray": ray,
           "z": np.full(n * 24, 9000.0), "band": np.array([8872, 10372])}  # fmt: skip
    as_run, turned = zc.by_level(psi)
    assert zc.paired(as_run)["6"]["from_this_level"] == 0.7
    mended = zc.paired(turned)["6"]
    assert mended["from_this_level"] == mended["right_kept"] == 1.0
    assert mended["wrong_put_right"] is None


RECORD = json.loads((ROOT / "reports/first_letters_0358_winding_model_check.json").read_text())  # fmt: skip
REPORT = " ".join((ROOT / "reports/first_letters_0358_winding_model_check.md").read_text().split())  # fmt: skip
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())


def test_the_report_s_figures_and_decision_are_the_record_s():
    s, after = RECORD["S"], RECORD["not_registered"]
    assert zc.decide(s) == RECORD["decision"] == "NO_GO"
    assert "**Decision: `NO_GO`, no refit.**" in REPORT and "(`NO_GO`;" in STRATEGY
    far = max(s[str(sign * k)]["share"] for sign in (-1, 1) for k in range(6, 13))
    best = max(v["share"] for k, v in s.items() if k != "0")
    assert f"on the sheet itself | {s['0']['share']} |" in REPORT
    assert f"0.20 above our fit) | {far} | | best at any level | {best} |" in REPORT
    assert f"From {RECORD['rays']:,} rays" in REPORT and f"{RECORD['rays']:,} rays" in STRATEGY  # fmt: skip
    known = RECORD["known_answer"]
    assert known["matched_by_level"] == 1.0 and known["rays_with_the_same_number"] == known["rays"] == 16  # fmt: skip
    assert f"finds all {known['their_crossings']} crossings" in REPORT
    assert f"at most {known['apart_vx']['max']:.2f} voxels apart" in REPORT
    fit = after["our_fit_on_the_sheet"]
    assert f"{100 * fit['within_a_half']:.0f}% of the rays lie within half a winding" in REPORT  # fmt: skip
    assert f"and {100 * fit['over_one']:.0f}% are more than one off" in REPORT
    reach = after["largest_share_of_rays_with_a_level_6_to_12_away"]
    assert f"It needed {s['0']['share'] + 0.20:.2f}, and at most {100 * reach:.0f}% of the rays" in REPORT  # fmt: skip
    assert s["0"]["share"] + 0.20 > reach  # why no pass was possible
    assert f"{after['rays_turned']} rays were affected" in REPORT


def test_the_fairer_comparison_is_the_record_s():
    turned = RECORD["not_registered"]["same_rays_turned_by_our_fit"]
    behind = {k: v["on_the_sheet"] - v["from_this_level"] for k, v in turned.items()}
    closest = min(behind, key=behind.__getitem__)
    assert closest == "1" and min(behind.values()) > 0
    assert (f"The closest is one sheet outward, {turned['1']['from_this_level']} against "
            f"{turned['1']['on_the_sheet']}.") in REPORT  # fmt: skip
    most = max(turned, key=lambda k: turned[k]["wrong_put_right"])
    assert most == "-7" and f"at most {100 * turned[most]['wrong_put_right']:.0f}% of the rays right" in REPORT  # fmt: skip
    assert 0.45 < turned[most]["right_kept"] < 0.55  # "loses half of the rays our fit has right"  # fmt: skip


def test_the_surface_shares_are_finding_148_s_and_the_plan_is_kept_whole():
    d = json.loads((ROOT / "reports/first_letters_0358_winner_coverage.json").read_text())  # fmt: skip
    fit, read = (d[k]["nearest_overall"]["on_sheet"] for k in ("fit", "read"))
    assert (f"within 2 voxels of the winners' sheet on {100 * fit:.0f}% of the zone, and our final surfaces on "
            f"{100 * read:.0f}%") in REPORT  # fmt: skip
    assert "Written 2026-12-24 about 14:45 Pacific, before the model was run anywhere on PHerc. 0358" in RECORD["plan"]  # fmt: skip
    assert "at least 0.50 and at least S(0) + 0.20" in RECORD["plan"]
