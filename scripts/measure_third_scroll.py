"""Is the calibration shift specific to Scroll 1, or general to non-home scrolls?
Third scroll: PHerc 0139, which publishes a 2.399um surface volume."""

from typing import TYPE_CHECKING

import numpy as np
import torch

if TYPE_CHECKING or __package__:
    from . import measure_calibration_transfer as calibration
else:
    import measure_calibration_transfer as calibration


U = {
    "PHerc1667 (home)": (
        "https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1667/segments/"
        "20260108140509-w011_20260108140509268_flatboi/surface-volumes/2.399um-0.22m-78keV-volume-20251217075048.zarr"
    ),
    "PHerc0139 (third)": (
        "https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0139/segments/"
        "20250108000000-w025_2025010863/surface-volumes/2.399um-0.22m-78keV-volume-20260102150214.zarr"
    ),
}


def main():
    directory = calibration.checkpoint_directory()
    for mem in ("it3", "it5"):
        model = calibration.load_member(directory, mem, "cuda")
        print(f"\n=== {mem} ===", flush=True)
        med = {}
        for name, url in U.items():
            samples = calibration.rates(
                model, url, calibration.SAMPLE_FRACTIONS, "cuda"
            )
            rates = [value for _, _, value in samples]
            med[name] = float(np.median(rates))
            print(
                f"  {name:<20} median {med[name]:.4f}   n={len(rates)}  range {min(rates):.3f}-{max(rates):.3f}",
                flush=True,
            )
        h, t = med["PHerc1667 (home)"], med["PHerc0139 (third)"]
        print(f"  shift home -> PHerc0139: {t / max(h, 1e-9):.2f}x")
        del model
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
