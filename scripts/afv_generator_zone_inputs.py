"""Verify finding 107 inputs for the join comparisons in finding 140."""

import hashlib
import json
import re

import afv_generator_cross_block_duplicates as xd
import afv_generator_default_zone as dz
import numpy as np


def valid_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def valid_field_hashes(digests, arm):
    return (
        isinstance(digests, dict)
        and set(digests) == {f"prob_{arm}_{i}.npy" for i in range(8)}
        and all(valid_digest(d) for d in digests.values())
    )


def zone_digests(work, recorded, reference, crops):
    """Bind a new run to its producer. Only the published result predates manifests."""
    path = work / "zone-fields.json"
    if not path.exists() and recorded == reference:
        # No independent hashes survive for finding 107. Pin each main read
        # in memory so the other arm must at least consume identical bytes.
        return {}
    try:
        raw = path.read_bytes()
        manifest = json.loads(raw)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"gate failed: unreadable zone manifest: {exc}") from exc
    if hashlib.sha256(raw).hexdigest() != recorded.get("zone_fields_sha256"):
        raise SystemExit("gate failed: zone manifest differs from the producer result")
    inputs = manifest.get("inputs") if isinstance(manifest, dict) else None
    expected = {
        "version": 1,
        "context_sha256": reference["context_sha256"],
        "crops_xyz": [[lo.tolist(), hi.tolist()] for _, _, lo, hi in crops],
        **{
            k: reference["settings"][k]
            for k in ("device", "mirror", "model", "revision")
        },
    }
    if not isinstance(inputs, dict) or any(
        inputs.get(k) != v for k, v in expected.items()
    ):
        raise SystemExit("gate failed: zone prediction inputs differ from finding 107")
    digests = manifest.get("sha256")
    if not valid_field_hashes(digests, "block"):
        raise SystemExit("gate failed: incomplete zone field hashes")
    return digests


def paired_field(path, shape, digests):
    data = np.load(path)
    digest = dz.field_digest(data, shape)
    if digests.setdefault(path.name, digest) != digest:
        raise SystemExit(f"gate failed: changed prediction field {path.name}")
    return data


def valid_zone_fields(fields):
    return (
        isinstance(fields, dict)
        and set(fields) == {"manifest_sha256", "sha256"}
        and valid_field_hashes(fields["sha256"], "block")
        and (
            fields["manifest_sha256"] is None or valid_digest(fields["manifest_sha256"])
        )
    )


def field_problems(
    result: dict, prior: dict | None = None, *, prior_name="gate"
) -> list[str]:
    """Published rows predate digests. Compare predictions when the prior row has hashes."""
    fields = result.get("zone_fields")
    if "zone_fields" in result and not valid_zone_fields(fields):
        return ["invalid zone field hashes"]
    if prior is not None and "zone_fields" in prior:
        expected = prior["zone_fields"]
        if not valid_zone_fields(expected):
            return [f"invalid {prior_name} zone field hashes"]
        # Identical predictions may come from separately written manifests.
        if fields is None or fields["sha256"] != expected["sha256"]:
            return [f"zone fields do not reproduce the {prior_name} inputs"]
    return []


def zone_record(work):
    """Check provenance before loading the stitcher or its dependencies."""
    recorded = json.loads((work / "result.json").read_text())
    if recorded.get("smoke") or (work / "zone-smoke.txt").exists():
        raise SystemExit(
            "gate failed: smoke predictions cannot establish a zone comparison"
        )
    reference = json.loads(xd.RECORD_107.read_text())["result"]
    if recorded["context_sha256"] != reference["context_sha256"]:
        raise SystemExit("gate failed: the recorded scan is not finding 107's")
    missing = [i for i in range(8) if not (work / f"prob_block_{i}.npy").exists()]
    if missing or recorded["identity_problems"]:
        raise SystemExit(
            f"gate failed: fields missing {missing}, identity {recorded['identity_problems']}"
        )
    return recorded, reference


def zone_blocks(work, cli, recorded, reference):
    """Return lazy reads and their digests, filled on first read for the archive."""
    ct = np.load(work / "context.npy", mmap_mode="r")
    if dz.file_sha256(work / "context.npy") != recorded["context_sha256"]:
        raise SystemExit("gate failed: the scan is not finding 107's")
    shape_xyz = np.asarray(ct.shape[::-1])
    reach_low, reach_high = dz.read_box(shape_xyz)
    blocks = []
    crops = dz.block_crops(cli, shape_xyz)
    if len(crops) != 8:
        raise SystemExit("gate failed: expected eight zone crops")
    digests = zone_digests(work, recorded, reference, crops)
    for i, (origin, size, low, high) in enumerate(crops):
        sl = tuple(
            slice(int(a), int(b)) for a, b in zip(low[::-1], high[::-1], strict=True)
        )
        blocks.append(
            (
                low,
                high,
                origin,
                size,
                np.asarray(ct[sl]),
                (
                    lambda i=i, shape=ct[sl].shape: paired_field(
                        work / f"prob_block_{i}.npy", shape, digests
                    )
                ),
            )
        )
    fields = {
        "manifest_sha256": recorded.get("zone_fields_sha256"),
        "sha256": digests,
    }
    return blocks, reach_low, reach_high, fields
