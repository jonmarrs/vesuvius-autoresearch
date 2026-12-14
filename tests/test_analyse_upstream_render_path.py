"""Render-path rule: tested before any arm was rendered."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyse_upstream_render_path import ARMS, PIN, REF, UP, decide  # noqa: E402

BASE = 3_279_498.0


def _arms(up_a, up_b, pin_a, ref=BASE, **over):
    ink = {"rpath_up_a": up_a, "rpath_up_b": up_b, "rpath_pin_a": pin_a, REF: ref}
    arms = {
        a: {
            "ink": ink[a],
            "villa_sha": sha,
            "image_id": "img",
            "flatten_deterministic": "1",
        }
        for a, sha in ARMS.items()
    }
    for a, kw in over.items():
        arms[a] = {**arms[a], **kw}
    return arms


def test_partial_sample_is_refused():
    arms = _arms(BASE, BASE, BASE)
    del arms["rpath_up_b"]
    with pytest.raises(ValueError, match="partial"):
        decide(arms)


@pytest.mark.parametrize(
    "over",
    [
        {"rpath_up_a": {"villa_sha": PIN}},  # upstream arm built from the pin
        {"rpath_pin_a": {"villa_sha": UP}},
        {"rpath_up_b": {"image_id": "other"}},
        {"rpath_up_a": {"flatten_deterministic": "0"}},
    ],
)
def test_provenance_gates(over):
    res = decide(_arms(BASE * 1.1, BASE * 1.1, BASE, **over))
    assert res["verdict"] == "INVALID" and "effect" not in res


def test_environment_drift_withholds_the_comparison():
    res = decide(_arms(BASE * 1.1, BASE * 1.1, BASE * 1.002))
    assert res["verdict"] == "INVALID" and "effect" not in res


def test_identical_output_is_inert():
    res = decide(_arms(BASE, BASE, BASE))
    assert res["verdict"] == "RENDER PATH INERT (within 0.5%)" and res["effect"] == 0


def test_a_deterministic_change_is_called():
    res = decide(_arms(BASE * 1.03, BASE * 1.03, BASE))
    assert res["verdict"] == "RENDER PATH CHANGES INK"
    assert res["effect"] == pytest.approx(0.03)


def test_a_stochastic_stage_needs_three_times_its_spread():
    # repeats differ by 2%: a 3% effect is inside 3x that and is not resolved
    res = decide(_arms(BASE * 1.02, BASE * 1.04, BASE))
    assert res["upstream_deterministic"] is False
    assert res["verdict"] == "NOT RESOLVED (upstream stage nondeterministic)"
    res = decide(_arms(BASE * 1.20, BASE * 1.21, BASE))
    assert res["verdict"].startswith("RENDER PATH CHANGES INK")


@pytest.fixture
def render_study(tmp_path):
    root = Path(__file__).resolve().parents[1]
    published = json.loads(
        (root / "reports/upstream_render_path_verdict.json").read_text()
    )
    for arm, sha in ARMS.items():
        work = tmp_path / arm
        (work / "ink_metric").mkdir(parents=True)
        (work / "VILLA_SHA").write_text(sha)
        summary = {"total_fg_pixels": int(published["per_arm"][arm])}
        (work / "ink_metric/metrics.json").write_text(json.dumps({"summary": summary}))

    def run(record):
        for arm in ARMS:
            (tmp_path / arm / "RENDER_IMAGE").write_text(
                f"{record}\nflatten_deterministic=1\n"
            )
        out = tmp_path / "verdict.json"
        subprocess.run(
            [
                sys.executable,
                str(root / "scripts/analyse_upstream_render_path.py"),
                "--spiral-out",
                str(tmp_path),
                "--out",
                str(out),
            ],
            check=True,
        )
        return json.loads(out.read_text())

    return run, published


@pytest.mark.parametrize(
    "record",
    ["", "image_id=", "image_id=unknown", "image_id=other\nimage_id=shared"],
)
def test_matching_unverified_images_do_not_establish_a_shared_render(
    render_study, record
):
    run, _ = render_study
    report = run(record)
    assert report["verdict"] == "INVALID"
    assert "effect" not in report and "pin_reproducibility" not in report
    for arm in ARMS:
        assert any(arm in msg and "image_id" in msg for msg in report["failed_gates"])


def test_conflicting_flatten_flags_do_not_prove_determinism(render_study):
    run, _ = render_study
    report = run("image_id=shared\nflatten_deterministic=0")
    assert report["verdict"] == "INVALID" and "effect" not in report


@pytest.mark.parametrize(
    "record", ["image_id=shared", "image_id=shared\nimage_id=shared"]
)
def test_consistent_records_reproduce_published_values(render_study, record):
    run, published = render_study
    assert run(record) == published


def test_boolean_count_is_refused_before_output(render_study, tmp_path, capfd):
    run, _ = render_study
    (tmp_path / "rpath_up_a/ink_metric/metrics.json").write_text(
        '{"summary":{"total_fg_pixels":true}}'
    )
    out = tmp_path / "verdict.json"
    out.write_text("prior report")
    with pytest.raises(subprocess.CalledProcessError) as exc:
        run("image_id=shared")
    assert exc.value.returncode == 2
    output = capfd.readouterr()
    assert "rpath_up_a" in output.err and "total_fg_pixels" in output.err
    assert not output.out and out.read_text() == "prior report"


@pytest.mark.parametrize("arm", [REF, "rpath_up_a"])
def test_zero_reference_withholds_relative_comparison(render_study, tmp_path, arm):
    run, _ = render_study
    (tmp_path / arm / "ink_metric/metrics.json").write_text(
        '{"summary":{"total_fg_pixels":0}}'
    )
    report = run("image_id=shared")
    assert report["verdict"] == "INVALID" and "effect" not in report
    assert any(arm in msg and "zero" in msg for msg in report["failed_gates"])
    assert report["per_arm"][arm] == 0


def test_zero_numerator_is_still_a_measured_change():
    report = decide(_arms(BASE, 0, BASE))
    assert report["upstream_reproducibility"] == -1
    assert report["verdict"].startswith("NOT RESOLVED")
