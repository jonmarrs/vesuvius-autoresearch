"""Reconstruction sensitivity: PHerc 0500P2 publishes at 2.215um-0.4m-111keV, a
third reconstruction on a non-home scroll. If it over-fires like Scroll 1's
2.4um, the models are reconstruction-sensitive rather than Scroll-1-specific.

Scroll and reconstruction cannot be separated directly: no other scroll ships
Scroll 1's 2.4um-0.22m-78keV, and Scroll 1 ships no 2.399um.
"""

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING or __package__:
    from . import measure_calibration_transfer as calibration
else:
    import measure_calibration_transfer as calibration


U = {
    "PHerc1667 w011 (home, 2.399um)": (
        "https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1667/segments/"
        "20260108140509-w011_20260108140509268_flatboi/surface-volumes/2.399um-0.22m-78keV-volume-20251217075048.zarr"
    ),
    "PHerc0500P2 (2.215um/111keV)": (
        "https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0500P2/segments/20250609204953-z_dbg_gen_00612/"
        "surface-volumes/2.215um-0.4m-111keV-volume-20250526151718.zarr"
    ),
}


def main():
    model = calibration.load_member(calibration.checkpoint_directory(), "it5", "cuda")
    for name, url in U.items():
        try:
            a = calibration.open_level_zero(url)
        except Exception as e:
            print(f"  {name}: unavailable ({type(e).__name__})")
            continue
        samples = calibration.sample_rates(
            model, a, calibration.SAMPLE_FRACTIONS, "cuda", pad_depth=True
        )
        rates = [value for _, _, value in samples]
        print(
            f"  {name:<34} shape {str(a.shape):>22} median {np.median(rates):.4f} n={len(rates)}",
            flush=True,
        )


if __name__ == "__main__":
    main()
