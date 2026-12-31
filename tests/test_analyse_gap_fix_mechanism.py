"""The gap mechanism table describes the supplied twelve fits."""

import hashlib
import json
import math
import sys

import numpy as np
import pytest
from scipy import stats

from scripts import analyse_gap_fix_mechanism as mod


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    out = tmp_path / "result.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "analyse_gap_fix_mechanism",
            "--spiral-out",
            str(tmp_path),
            "--overlap-dir",
            str(tmp_path),
            "--json",
            str(out),
        ],
    )
    for tags, ink, duplicates in [(mod.BASE, 10, 4), (mod.GAP, 20, 2)]:
        for i, tag in enumerate(tags):
            directory = tmp_path / f"outer_{tag}" / "ink_metric"
            directory.mkdir(parents=True)
            summary = {
                "total_fg_pixels": ink + i,
                "overall_fg_fraction": (ink + i) / 100,
                "total_pixels": 100,
            }
            (directory / "metrics.json").write_text(json.dumps({"summary": summary}))
            write_overlap(tmp_path, tag, duplicates)
    return out


def write_overlap(root, tag, count):
    hashes = {}
    for w in range(120, 130):
        name = f"w{w}_spliced_{tag}"
        mesh = root / f"outer_{tag}" / "meshes" / name
        mesh.mkdir(parents=True, exist_ok=True)
        for axis in "xyz":
            key = f"{name}/{axis}.tif"
            (mesh / f"{axis}.tif").write_bytes(key.encode())
            hashes[key] = hashlib.sha256(key.encode()).hexdigest()
    quant = {"4": {"occupied": 50, "far_gap2": count}}
    rows = [(i, 118, 120) for i in range(count)]
    dump = root / f"w_{tag}.npy"
    np.save(dump, np.array(rows, np.int64))
    summary = {
        "meshes_dir": f"run-patch_{tag}/meshes/fitted_{tag}",
        "mesh_sha256": hashes,
        "quant": quant,
        "winding_dump": {
            "quant": 4,
            "sha256": hashlib.sha256(dump.read_bytes()).hexdigest(),
        },
    }
    (root / f"ovw_{tag}.json").write_text(json.dumps(summary))


def test_table_follows_measured_ink_gain(inputs, capsys):
    assert mod.main() == 0
    text = capsys.readouterr().out
    assert "+80.00%" in text and "-50.00%" in text
    assert "10% less ink" not in text and "RELOCATES" not in text
    ink = json.loads(inputs.read_text())["ink  total_fg_pixels"]
    expected = stats.ttest_ind(range(10, 16), range(20, 26), equal_var=False)
    assert ink == pytest.approx(
        {"baseline": 12.5, "gap133": 22.5, "rel": 0.8, "p": expected.pvalue}
    )


def test_constant_groups_keep_means_without_claiming_significance(inputs, capsys):
    assert mod.main() == 0
    data = json.loads(inputs.read_text())
    assert data["2D strip area"]["p"] is None
    assert data["duplicated cells (w>=120)"] == {
        "baseline": 4,
        "gap133": 2,
        "rel": -0.5,
        "p": None,
    }
    assert "N/A" in capsys.readouterr().out
    json.dumps(data, allow_nan=False)


def test_empty_baseline_dumps_allow_a_test_when_gap_counts_vary(inputs):
    for tag in mod.BASE:
        write_overlap(inputs.parent, tag, 0)
    write_overlap(inputs.parent, mod.GAP[0], 3)
    assert mod.main() == 0
    data = json.loads(inputs.read_text())
    for label in ("duplicated cells (all w)", "duplicated cells (w>=120)"):
        assert data[label]["baseline"] == 0
        assert data[label]["rel"] is None
        assert 0 < data[label]["p"] < 1


def test_nonfinite_measurement_preserves_existing_output(inputs):
    inputs.write_text("previous")
    path = inputs.parent / "outer_baseline01/ink_metric/metrics.json"
    data = json.loads(path.read_text())
    data["summary"]["overall_fg_fraction"] = float("nan")
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="finite"):
        mod.main()
    assert inputs.read_text() == "previous"


HUGE = 10**400
# A 4301-digit literal never reaches the finite guard: json.loads refuses it
# at the 4300-digit limit. A huge far_gap2 is refused earlier by the dump-shape
# check, because the winding array cannot have that many rows.


@pytest.mark.parametrize(
    "source,field,label",
    [
        ("metrics", "total_fg_pixels", "ink  total_fg_pixels"),
        ("metrics", "overall_fg_fraction", "ink density  fg_fraction"),
        ("metrics", "total_pixels", "2D strip area"),
        ("overlap", "occupied", "3D occupied cells"),
    ],
)
def test_a_huge_integer_measurement_is_refused_by_name_not_a_crash(
    inputs, source, field, label
):
    """math.isfinite() raises OverflowError on a 400-digit JSON integer;
    corrupt input must be refused by name, not crash the table."""
    inputs.write_text("previous")
    if source == "metrics":
        path = inputs.parent / "outer_baseline01/ink_metric/metrics.json"
        data = json.loads(path.read_text())
        data["summary"][field] = HUGE
        path.write_text(json.dumps(data))
    else:
        path = inputs.parent / "ovw_baseline01.json"
        data = json.loads(path.read_text())
        data["quant"]["4"][field] = HUGE
        path.write_text(json.dumps(data))
    with pytest.raises(
        ValueError, match=rf"baseline01: expected a finite number for {label}"
    ):
        mod.main()
    assert inputs.read_text() == "previous"


def test_a_negative_huge_integer_measurement_is_refused_by_name(inputs):
    """OverflowError must refuse a negative huge int, not treat value < 0 as finite."""
    inputs.write_text("previous")
    path = inputs.parent / "outer_baseline01/ink_metric/metrics.json"
    data = json.loads(path.read_text())
    data["summary"]["overall_fg_fraction"] = -HUGE
    path.write_text(json.dumps(data))
    with pytest.raises(
        ValueError,
        match=r"baseline01: expected a finite number for ink density  fg_fraction",
    ):
        mod.main()
    assert inputs.read_text() == "previous"


@pytest.mark.parametrize("flag", [True, False])
def test_a_boolean_measurement_is_refused_by_name(inputs, flag):
    """bool is a subclass of int, so isinstance(..., (float, int)) would accept it."""
    inputs.write_text("previous")
    path = inputs.parent / "outer_baseline01/ink_metric/metrics.json"
    data = json.loads(path.read_text())
    data["summary"]["overall_fg_fraction"] = flag
    path.write_text(json.dumps(data))
    with pytest.raises(
        ValueError,
        match=r"baseline01: expected a finite number for ink density  fg_fraction",
    ):
        mod.main()
    assert inputs.read_text() == "previous"


def _largest_finite_int():
    """Largest int math.isfinite accepts; the next integer raises OverflowError."""
    lo, hi = 0, 1 << 1024
    while lo < hi:
        mid = (lo + hi + 1) // 2
        try:
            finite = math.isfinite(mid)
        except OverflowError:
            finite = False
        if finite:
            lo = mid
        else:
            hi = mid - 1
    return lo


def test_the_float_conversion_boundary_is_the_finite_cutoff():
    last = _largest_finite_int()
    first = last + 1
    assert mod._finite_number(last)
    assert mod._finite_number(-last)
    assert not mod._finite_number(first)
    assert not mod._finite_number(-first)
    with pytest.raises(OverflowError):
        math.isfinite(first)


def test_the_first_overflowing_integer_is_refused_by_name(inputs):
    inputs.write_text("previous")
    path = inputs.parent / "outer_baseline01/ink_metric/metrics.json"
    data = json.loads(path.read_text())
    data["summary"]["overall_fg_fraction"] = _largest_finite_int() + 1
    path.write_text(json.dumps(data))
    with pytest.raises(
        ValueError,
        match=r"baseline01: expected a finite number for ink density  fg_fraction",
    ):
        mod.main()
    assert inputs.read_text() == "previous"


def test_empty_dump_must_agree_with_overlap_count(inputs):
    write_overlap(inputs.parent, "baseline01", 0)
    path = inputs.parent / "ovw_baseline01.json"
    data = json.loads(path.read_text())
    data["quant"]["4"]["far_gap2"] = 4
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="baseline01.*quant 4"):
        mod.main()
    assert not inputs.exists()


def test_same_count_replacement_cannot_change_the_outer_winding_result(inputs):
    inputs.write_text("previous")
    other = np.array([(i, 110, 112) for i in range(4)], np.int64)
    np.save(inputs.parent / "w_baseline01.npy", other)
    with pytest.raises(ValueError, match="baseline01.*SHA-256"):
        mod.main()
    assert inputs.read_text() == "previous"


@pytest.mark.parametrize("include_four", [True, False])
def test_matching_digest_at_wrong_resolution_is_rejected(inputs, include_four):
    path = inputs.parent / "ovw_baseline01.json"
    data = json.loads(path.read_text())
    data["quant"]["8"] = data["quant"]["4"]
    if not include_four:
        del data["quant"]["4"]
    data["winding_dump"]["quant"] = 8
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="baseline01.*quant 4"):
        mod.main()
    assert not inputs.exists()


def test_only_missing_legacy_metadata_can_be_explicitly_accepted(
    inputs, monkeypatch, capsys
):
    path = inputs.parent / "ovw_baseline01.json"
    data = json.loads(path.read_text())
    dump = data.pop("winding_dump")
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="baseline01.*missing"):
        mod.main()
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--allow-legacy-windings"])
    assert mod.main() == 0
    assert "baseline01" in capsys.readouterr().err
    data["winding_dump"] = None
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="baseline01"):
        mod.main()
    dump["sha256"] = "0" * 64
    data["winding_dump"] = dump
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="baseline01.*SHA-256"):
        mod.main()


def test_renamed_summary_and_matching_dump_cannot_cross_fits(inputs, monkeypatch):
    inputs.write_text("previous")
    root = inputs.parent
    for name in ("ovw_{}.json", "w_{}.npy"):
        (root / name.format("baseline01")).write_bytes(
            (root / name.format("gap133")).read_bytes()
        )
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--allow-legacy-windings"])
    with pytest.raises(ValueError, match="baseline01.*gap133"):
        mod.main()
    assert inputs.read_text() == "previous"


@pytest.mark.parametrize(
    "tags", [["gap133s2"], ["gap133", "gap133s2"], [], None, "gap133"]
)
def test_mesh_tags_must_identify_only_the_requested_fit(inputs, tags):
    path = inputs.parent / "ovw_gap133.json"
    data = json.loads(path.read_text())
    data["mesh_tags"] = tags
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="gap133.*mesh"):
        mod.main()
    assert not inputs.exists()


def test_mesh_tags_support_a_relocated_directory(inputs):
    path = inputs.parent / "ovw_gap133.json"
    data = json.loads(path.read_text())
    data.update(meshes_dir="archive/meshes", mesh_tags=["gap133"])
    path.write_text(json.dumps(data))
    assert mod.main() == 0
    data["meshes_dir"] = "archive/meshes/fitted_gap133s2"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="gap133.*mesh"):
        mod.main()


@pytest.mark.parametrize(
    "source",
    [
        "run-patch_gap133s2/meshes/fitted_gap133",
        "fitted_gap133s2",
        "archive/unidentified",
        None,
    ],
)
def test_old_summaries_need_an_unambiguous_fit_path(inputs, source):
    path = inputs.parent / "ovw_gap133.json"
    data = json.loads(path.read_text())
    data["meshes_dir"] = source
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="gap133.*mesh"):
        mod.main()


@pytest.mark.parametrize(
    "plane", ["w120_spliced_seed02/x.tif", "w129_spliced_seed02/z.tif"]
)
def test_same_tag_rerun_cannot_replace_a_render_plane(inputs, monkeypatch, plane):
    inputs.write_text("previous")
    path = inputs.parent / "outer_seed02" / "meshes" / plane
    path.write_bytes(b"another run")
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--allow-legacy-windings"])
    with pytest.raises(ValueError, match=f"seed02.*{plane}"):
        mod.main()
    assert inputs.read_text() == "previous"


def test_unexpected_render_winding_stops_comparison(inputs):
    (inputs.parent / "outer_gap133/meshes/w119_spliced_gap133").mkdir()
    with pytest.raises(ValueError, match="gap133.*w119"):
        mod.main()
    assert not inputs.exists()


def test_only_absent_mesh_hashes_can_use_legacy_option(inputs, monkeypatch, capsys):
    path = inputs.parent / "ovw_baseline01.json"
    data = json.loads(path.read_text())
    hashes = data.pop("mesh_sha256")
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="baseline01.*missing mesh"):
        mod.main()
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--allow-legacy-windings"])
    assert mod.main() == 0
    assert "baseline01" in capsys.readouterr().err
    del hashes["w125_spliced_baseline01/y.tif"]
    for broken in (None, hashes):
        data["mesh_sha256"] = broken
        path.write_text(json.dumps(data))
        with pytest.raises(ValueError, match="baseline01.*mesh"):
            mod.main()


def test_score_record_checked_before_gap_output(inputs, monkeypatch):
    from repro.spiral_render.artifacts import validate_arm

    arm = inputs.parent / "outer_baseline01"
    path = arm / "ink_metric/metrics.json"
    metrics = json.loads(path.read_bytes())
    metrics["strips"] = [{"total_pixels": 100, "fg_pixels": 10}]
    path.write_text(json.dumps(metrics))
    meshes = arm / "meshes"
    validate_arm(arm, 120, 129, source=meshes, record="rendering")
    for file in (meshes / "concat/w120-129_flat/ink/00.tif", meshes / "ink/strip.jpg"):
        file.parent.mkdir(parents=True)
        file.write_bytes(b"ink")
    validate_arm(arm, 120, 129, source=meshes, record="scoring")
    validate_arm(arm, 120, 129, source=meshes, record="complete")
    assert mod.main() == 0
    original = inputs.read_bytes()

    metrics["summary"].update(total_fg_pixels=11, overall_fg_fraction=0.11)
    metrics["strips"][0]["fg_pixels"] = 11
    path.write_text(json.dumps(metrics))
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--allow-legacy-windings"])
    with pytest.raises(ValueError, match="score record"):
        mod.main()
    assert inputs.read_bytes() == original
