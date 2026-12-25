"""The plain matrices that carry a point of a new volume to the old one, in the open-data bucket's own layout."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "repro" / "new_reconstruction"
OUT = HERE / "transforms"


@pytest.fixture(scope="module")
def matrix():
    names = ("ct_store", "surface", "align", "matrix")
    before, path = {n: sys.modules.get(n) for n in names}, list(sys.path)
    sys.path.insert(0, str(HERE))
    try:
        for n in names:
            spec = importlib.util.spec_from_file_location(n, HERE / f"{n}.py")
            sys.modules[n] = module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        yield module
    finally:
        sys.path[:] = path
        for n, m in before.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m


TRUE = np.array([[0.9967, 1e-4, -2e-4, 14.0], [3e-5, 1.0004, 1e-5, -2.0], [-4e-5, 2e-5, 0.9999, 0.5]])  # fmt: skip


def pairs(n=300, seed=0, noise=0.0):
    rng = np.random.default_rng(seed)
    new = rng.uniform(500, 9000, (n, 3))
    return new, new @ TRUE[:, :3].T + TRUE[:, 3] + rng.normal(0, noise, (n, 3))


def test_the_matrix_is_recovered_and_a_few_wrong_matches_do_not_bend_it(matrix):
    new, old = pairs()
    assert np.allclose(matrix.fit(new, old), TRUE, atol=1e-6)
    new, old = pairs(noise=0.1)
    old[:10] += 5.0
    got = matrix.apply(matrix.fit(new, old), new[10:]) - matrix.apply(TRUE, new[10:])
    assert np.abs(got).max() < 0.15


def test_the_written_matrix_is_in_x_y_z_order(matrix):
    p = np.array([1000.0, 2000.0, 3000.0])  # zyx
    want = matrix.apply(TRUE, p[None])[0]
    written = np.array(matrix.xyz(TRUE))
    assert np.allclose(written @ np.append(p[::-1], 1.0), want[::-1])


def test_errors_come_from_surfaces_the_matrix_was_not_fitted_on(matrix):
    new, old = pairs(n=400, noise=0.1)
    group = np.repeat(np.arange(4), 100)
    clean = matrix.held_out(new, old, group)
    old[group == 1] += [0.0, 3.0, 0.0]  # one surface that is out of place must show, not be fitted away  # fmt: skip
    assert clean["max"] < 1.0
    assert matrix.held_out(new, old, group)["p95"] > 2.0
    assert clean["points"] == 400


@pytest.mark.parametrize("scroll", ["PHerc0343P", "PHerc0009B"])
def test_the_published_files_fit_their_own_points(matrix, scroll):
    names = matrix.SCROLLS[scroll]
    new, old = (names[k].split("-")[0] for k in ("new", "old"))
    got = json.loads((OUT / scroll / f"{new}-to-{old}-r1" / "fit" / "transform.json").read_text())  # fmt: skip
    assert got["schema_version"] == "1.1.0"
    assert got["fixed_volume"] == names["old"]
    fixed, moving = np.array(got["fixed_landmarks"]), np.array(got["moving_landmarks"])
    assert len(fixed) == len(moving) == got["fit"]["landmark_pairs"]
    m = np.array(got["transformation_matrix"])
    miss = np.linalg.norm(moving @ m[:, :3].T + m[:, 3] - fixed, axis=1)
    assert np.sqrt((miss**2).mean()) == pytest.approx(got["fit"]["in_sample_rms"], abs=2e-3)  # fmt: skip
    assert m[2, 2] == pytest.approx(0.9967, abs=3e-4)  # the stretch is along z, the last axis  # fmt: skip
    assert "/home/" not in json.dumps(got)


@pytest.mark.parametrize("scroll", ["PHerc0343P", "PHerc0009B"])
def test_the_report_gives_the_files_numbers(scroll):
    report = " ".join(
        (ROOT / "reports" / "new_reconstruction_ink.md").read_text().split()
    )
    (path,) = (OUT / scroll).glob("*/fit/transform.json")
    fit = json.loads(path.read_text())["fit"]
    new, old = path.parts[-3].removesuffix("-r1").split("-to-")
    with_it, without = fit["held_out_voxels"], fit["no_transform_voxels"]
    row = (f"| {scroll.removeprefix('PHerc')} | `{new}` to `{old}` | {fit['landmark_pairs']} | {without['median']:.2f} "
           f"| {with_it['median']:.2f} | {with_it['p95']:.2f} | {with_it['max']:.2f} |")  # fmt: skip
    assert row in report
    low, high = (round(p[0]) for p in fit["range_zyx"])
    assert f"{low:,} to {high:,} in {scroll.removeprefix('PHerc')}".replace("PHerc", "") in report  # fmt: skip
