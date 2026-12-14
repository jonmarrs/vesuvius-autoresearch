"""Upstream-fitter rule: tested before any upstream arm was fitted."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyse_upstream_fitter import (  # noqa: E402
    BASELINE,
    RENDER_TREE,
    UPSTREAM,
    decide,
    main,
    read_arm,
)

IMG = "sha256:1f3a"


def _arm(ink, sha=RENDER_TREE, img=IMG, det="1", fit_tree=None):
    return {"ink": ink, "villa_sha": sha, "image_id": img,
            "flatten_deterministic": det, "fit_tree": fit_tree}  # fmt: skip


def _arms(base_ink, up_ink, **over):
    arms = {a: _arm(v) for a, v in zip(BASELINE, base_ink, strict=False)}
    arms.update(
        {
            a: _arm(v, fit_tree="75c79ac5f")
            for a, v in zip(UPSTREAM, up_ink, strict=False)
        }
    )
    for a, kw in over.items():
        arms[a] = {**arms[a], **kw}
    return arms


BASE = [3.16e6, 2.96e6, 3.58e6, 3.02e6, 2.84e6, 2.85e6]


def test_partial_sample_is_refused():
    arms = _arms(BASE, [3.0e6, 3.1e6, 2.9e6])
    del arms["detfit_up3"]
    with pytest.raises(ValueError, match="partial"):
        decide(arms)


@pytest.mark.parametrize(
    "over",
    [
        {"detfit_up1": {"villa_sha": "75c79ac5f"}},  # rendered on the wrong tree
        {"detfit_s4": {"image_id": "sha256:other"}},  # a different sampler
        {"detfit_up2": {"flatten_deterministic": "0"}},  # stochastic flatten
        {"detfit_up3": {"fit_tree": None}},  # provenance of the fit unknown
        {"detfit_up1": {"fit_tree": "75c79ac5"}},
        {"detfit_up2": {"fit_tree": "75c79ac5f-invalid"}},
        {"detfit_up3": {"fit_tree": "75c79ac5f506d4b9a89bcfbef8e8c0f2f0c3acb0"}},
        {"detfit_up1": {"fit_tree": "be09a8503"}},  # fitted on the old tree
    ],
)
def test_a_failed_gate_withholds_the_verdict(over):
    res = decide(_arms(BASE, [4.0e6, 4.1e6, 4.2e6], **over))
    assert res["verdict"] == "INVALID"
    assert "relative_ci" not in res and res["failed_gates"]


def test_a_large_rise_is_detected():
    res = decide(_arms(BASE, [4.9e6, 5.0e6, 5.1e6]))
    assert res["verdict"] == "FITTER CHANGED READING (+)"
    assert res["relative_ci"]["lo"] > 0


def test_a_large_fall_is_detected():
    res = decide(_arms(BASE, [2.0e6, 2.1e6, 2.05e6]))
    assert res["verdict"] == "FITTER CHANGED READING (-)"


def test_a_change_inside_the_noise_is_not_called():
    res = decide(_arms(BASE, [3.0e6, 3.2e6, 3.1e6]))
    assert res["verdict"] == "NO DETECTED CHANGE"
    c = res["relative_ci"]
    assert c["lo"] < 0 < c["hi"]


def test_read_arm_parses_a_real_work_dir_layout(tmp_path):
    w = tmp_path / "detfit_up1"
    (w / "ink_metric").mkdir(parents=True)
    (w / "ink_metric" / "metrics.json").write_text(
        '{"summary": {"total_fg_pixels": 123}}'
    )
    (w / "VILLA_SHA").write_text(RENDER_TREE + "\n")
    (w / "RENDER_IMAGE").write_text(
        "image=vc-render:local\nimage_id=sha256:1f3a\nflatten_deterministic=1\n"
    )
    (w / "FIT_TREE").write_text("75c79ac5f\n")
    r = read_arm(w)
    assert r == {"ink": 123.0, "villa_sha": RENDER_TREE, "image_id": "sha256:1f3a",
                 "flatten_deterministic": "1", "fit_tree": "75c79ac5f"}  # fmt: skip


def test_the_real_baseline_arms_pass_the_render_gates():
    """The six baselines already exist: they must satisfy the same render gates
    the new arms will be held to, or the comparison is broken before it starts."""
    root = Path("/home/jon/openclaw-workspace/Neo-VM/spiral_out")
    if not (root / "detfit_s4").exists():
        pytest.skip("spiral_out not present")
    rows = [read_arm(root / a) for a in BASELINE]
    assert {r["villa_sha"] for r in rows} == {RENDER_TREE}
    assert {r["flatten_deterministic"] for r in rows} == {"1"}
    assert all(r["image_id"] not in (None, "", "unknown") for r in rows)
    assert len({r["image_id"] for r in rows}) == 1


@pytest.fixture
def study(tmp_path, monkeypatch):
    root = tmp_path / "study[1]"
    out = tmp_path / "verdict.json"
    monkeypatch.setattr(
        sys, "argv", ["analyse", "--spiral-out", str(root), "--out", str(out)]
    )
    for arm, row in _arms(BASE, [3.0e6, 3.2e6, 3.1e6]).items():
        work = root / arm
        (work / "ink_metric").mkdir(parents=True)
        (work / "ink_metric/metrics.json").write_text(
            json.dumps({"summary": {"total_fg_pixels": int(row["ink"])}})
        )
        (work / "VILLA_SHA").write_text(RENDER_TREE)
        (work / "RENDER_IMAGE").write_text(f"image_id={IMG} flatten_deterministic=1")
        if arm in UPSTREAM:
            (work / "FIT_TREE").write_text(row["fit_tree"])
    return root, out


@pytest.mark.parametrize(
    "metrics",
    [
        *(
            {"summary": {"total_fg_pixels": value}}
            for value in (True, False, -1, 1.5, "2")
        ),
        {"summary": {"total_fg_pixels": 3, "total_pixels": 2}},
        {
            "summary": {"total_fg_pixels": 1, "total_pixels": 2},
            "strips": [{"fg_pixels": 2, "total_pixels": 2}],
        },
    ],
)
def test_invalid_ink_preserves_report(study, capsys, metrics):
    root, out = study
    (root / "detfit_up1/ink_metric/metrics.json").write_text(json.dumps(metrics))
    out.write_text("prior report")
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert "detfit_up1" in output.err and "ink" in output.err
    assert not output.out and out.read_text() == "prior report"


def test_complete_strip_counts_accept_zero_ink(study):
    root, out = study
    metrics = {
        "summary": {"total_fg_pixels": 0, "total_pixels": 12},
        "strips": [{"fg_pixels": 0, "total_pixels": 12}],
    }
    (root / "detfit_s4/ink_metric/metrics.json").write_text(json.dumps(metrics))
    assert main() == 0
    assert json.loads(out.read_text())["per_arm"]["detfit_s4"] == 0


def _fit(path, score=None):
    path.mkdir()
    if score is not None:
        (path / "satisfaction_metrics_fitted.json").write_text(
            json.dumps({"summary": {"satisfied_area_fraction": score}})
        )


@pytest.mark.parametrize("second_score", [0.9, None])
def test_duplicate_fit_refused_before_replacing_report(study, second_score):
    root, out = study
    _fit(root / "a-patch_upfit_s2", 0.1)
    _fit(root / "z-patch_upfit_s2", second_score)
    out.write_text("prior report")
    with pytest.raises(ValueError, match="upfit_s2.*found 2"):
        main()
    assert out.read_text() == "prior report"


def test_optional_geometry_uses_only_the_matching_fit(study):
    root, out = study
    assert main() == 0
    before = json.loads(out.read_text())
    assert before.pop("upstream_satisfied_area_fraction") == {}
    _fit(root / "run-patch_upfit_s1", 0.8)
    _fit(root / "run-patch_upfit_s10", 0.9)
    _fit(root / "run-patch_upfit_s3")
    (root / "file-patch_upfit_s1").touch()
    assert main() == 0
    after = json.loads(out.read_text())
    assert after.pop("upstream_satisfied_area_fraction") == {"detfit_up1": 0.8}
    assert before == after


@pytest.mark.parametrize(
    "value",
    [
        1.5,
        -0.01,
        float("nan"),
        float("inf"),
        -float("inf"),
        True,
        False,
        "0.8",
        None,
        [],
        {},
    ],
)
def test_bad_geometry_warns_without_changing_ink(study, capsys, value):
    root, out = study
    assert main() == 0
    before = json.loads(out.read_text())
    before.pop("upstream_satisfied_area_fraction")
    stdout = capsys.readouterr().out

    _fit(root / "run-patch_upfit_s1", 0)
    bad = root / "run-patch_upfit_s2"
    bad.mkdir()
    (bad / "satisfaction_metrics_fitted.json").write_text(
        json.dumps({"summary": {"satisfied_area_fraction": value}})
    )
    _fit(root / "run-patch_upfit_s3", 1.0)
    assert main() == 0
    after = json.loads(out.read_text())
    assert after.pop("upstream_satisfied_area_fraction") == {
        "detfit_up1": 0,
        "detfit_up3": 1.0,
    }
    warnings = after.pop("geometry_warnings")
    assert set(warnings) == {"detfit_up2"}
    assert "satisfied_area_fraction" in warnings["detfit_up2"]
    assert after == before
    output = capsys.readouterr()
    assert output.out == stdout
    assert "detfit_up2" in output.err and warnings["detfit_up2"] in output.err


@pytest.mark.parametrize("arm", ["detfit_s9", "detfit_up1"])
@pytest.mark.parametrize("first", [True, False])
@pytest.mark.parametrize(
    "field,value", [("image_id", "other"), ("flatten_deterministic", "0")]
)
def test_conflicting_render_records_withhold_ink(
    study, capsys, arm, first, field, value
):
    root, out = study
    path = root / arm / "RENDER_IMAGE"
    records = [f"{field}={value}", path.read_text()]
    path.write_text("\n".join(records if first else reversed(records)))
    assert main() == 0
    report = json.loads(out.read_text())
    assert report["verdict"] == "INVALID"
    assert any(arm in msg and field in msg for msg in report["failed_gates"])
    assert set(report) == {
        "verdict",
        "failed_gates",
        "upstream_satisfied_area_fraction",
    }
    stdout = capsys.readouterr().out
    assert "INVALID" in stdout and "95% CI" not in stdout


def test_identical_render_records_preserve_verdict(study):
    root, out = study
    assert main() == 0
    before = out.read_bytes()
    for arm in BASELINE + UPSTREAM:
        path = root / arm / "RENDER_IMAGE"
        path.write_text((path.read_text() + "\n") * 2)
    assert main() == 0
    assert out.read_bytes() == before


@pytest.mark.parametrize("image_id", [None, "", "unknown", "UNKNOWN"])
def test_unavailable_image_ids_do_not_establish_a_shared_render(study, image_id):
    root, out = study
    for arm in BASELINE + UPSTREAM:
        image = "" if image_id is None else f"image_id={image_id}"
        (root / arm / "RENDER_IMAGE").write_text(f"{image} flatten_deterministic=1")
    assert main() == 0
    report = json.loads(out.read_text())
    assert report["verdict"] == "INVALID"
    assert "relative_ci" not in report
    assert any("image_id" in failure for failure in report["failed_gates"])


@pytest.mark.parametrize(
    "base, up, reason",
    [
        ([100] * 6, [100] * 3, "no variance"),
        ([100] * 6, [200] * 3, "no variance"),
        ([0] * 6, [1, 2, 3], "zero baseline"),
        ([0] * 6, [0] * 3, "zero baseline"),
    ],
)
def test_unavailable_interval_is_explained_in_report_and_cli(
    study, capsys, base, up, reason
):
    root, out = study
    for arm, ink in zip(BASELINE + UPSTREAM, base + up, strict=True):
        (root / arm / "ink_metric/metrics.json").write_text(
            json.dumps({"summary": {"total_fg_pixels": ink}})
        )
    assert main() == 0
    report = json.loads(out.read_text())
    assert report["verdict"] == "INVALID"
    assert "relative_ci" not in report
    assert reason in report["reason"]
    assert report["per_arm"] == dict(zip(BASELINE + UPSTREAM, base + up, strict=True))
    if not any(base):
        assert report["baseline_cv"] is None
    stdout = capsys.readouterr().out
    assert "INVALID" in stdout and report["reason"] in stdout
    assert "95% CI" not in stdout


def test_zero_upstream_mean_only_withholds_the_descriptive_cv():
    res = decide(_arms(BASE, [0, 0, 0]))
    assert res["verdict"] == "FITTER CHANGED READING (-)"
    assert res["relative_ci"]["rel"] == -1
    assert res["upstream_cv_df2"] is None


def test_missing_scipy_does_not_imply_constant_scores(monkeypatch):
    monkeypatch.setitem(sys.modules, "scipy", None)
    res = decide(_arms(BASE, [3.0e6, 3.2e6, 3.1e6]))
    assert res["verdict"] == "INVALID"
    assert "relative_ci" not in res
    assert "SciPy" in res["reason"]
