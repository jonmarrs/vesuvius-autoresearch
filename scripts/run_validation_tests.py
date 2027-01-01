#!/usr/bin/env python3
"""
Run the curated validation suite with the active Python interpreter.

Uses this checkout as the working directory and hides CUDA unless --allow-cuda
is supplied. --profile portable selects checks with the minimal CPU dependencies;
the default remains curated. --list only prints module paths; --match selects by path glob.
Pass pytest options after --, for example: --match '*noise_probe*' -- -x -rs
"""

import argparse
import fnmatch
import os
import shlex
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

VALIDATION_TESTS = [
    "tests/test_command_inventory.py",
    "tests/test_artifact_hashes.py",
    "tests/test_evaluate_villa_metrics.py",
    "tests/test_villa_modules.py",
    "tests/test_experimental_interfaces.py",
    "tests/test_preprocessing_contracts.py",
    "tests/test_noise_probe_contracts.py",
    "tests/test_noise_probe_v3_report.py",
    "tests/test_noise_probe_pooled.py",
    "tests/test_noise_probe_v3_pooled_report.py",
    "tests/test_fiber_diagnostic_contracts.py",
    "tests/test_fiber_miss_diagnostic.py",
    "tests/test_fiber_miss_diagnostic_report.py",
    "tests/test_volume_read_benchmark_contracts.py",
    "tests/test_mesh_preparation_contracts.py",
    "tests/test_ensemble_voting_contracts.py",
    "tests/test_swarm_voter.py",
    "tests/test_sheet_graph_contracts.py",
    "tests/test_data_catalogue_contracts.py",
    "tests/test_experiment_report_contracts.py",
    "tests/test_report_time_and_selection.py",
    "tests/test_daily_report.py",
    "tests/test_candidate_fiber_report_contracts.py",
    "tests/test_candidate_fiber_metadata.py",
    "tests/test_spatial_inspection_contracts.py",
    "tests/test_spatial_split_mask.py",
    "tests/test_pseudo_handoff_contracts.py",
    "tests/test_pseudo_label_quality.py",
    "tests/test_confidence_weighted_loss.py",
    "tests/test_confidence_vs_reproducibility.py",
    "tests/test_confidence_analysis_contracts.py",
    "tests/test_compare_ink_in_volume.py",
    "tests/test_analyse_consensus_retest.py",
    "tests/test_consensus_analysis_waiter.py",
    "tests/test_check_strip_nonblank.py",
    "tests/test_measure_strip_periodicity.py",
    "tests/test_soft_count_study.py",
    "tests/test_radial_mesh_inputs.py",
    "tests/test_placement_mechanism_inputs.py",
    "tests/test_spiral_roi_metadata.py",
    "tests/test_spiralcheck_collection.py",
    "tests/test_spiralcheck_validation.py",
    "tests/test_spiralcheck_pinned_replication.py",
    "tests/test_patch_scatter_inputs.py",
    "tests/test_anchor_gate_coverage.py",
    "tests/test_analyse_anchor_ablation.py",
    "tests/test_analyse_upstream_fitter.py",
    "tests/test_analyse_upstream_render_path.py",
    "tests/test_analyse_fit_only_floor.py",
    "tests/test_analyse_pooled_fit_only_floor.py",
    "tests/test_analyse_ink_maximum_offset.py",
    "tests/test_correlate_geometry_ink.py",
    "tests/test_measure_noise_floor.py",
    "tests/test_audit_arm_coverage.py",
    "tests/test_render_provenance_reconstruction.py",
    "tests/test_analyse_gap_contrast_exploratory.py",
    "tests/test_measure_winding_overlap.py",
    "tests/test_analyse_gap_fix_mechanism.py",
    "tests/test_analyse_gap_ink_arm.py",
    "tests/test_analyse_gap_ink_second_look.py",
    "tests/test_analyse_patch_bootstrap.py",
    "tests/test_analyse_stripmatch.py",
    "tests/test_analyse_same_winding.py",
    "tests/test_analyse_same_winding_current.py",
    "tests/test_samewinding_area.py",
    "tests/test_scan_quality.py",
    "tests/test_checkpoint_export_contracts.py",
    "tests/test_villa_optimized_inference_smoke.py",
    "tests/test_geometry_handoff_contracts.py",
    "tests/test_mutex_data_contracts.py",
    "tests/test_volumetric_label_contracts.py",
    "tests/test_pseudo_label_prediction_handoff.py",
    "tests/test_label_curation_contracts.py",
    "tests/test_label_edit_proposals.py",
    "tests/test_fiber_label_generation.py",
    "tests/test_candidate_preprocessing_contracts.py",
    "tests/test_candidate_content_provenance.py",
    "tests/test_crop_candidate_zarr.py",
    "tests/test_lasagna_fiber_worklist.py",
    "tests/test_worklist_planning_contracts.py",
    "tests/test_patch_dataset_artifacts.py",
    "tests/test_patch_input_checks.py",
    "tests/test_patch_selection_lineage.py",
    "tests/test_build_stripmatch_dataset.py",
    "tests/test_check_patch_selection.py",
    "tests/test_check_patch_spatial_balance.py",
    "tests/test_execute_lasagna_pipeline_resume.py",
    "tests/test_prepare_studio_input.py",
    "tests/test_prepare_studio_input_zarr.py",
    "tests/test_prepare_studio_input_model_smoke.py",
    "tests/test_surface_render_contracts.py",
    "tests/test_fullband_stitch.py",
    "tests/test_render_revalidation.py",
    "tests/test_surface_control_v2.py",
    "tests/test_render_surface.py",
    "tests/test_sota_convert.py",
    "tests/test_sota_conversion_contracts.py",
    "tests/test_sota_download.py",
    "tests/test_sota_qualitative.py",
    "tests/test_sota_distill_prep.py",
    "tests/test_sota_teacher_contracts.py",
    "tests/test_sota_gt_register.py",
    "tests/test_sota_register.py",
    "tests/test_placement_impl_parity.py",
    "tools/placement_check/test_placement_check.py",
    "tools/scroll_frames/test_scroll_frames.py",
    "tests/test_sota_registration_gates.py",
    "tests/test_sota_warp_alignment.py",
    "tests/test_ink_pyramid_depth.py",
    "tests/test_canvas_shift.py",
    "tests/test_canvas_artifact_contracts.py",
    "tests/test_fiber_workflow_contracts.py",
    "tests/test_analyze_orientation_field.py",
    "tests/test_export_fiber_targets_bench.py",
    "tests/test_fiber_benchmark_artifacts.py",
    "tests/test_fiber_benchmark_inputs.py",
    "tests/test_fiber_probability_cache.py",
    "tests/test_fiber_fetch.py",
    "tests/test_fiber_streaming_cli.py",
    "tests/test_fiber_streaming_storage.py",
    "tests/test_fiber_skeleton_io.py",
    "tests/test_nml_import_contracts.py",
    "tests/test_fiber_chain_loop_guard.py",
    "tests/test_seed_heading_chain_status.py",
    "tests/test_fibers.py",
    "tests/test_fiber_eigenvalue_scales.py",
    "tests/test_fiber_eigenvalue_scales_record.py",
    "tests/test_fibers_cli.py",
    "tests/test_fiber_eval_trace.py",
    "tests/test_checkpoint_tool_contracts.py",
    "tests/test_checkpoint_gate_519_followups.py",
    "tests/test_active_learning.py",
    "tests/test_uncertainty_handoff.py",
    "tests/test_active_learning_queue_contracts.py",
    "tests/test_generate_pseudo_labels.py",
    "tests/test_volume_inference_contracts.py",
    "tests/test_depth_band_for.py",
    "tests/test_region_tile_iteration.py",
    "tests/test_regional_artifact_plan.py",
    "tests/test_regional_resource_plan.py",
    "tests/test_regional_resource_preflight.py",
    "tests/test_regional_memory_profile.py",
    "tests/test_research_prerequisites.py",
    "tests/test_recover_arm_precheck.py",
    "tests/test_proofreader_launcher.py",
    "tests/test_proofreader_session.py",
    "tests/test_surface_volume_import.py",
    "tests/test_fragment_example.py",
    "tests/test_wheel_installation.py",
    "tests/test_training_split.py",
    "tests/test_training_checkpoint_paths.py",
    "tests/test_first_letters_checkpoint_reporting.py",
    "tests/test_depth_sweep_launcher.py",
    "tests/test_band_ink_tiffs_v2.py",
    "tests/test_first_letters_checkpoint_real_torch.py",
    "tests/test_legacy_figure_retirement.py",
    "tests/test_unsupported_launchers.py",
    "tests/test_preserved_source_policy.py",
    "tests/test_vram_probe_contracts.py",
    "tests/test_volume_read_contracts.py",
    "tests/test_detector_contracts.py",
    "tests/test_detector_data.py",
    "tests/test_detector_evaluation_inputs.py",
    "tests/test_detector_training_preflight.py",
    "tests/test_detector_train.py",
    "tests/test_detector_train_resenc.py",
    "tests/test_detector_report_artifacts.py",
    "tests/test_detector_prediction_artifacts.py",
    "tests/test_convert_fragment.py",
    "tests/test_detector_conversion_contracts.py",
    "tests/test_submission_contracts.py",
    "tests/test_evidence_workflow_contracts.py",
    "tests/test_interpolation_evidence.py",
    "tests/test_interpolation_drivers.py",
    "tests/test_production_predict.py",
    "tests/test_production_artifact_plan.py",
    "tests/test_predict_checkpoint_loading.py",
    "tests/test_loop_lifecycle.py",
    "tests/test_supervisor_startup.py",
    "tests/test_handoff_deadlines.py",
    "tests/test_loop_control_modules.py",
    "tests/test_lock_observation.py",
    "tests/test_loop_unchanged_control.py",
    "tests/test_workspace_status.py",
    "tests/test_v3_retirement.py",
    "tests/test_text_snapshot.py",
    "tests/test_autoresearch_measurement.py",
    "tests/test_shift_budgets.py",
    "tests/test_config_depth_band_fits_fragments.py",
    "tests/test_training_step_contracts.py",
    "tests/test_task_heads.py",
    "tests/test_uamt_compute.py",
    "tests/test_training_data_sources.py",
    "tests/test_ablation_harness_isolation.py",
    "tests/test_ink_ablation.py",
    "tests/test_research_script_imports.py",
    "tests/test_check_villa_copy_tree.py",
    "tests/test_ink_depth_profile.py",
    "tests/test_ink_offset_coherence.py",
    "tests/test_overfit_probe.py",
    "tests/test_vesuvius_loader.py",
    "tests/test_labeled_dataset_contracts.py",
    "tests/test_coordinate_cache_identity.py",
    "tests/test_coordinate_cache_publication.py",
    "tests/test_spiral_driver_failures.py",
    "tests/test_spiral_artifacts.py",
    "tests/test_run_render_slice_guard.py",
    "tests/test_import.py",
    "tests/test_imports.py",
    "tests/test_dice.py",
    "tests/test_grad.py",
    "tests/test_zarr_loading.py",
    "tests/test_volume_cartographer.py",
    "tests/test_prize_readiness.py",
    "tests/test_candidate_ranking_contracts.py",
    "tests/test_ranked_inference_planning.py",
    "tests/test_smoke_checkout.py",
    "tests/test_villa_metrics_integration.py",
    # Tests of code the loop runs that had never been listed (2026-10-16);
    # tests/test_validation_suite_covers_the_loop.py now fails when one is
    # missing.
    "tests/test_validation_suite_covers_the_loop.py",
    "tests/test_validation_runner.py",
    "tests/test_cpu_validation_guard.py",
    "tests/test_betti_loss.py",
    "tests/test_checkout_imports_its_own_code.py",
    "tests/test_detector_depth_ablation.py",
    "tests/test_detector_patch_origin.py",
    "tests/test_disable_augmentation.py",
    "tests/test_f1_improvement_criterion.py",
    "tests/test_file_modes.py",
    "tests/test_fit_floor_stats.py",
    "tests/test_staged_file_naming.py",
    "tests/test_prune_fit_checkpoints.py",
    "tests/test_reclaim_fit_checkpoints.py",
    "tests/test_frangi_fiber_target.py",
    "tests/test_frangi_torch.py",
    "tests/test_improvement_criterion.py",
    "tests/test_load.py",
    "tests/test_loader_workers.py",
    "tests/test_loop_control_arm.py",
    "tests/test_loop_does_not_request_lasagna.py",
    "tests/test_loop_lr_floor.py",
    "tests/test_loop_host_load.py",
    "tests/test_promote_loop_candidate.py",
    "tests/test_replicate_rule_live.py",
    "tests/test_loop_replicate_rule_floor.py",
    "tests/test_loop_model_depth_offset.py",
    "tests/test_loop_sample_targets.py",
    "tests/test_loop_tweak_replication.py",
    "tests/test_loop_confirmation_audit.py",
    "tests/test_loop_incumbent_reference.py",
    "tests/test_pooled_seg_metrics.py",
    "tests/test_post_sprint_villa_handoff.py",
    "tests/test_prize_promotion_gates.py",
    "tests/test_review_villa_pin.py",
    "tests/test_ridge_channel_augmentation.py",
    "tests/test_scroll_specific_augmentations.py",
    "tests/test_augmentation_dependencies.py",
    "tests/test_skeleton_hist_dir.py",
    "tests/test_summarize_villa_evidence_preflight.py",
    "tests/test_topology_threshold.py",
    "tests/test_training_crop_coverage.py",
    "tests/test_vesuvius_s3_dataset.py",
    "tests/test_villa_centerline_dice_range.py",
    "tests/test_villa_component_coverage.py",
    "tests/test_villa_prize_action_matrix.py",
    "tests/test_villa_prize_opportunities.py",
    "tests/test_villa_review_manifest.py",
    "tests/test_volume_cartographer_readiness.py",
    # Tests of a script the evidence chain runs by path, which the guard did not
    # see until 2026-10-22.
    "tests/test_villa_baselines_launchers.py",
    # It writes a stand-in predict.py, the name of the loop's own predictor, so the
    # guard counts it.
    "tests/test_afv_generator_default_zone.py",
    "tests/test_cldice_loss.py",
    "tests/test_detector_metrics.py",
    "tests/test_fiber_direction_tiled.py",
    "tests/test_fiber_boundary_halo_record.py",
    "tests/test_fiber_orientation.py",
    "tests/test_fiber_trace.py",
    "tests/test_fiber_relink.py",
    "tests/test_fiber_relink_record.py",
    "tests/test_model_shapes.py",
    "tests/test_pixel_auc.py",
    "tests/test_analyse_interp_vs_labels.py",
    "tests/test_resnet3d_decoder.py",
    "tests/test_scroll_aug_library.py",
    "tests/test_timesformer.py",
    "tests/test_villa_upstream_audit.py",
    "tests/test_wandb_tracking.py",
    # Reads train.py's promotion constants to check FINDINGS' description of the rule.
    "tests/test_findings_headline_numbers.py",
    "tests/test_patch_catalog_shape.py",
    # Tests of loop code added after the last registry update: checkpoint
    # path refusals, local file-URI host spellings, and depth-band protocol
    # checks. The loop guard fails until each is listed.
    "tests/test_checkpoint_refusal_path_sources.py",
    "tests/test_local_file_host_spellings.py",
    "tests/test_validation_protocol.py",
]


PORTABLE_TESTS = [
    "tests/test_prepare_studio_input.py",
    "tests/test_command_inventory.py",
    "tests/test_training_split.py",
    "tests/test_training_checkpoint_paths.py",
    "tests/test_first_letters_checkpoint_reporting.py",
    "tests/test_depth_sweep_launcher.py",
    "tests/test_legacy_figure_retirement.py",
    "tests/test_unsupported_launchers.py",
    "tests/test_recover_arm_precheck.py",
    "tests/test_research_prerequisites.py",
    "tests/test_regional_resource_plan.py",
    "tests/test_text_snapshot.py",
    "tests/test_validation_runner.py",
    "tests/test_cpu_validation_guard.py",
    "tests/test_workspace_status.py",
    "tests/test_supervisor_startup.py",
    "tests/test_loop_lifecycle.py",
    "tests/test_loop_control_modules.py",
    "tests/test_v3_retirement.py",
    "tools/placement_check/test_placement_check.py",
    "tools/scroll_frames/test_scroll_frames.py",
]


def select_tests(patterns, profile="curated"):
    """Select the union of globs in registry order, rejecting silent omissions."""
    if not VALIDATION_TESTS or len(set(VALIDATION_TESTS)) != len(VALIDATION_TESTS):
        raise ValueError(
            "validation registry must be nonempty and contain no duplicates"
        )
    for name in VALIDATION_TESTS:
        path = REPO_ROOT / name
        if not path.is_file() or not path.resolve().is_relative_to(REPO_ROOT):
            raise ValueError(
                f"validation module is missing or outside this checkout: {name}"
            )
    if profile not in {"curated", "portable"}:
        raise ValueError(f"unknown validation profile: {profile!r}")
    available = VALIDATION_TESTS
    if profile == "portable":
        if (
            not PORTABLE_TESTS
            or len(set(PORTABLE_TESTS)) != len(PORTABLE_TESTS)
            or not set(PORTABLE_TESTS).issubset(VALIDATION_TESTS)
        ):
            raise ValueError(
                "portable registry must be a nonempty unique curated subset"
            )
        available = [name for name in VALIDATION_TESTS if name in PORTABLE_TESTS]
    selected = set()
    for pattern in patterns:
        matches = {name for name in available if fnmatch.fnmatchcase(name, pattern)}
        if not matches:
            raise ValueError(
                f"--match pattern matched no {profile} modules: {pattern!r}"
            )
        selected.update(matches)
    return [name for name in available if not patterns or name in selected]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--profile",
        choices=["curated", "portable"],
        default="curated",
        help="portable runs the bounded CPU subset; curated remains the default",
    )
    parser.add_argument(
        "--match",
        action="append",
        default=[],
        metavar="GLOB",
        help="Select curated module paths by glob; repeat to take their union",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List selected modules without running pytest",
    )
    parser.add_argument(
        "--allow-cuda",
        action="store_true",
        help="Preserve inherited CUDA visibility for tests (default: hide CUDA)",
    )
    arguments = list(sys.argv[1:] if argv is None else argv)
    separator = arguments.index("--") if "--" in arguments else len(arguments)
    args = parser.parse_args(arguments[:separator])
    pytest_args = arguments[separator + 1 :]
    if args.list and pytest_args:
        parser.error("--list does not run pytest; remove arguments after --")
    try:
        tests = select_tests(args.match, profile=args.profile)
    except ValueError as exc:
        parser.error(str(exc))
    if args.list:
        print("\n".join(tests))
        return 0

    cmd = [sys.executable, "-m", "pytest", "-q", *tests, *pytest_args]
    env = os.environ.copy()
    if not args.allow_cuda:
        env["CUDA_VISIBLE_DEVICES"] = ""
    profile_size = len(
        PORTABLE_TESTS if args.profile == "portable" else VALIDATION_TESTS
    )
    print(
        f"Validation scope: {len(tests)}/{profile_size} {args.profile} modules",
        flush=True,
    )
    print(f"Working directory: {REPO_ROOT}", flush=True)
    print(
        "CUDA visibility: " + ("inherited" if args.allow_cuda else "hidden"), flush=True
    )
    print("Running:", shlex.join(cmd), flush=True)
    try:
        status = subprocess.call(cmd, cwd=REPO_ROOT, env=env)
    except OSError as exc:
        print(f"Could not launch validation: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nValidation interrupted.", file=sys.stderr)
        return 130
    return status if status >= 0 else 128 - status


if __name__ == "__main__":
    raise SystemExit(main())
