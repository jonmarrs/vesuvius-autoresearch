"""Stat-only local/remote volume identities shared by split and depth checks."""

import os
from pathlib import Path
from urllib.parse import unquote, urlsplit


def is_local_file_host(netloc: str) -> bool:
    """Whether a file URI's authority names this machine.

    Host names are case-insensitive, and a trailing dot is the same host:
    file://LOCALHOST/... and file://localhost./... are local too. Every
    file-URI reader must agree with volume_location on this, or a spelling
    the split check treats as the local validation volume is refused (or,
    worse, the reverse) by another reader.
    """
    return netloc.lower() in ("", "localhost", "localhost.")


def select_local_zarr_array(path: Path) -> Path:
    """Select a bare local Zarr array or its OME level 0 using filesystem metadata."""
    path = path.resolve()
    level_zero = path / "0"
    if not (path / ".zarray").exists() and (level_zero / ".zarray").exists():
        return level_zero.resolve()
    return path


def volume_location(uri, base, *, resolve_local=True):
    """Classify one identifier without opening arrays or contacting a server.

    Existing paths win over URL parsing, matching FastVesuviusVolume. Remote
    identities retain authority, query and fragment and recognize root/level 0.
    Keep a lexical local path when deriving annotations beside a volume symlink.
    """
    if not isinstance(uri, str) or not uri.strip():
        raise ValueError("volume identifiers must be nonempty strings")
    base = Path(base)
    candidate = base / uri
    if os.path.exists(candidate):
        return (candidate.resolve() if resolve_local else candidate), None
    parts = urlsplit(uri)
    # Treating a localhost spelling as remote would let it slip past the
    # split overlap check against a local validation volume.
    if not parts.scheme or (
        parts.scheme == "file" and is_local_file_host(parts.netloc)
    ):
        if parts.scheme == "file":
            if parts.query or parts.fragment:
                raise ValueError("local file URIs cannot have a query or fragment")
            path = unquote(parts.path)
        else:
            path = uri
        local = base / path
        return (local.resolve() if resolve_local else local), None
    path = parts.path.rstrip("/")
    if path.endswith("/0"):
        path = path[:-2]
    return None, (parts.scheme, parts.netloc, path, parts.query, parts.fragment)
