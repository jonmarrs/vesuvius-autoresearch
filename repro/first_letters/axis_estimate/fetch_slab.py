"""Fetch one z-chunk slab of a scroll's published surface prediction (anonymous HTTPS GET; nothing is uploaded).

    fetch_slab.py SCROLL VOLUME_ID OUT LEVEL ZCHUNK     writes OUT (a zarr group holding LEVEL's chunks ZCHUNK/*/*)

Resumable: a chunk already on disk is kept.
"""

import os
import re
import sys
import urllib.parse
import urllib.request

BUCKET = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/"


def main(argv: list[str]) -> int:
    scroll, volume, out, level, zchunk = argv[:5]
    root = f"{scroll}/representations/predictions/surfaces/{volume}-surface-20260413222639-surface-m7-L0-th0.2.zarr/"
    os.makedirs(f"{out}/{level}", exist_ok=True)
    for meta in (".zgroup", ".zattrs", f"{level}/.zarray"):
        urllib.request.urlretrieve(BUCKET + root + meta, f"{out}/{meta}")
    keys: list[str] = []
    token = None
    while True:
        query = {"list-type": "2", "prefix": f"{root}{level}/{zchunk}/"}
        if token:
            query["continuation-token"] = token
        listing = (
            urllib.request.urlopen(
                BUCKET + "?" + urllib.parse.urlencode(query), timeout=60
            )
            .read()
            .decode()
        )
        keys += re.findall(r"<Key>([^<]+)</Key>", listing)
        more = re.search(
            r"<NextContinuationToken>([^<]+)</NextContinuationToken>", listing
        )
        if not more:
            break
        token = more.group(1)
    for key in keys:
        dst = f"{out}/{key[len(root) :]}"
        if os.path.exists(dst):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        data = urllib.request.urlopen(
            BUCKET + urllib.parse.quote(key), timeout=120
        ).read()
        with open(dst + ".part", "wb") as fh:
            fh.write(data)
        os.replace(dst + ".part", dst)
    print(scroll, len(keys), "chunks")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
