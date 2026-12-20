"""One local entry page for every eligible-band read: a row per band, linking its look-first page and main page.

Reads only small JSON records beside each page (summary.json, look_first.json, near_axis.json, work/fit_verdict.json);
opens no image. Writes FL_ROOT/look_here.html with relative links. Bands are listed by scroll, not ranked: the glyph
order was tested within one band (finding 138), not across bands.

With --eligibility, villa's scrollprize.org/src/data/prizeEligibility.json, each row says whether its scroll is still on
the First Letters list, and the rows of scrolls that are not come last. Villa takes a scroll off that list when its
First Letters prize is awarded (PHerc. 211, 846A, 846B and 358 so far), so a band on such a scroll cannot win one.
--eligibility-source names the copy read (for example the villa commit); the page prints it.

usage: python3 -I bands_page.py FL_ROOT [--eligibility PRIZE_ELIGIBILITY_JSON --eligibility-source TEXT]
"""

from __future__ import annotations

import argparse
import html
import json
import time
from pathlib import Path

# (run directory, Studio arm, finding) for the eligible-scroll band reads, as recorded in the reports
BANDS = [
    ("pherc0125_band", "fulldense", 139),
    ("pherc0191_band", "fulldense", 144),
    ("pherc0257_band", "fulldense", 142),
    ("pherc0358_band", "fulldense", 126),
    ("pherc0800_band", "fulldense", 133),
    ("pherc0813_band", "fulldense", 129),
    ("pherc0826_band", "outer80", 125),
]


def load(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def first_letters_scrolls(path: Path) -> set[str]:
    """The scroll ids (e.g. PHerc0125) on the one First Letters list in villa's prizeEligibility.json."""
    data = json.loads(path.read_text())
    keys = [k for k in data if k.startswith("first-letters")]
    if len(keys) != 1:
        raise SystemExit(
            f"{path}: expected one first-letters list, found {keys or 'none'}"
        )
    return {entry["scroll"] for entry in data[keys[0]]}


def scroll_id(run: str) -> str:
    """pherc0358_band -> PHerc0358, the id villa's lists use."""
    return "PHerc" + run[5:9]


def row(
    root: Path, run: str, arm: str, finding: int, listed: set[str] | None
) -> str | None:
    s = root / run / "work" / f"studio_{arm}" / "summary"
    if not (s / "look_first.html").exists():
        return None
    summary = load(s / "summary.json") or {}
    lf = load(s / "look_first.json") or {}
    near = load(s / "near_axis.json")
    verdict = (load(root / run / "work" / "fit_verdict.json") or {}).get(
        "verdict", "in the finding's report"
    )
    marked = (
        "none (published axis)"
        if near is None
        else str(sum(bool(w.get("near")) for w in near["windings"].values()))
    )
    when = time.strftime(
        "%Y-%m-%d", time.localtime((s / "look_first.html").stat().st_mtime)
    )
    rel = f"{run}/work/studio_{arm}/summary"
    scroll = "PHerc. " + run[5:9]
    if listed is None:
        on_list = "not checked"
    elif scroll_id(run) in listed:
        on_list = "yes"
    else:
        on_list = "no: skip for First Letters"
    cells = [
        scroll,
        on_list,
        str(finding),
        str(len(summary.get("windings", {}))),
        str(lf.get("windows", "?")),
        marked,
        verdict,
        when,
        f"<a href='{html.escape(rel)}/look_first.html'>look first</a> · <a href='{html.escape(rel)}/index.html'>all windings</a>",
    ]
    return (
        "<tr>"
        + "".join(
            f"<td>{c if c.startswith('<a') else html.escape(c)}</td>" for c in cells
        )
        + "</tr>"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root", type=Path, help="FL_ROOT")
    ap.add_argument("--eligibility", type=Path, help="villa's prizeEligibility.json")
    ap.add_argument(
        "--eligibility-source", default="", help="which copy was read, for the page"
    )
    a = ap.parse_args()
    if a.eligibility is not None and not a.eligibility_source:
        ap.error("--eligibility needs --eligibility-source")
    root = a.root
    listed = None if a.eligibility is None else first_letters_scrolls(a.eligibility)
    bands = BANDS
    if (
        listed is not None
    ):  # scrolls still on the list first; the order within each group stays by scroll
        bands = sorted(BANDS, key=lambda b: scroll_id(b[0]) not in listed)
    rows = [r for r in (row(root, *b, listed) for b in bands) if r]
    if listed is None:
        checked = "Whether each scroll is still on villa's First Letters list was not checked."
    else:
        checked = (
            f"First Letters list read from {html.escape(a.eligibility_source)}. Villa takes a scroll off it when "
            "its First Letters prize is awarded; rows marked <b>no</b> come last and cannot win one."
        )
    head = ["Scroll", "On the First Letters list", "Finding", "Windings read", "Windows scored",
            "Marked near an estimated axis", "Fit", "Pages made", "Open"]  # fmt: skip
    page = (
        "<!doctype html><meta charset='utf-8'><title>Band reads: where to look</title>"
        "<style>body{font:15px system-ui,sans-serif;margin:24px;max-width:1100px}"
        "table{border-collapse:collapse}td,th{border:1px solid #bbb;padding:6px 10px;text-align:left}"
        "th{background:#eee}</style>"
        "<h1>First Letters band reads: where to look</h1>"
        "<p>One row per band read so far. Each band's <b>look first</b> page shows its first 10 windows in the "
        "glyph network's order (finding 138), then every scored window; <b>all windings</b> is the band's main page. "
        "Bands are listed by scroll, not ranked against each other. Windings marked near an estimated axis may lie "
        "across sheets (finding 141). These scrolls are prize-eligible: the images stay on this machine.</p>"
        f"<p>{checked}</p>"
        "<table><tr>"
        + "".join(f"<th>{h}</th>" for h in head)
        + "</tr>"
        + "".join(rows)
        + "</table>"
        f"<p>Written {time.strftime('%Y-%m-%d %H:%M')} by bands_page.py from the records beside each page.</p>"
    )
    (root / "look_here.html").write_text(page)
    print(f"{root / 'look_here.html'}: {len(rows)} bands")


if __name__ == "__main__":
    main()
