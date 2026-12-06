"""GPU-native fiber / ridge / vesselness detection for scroll CT.

Vendored from the validated `sprint033-fibers-gpu` branch (proposed as
ScrollPrize/villa PR #1033). The closed-form symmetric-3x3 eigensolver
(`compute_eigenvalues_3x3_batch`) avoids the cuSolver `eigvalsh` failure on
large Hessian batches; `get_backend` dispatches per-array so the same functions
run on NumPy (CPU) or CuPy (GPU). Tiled variants process volumes larger than
VRAM with a halo, normalizing each block against the global smoothed range.
"""

import math

import numpy as np
from scipy import ndimage

# 1: uncentered cubic with absolute epsilon; 2: scaled, centered cubic.
EIGENSOLVER_VERSION = 2
_CROSS_BLOCK_SIZE = 65_536

try:
    import cupy as cp
    from cupyx.scipy import ndimage as cupy_ndimage

    HAS_CUPY = True
except ImportError:
    HAS_CUPY = False


def get_backend(volume):
    if HAS_CUPY and isinstance(volume, cp.ndarray):
        return cp, cupy_ndimage
    return np, ndimage


def _volume(volume, *, promote=True):
    """Validate CT input and optionally prepare its dtype for filtering."""
    xp, _ = get_backend(volume)
    volume = xp.asarray(volume)
    if volume.ndim != 3 or any(s < 3 for s in volume.shape):
        raise ValueError("volume must have shape (Z, Y, X), each axis at least 3")
    kind = volume.dtype.kind
    # The extrema propagate NaN and expose either infinity without a voxel mask.
    if kind not in "uif" or (
        kind == "f" and not bool(xp.isfinite(volume.min()) & xp.isfinite(volume.max()))
    ):
        raise ValueError("volume must contain finite real CT values")
    return _float_volume(volume) if promote else volume


def _float_volume(volume):
    # Gaussian filtering preserves input dtype. Integer CT would round away
    # derivatives, and SciPy does not support float16 smoothing.
    if volume.dtype.kind != "f" or volume.dtype.itemsize < 4:
        return volume.astype(np.float32)
    return volume


def _smooth_volume(volume, gauss_sigma, xndimage, *, promote=True):
    floating = _float_volume(volume) if promote else volume
    if xndimage is ndimage:
        # SciPy can smooth the owned promotion buffer in place.
        if floating is not volume:
            return ndimage.gaussian_filter(floating, sigma=gauss_sigma, output=floating)
        if floating.dtype.type is np.float64 and _gaussian_radius(gauss_sigma) > 0:
            # SciPy adds symmetric samples before weighting them. Leave
            # room for that sum and rounding in the later axis passes.
            limit = np.finfo(np.float64).max * 0.25
            if floating.max() > limit or floating.min() < -limit:
                scaled = np.empty_like(floating, subok=False)
                np.multiply(floating, 0.25, out=scaled)
                ndimage.gaussian_filter(scaled, sigma=gauss_sigma, output=scaled)
                # Keep restoration finite if rounding crossed the dtype limit.
                np.clip(scaled, -limit, limit, out=scaled)
                scaled *= 4
                return scaled
    return xndimage.gaussian_filter(floating, sigma=gauss_sigma)


def _filter_settings(gauss_sigma, sigma, gamma=1.5, beta1=0.5, beta2=0.5):
    for name, value in [
        ("gauss_sigma", gauss_sigma),
        ("sigma", sigma),
        ("gamma", gamma),
        ("beta1", beta1),
        ("beta2", beta2),
    ]:
        if (
            isinstance(value, (bool, np.bool_))
            or not isinstance(value, (int, float, np.integer, np.floating))
            or not math.isfinite(value)
            or (value < 0 if name == "gauss_sigma" else value <= 0)
        ):
            raise ValueError(
                f"{name} must be finite and {'nonnegative' if name == 'gauss_sigma' else 'positive'}"
            )


def divide_nonzero(array1, array2, eps=1e-10, *, copy_denominator=True):
    """Divide arrays after replacing exact zero denominators with eps.

    Pass copy_denominator=False only for a writable denominator whose values
    are no longer needed.
    """
    xp, _ = get_backend(array1)
    denominator = xp.copy(array2) if copy_denominator else array2
    denominator[denominator == 0] = eps
    return xp.divide(array1, denominator)


def normalize(volume, norm_range=None):
    """
    Min-max normalize in place. If norm_range is given as (min, max), use it
    instead of the volume's own extrema (needed for tiled execution, where each
    block must be normalized against the global range to match dense results).
    """
    xp, _ = get_backend(volume)
    if norm_range is None:
        minim = xp.min(volume)
        maxim = xp.max(volume)
    else:
        minim, maxim = norm_range
        if not math.isfinite(minim) or not math.isfinite(maxim) or maxim < minim:
            raise ValueError("norm_range must contain finite ordered extrema")
    return _normalize_with_extrema(volume, minim, maxim)


def _normalize_with_extrema(volume, minim, maxim):
    with np.errstate(over="ignore"):
        denom = maxim - minim
    span = float(denom)
    if volume.dtype.kind == "f":
        limit = np.finfo(volume.dtype).max
        wide = denom > limit if volume.dtype.itemsize > 8 else span > float(limit)
        if wide:
            # Opposite-sign extrema can span more than the volume dtype.
            # Halve the values and extrema before subtracting in place.
            volume *= 0.5
            minim = minim * 0.5
            denom = maxim * 0.5 - minim
    volume -= minim
    # Constant input (e.g. blank CT regions outside the mask) would divide by
    # zero -> NaN, which poisons downstream training/validation. A constant
    # volume normalizes to all-zeros, so skip the division when the range is 0.
    if span != 0.0:
        volume /= denom
    return volume


def hessian(volume, gauss_sigma=2, sigma=6, norm_range=None):
    return _hessian_with_mask(volume, gauss_sigma, sigma, norm_range)


def _hessian_with_mask(volume, gauss_sigma, sigma, norm_range, *, interior=np.s_[:, :, :]):
    joint_hessian = _hessian_matrix(
        volume, gauss_sigma, sigma, norm_range, interior=interior
    )
    xp, _ = get_backend(joint_hessian)
    shape = joint_hessian.shape[:-2]
    zero_mask = xp.empty(shape, dtype=bool)
    for index in _cross_blocks(shape):
        trace = xp.trace(joint_hessian[index], axis1=-2, axis2=-1)
        xp.equal(trace, 0, out=zero_mask[index])
        del trace
    return joint_hessian, zero_mask


def _hessian_matrix(volume, gauss_sigma, sigma, norm_range, *, interior):
    """Build the Hessian for a contiguous interior with source context."""
    volume = _volume(volume, promote=False)
    _filter_settings(gauss_sigma, sigma)
    xp, xndimage = get_backend(volume)

    core_shape = volume[interior].shape
    # A derived range needs the extrema of the entire smoothed source.
    # With a known range, only the Gaussian support of the stencil is needed.
    radius = None if norm_range is None else _gaussian_radius(gauss_sigma)
    source = []
    stencil = []
    local_interior = []
    for extent, core in zip(volume.shape, interior, strict=True):
        start, stop, _ = core.indices(extent)
        lo, hi = _block_bounds(start, extent, stop - start, halo=2, gauss_sigma=0)
        source_lo, source_hi = 0, extent
        if radius is not None:
            source_lo, source_hi = max(0, lo - radius), min(extent, hi + radius)
        source.append(slice(source_lo, source_hi))
        stencil.append(slice(lo - source_lo, hi - source_lo))
        local_interior.append(slice(start - lo, stop - lo))

    smoothed = _smooth_volume(volume[tuple(source)], gauss_sigma, xndimage)
    volume = smoothed[tuple(stencil)]
    if norm_range is None:
        volume = _normalize_with_extrema(volume, xp.min(smoothed), xp.max(smoothed))
    else:
        volume = normalize(volume, norm_range=norm_range)
    del smoothed

    scale = sigma**2
    hessian_shape = core_shape + (3, 3)
    raw_dtype = xp.dtype(float)
    result_dtype = xp.result_type(scale, raw_dtype)
    if result_dtype != raw_dtype and math.prod(core_shape) > _CROSS_BLOCK_SIZE:
        joint_hessian = xp.empty(hessian_shape, dtype=result_dtype)
        _fill_hessian_blocks(volume, joint_hessian, local_interior, xp, promoted_scale=scale)
        return joint_hessian

    # The eigensolver consumes the upper triangle.
    joint_hessian = xp.zeros(hessian_shape, dtype=raw_dtype)
    _fill_hessian_blocks(volume, joint_hessian, local_interior, xp)
    out = joint_hessian if result_dtype == raw_dtype else None
    return xp.multiply(scale, joint_hessian, out=out)


def _fill_hessian_blocks(volume, joint_hessian, interior, xp, *, promoted_scale=None):
    """Write derivative blocks from the shared smoothed stencil."""
    shape = joint_hessian.shape[:-2]
    for index in _cross_blocks(shape):
        if index == (...,):
            _fill_hessian_derivatives(volume, joint_hessian, interior, xp, promoted_scale)
            return

        # Gradient axes must stay present even when a block uses one plane.
        target = tuple(part if isinstance(part, slice) else slice(part, part + 1) for part in index)
        target += (slice(None),) * (len(shape) - len(target))
        source = []
        local_core = []
        for extent, core, size, window in zip(volume.shape, interior, shape, target, strict=True):
            start, stop, _ = window.indices(size)
            start, stop = core.start + start, core.start + stop
            lo, hi = _block_bounds(start, extent, stop - start, halo=2, gauss_sigma=0)
            source.append(slice(lo, hi))
            local_core.append(slice(start - lo, stop - lo))
        _fill_hessian_derivatives(
            volume[tuple(source)], joint_hessian[target], local_core, xp, promoted_scale
        )


def _fill_hessian_derivatives(volume, output, interior, xp, promoted_scale):
    # Round derivatives to float64 before applying an extended-precision scale.
    joint_hessian = output if promoted_scale is None else xp.zeros(output.shape, dtype=float)
    z, y, x = interior

    # Each gradient needs the stencil along its own axis. Keep it on
    # any axis used by a subsequent gradient and crop the others early.
    Dz = xp.gradient(volume[:, y, x], axis=0, edge_order=2)
    joint_hessian[..., 2, 2] = xp.gradient(Dz, axis=0, edge_order=2)[z]
    del Dz

    Dy = xp.gradient(volume[:, :, x], axis=1, edge_order=2)
    joint_hessian[..., 1, 1] = xp.gradient(Dy[z], axis=1, edge_order=2)[:, y]
    joint_hessian[..., 1, 2] = xp.gradient(Dy[:, y], axis=0, edge_order=2)[z]
    del Dy

    Dx = xp.gradient(volume, axis=2, edge_order=2)
    joint_hessian[..., 0, 0] = xp.gradient(Dx[z, y], axis=2, edge_order=2)[..., x]
    joint_hessian[..., 0, 1] = xp.gradient(Dx[z, :, x], axis=1, edge_order=2)[:, y]
    joint_hessian[..., 0, 2] = xp.gradient(Dx[:, y, x], axis=0, edge_order=2)[z]
    if promoted_scale is not None:
        del Dx
        xp.multiply(promoted_scale, joint_hessian, out=output)


def _safe_hessian_scale(xp, components):
    """Find the maximum magnitude and replace nonpositive or NaN scales with one."""
    scale = xp.asarray(xp.abs(components[0]))
    for component in components[1:]:
        xp.maximum(scale, xp.abs(component), out=scale)
    xp.copyto(scale, scale.dtype.type(1), where=~(scale > 0))
    return scale


def compute_eigenvalues_3x3_batch(J):
    """Ascending eigenvalues of symmetric (..., 3, 3) upper-triangle matrices.

    Scale and center the problem before solving its characteristic cubic
    (Eberly, RobustEigenSymmetric3x3, section 5.1). Fixed absolute epsilon terms
    in the old uncentered cubic fabricated curvatures and changed signs on weak
    Hessians. Only exact zero divisors receive a safe denominator here.
    Diagonal matrices return their diagonal exactly, including zero/isotropic
    inputs. No batched eigvalsh/cuSolver call is required.
    """
    xp, _ = get_backend(J)
    batch_shape = J.shape[:-2]
    spectrum_shape = batch_shape + (3,)
    spectrum = None
    for index in _cross_blocks(batch_shape):
        block = _solve_eigenvalues_3x3(J[index], xp)
        if spectrum is None:
            if block.shape == spectrum_shape:
                return block
            spectrum = xp.empty(spectrum_shape, dtype=block.dtype)
        spectrum[index] = block
        del block
    return spectrum


def _solve_eigenvalues_3x3(J, xp):
    a11, a22, a33 = J[..., 0, 0], J[..., 1, 1], J[..., 2, 2]
    a12, a13, a23 = J[..., 0, 1], J[..., 0, 2], J[..., 1, 2]
    diagonal = (a12 == 0) & (a13 == 0) & (a23 == 0)

    # Bound the six independent components before squaring or taking a
    # determinant. A uniform rescaling must rescale the spectrum, not change it.
    safe_scale = _safe_hessian_scale(xp, (a11, a22, a33, a12, a13, a23))
    d1, d2, d3 = a11 / safe_scale, a22 / safe_scale, a33 / safe_scale
    o1, o2, o3 = a12 / safe_scale, a13 / safe_scale, a23 / safe_scale
    mean = (d1 + d2 + d3) / 3.0
    # The scaled coefficients own their storage and can be reused for the cubic.
    d1 -= mean
    d2 -= mean
    d3 -= mean
    p = xp.sqrt((d1 * d1 + d2 * d2 + d3 * d3 + 2 * (o1 * o1 + o2 * o2 + o3 * o3)) / 6.0)
    safe_p = xp.where(p > 0, p, p.dtype.type(1))
    d1 /= safe_p
    d2 /= safe_p
    d3 /= safe_p
    o1 /= safe_p
    o2 /= safe_p
    o3 /= safe_p
    del safe_p
    # No later cofactor needs d1, so its buffer can hold the determinant.
    determinant = d1
    determinant *= d2 * d3 - o3 * o3
    determinant -= o1 * (o1 * d3 - o2 * o3)
    determinant += o2 * (o1 * o3 - o2 * d2)
    del d1, d2, d3, o1, o2, o3
    phi = xp.arccos(xp.clip(determinant / 2.0, -1.0, 1.0)) / 3.0
    del determinant
    largest = mean + 2.0 * p * xp.cos(phi)
    smallest = mean + 2.0 * p * xp.cos(phi + 2.0 * math.pi / 3.0)
    middle = 3.0 * mean - largest - smallest
    del mean, p, phi
    values = xp.stack([smallest, middle, largest], axis=-1)
    del smallest, middle, largest
    scale = safe_scale[..., None]
    # Rescale the stacked spectrum in place when multiplication keeps its dtype.
    out = values if xp.result_type(values, scale) == values.dtype else None
    values = xp.multiply(values, scale, out=out)
    del scale, safe_scale
    # Restore exact diagonal entries directly in the calculated spectrum.
    for index, entry in enumerate((a11, a22, a33)):
        xp.copyto(values[..., index], entry, where=diagonal)
    # CuPy's in-place sort requires C-contiguous storage.
    if not values.flags.c_contiguous:
        return xp.sort(values, axis=-1)
    values.sort(axis=-1)
    return values


def symmetrize_upper(J):
    """
    Mirror the upper triangle of a batched 3x3 into a full symmetric matrix.

    `hessian()` fills only the upper triangle because
    the eigensolvers read only the diagonal and upper triangle. Callers using
    general matrix operations must mirror it first or they operate on a
    non-symmetric matrix.
    """
    xp, _ = get_backend(J)
    A = xp.copy(J)
    A[..., 1, 0] = A[..., 0, 1]
    A[..., 2, 0] = A[..., 0, 2]
    A[..., 2, 1] = A[..., 1, 2]
    return A


def compute_eigenvectors_3x3_batch(J, eigenvalues, index, eps=1e-8):
    """
    Closed-form unit eigenvector for one eigenvalue of a batched symmetric 3x3.

    Companion to `compute_eigenvalues_3x3_batch`, which returns eigenvalues
    only. A fiber tracer needs the local *direction*, so it needs eigenvectors.
    Same motivation as the eigenvalue solver: CuPy's batched `eigh` fails on
    large batches of small matrices, so we avoid it entirely.

    Method (Eberly): the eigenvector for eigenvalue L lies in the null space of
    (A - L*I). Two independent rows of that matrix span its row space, so their
    cross product spans the null space. All three pairwise cross products are
    computed and the largest is selected, which is the numerically stable
    choice.

    Args:
        J: (..., 3, 3) upper-triangular-symmetric matrices, as `hessian()` emits.
        eigenvalues: (..., 3) ascending eigenvalues from
            `compute_eigenvalues_3x3_batch`.
        index: which eigenvalue to take the eigenvector of (0, 1 or 2 in the
            ascending order).
        eps: squared-norm floor below which the null space is treated as
            degenerate.

    Returns:
        (vectors, valid) where vectors is (..., 3) unit vectors in the array's
        own axis order -- component 0 is the axis-2 (x) direction, component 1
        is axis-1 (y), component 2 is axis-0 (z), matching `hessian()`'s
        convention -- and valid is a boolean (...) mask. Where valid is False
        the eigenvalue is repeated (so the eigenvector is not unique) or the
        voxel is near-isotropic; vectors is set to zero there rather than to an
        arbitrary direction. Callers must respect the mask: this module has had
        silent-zero and NaN bugs before, and an arbitrary "direction" is exactly
        the kind of value a tracer would follow off a fiber.
    """
    return _eigenvectors_for_values(J, eigenvalues[..., index], eps)


def _cross_hessian_rows(left, right, cross, product, xp):
    """Write a cross product from two tuples of Hessian components."""
    for axis, (j, k) in enumerate(((1, 2), (2, 0), (0, 1))):
        component = cross[..., axis]
        xp.multiply(left[j], right[k], out=component)
        xp.multiply(left[k], right[j], out=product)
        component -= product


def _select_cross_candidate(vectors, best_norm, candidate, xp):
    norm = xp.sum(candidate * candidate, axis=-1)
    # Keep the first candidate on ties and propagate NaN to the validity check.
    xp.copyto(vectors, candidate, where=(norm > best_norm)[..., None])
    xp.maximum(best_norm, norm, out=best_norm)


def _cross_blocks(shape):
    """Slice a batch into bounded blocks with basic indexing."""
    if math.prod(shape) <= _CROSS_BLOCK_SIZE:
        yield (...,)
        return
    tail_size = 1
    for axis in range(len(shape) - 1, -1, -1):
        extent = shape[axis]
        if extent * tail_size > _CROSS_BLOCK_SIZE:
            step = _CROSS_BLOCK_SIZE // tail_size
            for prefix in np.ndindex(shape[:axis]):
                for start in range(0, extent, step):
                    yield (*prefix, slice(start, start + step))
            return
        tail_size *= extent


def _normalize_cross_vectors(vectors, best_norm, eps, xp):
    valid = best_norm > eps
    invalid = ~valid
    # Use a safe denominator for directions that will be zeroed.
    xp.copyto(best_norm, best_norm.dtype.type(1), where=invalid)
    norm_out = best_norm if best_norm.dtype.kind in "fc" else None
    denom = xp.sqrt(best_norm, out=norm_out)
    # Integral candidates need a floating result.
    out = vectors if vectors.dtype == denom.dtype else None
    vectors = xp.divide(vectors, denom[..., None], out=out)
    xp.copyto(vectors, vectors.dtype.type(0), where=invalid[..., None])
    return vectors, valid


def _eigenvectors_for_values(J, L, eps):
    xp, _ = get_backend(J)
    J = xp.asarray(J)
    if J.shape[-1] != 3:
        raise ValueError("Hessian rows must have three components")

    shape = J.shape[:-2]
    eigenvalues = xp.broadcast_to(L, shape)
    thresholds = None
    if not np.isscalar(eps):
        eps = xp.asarray(eps)
        if eps.ndim:
            thresholds = xp.broadcast_to(eps, shape)
    capacity = min(math.prod(shape), _CROSS_BLOCK_SIZE)
    candidate_buffer = xp.empty((capacity, 3), dtype=J.dtype)
    product_buffer = xp.empty(capacity, dtype=J.dtype)
    selected_buffer = xp.empty_like(candidate_buffer)
    vectors = valid = None

    for index in _cross_blocks(shape):
        matrices = J[index]
        values = eigenvalues[index]
        # Shift only the diagonal of A - L*I within this block.
        d0, d1, d2 = (matrices[..., idx, idx].copy() for idx in range(3))
        d0 -= values
        d1 -= values
        d2 -= values
        row0 = (d0, matrices[..., 0, 1], matrices[..., 0, 2])
        row1 = (row0[1], d1, matrices[..., 1, 2])
        row2 = (row0[2], row1[2], d2)
        block_shape = matrices.shape[:-2]
        vector_shape = block_shape + (3,)
        size = d0.size
        if selected_buffer is None:
            selected = vectors[index]
        else:
            selected = selected_buffer[:size].reshape(vector_shape)
        candidate = candidate_buffer[:size].reshape(vector_shape)
        product = product_buffer[:size].reshape(block_shape)
        _cross_hessian_rows(row0, row1, selected, product, xp)
        flat = selected.reshape(-1, 3)
        best = xp.sum(flat * flat, axis=-1).reshape(block_shape)
        _cross_hessian_rows(row0, row2, candidate, product, xp)
        _select_cross_candidate(selected, best, candidate, xp)
        _cross_hessian_rows(row1, row2, candidate, product, xp)
        _select_cross_candidate(selected, best, candidate, xp)
        del row0, row1, row2, d0, d1, d2

        block_eps = eps if thresholds is None else thresholds[index]
        normalized, block_valid = _normalize_cross_vectors(selected, best, block_eps, xp)
        if vectors is None:
            if block_shape == shape:
                return normalized, block_valid
            vectors = xp.empty(shape + (3,), dtype=normalized.dtype)
            valid = xp.empty(shape, dtype=block_valid.dtype)
        if selected_buffer is not None:
            vectors[index] = normalized
            # Later blocks can select directly into the result at matching precision.
            if vectors.dtype == J.dtype:
                selected_buffer = None
        valid[index] = block_valid
        del selected, flat, best, normalized, block_valid

    return vectors, valid


def _select_direction_eigenvalues(eigenvalues, xp):
    """Gather the signed eigenvalue of least magnitude for each Hessian."""
    shape = eigenvalues.shape[:-1]
    selected = None
    for index in _cross_blocks(shape):
        block = eigenvalues[index]
        indices = xp.argmin(xp.abs(block), axis=-1)
        values = xp.take_along_axis(block, indices[..., None], axis=-1)[..., 0]
        if selected is None:
            if values.shape == shape:
                return values
            selected = xp.empty(shape, dtype=values.dtype)
        selected[index] = values
        del indices, values
    return selected


def fiber_direction(J, eigenvalues=None, eps=1e-8):
    """
    Local fiber tangent direction from the Hessian, in **(z, y, x)** order.

    For a tube-like structure the second derivative along the tube is close to
    zero while the two cross-sectional curvatures are large, so the tangent is
    the eigenvector of the **smallest-magnitude** eigenvalue. Selecting by
    magnitude rather than by a fixed index keeps this correct for both bright
    and dark structures, since the sign pattern flips between them.

    IMPORTANT, and the source of a real bug during development: `hessian()`
    builds its matrix with index 0 <-> x, 1 <-> y, 2 <-> z, so the raw
    eigenvectors from `compute_eigenvectors_3x3_batch` come out in (x, y, z)
    order -- the reverse of how volumes are indexed everywhere else here
    (`vol[z, y, x]`). Walking a volume with an (x, y, z) direction vector moves
    along the wrong axis and looks superficially plausible. This function
    therefore returns the tangent **reversed into (z, y, x)** so it can be added
    directly to a (z, y, x) position. Use this for anything that steps through a
    volume; use `compute_eigenvectors_3x3_batch` directly only if you want the
    literal eigenvector of J.

    Returns (directions, valid); `valid` semantics are unchanged from
    `compute_eigenvectors_3x3_batch`.
    """
    xp, _ = get_backend(J)
    if eigenvalues is None:
        eigenvalues = compute_eigenvalues_3x3_batch(J)
    selected = _select_direction_eigenvalues(eigenvalues, xp)
    del eigenvalues
    directions, valid = _eigenvectors_for_values(J, selected, eps)

    # (x, y, z) from hessian()'s matrix convention -> (z, y, x) to match volume
    # indexing. See the note in this function's docstring; getting this wrong
    # makes a tracer walk along the wrong axis while still looking plausible.
    directions = directions[..., ::-1]
    return directions, valid


def _filter_eigenvalues(volume, gauss_sigma, sigma, norm_range, *, interior=np.s_[:, :, :]):
    joint_hessian, zero_mask = _hessian_with_mask(
        volume, gauss_sigma, sigma, norm_range, interior=interior
    )
    xp, _ = get_backend(joint_hessian)
    eigvals = compute_eigenvalues_3x3_batch(joint_hessian)
    del joint_hessian
    # The eigensolver owns this spectrum. Reorder signed values in place.
    for index in _cross_blocks(eigvals.shape[:-1]):
        values = eigvals[index]
        indices = xp.argsort(xp.abs(values), axis=-1)
        values[...] = xp.take_along_axis(values, indices, axis=-1)
        del indices
    xp.copyto(eigvals, eigvals.dtype.type(0), where=zero_mask[..., None])
    return eigvals


def _score_spectrum_blocks(eigvals, score, gamma, beta1, beta2):
    """Score the spectrum in blocks and assemble the voxel response."""
    xp, _ = get_backend(eigvals)
    shape = eigvals.shape[:-1]
    response = None
    for index in _cross_blocks(shape):
        block = score(eigvals[index], gamma, beta1, beta2, xp)
        if response is None:
            if block.shape == shape:
                return block
            response = xp.empty(shape, dtype=block.dtype)
        response[index] = block
        del block
    return response


def detect_ridges(
    volume, gamma=1.5, beta1=0.5, beta2=0.5, gauss_sigma=2, sigma=6, norm_range=None
):
    _filter_settings(gauss_sigma, sigma, gamma, beta1, beta2)
    eigvals = _filter_eigenvalues(volume, gauss_sigma, sigma, norm_range)
    return _ridge_response(eigvals, gamma, beta1, beta2)


def _ridge_response(eigvals, gamma, beta1, beta2):
    return _score_spectrum_blocks(eigvals, _ridge_response_block, gamma, beta1, beta2)


def _ridge_response_block(eigvals, gamma, beta1, beta2, xp):
    S = xp.sqrt(xp.square(eigvals).sum(axis=-1))
    background_term = 1 - xp.exp(-(0.5 * xp.square(S / gamma)))
    del S

    L2 = eigvals[..., 1]
    L3 = eigvals[..., 2]
    Ra = divide_nonzero(xp.abs(L2), xp.abs(L3), copy_denominator=False)
    planar_term = xp.exp(-(0.5 * xp.square(Ra / beta1)))
    del Ra
    ridges = background_term * planar_term
    del background_term, planar_term

    # Use fresh magnitudes after the planarity division replaced zeros.
    denominator = xp.sqrt(xp.multiply(xp.abs(L2), xp.abs(L3)))
    Rb = divide_nonzero(xp.abs(eigvals[..., 0]), denominator, copy_denominator=False)
    del denominator
    blob_term = xp.exp(-(0.5 * xp.square(Rb / beta2)))
    del Rb

    ridges = ridges * blob_term
    del blob_term
    ridges[L3 > 0] = 0

    return ridges


def detect_vesselness(
    volume, gamma=1.5, beta1=0.5, beta2=0.5, gauss_sigma=2, sigma=6, norm_range=None
):
    """
    Detect vesselness using the Frangi filter.

    Parameters:
    - volume: 3D array representing the input volume.
    - gamma: Sensitivity to overall structure strength (controls suppression of background).
    - beta1: Controls sensitivity to tubular structures.
    - beta2: Controls sensitivity to blob-like structures.
    - gauss_sigma: Gaussian smoothing applied to the Hessian matrix.
    - sigma: Scale of differentiation for computing the Hessian.

    Returns:
    - vesselness: 3D array representing vesselness probability at each voxel.
    """
    _filter_settings(gauss_sigma, sigma, gamma, beta1, beta2)
    eigvals = _filter_eigenvalues(volume, gauss_sigma, sigma, norm_range)
    return _vesselness_response(eigvals, gamma, beta1, beta2)


def _vesselness_response(eigvals, gamma, beta1, beta2):
    return _score_spectrum_blocks(eigvals, _vesselness_response_block, gamma, beta1, beta2)


def _vesselness_response_block(eigvals, gamma, beta1, beta2, xp):
    # Extract eigenvalues
    L1 = eigvals[..., 0]
    L2 = eigvals[..., 1]
    L3 = eigvals[..., 2]

    # Compute each Frangi term before allocating scratch for the next.
    S = xp.sqrt(xp.square(eigvals).sum(axis=-1))
    background_term = 1 - xp.exp(-0.5 * xp.square(S / gamma))
    del S

    # Tubularity ratio
    Ra = divide_nonzero(xp.abs(L2), xp.abs(L3), copy_denominator=False)
    planar_term = 1 - xp.exp(-0.5 * xp.square(Ra / beta1))
    del Ra
    vesselness = background_term * planar_term
    del background_term, planar_term

    # Blobness ratio
    Rb = divide_nonzero(xp.abs(L1), xp.sqrt(xp.abs(L2 * L3)), copy_denominator=False)
    blob_term = xp.exp(-0.5 * xp.square(Rb / beta2))
    del Rb

    vesselness = vesselness * blob_term
    del blob_term

    # Suppress areas where L2 or L3 are positive (non-tubular regions)
    vesselness[L2 > 0] = 0
    vesselness[L3 > 0] = 0

    return vesselness


def _gaussian_radius(gauss_sigma):
    return int(4 * float(gauss_sigma) + 0.5)


def _block_bounds(start, extent, block_size, halo, gauss_sigma):
    """Source window including the one-sided Hessian stencil at physical faces.

    Two central derivatives reach two smoothed voxels beyond the core. At a
    physical face, composing two second-order one-sided gradients reaches three.
    A singleton core at that face needs one extra source voxel at minimum halo.
    """
    stop = min(extent, start + block_size)
    lower, upper = max(0, start - halo), min(extent, stop + halo)
    face_support = _gaussian_radius(gauss_sigma) + 4
    if start == 0:
        upper = max(upper, min(extent, face_support))
    if stop == extent:
        lower = min(lower, max(0, extent - face_support))
    return lower, upper


def _gaussian_range_blocks(shape, gauss_sigma, block_size):
    """Yield source and interior slices for the smoothed range pass."""
    radius = _gaussian_radius(gauss_sigma)
    Z, Y, X = shape
    for z in range(0, Z, block_size):
        for y in range(0, Y, block_size):
            for x in range(0, X, block_size):
                z0, z1 = max(0, z - radius), min(Z, z + block_size + radius)
                y0, y1 = max(0, y - radius), min(Y, y + block_size + radius)
                x0, x1 = max(0, x - radius), min(X, x + block_size + radius)
                source = np.s_[z0:z1, y0:y1, x0:x1]
                interior = np.s_[
                    z - z0 : z - z0 + min(block_size, Z - z),
                    y - y0 : y - y0 + min(block_size, Y - y),
                    x - x0 : x - x0 + min(block_size, X - x),
                ]
                yield source, interior


def _smoothed_global_range(volume, gauss_sigma, block_size):
    """Find the Gaussian-smoothed volume's extrema from its tile interiors."""
    xp, xndimage = get_backend(volume)
    gmin, gmax = xp.inf, -xp.inf
    for source, interior in _gaussian_range_blocks(volume.shape, gauss_sigma, block_size):
        smoothed = _smooth_volume(volume[source], gauss_sigma, xndimage)
        core = smoothed[interior]
        gmin = min(gmin, float(core.min()))
        gmax = max(gmax, float(core.max()))
        # The core view also keeps the smoothed buffer alive.
        del core, smoothed
        if HAS_CUPY and isinstance(volume, cp.ndarray):
            cp.get_default_memory_pool().free_all_blocks()
    return gmin, gmax


def _score_filter_block(
    volume,
    response,
    gauss_sigma,
    norm_range,
    *,
    interior,
    sigma=6,
    gamma=1.5,
    beta1=0.5,
    beta2=0.5,
):
    """Score the requested interior using derivatives from the full source block."""
    eigvals = _filter_eigenvalues(volume, gauss_sigma, sigma, norm_range, interior=interior)
    return response(eigvals, gamma, beta1, beta2)


def _detect_tiled(
    volume,
    response,
    block_size,
    halo,
    *,
    gamma=1.5,
    beta1=0.5,
    beta2=0.5,
    gauss_sigma=2,
    sigma=6,
    norm_range=None,
):
    """
    Run a volumetric filter in blocks with a halo to fit in GPU memory.
    Source blocks include the Gaussian and derivative support. Hessians,
    eigenvalues and scores are computed for the interior. A first pass computes
    the global smoothed range when the caller does not supply one.
    """
    volume = _volume(volume, promote=False)
    _filter_settings(gauss_sigma, sigma, gamma, beta1, beta2)
    if (
        isinstance(block_size, (bool, np.bool_))
        or not isinstance(block_size, (int, np.integer))
        or block_size <= 0
    ):
        raise ValueError("block_size must be a positive integer")
    required_halo = _gaussian_radius(gauss_sigma) + 2
    if (
        isinstance(halo, (bool, np.bool_))
        or not isinstance(halo, (int, np.integer))
        or halo < required_halo
    ):
        raise ValueError(
            f"halo must be an integer >= {required_halo} (Gaussian support plus two derivatives)"
        )
    xp, _ = get_backend(volume)
    Z, Y, X = volume.shape
    # Allocated from the first block's output dtype, not the input's: the filters return
    # float64, and a float32 buffer rounded every value (a 2.5e-9 difference from the dense
    # path in ~20% of voxels), enough to reorder seeds at a percentile cut.
    result = None

    if norm_range is None:
        norm_range = _smoothed_global_range(volume, gauss_sigma, block_size)

    for z in range(0, Z, block_size):
        for y in range(0, Y, block_size):
            for x in range(0, X, block_size):
                z0, z1 = _block_bounds(z, Z, block_size, required_halo, gauss_sigma)
                y0, y1 = _block_bounds(y, Y, block_size, required_halo, gauss_sigma)
                x0, x1 = _block_bounds(x, X, block_size, required_halo, gauss_sigma)

                bz, by, bx = z - z0, y - y0, x - x0
                nz, ny, nx = (
                    min(block_size, Z - z),
                    min(block_size, Y - y),
                    min(block_size, X - x),
                )
                block_res = _score_filter_block(
                    volume[z0:z1, y0:y1, x0:x1],
                    response,
                    gauss_sigma,
                    norm_range,
                    interior=np.s_[bz : bz + nz, by : by + ny, bx : bx + nx],
                    sigma=sigma,
                    gamma=gamma,
                    beta1=beta1,
                    beta2=beta2,
                )
                if result is None:
                    result = xp.zeros((Z, Y, X), dtype=block_res.dtype)

                result[z : z + nz, y : y + ny, x : x + nx] = block_res
                del block_res
                if HAS_CUPY and isinstance(volume, cp.ndarray):
                    cp.get_default_memory_pool().free_all_blocks()

    return result


def detect_ridges_tiled(volume, block_size=128, halo=16, **kwargs):
    """
    Run detect_ridges in blocks to fit in GPU memory.
    """
    return _detect_tiled(volume, _ridge_response, block_size, halo, **kwargs)


def fiber_direction_tiled(volume, gauss_sigma=2, sigma=6, block_size=128, halo=16):
    """`fiber_direction(hessian(volume, gauss_sigma, sigma)[0])`, computed in blocks.

    The original dense path used about 30 GB at 512^3, which the OOM killer
    stopped three times on 2026-10-05. Here only one block is live at a time.
    As in `_detect_tiled`, each block carries the Gaussian and derivative support,
    including extra context for one-sided physical-face stencils. Each block
    uses the global smoothed range for normalization. The interior sees the
    same smoothed values as the dense path. Hessian storage and the per-voxel
    eigensolve cover the interior.
    `tests/test_fiber_direction_tiled.py` checks exact parity with the dense path.

    Returns (directions (Z, Y, X, 3) in (z, y, x) order, valid (Z, Y, X)), as `fiber_direction`.
    """
    volume = _volume(volume, promote=False)
    _filter_settings(gauss_sigma, sigma)
    if (
        isinstance(block_size, (bool, np.bool_))
        or not isinstance(block_size, (int, np.integer))
        or block_size <= 0
    ):
        raise ValueError("block_size must be a positive integer")
    required_halo = _gaussian_radius(gauss_sigma) + 2
    if (
        isinstance(halo, (bool, np.bool_))
        or not isinstance(halo, (int, np.integer))
        or halo < required_halo
    ):
        raise ValueError(
            f"halo must be an integer >= {required_halo} (Gaussian support plus two derivatives)"
        )
    xp, _ = get_backend(volume)
    Z, Y, X = volume.shape
    norm_range = _smoothed_global_range(volume, gauss_sigma, block_size)
    directions = None
    valid = xp.zeros((Z, Y, X), dtype=bool)
    for z in range(0, Z, block_size):
        for y in range(0, Y, block_size):
            for x in range(0, X, block_size):
                z0, z1 = _block_bounds(z, Z, block_size, required_halo, gauss_sigma)
                y0, y1 = _block_bounds(y, Y, block_size, required_halo, gauss_sigma)
                x0, x1 = _block_bounds(x, X, block_size, required_halo, gauss_sigma)
                bz, by, bx = z - z0, y - y0, x - x0
                nz, ny, nx = (
                    min(block_size, Z - z),
                    min(block_size, Y - y),
                    min(block_size, X - x),
                )
                J = _hessian_matrix(
                    volume[z0:z1, y0:y1, x0:x1],
                    gauss_sigma,
                    sigma,
                    norm_range,
                    interior=np.s_[bz : bz + nz, by : by + ny, bx : bx + nx],
                )
                d, v = fiber_direction(J)
                del J
                if directions is None:
                    directions = xp.zeros((Z, Y, X, 3), dtype=d.dtype)
                directions[z : z + nz, y : y + ny, x : x + nx] = d
                valid[z : z + nz, y : y + ny, x : x + nx] = v
                del d, v
                if HAS_CUPY and isinstance(volume, cp.ndarray):
                    cp.get_default_memory_pool().free_all_blocks()
    return directions, valid


def detect_vesselness_tiled(volume, block_size=128, halo=16, **kwargs):
    """
    Run detect_vesselness in blocks to fit in GPU memory.
    """
    return _detect_tiled(volume, _vesselness_response, block_size, halo, **kwargs)
