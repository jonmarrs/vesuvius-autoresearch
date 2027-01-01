"""Strip-area limits for the September 28 same-winding extension."""


def valid_area(value: object) -> bool:
    return type(value) is int and value > 0


def check_area(area: int, controls: list[int], *, percent: int) -> tuple[float, bool]:
    """Return the displayed deviation and whether the inclusive limit was exceeded."""
    if not controls or not all(valid_area(n) for n in [area, *controls]):
        raise ValueError("total_pixels must be a positive integer for every strip")

    # Compare against the exact mean without rounding either the mean or
    # the relative difference. For example, 1050 / 1000 - 1 exceeds 0.05.
    total = sum(controls)
    delta = area * len(controls) - total
    outside = 100 * abs(delta) > percent * total
    return area / (total / len(controls)) - 1, outside
