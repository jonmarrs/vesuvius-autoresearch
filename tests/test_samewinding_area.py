"""Check the September area gates independently of the local inkdelta checkout."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.samewinding_area import check_area


@pytest.fixture
def study(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setattr(sys, "argv", ["analysis"])
    monkeypatch.setitem(sys.modules, "inkdelta.compare", SimpleNamespace(compare=None))
    monkeypatch.setitem(sys.modules, "inkdelta.runs", SimpleNamespace(load_run=None))
    monkeypatch.setitem(
        sys.modules,
        "inkdelta.stats",
        SimpleNamespace(
            t_ppf=lambda *_: 2, welch_relative=lambda *_: {"rel": 0, "lo": -1, "hi": 1}
        ),
    )
    # Keep the fake inkdelta bindings local to this test.
    path = (
        Path(__file__).resolve().parents[1] / "scripts/analyse_samewinding_extension.py"
    )
    spec = importlib.util.spec_from_file_location(
        "scripts.analyse_samewinding_extension", path
    )
    registered = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(registered)
    from scripts import samewinding_extension_posthoc as posthoc

    monkeypatch.setattr(registered, "SO", tmp_path)
    monkeypatch.setattr(posthoc, "SO", tmp_path)
    monkeypatch.setattr(
        registered, "run", lambda tag: SimpleNamespace(findings=[], log_path="log")
    )
    (tmp_path / "reports").mkdir()
    for tag in registered.ALL_NINE + registered.ABLATED:
        folder = tmp_path / f"outer_{tag}"
        (folder / "ink_metric").mkdir(parents=True)
        (folder / "VILLA_SHA").write_text(registered.RENDER_SHA)
        write_area(folder, 1000)
    return registered, posthoc


def write_area(folder, area):
    summary = {"total_pixels": area, "total_fg_pixels": 100 + int(folder.name[-1])}
    (folder / "ink_metric/metrics.json").write_text(json.dumps({"summary": summary}))


def test_original_gate_keeps_both_limits_and_drops_one_pixel_over(study, tmp_path):
    _, posthoc = study
    for seed, area in enumerate((950, 1050, 1051), 4):
        write_area(tmp_path / f"outer_nosamecur_s{seed}", area)
    posthoc.main()
    result = json.loads(
        (tmp_path / "reports/samewinding_extension_posthoc.json").read_text()
    )
    assert result["primary_without_5pct_failures"]["ablated_seeds"] == [1, 2, 3, 4, 5]
    assert result["paired"]["seeds"] == [1, 2, 3, 4, 5, 6]


def test_amended_gate_accepts_both_limits_and_refuses_one_pixel_over(study, tmp_path):
    registered, _ = study
    for seed, area in enumerate((900, 1100, 1101), 4):
        write_area(tmp_path / f"outer_nosamecur_s{seed}", area)
    assert registered.main() == 2
    result = json.loads(
        (tmp_path / "reports/samewinding_extension_verdict.json").read_text()
    )
    assert result["verdict"] == "GATE FAILURE"
    assert [tag for tag, failures in result["gates"].items() if failures] == [
        "nosamecur_s6"
    ]


def test_invalid_new_arm_is_reported_as_a_gate_failure(study, tmp_path):
    registered, _ = study
    write_area(tmp_path / "outer_nosamecur_s4", 0)
    assert registered.main() == 2
    result = json.loads(
        (tmp_path / "reports/samewinding_extension_verdict.json").read_text()
    )
    assert "total_pixels" in result["gates"]["nosamecur_s4"][0]


@pytest.mark.parametrize("percent", [5, 10])
@pytest.mark.parametrize("sign", [-1, 1])
def test_one_pixel_inside_and_outside(percent, sign):
    limit = 1000 + sign * 10 * percent
    for step in (-1, 0, 1):
        _, failed = check_area(limit + sign * step, [1000] * 6, percent=percent)
        assert failed == (step > 0)


def test_fractional_mean_is_not_rounded_to_a_pixel():
    controls = [1000] * 5 + [999]
    assert check_area(1050, controls, percent=5)[1]
    assert not check_area(1049, controls, percent=5)[1]


@pytest.mark.parametrize("bad", [False, 0, -1, 1.5, float("nan")])
def test_invalid_pixel_count_cannot_pass(bad):
    with pytest.raises(ValueError, match="total_pixels"):
        check_area(bad, [1000] * 6, percent=10)
    with pytest.raises(ValueError, match="total_pixels"):
        check_area(1000, [1000] * 5 + [bad], percent=10)


def test_invalid_control_stops_before_recommending_new_renders(study, tmp_path):
    registered, _ = study
    write_area(tmp_path / "outer_curbase_s5", 0)
    output = tmp_path / "reports/samewinding_extension_verdict.json"
    output.write_text("previous")
    with pytest.raises(SystemExit, match="curbase_s5"):
        registered.main()
    assert output.read_text() == "previous"
