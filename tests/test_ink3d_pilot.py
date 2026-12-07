"""Finding 143's pure steps: chunk plans, render geometry, boxes, label lifting, the budget rule, agreement."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1] / "repro" / "ink3d"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"ink3d_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


chunks = _load("chunks")
sys.path.insert(0, str(HERE))
lift = _load("lift")
pilot = _load("pilot")


def brute_near(points, margin, shape, chunk):
    out = set()
    hi = (np.asarray(shape) - 1) // chunk
    for p in points:
        lo = np.clip(np.floor((p - margin) / chunk).astype(int), 0, hi)
        up = np.clip(np.floor((p + margin) / chunk).astype(int), 0, hi)
        for z in range(lo[0], up[0] + 1):
            for y in range(lo[1], up[1] + 1):
                for x in range(lo[2], up[2] + 1):
                    out.add((z, y, x))
    return out


def test_chunk_plan_matches_a_point_by_point_count_and_clips_to_the_volume():
    rng = np.random.default_rng(0)
    pts = rng.uniform([0, 0, 0], [1000, 700, 700], size=(200, 3))
    shape = (1000, 700, 700)
    keys = chunks.chunk_keys_near(pts, 321, shape, 128)
    assert {tuple(k) for k in keys.tolist()} == brute_near(pts, 321, shape, 128)
    assert keys.min() >= 0 and (keys.max(0) <= (np.array(shape) - 1) // 128).all()


def test_chunk_plan_is_stos_s_margin_rule():
    # stos.data.required_chunk_coords: margin = ceil(sqrt(3) * view_side * 1.4) + MASK_TILE + 2
    assert int(np.ceil(np.sqrt(3.0) * 128 * 1.4)) + 8 + 2 == 321


def test_bbox_plan_covers_every_chunk_of_the_grown_box():
    pts = np.array([[10.0, 10.0, 10.0], [300.0, 260.0, 130.0]])
    keys = {
        tuple(k)
        for k in chunks.chunk_keys_bbox(pts, 4, (1000, 1000, 1000), 128).tolist()
    }
    assert keys == {
        (z, y, x) for z in range(0, 3) for y in range(0, 3) for x in range(0, 2)
    }


def test_plan_refuses_the_reserved_region():
    keys = np.array([[108, 0, 0]])  # rows 13824..13951
    with pytest.raises(ValueError):
        chunks.check_below(keys, 13893)
    chunks.check_below(np.array([[107, 0, 0]]), 13893)  # last row 13823


def test_fetch_writes_zeros_for_absent_chunks_only_under_a_zero_fill(
    tmp_path, monkeypatch
):
    def zarray(fill):
        meta = {"zarr_format": 2, "chunks": [2, 2, 2], "dtype": "|u1"}
        meta |= {"compressor": None, "dimension_separator": "/", "fill_value": fill}
        return json.dumps(meta).encode()

    store = {"u/0/.zarray": zarray(0), "u/0/0/0/0": bytes(range(8))}
    monkeypatch.setattr(chunks, "_get", lambda url, **kw: store.get(url))
    chunks.fetch("u", tmp_path / "a.zarr", np.array([[0, 0, 0], [0, 0, 1]]), threads=1)
    assert (tmp_path / "a.zarr" / "0" / "0" / "0" / "0").read_bytes() == bytes(range(8))
    assert (tmp_path / "a.zarr" / "0" / "0" / "0" / "1").read_bytes() == bytes(8)
    store["u/0/.zarray"] = zarray(255)
    with pytest.raises(ValueError, match="fill_value"):
        chunks.fetch("u", tmp_path / "b.zarr", np.array([[0, 0, 1]]), threads=1)


def plane_grid(H=40, W=30, scale=0.05, z=500.0):
    """A flat tifxyz grid: node (r, c) at x = c / scale, y = r / scale, z constant."""
    r, c = np.meshgrid(np.arange(H), np.arange(W), indexing="ij")
    xyz = np.stack([c / scale, r / scale, np.full(r.shape, z)], axis=-1).astype(
        np.float64
    )
    return xyz, np.ones((H, W), dtype=bool)


def test_render_pixels_land_on_the_grid_with_the_half_pixel_shift():
    xyz, valid = plane_grid()
    pt, n = lift.surface_frame(
        xyz, valid, 0.05, np.array([100.0]), np.array([60.0]), 0.5, 1.0
    )
    # (60 + 0.5) * 0.05 nodes = 3.025 nodes = 60.5 voxels along x.
    assert np.allclose(pt[0], [60.5, 100.5, 500.0])
    # cross(step along columns (+x), step along rows (+y)) = +z
    assert np.allclose(n[0], [0, 0, 1])


def test_layers_sit_symmetrically_about_the_surface():
    assert [lift.layer_offset(i, 18) for i in (0, 8, 9, 17)] == [-8.5, -0.5, 0.5, 8.5]
    xyz, valid = plane_grid()
    pts = lift.layer_points(
        xyz, valid, 0.05, np.array([100.0]), np.array([60.0]), 18, 0.5, -1.0
    )
    assert np.isclose(pts[0, 0, 2], 508.5) and np.isclose(pts[17, 0, 2], 491.5)


def test_boxes_are_drawn_from_dense_cells_reproducibly():
    rng = np.random.default_rng(1)
    dense = rng.uniform(
        [10744, 0, 0], [11255, 1536, 1536], size=(9000, 3)
    )  # 9 cells of 512
    sparse = rng.uniform([10744, 2048, 2048], [11255, 2559, 2559], size=(10, 3))
    nodes = np.concatenate([dense, sparse])
    a = lift.choose_boxes(nodes, 512, 11000, 6, 143, 500)
    b = lift.choose_boxes(nodes, 512, 11000, 6, 143, 500)
    assert a == b and len(a) == 6
    assert all(box["lo_zyx"][0] == 10744 and box["lo_zyx"][1] < 1536 for box in a)
    with pytest.raises(ValueError):
        lift.choose_boxes(nodes, 512, 11000, 10, 143, 500)


def test_labels_are_trusted_pixels_inside_boxes_at_the_surface():
    xyz, valid = plane_grid()
    mask = np.full(valid.shape, 255, dtype=np.uint8)
    mask[:, :10] = 128  # other side: never a label
    prob = np.zeros((800, 600), dtype=np.float32)
    prob[400:, :] = 0.9
    boxes = [{"lo_zyx": [400, 0, 0], "side": 1000}]
    zyx, ink, which = lift.lift_winding(
        xyz, valid, 0.05, mask, prob, False, 0.5, 4, boxes
    )
    assert len(ink) and (which == 0).all()
    assert np.allclose(zyx[:, 0], 500.0)  # on the surface, layer offset 0
    assert (zyx[:, 2] >= 9.5 * 20 - 20).all()  # nothing from the untrusted columns
    rows = zyx[:, 1] - 0.5
    assert np.allclose(ink[rows >= 400], 0.9) and np.allclose(ink[rows < 400], 0.0)


def test_maps_scale_to_probabilities(tmp_path):
    import tifffile

    tifffile.imwrite(
        tmp_path / "m.tif", np.array([[0, 128, 255]], dtype=np.uint8)
    )  # finding 120's maps are uint8
    assert np.allclose(lift.read_map(tmp_path / "m.tif"), [[0.0, 128 / 255, 1.0]])
    tifffile.imwrite(tmp_path / "f.tif", np.array([[0.25]], dtype=np.float32))
    assert np.allclose(lift.read_map(tmp_path / "f.tif"), [[0.25]])


def smoke(b, completed=True, own=6000, others=15000, rate=0.5):
    return {
        "batch_size": b,
        "completed": completed,
        "own_peak_mib": own,
        "others_peak_mib": others,
        "updates_per_second": rate,
    }


def test_budget_takes_the_largest_fitting_batch_and_caps_the_updates():
    res = pilot.choose_budget([smoke(8, own=9000), smoke(4, own=5000, rate=0.4)])
    assert res["batch_size"] == 4 and res["parts"] == 4
    assert res["updates"] == 20_000  # 0.4/s x 30 h = 43,200 -> capped
    res = pilot.choose_budget([smoke(8, own=7000, rate=0.1)])
    assert (
        res["batch_size"] == 8 and res["updates"] == 10_000
    )  # 0.1 x 108,000 = 10,800 -> 10,000
    with pytest.raises(ValueError):
        pilot.choose_budget([smoke(8, completed=False), smoke(4, own=9000)])


def test_agreement_auc_and_r():
    teacher = np.array([0.9, 0.8, 0.1, 0.2, np.nan])
    pred = np.array([0.7, 0.6, 0.3, 0.2, 0.5])
    res = pilot.agreement(pred, teacher)
    assert (
        res["points"] == 4 and res["auc_vs_teacher"] == 1.0 and res["pearson_r"] > 0.9
    )
    assert pilot.roc_auc(np.array([0.5]), np.array([0.5])) == 0.5


def test_the_registration_and_scripts_agree_on_the_pinned_numbers():
    reg = (
        Path(__file__).resolve().parents[1]
        / "docs"
        / "preregistration"
        / "2026-12-06_ink3d_v3_student.md"
    ).read_text()
    env = (HERE / "env.sh").read_text()
    pilot_sh = (HERE / "run_pilot.sh").read_text()
    assert "RESERVED_Z=13893" in env and "13893" in reg
    assert (
        "--seed 143 --min-points 15000" in pilot_sh
        and "default_rng(143)" in reg
        and "15,000" in reg
    )
    assert "--margin 321" in pilot_sh and "--margin 136" in pilot_sh
    assert "--shift 0.5 --stride 4" in pilot_sh
    assert (
        pilot.CROPS_PER_UPDATE == 16
        and pilot.HOURS == 30
        and pilot.MAX_UPDATES == 20_000
    )
    assert "0.65" in reg and "6f6e11ce" in env and "6f6e11ce" in reg
    assert json.loads(json.dumps({"ok": True}))


report = _load("report")


def _bench(at_point, band_max):
    seg = {
        "points": 10,
        "ink_fraction": 0.25,
        "9.366um at point": at_point,
        "9.366um band max": band_max,
        "per_offset": {"9.366um": {"0": at_point}},
    }
    return {
        "checkpoint": {"path": "x.pt", "sha256": "ab", "weights": "teacher"},
        "segments": {"s1": seg},
        "mean_over_segments": {
            "9.366um at point": at_point,
            "9.366um band max": band_max,
        },
    }


def test_the_verdict_is_the_registered_kill_line():
    assert report.verdict(0.65) == "STUDENT_CLEARS"
    assert report.verdict(0.6499) == "STUDENT_BELOW"
    assert report.KILL_LINE == 0.65 and report.STOS_REGISTERED == 0.550


def _pilot_tree(tmp_path, student_at_point=0.66):
    ink3d = tmp_path
    p = ink3d / "pilot"
    for d in ("run", "teacher/logs", "smoke_b8", "../bench"):
        (p / d).mkdir(parents=True, exist_ok=True)
    (ink3d / "volumes" / "PHerc0125_9.362um.zarr").mkdir(parents=True)
    (ink3d / "logs").mkdir()
    w = lambda path, obj: path.write_text(json.dumps(obj))  # noqa: E731
    w(
        p / "budget.json",
        {"batch_size": 8, "parts": 2, "updates": 40, "limit_mib": 1, "smoke": {}},
    )
    (p / "run" / "checkpoint-40.pt").write_bytes(b"weights")
    w(p / "student_9366.json", _bench(student_at_point, 0.67))
    w(ink3d / "bench" / "stos_9366.json", _bench(0.5504, 0.5456))
    (p / "run" / "log.jsonl").write_text(
        "\n".join(
            json.dumps({"update": u, "loss": 1.0 / u, "lr": 1e-4, "seconds": u})
            for u in (10, 20, 30, 40)
        )
    )
    w(p / "run" / "settings.json", {"net": "residual"})
    (p / "run" / "gpu.tsv").write_text("1\t100\t0\n2\t6400\t5\n")
    w(
        ink3d / "volumes" / "PHerc0125_9.362um.zarr" / "fetch_record.json",
        [{"url": "u", "chunks": 3}],
    )
    w(p / "smoke_b8" / "smoke.json", {"batch_size": 8, "completed": True, "log": [1]})
    for part, n in (("train", 5), ("heldout", 1)):
        w(
            p / f"labels_{part}.json",
            {
                "points": n,
                "per_box": [n],
                "ink_ge_0.5": 0.1,
                "ink_mean": 0.2,
                "per_winding": {"w1": n},
            },
        )
    for who in ("student", "stos"):
        w(
            p / f"agree_{who}.json",
            {"checkpoint": "c", "points": 4, "auc_vs_teacher": 0.7, "pearson_r": 0.3},
        )
    w(p / "boxes.json", [{"lo_zyx": [0, 0, 0]}] * 6)
    w(p / "plan_train.json", [[0, 0, 0], [0, 0, 1]])
    w(p / "plan_heldout.json", [[0, 0, 0]])
    (p / "teacher" / "logs" / "timings.tsv").write_text("w1\t10\nw2\t30\n")
    (p / "teacher" / "logs" / "oom.log").write_text(
        "w2: out of GPU memory (attempt 1), retrying in 60 s\n" * 2
    )
    (p / "teacher" / "w1__reader_v3_reverse.tif").write_bytes(b"")
    (ink3d / "logs" / "pilot.log").write_text(
        "STEP boxes old\nFAILED teacher old\nSTEP boxes 2026-12-07T01:00\nTEACHER_EXIT 0 99s now\n"
        "LOOP_PAUSED 2026-12-07T02:00\nSTEP train 2026-12-07T02:01\n"
        "TRAIN_START 2026-12-07T02:01 mode=full B=8 parts=2 updates=40\nTRAIN_EXIT 0 3600s t\n"
        "PILOT_DONE 2026-12-07T04:00\nLOOP_PAUSE_LIFTED 2026-12-07T04:00 (watchdog)\n"
    )
    return ink3d


def test_the_record_is_assembled_from_the_pilot_outputs(tmp_path):
    ink3d = _pilot_tree(tmp_path)
    p = ink3d / "pilot"
    rec = report.build(ink3d)
    assert (
        rec["verdict"] == "STUDENT_CLEARS"
        and rec["student_minus_stos_at_point"] == 0.1096
    )
    assert rec["student_at_or_below_stos_registered"] is False
    assert rec["student"]["file_sha256"] == report.sha256(
        p / "run" / "checkpoint-40.pt"
    )
    assert rec["teacher"] == {
        "windings": 2,
        "maps_written": 1,
        "wall_seconds_summed": 40,
        "slowest_wall_seconds": 30,
        "out_of_memory_retries": {"w2": 2},
    }
    assert (
        rec["labels"]["train"]["windings"] == 1 and rec["ct"]["plan_train_chunks"] == 2
    )
    assert (
        rec["ct"]["fetch"] == [{"chunks": 3}] and "log" not in rec["smoke"]["smoke_b8"]
    )
    assert [r["update"] for r in rec["training"]["loss_curve"]] == [40]
    assert rec["training"]["gpu"] == {
        "samples": 2,
        "own_peak_mib": 6400,
        "others_peak_mib": 5,
    }
    ev = rec["events"]
    assert [launch["step_boxes"] for launch in ev["launches"]] == [
        "old",
        "2026-12-07T01:00",
    ]
    assert (
        ev["launches"][0]["failed"] == ["teacher"] and ev["launches"][1]["failed"] == []
    )
    assert ev["launches"][1]["teacher_exits"] == [{"rc": 0, "seconds": 99}]
    assert ev["train_exit"] == 0 and ev["train_seconds"] == 3600
    assert ev["loop_paused"] == "2026-12-07T02:00" and "pilot_done" in ev


def test_the_verdict_reads_the_benchmark_s_own_mean_not_the_rounded_one(tmp_path):
    rec = report.build(_pilot_tree(tmp_path / "a", 0.64996))
    assert rec["student_mean_at_point"] == 0.65 and rec["verdict"] == "STUDENT_BELOW"
    assert rec["student_mean_at_point_unrounded"] == 0.64996
    rec = report.build(_pilot_tree(tmp_path / "b", 0.55004))
    assert rec["student_mean_at_point"] == 0.55
    assert rec["student_at_or_below_stos_registered"] is False


def test_a_relaunch_after_training_keeps_the_training_run_and_the_pause():
    log = (
        "STEP boxes t1\nTEACHER_EXIT 0 13297s t\nLOOP_PAUSED p1\n"
        "TRAIN_START t mode=full B=8 parts=2 updates=40\nTRAIN_EXIT 0 8002s t\n"
        "FAILED agree student t\nLOOP_PAUSE_LIFTED l1\n"
        "STEP boxes t2\nTEACHER_EXIT 0 3s t\nLOOP_PAUSED p2\nSTEP train t\n"
        "PILOT_DONE d2\nLOOP_PAUSE_LIFTED l2\n"
    )
    ev = report.pilot_events(log)
    assert ev["train_exit"] == 0 and ev["train_seconds"] == 8002
    assert ev["loop_paused"] == "p2" and ev["loop_pause_lifted"] == "l2"
    assert [launch["teacher_exits"][0]["seconds"] for launch in ev["launches"]] == [
        13297,
        3,
    ]
    assert ev["launches"][0]["failed"] == ["agree student"]


def test_the_record_and_its_page_agree():
    root = Path(__file__).resolve().parents[1]
    rec = json.loads((root / "reports" / "ink3d_v3_student.json").read_text())
    page = (root / "reports" / "ink3d_v3_student.md").read_text()
    assert (
        rec["verdict"]
        == report.verdict(rec["student_mean_at_point"])
        == "STUDENT_BELOW"
    )
    assert rec["registered_at"] == "feff7e31" and rec["kill_line"] == 0.65
    assert f"`{rec['verdict']}`" in page
    assert f"{rec['student_mean_at_point']:.3f} for the student" in page
    assert f"against {rec['stos_mean_at_point']:.3f} for stos" in page
    assert (
        f"| **{rec['student']['mean_at_point']:.4f}** | **{rec['stos']['mean_at_point']:.4f}** |"
        in page
    )
    for name, seg in rec["student"]["segments"].items():
        stos = rec["stos"]["segments"][name]
        row = (
            f"| {name} | {seg['points']:,} | {seg['at_point']:.4f} | {stos['at_point']:.4f} "
            f"| {seg['band_max']:.4f} | {stos['band_max']:.4f} |"
        )
        assert row in page, row
    held = rec["heldout_agreement"]
    assert (
        f"**{held['student']['auc_vs_teacher']}**" in page
        and str(held["student"]["pearson_r"]) in page
    )
    assert f"{held['stos']['auc_vs_teacher']} and r {held['stos']['pearson_r']}" in page
    assert f"{rec['labels']['train']['points']:,} points" in page
    assert f"{rec['labels']['heldout']['points']:,} points" in page
    assert (
        rec["student"]["file_sha256"].startswith("8db9a4fa") and "`8db9a4fa…`" in page
    )
    assert f"{rec['student_minus_stos_at_point']}" in page
    assert rec["events"]["loop_paused"].startswith("2026-12-07T03:05:32")
    assert rec["events"]["loop_pause_lifted"].startswith("2026-12-07T05:22:37")
    assert "03:05:32 to 05:22:37" in page
