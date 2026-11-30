"""Fetch a scroll's published xy normal grids at chosen slices (anonymous HTTPS GET; nothing is uploaded).

    fetch_grids.py SCROLL VOLUME_ID OUT Z0 Z1 STEP      writes OUT/metadata.json and OUT/xy/NNNNNN.grid

Empty grids (slices outside the scroll) are not written. Resumable: a grid already on disk is kept.
"""

import os
import sys
import urllib.request

BUCKET = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/"


def main(argv: list[str]) -> int:
    scroll, volume, out = argv[0], argv[1], argv[2]
    z0, z1, step = (int(v) for v in argv[3:6])
    prefix = (
        f"{scroll}/representations/predictions/surfaces/"
        f"{volume}-surface-20260413222639-surface-m7-L0-th0.2.normal-grids/"
    )
    os.makedirs(f"{out}/xy", exist_ok=True)
    urllib.request.urlretrieve(
        BUCKET + prefix + "metadata.json", f"{out}/metadata.json"
    )
    got = empty = 0
    for z in range(z0, z1 + 1, step):
        dst = f"{out}/xy/{z:06d}.grid"
        if os.path.exists(dst):
            got += 1
            continue
        try:
            data = urllib.request.urlopen(
                BUCKET + prefix + f"xy/{z:06d}.grid", timeout=120
            ).read()
        except OSError as e:
            print("miss", z, e)
            continue
        if not data:
            empty += 1
            continue
        with open(dst + ".part", "wb") as fh:
            fh.write(data)
        os.replace(dst + ".part", dst)
        got += 1
    print(scroll, "grids", got, "empty", empty)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
