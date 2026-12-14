"""Is the over-firing a property of Scroll 1, or of the 2023-era segmentation?

Three Scroll 1 segments, all rendered from the SAME 2.4um CT volume:
  20231210121321                          2023-era  (the one that over-fires: it5 3.9x, the six members 3.3-7.4x)
  20230702185753                          2023-era
  20260602230115-20230702185753_v14       2026 RE-SEGMENTATION of the same sheet as above

The third is the control that separates vintage from sheet content: same sheet,
same scan, different segmentation.
"""

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING or __package__:
    from . import measure_calibration_transfer as calibration
else:
    import measure_calibration_transfer as calibration


B = (
    "https://vesuvius-challenge-open-data.s3.amazonaws.com/PHercParis4/segments/"
    "%s/surface-volumes/2.4um-0.22m-78keV-volume-20260411134726.zarr"
)
SEGS = {
    "20231210121321 (2023)": B % "20231210121321",
    "20230702185753 (2023)": B % "20230702185753",
    "..._v14 (2026 reseg)": B % "20260602230115-20230702185753_v14",
}
HOME = (
    "https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1667/segments/"
    "20260108140509-w011_20260108140509268_flatboi/surface-volumes/"
    "2.399um-0.22m-78keV-volume-20251217075048.zarr"
)


def main():
    model = calibration.load_member(calibration.checkpoint_directory(), "it5", "cuda")
    for name, url in [("PHerc1667 w011 (home)", HOME), *SEGS.items()]:
        a = calibration.open_level_zero(url)
        samples = calibration.sample_rates(
            model, a, calibration.SAMPLE_FRACTIONS, "cuda"
        )
        rates = [value for _, _, value in samples]
        print(
            f"  {name:<26} shape {str(a.shape):>22}  median {np.median(rates):.4f}  "
            f"n={len(rates)}  range {min(rates):.3f}-{max(rates):.3f}",
            flush=True,
        )


if __name__ == "__main__":
    main()
