"""Recover which villa tree an arm rendered from, for arms predating VILLA_SHA.

`setup_workdir.sh` only started recording `VILLA_SHA` on 2026-09-14. Arms rendered
before that left no direct record, and their work dirs are deleted after scoring,
so the extracted tree cannot be hashed either. But two things survive:

* `sequence_<arm>.log` carries `[render] <arm> <ISO timestamp>`. The first
  start after setup approximates when `setup_workdir.sh` resolved the ref.
* the villa checkout's **reflog for `origin/main`** records every fetch that moved
  it, with timestamps.

Intersecting the two recovers the SHA. This is reconstruction, not a record, so it
is validated against arms whose setup logs record `origin/main`: if the method
cannot reproduce those, it is not trusted for the others. As of 2026-09-14 it
reproduces `curbase_s6` (bfef6abe0) and `curbase_s7` (be09a8503) exactly.

A VILLA_SHA file alone records the revision but leaves the ref unknown.
Report it without using it to validate or reject the reconstruction.

Why it matters: a study comparing arms rendered from different trees is confounded
unless those trees are equivalent on the render path. Pair this with
`check_render_equivalence.py`, which answers whether the difference can matter.

Usage:
  ./.venv/bin/python scripts/reconstruct_render_provenance.py curbase_s1 curbase_s2
  ... --spiral-out DIR --villa DIR
"""

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_villa_render_path import git, not_own_repository  # noqa: E402

SETUP_MARKER = "[setup_workdir] villa "
RENDER_RE = re.compile(
    r"^\[render\]\s+(\S+)\s+(\d{4}-\d{2}-\d{2}T[\d:]{8}[+-]\d{2}:\d{2})"
)
REFLOG_RE = re.compile(r"^(\w+) \S+@\{([\d-]+ [\d:]+ [+-]\d{4})\}")


def reflog(villa: str) -> list[tuple[datetime, str]]:
    """(when origin/main became this sha, sha), oldest first."""
    repo = Path(villa)
    refusal = not_own_repository(repo)
    if refusal:
        raise ValueError(refusal)
    # Use the remote-tracking ref and full IDs regardless of core.abbrev.
    out = git(
        repo,
        "reflog",
        "show",
        "--date=iso",
        "--format=%H %gD",
        "refs/remotes/origin/main",
        "--",
        timeout=60,
    )
    moves = []
    for line in out.splitlines():
        m = REFLOG_RE.match(line)
        if m:
            moves.append(
                (datetime.strptime(m.group(2), "%Y-%m-%d %H:%M:%S %z"), m.group(1))
            )
    if not moves:
        raise ValueError(f"no usable origin/main reflog entries in {repo}")
    # Git lists newest first. Preserve update order for timestamps tied to the second.
    return sorted(reversed(moves), key=lambda move: move[0])


def render_start(spiral_out: str, arm: str) -> datetime | None:
    p = Path(spiral_out) / f"sequence_{arm}.log"
    if not p.exists():
        return None
    return _first_render(p.read_text(errors="replace"), arm)


def _first_render(sequence: str, arm: str) -> datetime | None:
    # Retries reuse the extracted tree until setup runs again. A new setup
    # invalidates earlier starts even if the new render never starts. With
    # no setup marker, rpartition retains the entire historical sequence.
    sequence = sequence.rpartition(SETUP_MARKER)[2]
    for line in sequence.splitlines():
        m = RENDER_RE.match(line)
        if m and m.group(1) == arm:
            return datetime.fromisoformat(m.group(2))
    return None


def _log_arm(name: str) -> str | None:
    """Read the whole tag, including underscores, from a per-arm log name."""
    if name.endswith(".render.log"):
        return name.removesuffix(".render.log")
    prefix, _, rest = name.partition("_")
    if prefix == "sequence":
        return rest.removesuffix(".log")
    # Outer renders and older <prefix>_<arm>_render.log files.
    if rest.endswith("_render.log"):
        return rest.removesuffix("_render.log")
    return None


def _recorded_sha(value: str, path: Path) -> str:
    """Keep the full record for conflict checks, with at least nine digits to compare."""
    sha = value.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{9,64}", sha):
        raise ValueError(f"{path}: invalid Villa SHA (expected at least 9 hex digits)")
    return sha


def logged(spiral_out: str, arm: str) -> tuple[str | None, str | None]:
    """(sha, ref) as actually recorded. The REF decides whether reconstruction
    even applies: an arm built with an explicit VILLA_REF never consulted
    origin/main, so intersecting its render time with the reflog is meaningless.
    Validating the method against a PINNED arm reports a mismatch that is an
    artefact of the check, not of the method -- which is how this was found."""
    return _read_evidence(spiral_out, arm)[1]


def _read_evidence(
    spiral_out: str, arm: str
) -> tuple[str, tuple[str | None, str | None]]:
    """Read the sequence once so its timestamps and setup records stay together."""
    root = Path(spiral_out)
    sequence = ""
    records = set()
    for log in root.glob("*.log"):
        if _log_arm(log.name) != arm:
            continue
        content = log.read_text(errors="replace")
        if log.name == f"sequence_{arm}.log":
            sequence = content
        for line in content.splitlines():
            _, marker, setup = line.partition(SETUP_MARKER)
            if marker:
                ref, arrow, sha = setup.rpartition("->")
                if not arrow or not ref.strip():
                    raise ValueError(f"{log}: invalid Villa setup record")
                records.add((_recorded_sha(sha, log), ref.strip()))
    if len(records) > 1:
        raise ValueError(f"{arm}: conflicting Villa setup records in {root}")
    sha, ref = records.pop() if records else (None, None)
    for folder in (f"outer_{arm}", f"work_{arm}"):
        path = root / folder / "VILLA_SHA"
        if path.exists():
            recorded = _recorded_sha(path.read_text(), path)
            if sha is not None and recorded != sha:
                raise ValueError(f"{arm}: conflicting Villa SHA in {path}")
            sha = recorded
    return sequence, (sha[:9] if sha else None, ref)


def resolve(moves: list[tuple[datetime, str]], when: datetime) -> tuple[str, str]:
    """The sha origin/main held at `when`, plus the margin to the next move."""
    prior = [(t, s) for t, s in moves if t <= when]
    if not prior:
        return "?", "no reflog entry that old"
    t0, sha = prior[-1]
    later = [t for t, _ in moves if t > when]
    margin = f"held from {t0:%m-%d %H:%M}" + (
        f", next move in {(later[0] - when).total_seconds() / 60:.0f} min"
        if later
        else ""
    )
    return sha[:9], margin


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("arms", nargs="+")
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    ap.add_argument(
        "--villa",
        default="/home/jon/openclaw-workspace/Neo-VM/projects/vesuvius-autoresearch/villa",
    )
    args = ap.parse_args()

    try:
        moves = reflog(args.villa)
        observations = []
        for arm in args.arms:
            sequence, record = _read_evidence(args.spiral_out, arm)
            observations.append((arm, _first_render(sequence, arm), record))
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        ap.error(str(exc))
    print(
        f"origin/main reflog: {len(moves)} moves, "
        f"{moves[0][0]:%Y-%m-%d} to {moves[-1][0]:%Y-%m-%d}\n"
    )
    print(f"{'arm':<14}{'render start':<24}{'sha':<11}{'source':<17}note")

    checked = failed = 0
    for arm, when, (truth, ref) in observations:
        start = when.strftime("%Y-%m-%d %H:%M:%S") if when else "-"
        if truth and ref is None:
            src, sha = "VILLA_SHA", truth
            note = (
                "ref unknown, reflog N/A" if when else "ref unknown, no [render] line"
            )
        elif when is None:
            src, sha = "logged" if truth else "-", truth or "?"
            note = (
                "no [render] start for this setup"
                if truth
                else "no [render] line in sequence log"
            )
        elif truth and ref != "origin/main":
            src, note, sha = "logged (pinned)", f"VILLA_REF={ref}; reflog N/A", truth
        elif truth:
            sha, note = resolve(moves, when)
            checked += 1
            ok = truth == sha
            failed += not ok
            src = "logged+checked" if ok else "MISMATCH"
            note = note if ok else f"reconstructed {sha}, logged {truth}"
            sha = truth
        else:
            sha, note = resolve(moves, when)
            src = "reconstructed"
            if "next move in" in note:
                mins = float(note.rsplit("next move in", 1)[1].split()[0])
                if mins < 60:
                    note += "  <-- TIGHT, verify by hand"
        print(f"{arm:<14}{start:<24}{sha:<11}{src:<17}{note}")

    print()
    if failed:
        print(
            f"METHOD FAILED on {failed}/{checked} arm(s) with a logged origin/main SHA. "
            "Do NOT trust the reconstructed rows."
        )
        return 1
    if checked:
        print(
            f"method reproduces all {checked} logged origin/main SHA(s). Reconstructed rows "
            "carry the same validation."
        )
    else:
        print(
            "No arm had both a render time and a logged origin/main revision, "
            "so nothing validated the method. Include one before trusting these."
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
