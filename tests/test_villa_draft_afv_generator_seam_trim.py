"""docs/VILLA_DRAFT_afv_generator_seam_trim.md: every figure from finding 106's record and the amended patch, and the
parts that are the owner's left to the owner."""

from __future__ import annotations

import json
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import afv_generator_block_seams as bs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "docs/VILLA_DRAFT_afv_generator_seam_trim.md"
RECORD = ROOT / "reports/afv_generator_block_seams.json"
PATCH = ROOT / "repro/fibers/villa_fiber_generator_trim_cut_ends_zone_7e6b82164.patch"
EVIDENCE = ROOT / "reports/evidence/afv_generator_seam_diag_2026-11-07.json"
REGISTRATION = ROOT / "docs/preregistration/2026-11-06_afv_generator_block_seams.md"


def flat() -> str:
    return " ".join(DRAFT.read_text().split())


def rows() -> list[dict]:
    d = json.loads(RECORD.read_text())
    return [d["cubes"][c]["rows"] for c in bs.HELD_OUT]


def pct(x: float) -> str:
    return f"{100 * x:+.1f}%"


def test_the_measurement_is_finding_106s_record():
    d, R, t = json.loads(RECORD.read_text()), rows(), flat()
    assert d["verdict"]["decision"] == "SUPPORTED" and "`SUPPORTED`" in t
    for tol in ("tol4", "tol2"):
        g = [bs.gain(r, "real", tol) for r in R]
        assert (
            f"{pct(statistics.median(g))} ({pct(min(g))} to {pct(max(g))}), up on {sum(x > 0 for x in g)} of 8"
            in t
        )
    m = [sum(r[f"real/{v}"]["tol2"]["merges"] for r in R) for v in ("main", "patched")]
    assert f"| merges, τ = 2, summed | {m[0]} | {m[1]} |" in t
    assert f"by a median {100 * statistics.median(bs.gain(r, 'real', 'tol4') for r in R):.1f}% at tolerance 4, with " \
           f"{100 * (1 - m[1] / m[0]):.1f}% fewer merges at tolerance 2" in t  # fmt: skip
    dup = [
        statistics.median(r[f"real/{v}"]["duplicated_share"] for r in R)
        for v in ("main", "patched")
    ]
    assert (
        f"| written length beside a same-family copy, median | {dup[0]:.3f} | {dup[1]:.3f} |"
        in t
    )
    assert f"a median {dup[0]:.3f} of the written length" in t
    assert f"at most {max(r['one/main']['duplicated_share'] for r in R):.4f}" in t
    w = {
        k: sum(r[k]["written"] for r in R)
        for k in ("one/main", "real/main", "real/patched")
    }
    assert (
        f"| fibers written (one block: {w['one/main']:,}) | {w['real/main']:,} | {w['real/patched']:,} |"
        in t
    )
    for v in ("main", "patched"):
        q = [
            r[f"real/{v}"]["tol4"]["erl_merge_penalized"]
            / r["one/main"]["tol4"]["erl_merge_penalized"]
            for r in R
        ]
        assert f"{min(q):.3f} to {max(q):.3f}" in t, v
    for r in json.loads(RECORD.read_text())["cubes"].values():
        s = r["settings"]
        assert (
            s["threshold"],
            s["max_join_angle"],
            s["min_length"],
            s["mirror"],
            s["extend"],
        ) == (60.0, 45.0, 100.0, False, False)


def test_what_it_costs_is_the_diagnosis():
    R, t = rows(), flat()
    e = json.loads(EVIDENCE.read_text())["totals"]["real"]
    x = {
        v: {
            k: sum(r[f"real/{v}"]["crossings"][k] for r in R)
            for k in ("whole", "broken", "lost")
        }
        for v in ("main", "patched")
    }
    n = sum(x["main"].values())
    assert (
        f"Of {n:,} places where a fiber written from the cube as one block crosses a block face, {x['patched']['lost']} are lost with the "
        f"trim against {x['main']['lost']} on main. Whole ones rise from {x['main']['whole']} to "
        f"{x['patched']['whole']}, and broken ones fall from {x['main']['broken']} to {x['patched']['broken']}."
    ) in t
    worse = sum(e["worse"].values())
    join, neither = (
        e["worse_by_join"]["chained only in main"],
        e["worse_by_join"]["chained in neither"],
    )
    assert (
        f"Of the {worse} crossings worse with the trim, {join} are joins main made" in t
    )
    r = e["reasons_chained_only_in_main"]
    named = {"the overlap is shorter than 24 voxels": "the trimmed overlap is shorter than `MIN_OVERLAP`",
             "one copy lies along the other, but the catalogue keeps both": "fails the strict duplicate test, so both stay unlinked",
             "an overlap candidate made ambiguous by another at the same end": "makes the candidate ambiguous"}  # fmt: skip
    assert set(sorted(r, key=r.get, reverse=True)[:3]) == set(named)
    assert (
        max(r[k] for k in named) - min(r[k] for k in named) <= 2
        and "Three reasons come up most often, in about equal measure" in t
    )
    assert all(f"{v} ({r[k]})" in t for k, v in named.items())
    assert f"In {neither}, the copies were never chained" in t
    # Crossings the trim worsens can be chained only with it too: the count is of the better ones.
    better = sum(e["better"].values())
    assert (f"The changes run both ways: of the {better} crossings better with the trim, "
            f"{e['better_by_join']['chained only with the trim']} are chained only with it.") in t  # fmt: skip


def test_the_bent_end_figures_are_the_registration_s_screen():
    """The registration's in-sample screen measured the bent ends (its scratch was not committed); the draft quotes it."""
    reg, t = " ".join(REGISTRATION.read_text().split()), flat()
    for draft, registered in (
        ("a median 1.6 voxels from the spline fitted to the same field in one block, and 0.33 voxels at 2–4 voxels",
         "a median 1.6 voxels from the one-block spline of the same field, 0.33 at 2–4 voxels"),
        ("True overlaps (median 0.15–0.27 voxels apart) then measure 15.3–19.5° at their ends, and the overlap test "
         "allows 15°", "15° endpoint test for overlaps (true overlaps of median 0.15–0.27 voxels measured 15.3–19.5°"),
        ("fail the strict duplicate test (0.65 voxel)", "fail its strict duplicate test (at most 0.65 voxel)"),
    ):  # fmt: skip
        assert draft in t and registered in reg, draft


def test_what_ran_names_villa_main_only_for_the_modules_the_gate_compared():
    """The run imported the #1934 head's package; identity() compared only bs.IDENTICAL with villa main, per cube."""
    d, t = json.loads(RECORD.read_text()), flat()
    assert all(r["identity_problems"] == [] for r in d["cubes"].values())
    ran = t.split("**What ran:**", 1)[1].split("**Limits:**", 1)[0]
    used = re.findall(r"`(\w+)\.(\w+)`", ran.split(")", 1)[0])
    assert {a for a, _ in used} == {"predict", "splines", "extend", "cleanup"}
    unchecked = sorted(
        {
            a
            for a, b in used
            if f"{a}.py" not in bs.IDENTICAL and f"{a}/{b}.py" not in bs.IDENTICAL
        }
    )
    extend = [Path(m).stem for m in bs.IDENTICAL if m.startswith("extend/")]
    main = {r["settings"]["villa_main"][:9] for r in d["cubes"].values()}
    assert (
        # A bare script name here would read to the suite guard as scripts/inference/predict.py.
        "predict" in {Path(m).stem for m in bs.IDENTICAL if "/" not in m}
        and unchecked == ["cleanup", "splines"]
        and len(main) == 1
    )
    assert (f"its `predict` and `extend` modules ({', '.join(f'`{m}`' for m in extend)}) were checked byte-identical "
            f"to villa main `{main.pop()}`'s. Its `cleanup` and `splines` modules were not compared with main's") in ran  # fmt: skip


def test_the_change_is_the_amended_patch():
    t = flat()
    counts: dict[str, list[int]] = {}
    name = None
    for line in PATCH.read_text().splitlines():
        if line.startswith("diff --git"):
            name = line.rsplit("/", 1)[1]
            counts[name] = [0, 0]
        elif line.startswith("+") and not line.startswith("+++"):
            counts[name][0] += 1
        elif line.startswith("-") and not line.startswith("---"):
            counts[name][1] += 1
    assert counts["stitch.py"] == [40, 0] and "`extend/stitch.py` +40" in t
    assert f"`cli.py` +{counts['cli.py'][0]}/−{counts['cli.py'][1]}" in t
    code = counts["stitch.py"][0] + counts["cli.py"][0]
    assert (
        f"the patch is {code} lines of code and comments in two files, plus {counts['test_stitch.py'][0]} lines"
        in t
    )
    assert "CUT_END = 16." in PATCH.read_text() and "`CUT_END = 16`" in t


def test_the_owners_parts_are_left_to_the_owner_and_nothing_is_signed():
    text = DRAFT.read_text()
    assert (
        text.startswith("# Draft:") and "**POSTED 2026-11-25 as [villa #2711]" in text
    )
    assert "- [ ] I personally verified" in text and "- [x]" not in text.lower()
    assert "[The owner's own words:" in text
    internal, postable = text.split("\n---\n", 1)
    assert "No AI-authorship markers" in internal
    assert not re.search(r"claude|generated with|co-authored|anthropic", postable, re.I)
    assert "{{" not in text


def test_the_files_it_points_to_exist():
    for rel in re.findall(
        r"`((?:scripts|docs|reports|repro)/[^`]+)`", DRAFT.read_text()
    ):
        assert (ROOT / rel).exists(), rel


ZONE_RECORD = ROOT / "reports/afv_generator_default_zone.json"


def test_how_often_it_bites_is_finding_107s_record():
    """The default-block-size case: finding 107's 1024³ zone at block 512, and finding 106's coverage beside it."""
    d, t = json.loads(ZONE_RECORD.read_text()), flat()
    assert (
        d["verdict"]["decision"] == "BITES_AT_DEFAULTS" and "`BITES_AT_DEFAULTS`" in t
    )
    r = d["result"]
    m, p = r["rows"]["main"], r["rows"]["patched"]
    assert (r["zone"], r["block"]) == (
        1024,
        512,
    ) and f"centred on the cube `{r['cube']}`" in t
    bites = t.split("**How often it bites:**", 1)[1].split(
        "**Why / where this is useful:**", 1
    )[0]
    assert (f"{m['zone']['duplicated_share']:.3f} of main's written length lies beside a same-family copy. With the "
            f"trim, {p['zone']['duplicated_share']:.3f} does. Fibers written fall from {m['zone']['written']:,} to "
            f"{p['zone']['written']:,}.") in bites  # fmt: skip
    g = [
        100
        * (
            p["cube"][k]["erl_merge_penalized"] / m["cube"][k]["erl_merge_penalized"]
            - 1
        )
        for k in ("tol4", "tol2")
    ]
    assert f"rises {g[0]:.1f}% at tolerance 4 and {g[1]:.1f}% at tolerance 2" in bites
    assert (
        f"fall from {m['cube']['tol2']['merges']} to {p['cube']['tol2']['merges']}"
        in bites
    )
    c = 100 * (1 - p["cube"]["tol4"]["coverage"] / m["cube"]["tol4"]["coverage"])
    assert f"Coverage falls {c:.1f}% at tolerance 4" in bites
    R = rows()
    assert all(
        r6["real/patched"]["tol4"]["coverage"] < r6["real/main"]["tol4"]["coverage"]
        and r6["real/main"]["tol4"]["coverage"] > r6["one/main"]["tol4"]["coverage"]
        for r6 in R
    )
    back = [
        r6["real/patched"]["tol4"]["coverage"] - r6["one/main"]["tol4"]["coverage"]
        for r6 in R
    ]
    assert (
        f"within {min(back):.3f} to +{max(back):.3f} of one block's".replace("-", "−")
        in bites
    )


def test_the_default_zone_is_finding_107s_zone_and_block():
    r, t = json.loads(ZONE_RECORD.read_text())["result"], flat()
    zone, block = r["zone"], r["block"]
    n = (zone // block) ** 3
    assert (
        f"on a {zone}³ zone of the Scroll-3 scan ({n} blocks of {block}) centred" in t
    )
    assert f"It ran a {zone}³ zone at block {block} on the CPU" in t
    assert f"The {zone}³ zone used {block}, but it is one zone and one cube" in t


XD_RECORD = ROOT / "reports/afv_generator_cross_block_duplicates.json"
XD_PATCH = (
    ROOT / "repro/fibers/villa_fiber_generator_cross_block_duplicates_c3d9da6fe.patch"
)


def numstat(patch: Path) -> dict[str, tuple[int, int]]:
    out, name = {}, None
    for line in patch.read_text().splitlines():
        if line.startswith("diff --git"):
            name = line.rsplit("/", 1)[1]
            out[name] = (0, 0)
        elif line.startswith(("+++", "---")):
            continue
        elif line.startswith(("+", "-")):
            a, r = out[name]
            out[name] = (a + line.startswith("+"), r + line.startswith("-"))
    return out


def test_the_bundling_option_is_finding_108s_record_and_patch():
    d, d106, t = (
        json.loads(XD_RECORD.read_text()),
        json.loads(RECORD.read_text())["cubes"],
        flat(),
    )
    option = t.split("## Option: bundle the cross-block change (finding 108)", 1)[1]
    assert d["verdict"]["decision"] == "SUPPORTED" and "`SUPPORTED`" in option
    n, trim = numstat(XD_PATCH), numstat(PATCH)
    assert f"`extend/catalog.py` +{n['catalog.py'][0]}/−{n['catalog.py'][1]}" in option
    assert f"two tests in `test_stitch.py` (+{n['test_stitch.py'][0]})" in option
    code = trim["stitch.py"][0] + trim["cli.py"][0]
    assert (
        f"from {code} to {code + n['catalog.py'][0]} added lines of code and comments in three files"
        in option
    )
    assert f"the patch is {code} lines of code and comments in two files" in t.lower()
    R = [d["cubes"][c]["rows"] for c in bs.HELD_OUT]

    def gain(r: dict, tol: str) -> float:
        return (
            r["trim+dup"][tol]["erl_merge_penalized"]
            / r["trim"][tol]["erl_merge_penalized"]
            - 1
        )

    g4, g2 = [gain(r, "tol4") for r in R], [gain(r, "tol2") for r in R]
    m = [sum(r[v]["tol2"]["merges"] for r in R) for v in ("trim", "trim+dup")]
    dup = d["verdict"]["P4_median_duplicated_share"][0]
    assert (f"up on {sum(x > 0 for x in g4)} of 8, by a median {pct(statistics.median(g4))} at τ = 4 "
            f"({pct(min(g4))} to {pct(max(g4))}) and {pct(statistics.median(g2))} at τ = 2; merges at τ = 2 "
            f"{m[0]} → {m[1]}; the median written-twice share {dup[0]:.3f} → {dup[1]:.3f}") in option  # fmt: skip
    both = {c: d["cubes"][c]["rows"]["trim+dup"] for c in bs.HELD_OUT}
    erl = lambda r, tol="tol4": r[tol]["erl_merge_penalized"]  # noqa: E731
    gm = {
        tol: [
            erl(both[c], tol) / erl(d106[c]["rows"]["real/main"], tol) - 1
            for c in bs.HELD_OUT
        ]
        for tol in ("tol4", "tol2")
    }
    mm = sum(d106[c]["rows"]["real/main"]["tol2"]["merges"] for c in bs.HELD_OUT)
    assert (f"a median {pct(statistics.median(gm['tol4']))} at τ = 4 ({pct(min(gm['tol4']))} to {pct(max(gm['tol4']))}) "
            f"and {pct(statistics.median(gm['tol2']))} at τ = 2, with merges at τ = 2 {mm} → {m[1]}") in option  # fmt: skip
    one = [erl(both[c]) / erl(d106[c]["rows"]["one/main"]) for c in bs.HELD_OUT]
    main = [
        erl(d106[c]["rows"]["real/main"]) / erl(d106[c]["rows"]["one/main"])
        for c in bs.HELD_OUT
    ]
    assert (f"eight blocks reach {min(one):.3f} to {max(one):.3f} at τ = 4 (main: {min(main):.3f} to "
            f"{max(main):.3f})") in option  # fmt: skip
    z = d["zone"]["rows"]
    zm = json.loads(ZONE_RECORD.read_text())["result"]["rows"]["main"]
    zg = [z["trim+dup"]["cube"]["tol4"]["erl_merge_penalized"] / x["cube"]["tol4"]["erl_merge_penalized"] - 1
          for x in (z["trim"], zm)]  # fmt: skip
    assert (f"falls from {z['trim']['zone']['duplicated_share']:.3f} with the trim to "
            f"{z['trim+dup']['zone']['duplicated_share']:.3f} (main: {zm['zone']['duplicated_share']:.3f})") in option  # fmt: skip
    assert (
        f"ERLpen rises {pct(zg[0])} at τ = 4 over the trim, and {pct(zg[1])} over main"
        in option
    )


def test_the_other_scrolls_section_is_finding_109s_record():
    import afv_generator_seam_confirmation as sc

    d = json.loads((ROOT / "reports/afv_generator_seam_confirmation.json").read_text())
    assert d["verdict"] == sc.verdict(d["cubes"])
    t = flat()
    assert f"(2026-11-10, `{d['verdict']['decision']}`)" in t
    option = t.split("## On other scrolls (finding 109)", 1)[1].split("## Option: bundle", 1)[0]  # fmt: skip
    assert f"verdict is `{d['verdict']['decision']}`" in option
    assert "It is not in the body above." in option
    big = [c for c in sc.CUBES if d["cubes"][c]["block"] == 256]
    small = [c for c in sc.CUBES if d["cubes"][c]["block"] == 128]
    assert (len(big), len(small)) == (4, 6)
    assert sorted(c[:2] for c in sc.CUBES).count("s1") == 3
    med = statistics.median

    def line(cubes: list[str], arm: str) -> str:
        R = [d["cubes"][c]["rows"] for c in cubes]
        g4 = [sc.gain(r, "main", arm, "tol4") for r in R]
        g2 = [sc.gain(r, "main", arm, "tol2") for r in R]
        assert all(x > 0 for x in g4 + g2)
        m = [sum(r[f"real/{v}"]["tol2"]["merges"] for r in R) for v in ("main", arm)]
        dup = [med(r[f"real/{v}"]["duplicated_share"] for r in R) for v in ("main", arm)]  # fmt: skip
        return (f"up on {len(R)} of {len(R)}, by a median {pct(med(g4))} at τ = 4 ({pct(min(g4))} to {pct(max(g4))}) "
                f"and {pct(med(g2))} at τ = 2; merges at τ = 2 {m[0]} → {m[1]}; the median written-twice share "
                f"{dup[0]:.3f} → {dup[1]:.3f}")  # fmt: skip

    trim, both = option.split("for the trim alone:**", 1)[1].split(
        "both changes over main:**"
    )
    for part, arm in ((trim, "trim"), (both, "trim+dup")):
        assert f"**The four cubes in blocks of 256:** merge-penalized ERL {line(big, arm)}" in part, arm  # fmt: skip
        assert f"**All ten:** {line(list(sc.CUBES), arm)}" in part, arm
    R = [d["cubes"][c]["rows"] for c in sc.CUBES]
    over = [sc.gain(r, "trim", "trim+dup", "tol4") for r in R]
    assert f"Over the trim alone, up on {sum(x > 0 for x in over)} of 10 at τ = 4, by a median {pct(med(over))}" in both  # fmt: skip

    def frac(r: dict, v: str) -> float:
        return r[f"real/{v}"]["tol4"]["erl_merge_penalized"] / r["one/main"]["tol4"]["erl_merge_penalized"]  # fmt: skip

    f = {v: [frac(r, v) for r in R] for v in ("main", "trim+dup")}
    assert (f"eight blocks reach {min(f['trim+dup']):.3f} to {max(f['trim+dup']):.3f} of the same cube's "
            f"merge-penalized ERL at τ = 4 (main: {min(f['main']):.3f} to {max(f['main']):.3f})") in both  # fmt: skip
    loss = {
        v: [100 * (1 - r[f"real/{v}"]["tol4"]["coverage"] / r["real/main"]["tol4"]["coverage"]) for r in R]
        for v in ("trim", "trim+dup")
    }  # fmt: skip
    assert all(x > 0 for xs in loss.values() for x in xs)
    a, b = loss["trim"], loss["trim+dup"]
    assert (f"Coverage at τ = 4 falls on every cube: by a median {med(a):.1f}% with the trim ({min(a):.1f}% to "
            f"{max(a):.1f}%), and {med(b):.1f}% with both changes ({min(b):.1f}% to {max(b):.1f}%)") in option  # fmt: skip
    lost = {v: sum(r[f"real/{v}"]["crossings"]["lost"] for r in R) for v in sc.VARIANTS}
    n = sum(sum(r["real/main"]["crossings"].values()) for r in R)
    assert (f"Of {n} face crossings, {lost['trim']} are lost with the trim and {lost['trim+dup']} with both, against "
            f"{lost['main']} on main") in option  # fmt: skip
    unseen = sorted(
        sc.gain(d["cubes"][c]["rows"], "main", "trim+dup", "tol4")
        for c in sc.BASE_MODEL_UNSEEN
    )
    assert len(sc.CUBES) - len(unseen) == 7
    assert "The three that are not rose " + ", ".join(pct(x) for x in unseen[:2]) + f" and {pct(unseen[2])}" in option  # fmt: skip
    worst = min(sc.CUBES, key=lambda c: frac(d["cubes"][c]["rows"], "trim+dup"))
    w = d["cubes"][worst]["rows"]
    assert (f"`{worst}` stays at {frac(w, 'trim+dup'):.3f} of its one-block ERL with both changes "
            f"(main: {frac(w, 'main'):.3f})") in option  # fmt: skip
    assert {d["cubes"][c]["block"] for c in sc.CUBES} == {128, 256}
    assert "No cube ran at villa's default block size of 512." in option
    body = t.split("## On other scrolls (finding 109)", 1)[0]
    assert "One hand tracing per cube, and eight cubes, all Scroll 3." in body
    assert "- [ ] I personally verified" in body and "- [x]" not in t


# --- review of #593: this draft and the prize draft record the same posting --------------------------------------

PRIZE = ROOT / "docs/PRIZE_FILING_2026-11_DRAFT.md"


def _finding(document: str, report: str) -> str:
    """The finding number a document links to the named report, the same in every link."""
    numbers = set(
        re.findall(rf"\[finding (\d+)\]\(\.\./reports/{re.escape(report)}\)", document)
    )
    assert len(numbers) == 1, (report, numbers)
    return numbers.pop()


def test_the_prize_draft_records_the_same_posting_as_this_draft():
    """This draft's header names the villa PR the trim was posted as, its date and what was posted: the trim alone,
    with the Scroll 1 and 5 figures of the confirmation finding, and without the cross-block finding's change. The
    prize draft's entry for that PR and its seam-trim item state the same, and each link opens the PR it names."""
    text, prize = DRAFT.read_text(), PRIZE.read_text()
    posted = re.search(
        r"\*\*POSTED (\d{4}-\d\d-\d\d) as \[villa #(\d+)\]\(https://github\.com/ScrollPrize/villa/pull/(\d+)\)\*\*",
        text,
    )
    assert posted, "this draft names no posted PR"
    day, number, linked = posted.groups()
    assert linked == number
    confirmation = _finding(text, "afv_generator_seam_confirmation.md")
    cross_block = _finding(text, "afv_generator_cross_block_duplicates.md")
    assert _finding(prize, "afv_generator_seam_confirmation.md") == confirmation
    assert _finding(prize, "afv_generator_cross_block_duplicates.md") == cross_block
    assert (
        f"trim alone (finding {cross_block}'s change not bundled), with finding {confirmation}'s Scroll 1 and 5 "
        "figures added to the proof"
    ) in flat()
    prize_flat = " ".join(prize.split())
    assert f"**Open, posted {day}," in prize
    assert (
        f"* [villa #{number}](https://github.com/ScrollPrize/villa/pull/{number}): "
        in prize
    )
    assert (
        f"**Posted {day} as villa #{number}** (above), on the owner's decision: the trim alone, with finding "
        f"{confirmation}'s Scroll 1 and 5 figures."
    ) in prize_flat
