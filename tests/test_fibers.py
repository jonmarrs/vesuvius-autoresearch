import tracemalloc
from weakref import ref

import numpy as np
import pytest
from conftest import (
    ambient_cuda_is_masked,
    gpu_available_ambiently,
    process_cuda_is_masked,
)

from vesuvius_autoresearch.fibers import (
    compute_eigenvalues_3x3_batch,
    detect_ridges,
    detect_ridges_tiled,
    detect_vesselness,
    detect_vesselness_tiled,
    detection,
    hessian,
)


def test_eigensolver_matches_numpy():
    rng = np.random.default_rng(0)
    A = rng.random((50, 3, 3)).astype(np.float64)
    A = (A + A.swapaxes(-1, -2)) / 2  # symmetric
    ours = np.asarray(compute_eigenvalues_3x3_batch(A))
    ref = np.linalg.eigvalsh(A)
    np.testing.assert_allclose(
        np.sort(ours, -1), np.sort(ref, -1), rtol=1e-4, atol=1e-6
    )


@pytest.mark.parametrize(("order", "scratch_arrays"), [("C", 1), ("F", 4)])
def test_eigensolver_reuses_the_stacked_spectrum(monkeypatch, order, scratch_arrays):
    matrix = np.array([[2.0, 1.0, 0.0], [1.0, 2.0, 0.0], [0.0, 0.0, 5.0]])
    hessians = np.broadcast_to(matrix, (128, 256, 3, 3)).copy(order=order)
    hessians[0, 0] = np.diag([4.0, -1.0, 0.0])
    hessians.flags.writeable = False
    stack = np.stack

    def trace_spectrum(*args, **kwargs):
        result = stack(*args, **kwargs)
        tracemalloc.start()
        return result

    monkeypatch.setattr(np, "stack", trace_spectrum)
    try:
        eigenvalues = compute_eigenvalues_3x3_batch(hessians)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    # The stack is already resident. Only the strided case needs a sorted copy.
    assert peak < scratch_arrays * (eigenvalues.nbytes // 3)
    eigenvalues = eigenvalues.reshape(-1, 3)
    np.testing.assert_array_equal(eigenvalues[0], [-1.0, 0.0, 4.0])
    np.testing.assert_allclose(
        eigenvalues[1:], np.broadcast_to([1.0, 3.0, 5.0], eigenvalues[1:].shape)
    )


@pytest.mark.parametrize(
    ("x_crop", "x_stencil_width"),
    [(np.s_[:1], 4), (np.s_[5:6], 5), (np.s_[-1:], 4)],
    ids=["lower-face", "interior", "upper-face"],
)
def test_hessian_derivatives_use_only_needed_halo_axes(monkeypatch, x_crop, x_stencil_width):
    volume = np.random.default_rng(4090).random((9, 11, 13), dtype=np.float32)
    interior = (np.s_[:2], np.s_[4:7], x_crop)
    expected = hessian(volume, gauss_sigma=1, sigma=2)[0][interior]
    gradient = np.gradient
    calls = []

    def record_gradient(array, *, axis, edge_order):
        calls.append((axis, array.shape))
        return gradient(array, axis=axis, edge_order=edge_order)

    monkeypatch.setattr(np, "gradient", record_gradient)
    actual = detection._hessian_matrix(volume, 1, 2, None, interior=interior)

    np.testing.assert_array_equal(actual, expected, strict=True)
    assert calls == [
        (0, (4, 3, 1)),
        (0, (4, 3, 1)),
        (1, (4, 7, 1)),
        (1, (2, 7, 1)),
        (0, (4, 3, 1)),
        (2, (4, 7, x_stencil_width)),
        (2, (2, 3, x_stencil_width)),
        (1, (2, 7, 1)),
        (0, (4, 3, 1)),
    ]


@pytest.mark.parametrize(
    ("norm_range", "smoothing_shape", "normalization_shape"),
    [(None, (31, 33, 35), (4, 7, 4)), ((0, 1), (8, 15, 8), (4, 7, 4))],
    ids=["derived-range", "known-range"],
)
def test_hessian_bounds_smoothing_and_normalization(
    monkeypatch, norm_range, smoothing_shape, normalization_shape
):
    volume = np.random.default_rng(4090).random((31, 33, 35), dtype=np.float32)[..., ::-1]
    # Place both smoothed extrema outside the derivative stencil.
    volume[12:19, 2:9, 12:19] = 3
    volume[20:27, 22:29, 14:21] = -2
    interior = np.s_[:1, 14:17, -1:]
    expected = hessian(volume, gauss_sigma=1, sigma=2, norm_range=norm_range)[0][interior]
    gaussian_filter = detection.ndimage.gaussian_filter
    normalize = detection._normalize_with_extrema
    smoothing_shapes = []
    normalization_shapes = []

    def record_smoothing(block, *, sigma):
        smoothing_shapes.append(block.shape)
        return gaussian_filter(block, sigma=sigma)

    def record_normalization(block, minim, maxim):
        normalization_shapes.append(block.shape)
        return normalize(block, minim, maxim)

    monkeypatch.setattr(detection.ndimage, "gaussian_filter", record_smoothing)
    monkeypatch.setattr(detection, "_normalize_with_extrema", record_normalization)
    actual = detection._hessian_matrix(volume, 1, 2, norm_range, interior=interior)

    np.testing.assert_array_equal(actual, expected, strict=True)
    assert smoothing_shapes == [smoothing_shape]
    assert normalization_shapes == [normalization_shape]


@pytest.mark.parametrize(
    ("shape", "block_size", "gradient_limit"),
    [((8, 64, 64), 65_536, 32_768), ((17, 128, 128), 65_536, 131_072), ((7, 8, 9), 7, 225)],
)
def test_hessian_scaling_reuses_the_float64_buffer(monkeypatch, shape, block_size, gradient_limit):
    volume = np.random.default_rng(4090).random(shape, dtype=np.float32)
    gradient = np.gradient
    gradient_sizes = []

    def record_gradient(array, *, axis, edge_order):
        gradient_sizes.append(array.size)
        return gradient(array, axis=axis, edge_order=edge_order)

    monkeypatch.setattr(np, "gradient", record_gradient)
    monkeypatch.setattr(detection, "_CROSS_BLOCK_SIZE", block_size)

    tracemalloc.start()
    try:
        actual, zero_mask = hessian(volume)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < 2 * actual.nbytes
    assert max(gradient_sizes) <= gradient_limit
    with monkeypatch.context() as patch:
        patch.setattr(detection, "_CROSS_BLOCK_SIZE", volume.size)
        unscaled, _ = hessian(volume, sigma=1)
    expected = np.multiply(6**2, unscaled)
    np.testing.assert_array_equal(actual, expected, strict=True)
    np.testing.assert_array_equal(zero_mask, np.trace(expected, axis1=-2, axis2=-1) == 0)


@pytest.mark.parametrize("sigma", [np.nextafter(np.longdouble(2), np.longdouble(3)), 1e-170])
def test_hessian_scaling_preserves_dtype_and_mask(sigma, monkeypatch):
    volume = np.random.default_rng(4090).random((4, 5, 6), dtype=np.float32)
    unscaled, _ = hessian(volume, sigma=1)
    expected = np.multiply(sigma**2, unscaled)
    trace = np.trace
    trace_sizes = []

    def record_trace(matrices, *, axis1, axis2):
        trace_sizes.append(matrices.size // 9)
        return trace(matrices, axis1=axis1, axis2=axis2)

    monkeypatch.setattr(detection, "_CROSS_BLOCK_SIZE", 13)
    monkeypatch.setattr(np, "trace", record_trace)
    actual, zero_mask = hessian(volume, sigma=sigma)

    assert max(trace_sizes) <= 13
    assert sum(trace_sizes) == volume.size
    np.testing.assert_array_equal(actual, expected, strict=True)
    np.testing.assert_array_equal(zero_mask, trace(expected, axis1=-2, axis2=-1) == 0, strict=True)


@pytest.mark.skipif(np.dtype(np.longdouble) == np.dtype(np.float64), reason="requires promoted dtype")
def test_promoted_hessian_scaling_bounds_workspace():
    volume = np.random.default_rng(4090).random((17, 128, 128), dtype=np.float32)
    volume.flags.writeable = False
    sigma = np.nextafter(np.longdouble(2), np.longdouble(3))

    tracemalloc.start()
    try:
        actual, zero_mask = hessian(volume, sigma=sigma)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    # Allow the promoted result, smoothed source, and one raw derivative block.
    assert peak < actual.nbytes + 10 * 1024**2
    unscaled, _ = hessian(volume, sigma=1)
    expected = np.multiply(sigma**2, unscaled)
    np.testing.assert_array_equal(actual, expected, strict=True)
    np.testing.assert_array_equal(zero_mask, np.trace(expected, axis1=-2, axis2=-1) == 0)


@pytest.mark.parametrize("detect", [detect_ridges, detect_vesselness])
def test_dense_filter_peak_releases_the_hessian(detect):
    volume = np.random.default_rng(4090).random((16, 64, 64), dtype=np.float32)

    tracemalloc.start()
    try:
        detect(volume)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    # Allow the Hessian and solver scratch, with headroom for array bookkeeping.
    assert peak < 176 * volume.size


@pytest.mark.parametrize("block_size", [65_536, 12_288])
def test_spectrum_mask_bounds_scratch_after_gather(monkeypatch, block_size):
    shape = (8, 64, 64)
    hessians = np.broadcast_to(np.diag([-4.0, 1.0, 3.0]), shape + (3, 3)).copy()
    hessians[0] = np.diag([-4.0, -1.0, 2.0])
    hessians[-1] = np.diag([-2.0, 1.0, 3.0])
    zero_mask = np.ones(shape, dtype=bool)
    zero_mask[0] = False
    zero_mask[-1] = False
    monkeypatch.setattr(detection, "_CROSS_BLOCK_SIZE", block_size)
    monkeypatch.setattr(detection, "_hessian_with_mask", lambda *args, **kwargs: (hessians, zero_mask))
    gather = np.take_along_axis
    argsort = np.argsort
    sort_sizes = []
    gathered_rows = 0

    def record_sort(magnitudes, *, axis):
        sort_sizes.append(magnitudes.size // 3)
        return argsort(magnitudes, axis=axis)

    def trace_mask(*args, **kwargs):
        nonlocal gathered_rows
        result = gather(*args, **kwargs)
        gathered_rows += result.size // 3
        if gathered_rows == zero_mask.size:
            tracemalloc.start()
        return result

    monkeypatch.setattr(np, "argsort", record_sort)
    monkeypatch.setattr(np, "take_along_axis", trace_mask)
    try:
        spectrum = detection._filter_eigenvalues(hessians[..., 0, 0], 2, 6, None)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert max(sort_sizes) <= block_size
    assert sum(sort_sizes) == gathered_rows == zero_mask.size
    assert peak < 4 * zero_mask.size
    np.testing.assert_array_equal(spectrum[zero_mask], 0)
    np.testing.assert_array_equal(spectrum[0], np.broadcast_to([-1, 2, -4], (64, 64, 3)))
    np.testing.assert_array_equal(spectrum[-1], np.broadcast_to([1, -2, 3], (64, 64, 3)))


@pytest.mark.parametrize("response", [detection._ridge_response, detection._vesselness_response])
def test_filter_response_bounds_scratch(response, monkeypatch):
    eigvals = np.random.default_rng(2026).normal(size=(16, 128, 128, 3))
    eigvals = np.take_along_axis(eigvals, np.argsort(np.abs(eigvals), axis=-1), axis=-1)
    eigvals.flags.writeable = False
    square = np.square
    spectrum_rows = []

    def record_square(values):
        if values.ndim == eigvals.ndim:
            spectrum_rows.append(values.size // eigvals.shape[-1])
        return square(values)

    monkeypatch.setattr(np, "square", record_square)

    tracemalloc.start()
    try:
        result = response(eigvals, 1.5, 0.5, 0.5)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert max(spectrum_rows) <= 65_536
    assert sum(spectrum_rows) == result.size
    # Allow the output and workspace for one block of response terms.
    assert peak < 3 * result.nbytes
    assert np.isfinite(result).all()

    sample = [0, 65_535, 65_536, 131_071, 131_072, result.size - 1]
    expected = response(eigvals.reshape(-1, 3)[sample][None, None, ...], 1.5, 0.5, 0.5)
    np.testing.assert_array_equal(result.ravel()[sample], expected.ravel(), strict=True)


def test_vesselness_nonzero_and_finite():
    rng = np.random.default_rng(0)
    vol = rng.random((24, 32, 32)).astype(np.float32)
    out = detect_vesselness(vol)
    assert out.shape == vol.shape
    assert np.isfinite(out).all()
    assert float(np.abs(out).sum()) > 0.0


def test_tiled_matches_dense_vesselness():
    rng = np.random.default_rng(42)
    vol = rng.random((64, 64, 64)).astype(np.float32)
    dense = detect_vesselness(vol.copy())
    tiled = detect_vesselness_tiled(vol.copy(), block_size=32, halo=16)
    np.testing.assert_allclose(dense, tiled, rtol=1e-3, atol=1e-4)


def test_constant_volume_is_finite():
    # Blank CT regions (constant/all-zero patches) must not produce NaN ridges:
    # normalize() would otherwise divide by (max - min) == 0.
    zeros = np.zeros((16, 32, 32), dtype=np.float32)
    rid = detect_ridges(zeros.copy())
    ves = detect_vesselness(zeros.copy())
    assert np.isfinite(rid).all() and np.isfinite(ves).all()
    const = np.full((16, 32, 32), 0.5, dtype=np.float32)
    assert np.isfinite(detect_ridges(const.copy())).all()


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_wide_finite_ct_range_matches_rescaled_input(dtype):
    values = np.array([-1, 0, 1], dtype=dtype)
    reference = np.random.default_rng(884).choice(values, size=(5, 7, 9))
    volume = reference * np.finfo(dtype).max
    volume.flags.writeable = False

    with np.errstate(over="raise", invalid="raise"):
        matrix, zero_mask = hessian(volume, gauss_sigma=0)
        dense = detect_ridges(volume, gauss_sigma=0)
        tiled = detect_ridges_tiled(volume, gauss_sigma=0, block_size=4, halo=2)
    expected_matrix, expected_mask = hessian(reference, gauss_sigma=0)
    expected_scores = detect_ridges(reference, gauss_sigma=0)

    np.testing.assert_array_equal(matrix, expected_matrix)
    np.testing.assert_array_equal(zero_mask, expected_mask)
    np.testing.assert_array_equal(dense, expected_scores)
    np.testing.assert_array_equal(tiled, expected_scores)


def test_tiled_matches_dense_ridges():
    rng = np.random.default_rng(7)
    vol = rng.random((64, 64, 64)).astype(np.float32)
    dense = detect_ridges(vol.copy())
    tiled = detect_ridges_tiled(vol.copy(), block_size=32, halo=16)
    np.testing.assert_allclose(dense, tiled, rtol=1e-3, atol=1e-4)


@pytest.mark.parametrize("strided", [False, True])
def test_tiled_validation_avoids_full_volume_mask(monkeypatch, strided):
    volume = np.zeros((8, 256, 256), dtype=np.float32)
    if strided:
        volume = volume[..., ::-1]
    limits = np.finfo(volume.dtype)
    volume[0, 0, 0], volume[-1, -1, -1] = limits.min, limits.max

    class ReachedSmoothing(Exception):
        pass

    def stop_before_smoothing(validated_volume, *args):
        assert validated_volume is volume
        raise ReachedSmoothing

    monkeypatch.setattr(detection, "_smoothed_global_range", stop_before_smoothing)
    tracemalloc.start()
    try:
        with pytest.raises(ReachedSmoothing):
            detect_ridges_tiled(volume)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < 128 * 1024


@pytest.mark.parametrize("invalid", [np.nan, np.inf, -np.inf, True, 1j])
def test_tiled_validation_rejects_invalid_ct(invalid):
    volume = np.zeros((4, 4, 6), dtype=type(invalid))[..., ::2]
    volume[-1, -1, -1] = invalid

    with pytest.raises(ValueError, match="finite real CT values"):
        detect_ridges_tiled(volume)


@pytest.mark.parametrize("dtype", [np.uint16, np.float16])
def test_tiled_promotion_allocates_only_the_first_halo_block(monkeypatch, dtype):
    volume = np.zeros((16, 512, 512), dtype=dtype)

    class ReachedSmoothing(Exception):
        pass

    def stop_at_smoothing(block, *, sigma, output=None):
        assert block.shape == (16, 72, 72)
        assert block.dtype == np.float32
        assert output is block
        raise ReachedSmoothing

    monkeypatch.setattr(detection.ndimage, "gaussian_filter", stop_at_smoothing)
    tracemalloc.start()
    try:
        with pytest.raises(ReachedSmoothing):
            detect_ridges_tiled(volume, block_size=64, halo=16)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < 1024**2


@pytest.mark.parametrize("dtype", [np.uint16, np.int16, np.float16])
def test_tiled_promotion_preserves_filter_and_direction_outputs(dtype):
    rng = np.random.default_rng(4090)
    low = 0 if dtype == np.uint16 else -512
    volume = rng.integers(low, low + 1024, size=(9, 11, 13)).astype(dtype)[..., ::-1]
    volume.flags.writeable = False
    float_volume = volume.astype(np.float32)
    settings = {"block_size": 5, "halo": 6, "gauss_sigma": 1}

    for operation in (detect_ridges_tiled, detect_vesselness_tiled):
        np.testing.assert_array_equal(
            operation(volume, **settings), operation(float_volume, **settings), strict=True
        )
    directions, valid = detection.fiber_direction_tiled(volume, **settings)
    expected, expected_valid = detection.fiber_direction_tiled(float_volume, **settings)
    np.testing.assert_array_equal(directions, expected, strict=True)
    np.testing.assert_array_equal(valid, expected_valid, strict=True)


@pytest.mark.parametrize(
    ("tiled", "module", "name"),
    [
        (detect_ridges_tiled, detection.ndimage, "gaussian_filter"),
        (detect_ridges_tiled, detection, "_ridge_response"),
        (detect_vesselness_tiled, detection, "_vesselness_response"),
    ],
    ids=["smoothing", "ridges", "vesselness"],
)
def test_tiled_releases_completed_blocks(monkeypatch, tiled, module, name):
    volume = np.random.default_rng(4090).random((16, 19, 21), dtype=np.float32)
    original = getattr(module, name)
    outputs = []

    def assert_previous_released():
        if outputs:
            assert outputs[-1]() is None, f"{name} retained the previous block"

    def track_output(*args, **kwargs):
        assert_previous_released()
        result = original(*args, **kwargs)
        outputs.append(ref(result))
        return result

    if module is detection:
        build_hessian = detection._hessian_matrix

        def check_before_next_hessian(*args, **kwargs):
            assert_previous_released()
            return build_hessian(*args, **kwargs)

        monkeypatch.setattr(detection, "_hessian_matrix", check_before_next_hessian)

    monkeypatch.setattr(module, name, track_output)
    tiled(volume, block_size=8, halo=4, gauss_sigma=0.5)

    assert len(outputs) > 1


@pytest.mark.skipif(
    not gpu_available_ambiently(),
    reason="no CUDA device (absent, or masked by the shell)",
)
def test_cpu_gpu_vesselness_parity():
    """Real GPU/CPU parity. The guard is deliberately three-way.

    Guarding on `import cupy` succeeding was wrong: it succeeds with no device,
    so this FAILED instead of skipping under masking. Guarding on an in-process
    device count was wrong in the other direction -- evaluated at collection
    time, so importing a probe module first would skip this test on a perfectly
    good GPU, deleting the coverage with no signal. So: skip if the machine has
    no GPU, skip if the SHELL asked for CPU-only, and FAIL if the machine has a
    GPU and the shell did not mask it but something in-process did. That is
    contamination, not a reason to go quiet.
    """
    if ambient_cuda_is_masked():
        pytest.skip("shell set CUDA_VISIBLE_DEVICES=''")
    if process_cuda_is_masked():
        pytest.fail(
            "CUDA was masked in-process by an unrelated test module; this test "
            "must not silently skip on a machine that has a GPU"
        )

    import cupy as cp  # imported here: at module scope it runs with no device

    rng = np.random.default_rng(42)
    vol = rng.random((32, 32, 32)).astype(np.float32)
    res_np = detect_vesselness(vol)
    res_cp = detect_vesselness(cp.asarray(vol))
    np.testing.assert_allclose(res_np, cp.asnumpy(res_cp), rtol=1e-3, atol=1e-4)
