"""The gap mechanism table describes the supplied twelve fits."""

import hashlib
import json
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
    quant = {"4": {"occupied": 50, "far_gap2": count}}
    rows = [(i, 118, 120) for i in range(count)]
    dump = root / f"w_{tag}.npy"
    np.save(dump, np.array(rows, np.int64))
    summary = {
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
