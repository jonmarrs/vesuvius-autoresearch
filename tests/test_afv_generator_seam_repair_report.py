"""reports/afv_generator_seam_repair.md (finding 140): every figure from reports/afv_generator_seam_repair.json, the
record the runner's verdict step wrote once, and the registration's predictions."""

from __future__ import annotations

import importlib.util
import json
import statistics
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "afv_generator_seam_repair", ROOT / "scripts/afv_generator_seam_repair.py"
)
assert _spec and _spec.loader
sr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sr)

RECORD = ROOT / "reports/afv_generator_seam_repair.json"
REPORT = ROOT / "reports/afv_generator_seam_repair.md"
REGISTRATION = ROOT / "docs/preregistration/2026-11-27_afv_generator_seam_repair.md"
ARMS = ("main", "trim", "repaired")


def flat(path: Path = REPORT) -> str:
    return " ".join(path.read_text().split())


def record() -> dict:
    return json.loads(RECORD.read_text())


def pct(x: float) -> str:
    return f"{100 * x:+.1f}%".replace("-", "−")


def gain(rows, arm, base, tol="tol4") -> float:
    return (
        rows[arm][tol]["erl_merge_penalized"] / rows[base][tol]["erl_merge_penalized"]
        - 1
    )


def cube_line(cube: str, r: dict) -> str:
    rows = r["rows"]
    e = " | ".join(str(rows[a]["tol4"]["erl_merge_penalized"]) for a in ARMS)
    merges = " → ".join(str(rows[a]["tol2"]["merges"]) for a in ARMS)
    dup = " → ".join(f"{rows[a]['duplicated_share']:.3f}" for a in ARMS)
    lost = " → ".join(str(rows[a]["crossings"]["lost"]) for a in ARMS)
    cov = rows["repaired"]["tol4"]["coverage"] / rows["main"]["tol4"]["coverage"] - 1
    return (f"| `{cube}` | {r['block']} | {e} | {pct(gain(rows, 'repaired', 'main'))} | "
            f"{pct(gain(rows, 'repaired', 'main', 'tol2'))} | {pct(gain(rows, 'repaired', 'trim'))} | {merges} | "
            f"{dup} | {lost} | {pct(cov)} |")  # fmt: skip


def totals(cubes: dict) -> dict:
    R = [c["rows"] for c in cubes.values()]
    med = statistics.median

    def by(f):
        return " | ".join(f(a) for a in ARMS)

    return {
        "crossings": by(lambda a: " / ".join(str(sum(r[a]["crossings"][k] for r in R)) for k in ("whole", "broken", "lost"))),  # noqa: E501
        "merges2": by(lambda a: str(sum(r[a]["tol2"]["merges"] for r in R))),
        "merges4": by(lambda a: str(sum(r[a]["tol4"]["merges"] for r in R))),
        "dup": by(lambda a: f"{med(r[a]['duplicated_share'] for r in R):.3f}"),
        "written": by(lambda a: f"{sum(r[a]['written'] for r in R):,}"),
        "length": by(lambda a: f"{round(sum(r[a]['length'] for r in R)):,}"),
        "cov4": by(lambda a: f"{med(r[a]['tol4']['coverage'] for r in R):.4f}"),
        "cov2": by(lambda a: f"{med(r[a]['tol2']['coverage'] for r in R):.4f}"),
        "prec4": by(lambda a: f"{med(r[a]['tol4']['precision'] for r in R):.4f}"),
        "splits4": by(lambda a: f"{sum(r[a]['tol4']['splits'] for r in R):,}"),
    }  # fmt: skip


TOTAL_LABELS = {
    "crossings": "face crossings whole / broken / lost",
    "merges2": "merges, τ = 2, summed",
    "merges4": "merges, τ = 4, summed",
    "dup": "written length beside a same-family copy, median",
    "written": "fibers written, summed",
    "length": "written length, voxels, summed",
    "cov4": "coverage, τ = 4, median",
    "cov2": "coverage, τ = 2, median",
    "prec4": "precision, τ = 4, median",
    "splits4": "splits, τ = 4, summed",
}


def spread(cubes: dict, arm: str, base: str, tol: str) -> str:
    g = [gain(c["rows"], arm, base, tol) for c in cubes.values()]
    return f"{pct(statistics.median(g))} ({pct(min(g))} to {pct(max(g))})"


def kept_share(cubes: dict) -> list[float]:
    out = []
    for c in cubes.values():
        r = c["rows"]
        main, trim, rep = (r[a]["tol4"]["erl_merge_penalized"] for a in ARMS)
        out.append((rep - main) / (trim - main))
    return out


def predictions(d: dict) -> list[tuple[str, str, bool]]:
    s3, all18 = d["scroll3"], {**d["cubes"]["scroll3"], **d["cubes"]["confirm"]}
    up18 = sum(gain(c["rows"], "repaired", "main") > 0 for c in all18.values())
    cov = {a: statistics.median(c["rows"][a]["tol4"]["coverage"] / c["rows"]["main"]["tol4"]["coverage"] - 1
                                for c in all18.values()) for a in ("trim", "repaired")}  # fmt: skip
    return [
        ("P1", f"{s3['up_tol4']} of 8, median {pct(s3['median_gain_tol4'])}",
         s3["up_tol4"] >= 7 and s3["median_gain_tol4"] >= 0.08),
        ("P2", f"{s3['lost_crossings']['repaired']}", s3["lost_crossings"]["repaired"] <= 190),
        ("P3", f"{s3['duplicated_share_median']['repaired']:.3f}", s3["duplicated_share_median"]["repaired"] <= 0.15),
        ("P4", f"{up18} of 18", up18 >= 15),
        ("P5", f"{pct(cov['repaired'])} against the trim's {pct(cov['trim'])}", cov["repaired"] > cov["trim"]),
    ]  # fmt: skip


def test_the_verdict_is_the_registered_rule_applied_to_the_record():
    d, t = record(), flat()
    assert d["problems"] == [] and d["missing"] == []
    assert d["verdict"] == sr.verdict(d["scroll3"]) == "REPAIR_KEEPS_THE_GAIN"
    assert d["scroll3"] == sr.summary(d["cubes"]["scroll3"])
    assert d["confirm"] == sr.summary(d["cubes"]["confirm"])
    assert set(d["cubes"]["scroll3"]) == set(sr.SETS["scroll3"][0])
    assert set(d["cubes"]["confirm"]) == set(sr.SETS["confirm"][0])
    assert f"**Decision `{d['verdict']}`.**" in t
    for s in d["cubes"].values():
        for r in s.values():
            assert r["reproduced"] and r["problems"] == []
            assert r["sha256"]["repaired_stitch"].startswith("62eddc21")
            assert r["sha256"]["old_first"].startswith("c9ab1700")
            assert r["sha256"]["old_zone"].startswith("362b78b1")
    assert "sha256 `62eddc21…`" in t


def test_the_per_cube_tables_are_the_record():
    d, t = record()["cubes"], flat()
    for s in ("scroll3", "confirm"):
        for c, r in d[s].items():
            assert cube_line(c, r) in t, c


def test_the_totals_are_the_record():
    d, t = record()["cubes"], flat()
    for s, head in (
        ("scroll3", "**Over the eight Scroll-3 cubes**"),
        ("confirm", "**Over the ten Scroll-1 and -5 cubes**"),
    ):  # noqa: E501
        part = t.split(head, 1)[1].split("**", 1)[0]
        for key, value in totals(d[s]).items():
            assert f"| {TOTAL_LABELS[key]} | {value} |" in part, (s, key)


def test_the_gain_spreads_and_kept_share_are_the_record():
    d, t = record()["cubes"], flat()
    for s, n in (("scroll3", 8), ("confirm", 10)):
        line = (f"| {n} | {spread(d[s], 'trim', 'main', 'tol4')} | {spread(d[s], 'repaired', 'main', 'tol4')} | "
                f"{spread(d[s], 'repaired', 'main', 'tol2')} | {spread(d[s], 'repaired', 'trim', 'tol4')} | "
                f"{statistics.median(kept_share(d[s])):.2f} |")  # fmt: skip
        assert line in t, s


def test_what_it_shows_is_the_record():
    d, t = record(), flat()
    s3, cf = d["cubes"]["scroll3"], d["cubes"]["confirm"]
    all18 = {**s3, **cf}

    def lost(cubes, arm):
        return sum(c["rows"][arm]["crossings"]["lost"] for c in cubes.values())

    extra = [lost(s, "trim") - lost(s, "main") for s in (s3, cf)]
    assert f"lost {extra[0]} more face crossings than main on Scroll 3" in t
    assert f"and {extra[1]} more on Scrolls 1 and 5" in t
    rep = [lost(s, "repaired") - lost(s, "main") for s in (s3, cf)]
    assert f"The repair loses {rep[0]} and {rep[1]} more." in t
    per = [
        c["rows"]["repaired"]["crossings"]["lost"]
        - c["rows"]["main"]["crossings"]["lost"]
        for c in all18.values()
    ]
    assert max(per) == 3 and sum(p < 0 for p in per) == 3 and min(per) == -1
    assert "at most 3 crossings more than main, and 1 fewer on three cubes" in t
    whole = {
        a: sum(c["rows"][a]["crossings"]["whole"] for c in s3.values()) for a in ARMS
    }
    assert (
        f"{whole['repaired']} of 1,304 on Scroll 3 (main {whole['main']}, trim {whole['trim']})"
        in t
    )
    for s in (s3, cf):
        w = {
            a: sum(c["rows"][a]["crossings"]["whole"] for c in s.values()) for a in ARMS
        }
        assert w["repaired"] == max(w.values())
    cov = {a: [c["rows"][a]["tol4"]["coverage"] / c["rows"]["main"]["tol4"]["coverage"] - 1 for c in all18.values()]
           for a in ("trim", "repaired")}  # fmt: skip
    assert (
        0.006 < max(abs(x) for x in cov["repaired"]) < 0.007
        and "to within 0.7% on all eighteen cubes" in t
    )
    assert f"(median {pct(statistics.median(cov['repaired']))})" in t
    assert all(x < 0 for x in cov["trim"])
    assert (
        f"below main on all eighteen (median {pct(statistics.median(cov['trim']))})"
        in t
    )
    below = [
        sum(gain(c["rows"], "repaired", "trim") < 0 for c in s.values())
        for s in (s3, cf)
    ]
    assert f"below the trim on {below[0]} of 8 and {below[1]} of 10 cubes" in t
    sp = {a: sum(c["rows"][a]["tol4"]["splits"] for c in s3.values()) for a in ARMS}
    assert f"({sp['main']:,} → {sp['repaired']:,})" in t
    assert (
        0.2 < 1 - sp["repaired"] / sp["main"] < 0.3
        and 0.45 < 1 - sp["trim"] / sp["main"] < 0.55
    )
    merges = {a: sum(c["rows"][a]["tol2"]["merges"] for c in s3.values()) for a in ARMS}
    assert (
        f"({merges['repaired']} against {merges['main']} at τ = 2 on Scroll 3; the trim had {merges['trim']})"
        in t
    )


def test_the_strategy_paragraph_is_the_record():
    d = record()
    t = (
        flat(ROOT / "docs/RESEARCH_STRATEGY.md")
        .split("[Finding 140]", 1)[1]
        .split("- [Finding", 1)[0]
    )
    s3, cf = d["scroll3"], d["confirm"]
    assert (
        f"rose over main on {s3['up_tol4']} of 8 cubes, by a median {pct(s3['median_gain_tol4'])}"
        in t
    )
    assert (
        f"(the posted trim: {pct(statistics.median(gain(c['rows'], 'trim', 'main') for c in d['cubes']['scroll3'].values()))})"
        in t
    )  # noqa: E501
    assert (
        f"with {s3['lost_crossings']['repaired']} face crossings lost against main's {s3['lost_crossings']['main']}"
        in t
    )  # noqa: E501
    assert f"(the posted trim: {s3['lost_crossings']['trim']})" in t
    assert f"`{d['verdict']}`" in t
    assert (
        f"the gain was {cf['up_tol4']} of 10, median {pct(cf['median_gain_tol4'])}" in t
    )
    kept = [
        statistics.median(kept_share(d["cubes"][s])) for s in ("scroll3", "confirm")
    ]
    assert f"a median {kept[0]:.2f} and {kept[1]:.2f} of the trim's gain" in t
    assert (
        f"(written-twice share {s3['duplicated_share_median']['repaired']:.3f} on Scroll 3"
        in t
    )


def test_the_predictions_table_is_the_registration_applied_to_the_record():
    reg, t = flat(REGISTRATION), flat()
    for claim in ("up on at least 7, median gain at least +8%", "at most 190 with the repair",
                  "at most 0.15 (main 0.246, trim 0.104)", "up over main on at least 15",
                  "falls less with the repair than with the trim"):  # fmt: skip
        assert claim in reg, claim
    for name, measured, held in predictions(record()):
        assert f"| {name} " in t
        assert f"| {measured} | {'yes' if held else 'no'} |" in t, name
    assert [held for *_, held in predictions(record())] == [
        True,
        True,
        False,
        True,
        True,
    ]


def test_the_zone_addendum_is_its_record():
    z = json.loads((ROOT / "reports/afv_generator_seam_repair_zone.json").read_text())
    f107 = json.loads((ROOT / "reports/afv_generator_default_zone.json").read_text())[
        "result"
    ]
    t = flat().split("## Addendum 1", 1)[1]
    assert (
        z["reproduced"]
        and z["problems"] == []
        and (z["finding"], z["addendum"]) == (140, 1)
    )
    for v in ("main", "patched"):
        assert z["rows"][v] == f107["rows"][v]
    assert (
        z["sha256"]["context"] == f107["context_sha256"]
        and f"sha256 `{z['sha256']['context'][:8]}…`" in t
    )
    assert z["sha256"]["repaired_stitch"].startswith("62eddc21")
    R = [z["rows"][v] for v in ("main", "patched", "repaired")]

    def line(label, f):
        return f"| {label} | " + " | ".join(f(r) for r in R) + " |"

    for label, f in (
        ("zone: fibers written", lambda r: f"{r['zone']['written']:,}"),
        ("zone: written length, voxels", lambda r: f"{round(r['zone']['length']):,}"),
        (
            "zone: written length beside a same-family copy",
            lambda r: f"{r['zone']['duplicated_share']:.3f}",
        ),
        ("cube: fibers written inside", lambda r: f"{r['cube']['written_inside']:,}"),
        (
            "cube: written length beside a same-family copy",
            lambda r: f"{r['cube']['duplicated_share']:.3f}",
        ),
        (
            "cube: ERLpen, τ = 4",
            lambda r: str(r["cube"]["tol4"]["erl_merge_penalized"]),
        ),
        (
            "cube: ERLpen, τ = 2",
            lambda r: str(r["cube"]["tol2"]["erl_merge_penalized"]),
        ),
        ("cube: merges, τ = 4", lambda r: str(r["cube"]["tol4"]["merges"])),
        ("cube: merges, τ = 2", lambda r: str(r["cube"]["tol2"]["merges"])),
        ("cube: coverage, τ = 4", lambda r: f"{r['cube']['tol4']['coverage']:.4f}"),
        ("cube: coverage, τ = 2", lambda r: f"{r['cube']['tol2']['coverage']:.4f}"),
    ):
        assert line(label, f) in t, label
    m, p, q = (r["cube"] for r in R)

    def g(a, tol):
        return pct(a[tol]["erl_merge_penalized"] / m[tol]["erl_merge_penalized"] - 1)

    def cov(a):
        return pct(a["tol4"]["coverage"] / m["tol4"]["coverage"] - 1)

    assert (
        f"by {g(q, 'tol4')} at τ = 4 and {g(q, 'tol2')} at τ = 2 (the trim: {g(p, 'tol4')} and {g(p, 'tol2')})"
        in t
    )
    assert (
        f"coverage at τ = 4 {cov(q)} (the trim: {cov(p)})" in t
        and q["tol2"]["merges"] == m["tol2"]["merges"]
    )
    zm, zp, zq = (r["zone"]["duplicated_share"] for r in R)
    assert (
        f"removes {(zm - zq) / (zm - zp):.2f} of the written-twice length the trim removes"
        in t
    )


def test_the_strategy_paragraph_states_the_zone_addendum():
    z = json.loads((ROOT / "reports/afv_generator_seam_repair_zone.json").read_text())[
        "rows"
    ]
    t = (
        flat(ROOT / "docs/RESEARCH_STRATEGY.md")
        .split("[Finding 140]", 1)[1]
        .split("- [Finding", 1)[0]
    )
    m, p, q = (z[v] for v in ("main", "patched", "repaired"))

    def g(a):
        return pct(
            a["cube"]["tol4"]["erl_merge_penalized"]
            / m["cube"]["tol4"]["erl_merge_penalized"]
            - 1
        )

    assert f"rose {g(q)} (the trim: {g(p)})" in t
    assert (f"fell from {m['zone']['duplicated_share']:.3f} to {q['zone']['duplicated_share']:.3f} "
            f"(the trim: {p['zone']['duplicated_share']:.3f})") in t  # fmt: skip


# Addendum 2: main and the repair again, with villa #2434 in both arms.

AFTER = ROOT / "reports/afv_generator_seam_repair_after_2434.json"
ZONE = ROOT / "reports/afv_generator_seam_repair_zone.json"
PAIR = ("main", "repaired")


def after() -> dict:
    return json.loads(AFTER.read_text())


def addendum2() -> str:
    return flat().split("## Addendum 2", 1)[1]


def body_figures(cubes: dict, zone: dict) -> dict[str, str]:
    """Each figure villa #2711's body quotes for main and the repair, from one record's cubes and zone rows."""
    s3, cf = cubes["scroll3"], cubes["confirm"]
    big = {c: r for c, r in cf.items() if r["size"] == 512}
    med = statistics.median

    def g(cs, tol="tol4"):
        return [gain(r["rows"], "repaired", "main", tol) for r in cs.values()]

    def spread_up(cs, tol):
        x = g(cs, tol)
        return f"{pct(med(x))} ({pct(min(x))} to {pct(max(x))}), up on {sum(v > 0 for v in x)} of {len(x)}"

    def arrow(f):
        return " → ".join(f(a) for a in PAIR)

    def total(cs, f):
        return arrow(lambda a: f"{sum(f(r['rows'][a]) for r in cs.values()):,}")

    def cov(cs):
        return [r["rows"]["repaired"]["tol4"]["coverage"] / r["rows"]["main"]["tol4"]["coverage"] - 1
                for r in cs.values()]  # fmt: skip

    zc = {a: zone[a]["cube"] for a in PAIR}
    lost = [r["rows"]["repaired"]["crossings"]["lost"] - r["rows"]["main"]["crossings"]["lost"]
            for s in (s3, cf) for r in s.values()]  # fmt: skip
    return {
        "zone: written-twice share": arrow(lambda a: f"{zone[a]['zone']['duplicated_share']:.3f}"),
        "zone: fibers written": arrow(lambda a: f"{zone[a]['zone']['written']:,}"),
        "zone's cube: ERLpen gain, τ = 4 and τ = 2": " and ".join(
            pct(zc["repaired"][t]["erl_merge_penalized"] / zc["main"][t]["erl_merge_penalized"] - 1)
            for t in ("tol4", "tol2")),
        "zone's cube: merges, τ = 2": arrow(lambda a: str(zc[a]["tol2"]["merges"])),
        "zone's cube: coverage, τ = 4": pct(zc["repaired"]["tol4"]["coverage"] / zc["main"]["tol4"]["coverage"] - 1),
        "Scroll 3: ERLpen gain, τ = 4": spread_up(s3, "tol4"),
        "Scroll 3: ERLpen gain, τ = 2": spread_up(s3, "tol2"),
        "Scroll 3: merges, τ = 2, summed": total(s3, lambda r: r["tol2"]["merges"]),
        "Scroll 3: written-twice share, median": arrow(
            lambda a: f"{med(r['rows'][a]['duplicated_share'] for r in s3.values()):.3f}"),
        "Scroll 3: face crossings whole / broken / lost": arrow(lambda a: " / ".join(
            str(sum(r["rows"][a]["crossings"][k] for r in s3.values())) for k in ("whole", "broken", "lost"))),
        "Scroll 3: coverage, τ = 4, median": arrow(
            lambda a: f"{med(r['rows'][a]['tol4']['coverage'] for r in s3.values()):.4f}"),
        "Scroll 3: fibers written, summed": total(s3, lambda r: r["written"]),
        "Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 4": spread_up(big, "tol4"),
        "Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 2, median": pct(med(g(big, "tol2"))),
        "Scrolls 1 and 5, the four 512³ cubes: merges, τ = 2, summed": total(big, lambda r: r["tol2"]["merges"]),
        "Scrolls 1 and 5, the four 512³ cubes: written-twice share, median": arrow(
            lambda a: f"{med(r['rows'][a]['duplicated_share'] for r in big.values()):.3f}"),
        "Scrolls 1 and 5, all ten: ERLpen gain, τ = 4": spread_up(cf, "tol4"),
        "Scrolls 1 and 5, all ten: ERLpen gain, τ = 2, median": pct(med(g(cf, "tol2"))),
        "Scrolls 1 and 5, all ten: merges, τ = 2, summed": total(cf, lambda r: r["tol2"]["merges"]),
        "Scrolls 1 and 5, all ten: face crossings lost": total(cf, lambda r: r["crossings"]["lost"]),
        "Scrolls 1 and 5, all ten: coverage, τ = 4, largest change": f"{100 * max(abs(v) for v in cov(cf)):.1f}%",
        "all eighteen: most crossings lost beyond main's, per cube": str(max(lost)),
    }  # fmt: skip


def figure_pairs() -> list[tuple[str, str, str]]:
    f140 = record()["cubes"]
    zone = json.loads(ZONE.read_text())["rows"]
    d = after()
    old, new = body_figures(f140, zone), body_figures(d["cubes"], d["zone"])
    return [(k, old[k], new[k]) for k in old]


def changed_cubes() -> dict[str, dict[str, tuple]]:
    f140, d = record()["cubes"], after()["cubes"]
    return {c: {a: (f140[s][c]["rows"][a], r["rows"][a]) for a in PAIR}
            for s in d for c, r in d[s].items()
            if any(f140[s][c]["rows"][a] != r["rows"][a] for a in PAIR)}  # fmt: skip


def test_addendum_2_verdict_is_the_registered_rule_applied_to_its_record():
    d, f140, t = after(), record(), addendum2()
    assert (d["finding"], d["addendum"]) == (140, 2)
    assert d["problems"] == [] and d["missing"] == []
    assert d["verdict"] == sr.verdict2434(d["scroll3"]) == "GAIN_HOLDS_AFTER_2434"
    for s in ("scroll3", "confirm"):
        assert set(d["cubes"][s]) == set(sr.SETS[s][0])
        assert d[s] == sr.summary2434(d["cubes"][s], f140["cubes"][s])
    assert d["lines"] == {"up": sr.UP_LINE, "keep_median": sr.KEEP_MEDIAN, "lose_median": sr.LOSE_MEDIAN,
                          "lost_margin": sr.LOST_MARGIN} == {"up": 7, "keep_median": 0.06, "lose_median": 0.03,
                                                             "lost_margin": 18}  # fmt: skip
    package = {"repaired_stitch": sr.REPAIRED_HEAD_SHA256, **sr.PACKAGE_2434_SHA256}
    assert d["sha256"] == {"patch_2434": sr.PATCH_2434_SHA256, **package}
    for s in d["cubes"].values():
        for r in s.values():
            assert r["addendum"] == 2 and r["sha256"] == package
    for short in (
        sr.PATCH_2434_SHA256,
        sr.REPAIRED_HEAD_SHA256,
        *sr.PACKAGE_2434_SHA256.values(),
    ):
        assert f"`{short[:8]}…`" in t
    s3 = d["scroll3"]
    assert f"**Decision `{d['verdict']}`.**" in t
    assert (f"ERLpen at τ = 4 rose over main on {s3['up_tol4']} of 8 cubes, by a median {pct(s3['median_gain_tol4'])}, "
            f"and {s3['lost_crossings']['repaired']} crossings were lost against main's {s3['lost_crossings']['main']} "
            f"(the line: {s3['lost_crossings']['main'] + sr.LOST_MARGIN})") in t  # fmt: skip


def test_addendum_2_gate_cube_reproduced_finding_140s_rows():
    t = addendum2()
    rows = record()["cubes"]["scroll3"][sr.GATE_CUBE]["rows"]
    erl = ", ".join(str(rows[a]["tol4"]["erl_merge_penalized"]) for a in ARMS)
    assert f"(`{sr.GATE_CUBE}`) ran again as finding 140 ran it" in t
    assert f"ERLpen at τ = 4 {erl.rsplit(', ', 1)[0]} and {erl.rsplit(', ', 1)[1]}" in t


def test_addendum_2_changed_cubes_are_the_two_records():
    t, changed = addendum2(), changed_cubes()
    assert (
        len(changed) == 4 and f"#2434 changed {len(changed)} of the eighteen cubes" in t
    )
    biggest = max(abs(new["tol4"]["erl_merge_penalized"] / old["tol4"]["erl_merge_penalized"] - 1)
                  for arms in changed.values() for old, new in arms.values())  # fmt: skip
    assert 0.0033 < biggest < 0.0035 and "none by more than 0.34%" in t
    assert all(
        old["crossings"] == new["crossings"]
        for arms in changed.values()
        for old, new in arms.values()
    )
    assert "No face crossing changed on any cube." in t
    for c, arms in changed.items():
        cells = []
        for a in PAIR:
            old, new = arms[a]
            change = (
                new["tol4"]["erl_merge_penalized"] / old["tol4"]["erl_merge_penalized"]
                - 1
            )
            cells += [f"{old['tol4']['erl_merge_penalized']} → {new['tol4']['erl_merge_penalized']} "
                      f"({100 * change:+.2f}%)".replace("-", "−"), f"{old['written']} → {new['written']}"]  # fmt: skip
        g = [gain({a: arms[a][i] for a in PAIR}, "repaired", "main") for i in (0, 1)]
        assert (
            f"| `{c}` | " + " | ".join(cells) + f" | {pct(g[0])} → {pct(g[1])} |" in t
        ), c


def test_addendum_2_figure_table_is_both_records():
    t, pairs = addendum2(), figure_pairs()
    for label, old, new in pairs:
        assert (
            f"| {label} | {old} | {new} | {'same' if old == new else 'moved'} |" in t
        ), label
    moved = sum(old != new for _, old, new in pairs)
    assert (
        moved == 6
        and f"Of the {len(pairs)} figures, {len(pairs) - moved} are the same" in t
    )
    # The prose on the six that moved, from the records.
    f140, d = record()["cubes"], after()
    zone140 = json.loads(ZONE.read_text())["rows"]
    big = [c for c, r in d["cubes"]["confirm"].items() if r["size"] == 512]

    def summed(s, f, cubes=None):
        return {a: sum(f(d["cubes"][s][c]["rows"][a]) - f(f140[s][c]["rows"][a]) for c in (cubes or d["cubes"][s]))
                for a in PAIR}  # fmt: skip

    assert summed("scroll3", lambda r: r["written"]) == {"main": 1, "repaired": 1}
    assert summed("confirm", lambda r: r["tol2"]["merges"], big) == {
        "main": 1,
        "repaired": 1,
    }
    assert summed("confirm", lambda r: r["tol2"]["merges"]) == {
        "main": 1,
        "repaired": 1,
    }
    assert all(
        d["zone"][a]["zone"]["written"] - zone140[a]["zone"]["written"] == 4
        for a in PAIR
    )
    for a in PAIR:
        cov = [statistics.median(x["cubes"]["scroll3"][c]["rows"][a]["tol4"]["coverage"]
                                 for c in d["cubes"]["scroll3"]) for x in ({"cubes": f140}, d)]  # fmt: skip
        assert round(cov[1] - cov[0], 5) == 0.00025
    assert "median coverage at τ = 4 rose by 0.00025 in each arm" in t
    top = "s1_08994_02494_03494_512"
    g = [
        gain(x[top]["rows"], "repaired", "main")
        for x in (f140["confirm"], d["cubes"]["confirm"])
    ]
    assert f"(`{top}`: {100 * g[0]:+.2f}% → {100 * g[1]:+.2f}%)" in t
    shifts = [abs(gain(r["rows"], "repaired", "main") - gain(f140[s][c]["rows"], "repaired", "main"))
              for s in d["cubes"] for c, r in d["cubes"][s].items()]  # fmt: skip
    assert 0.0003 < max(shifts) < 0.0004
    assert (
        "moved by under 0.04 percentage points" in t
        and "or by under 0.0004 in a share or a gain" in t
    )


def test_addendum_2_predictions_table_is_the_registration_applied_to_the_record():
    reg, t, d = flat(REGISTRATION), addendum2(), after()
    for claim in ("1. `GAIN_HOLDS_AFTER_2434`. Moderate to high confidence",
                  "lies within 2 percentage points of finding 140's +9.0%",
                  "by under 2% at the median over the eight Scroll-3 cubes",
                  "the written-twice share with the repaired trim is at most 0.09"):  # fmt: skip
        assert claim in reg, claim
    s3, f140 = d["scroll3"], record()["scroll3"]
    main_moves = [d["cubes"]["scroll3"][c]["rows"]["main"]["tol4"]["erl_merge_penalized"]
                  / record()["cubes"]["scroll3"][c]["rows"]["main"]["tol4"]["erl_merge_penalized"] - 1
                  for c in d["cubes"]["scroll3"]]  # fmt: skip
    zone_dup = d["zone"]["repaired"]["zone"]["duplicated_share"]
    rows = [
        ("P1", f"`{d['verdict']}`", d["verdict"] == "GAIN_HOLDS_AFTER_2434"),
        ("P2", f"{pct(s3['median_gain_tol4'])} (finding 140: {pct(f140['median_gain_tol4'])})",
         abs(s3["median_gain_tol4"] - f140["median_gain_tol4"]) <= 0.02),
        ("P3", f"{pct(s3['main_change_from_2434_tol4_median'])}; {sum(m == 0 for m in main_moves)} of 8 unchanged, "
               f"the largest {100 * max(main_moves, key=abs):+.2f}%",
         abs(s3["main_change_from_2434_tol4_median"]) < 0.02),
        ("P4", f"{zone_dup:.3f}", zone_dup <= 0.09),
    ]  # fmt: skip
    for name, measured, held in rows:
        assert f"| {name} " in t
        assert f"| {measured} | {'yes' if held else 'no'} |" in t, name
    assert all(held for *_, held in rows)


def test_the_strategy_paragraph_states_addendum_2():
    d = after()
    t = (
        flat(ROOT / "docs/RESEARCH_STRATEGY.md")
        .split("[Finding 140]", 1)[1]
        .split("- [Finding", 1)[0]
    )
    pairs = figure_pairs()
    assert f"`{d['verdict']}`" in t
    assert (
        f"#2434 changed {len(changed_cubes())} of the eighteen cubes, none by more than 0.34%"
        in t
    )
    assert (
        f"{len(pairs) - sum(o != n for _, o, n in pairs)} of the {len(pairs)} figures"
        in t
    )
    assert (
        f"(written-twice share {d['zone']['repaired']['zone']['duplicated_share']:.3f} on the zone)"
        in t
    )


CHECKED = ROOT / "reports/afv_generator_seam_outcome_check.json"
THREE = ("main", "repaired", "checked")
CUT = ("repaired", "checked")


def checked_record() -> dict:
    return json.loads(CHECKED.read_text())


def addendum3() -> str:
    return flat().split("## Addendum 3", 1)[1]


def a3_median_gain(d: dict, s: str, arm: str = "checked") -> float:
    """The median gain at τ = 4 over a set's cubes, unrounded. The record keeps it to four places, and rounding that
    again to one place can differ from rounding the gain once (Scrolls 1 and 5: 0.057459 → 0.0575 → +5.8%)."""
    return statistics.median(
        gain(r["rows"], arm, "main") for r in d["cubes"][s].values()
    )


def a3_runs(d: dict) -> dict[str, dict]:
    """The nineteen runs: the eighteen cubes and the zone."""
    return {
        **{c: r for s in d["cubes"].values() for c, r in s.items()},
        "zone": d["zone"],
    }


def a3_cube_line(cube: str, r: dict) -> str:
    rows, unc, check = r["rows"], r["uncovered"], r["check"]
    erl = [str(rows["main"]["tol4"]["erl_merge_penalized"])] + [
        f"{rows[a]['tol4']['erl_merge_penalized']} ({pct(gain(rows, a, 'main'))})"
        for a in CUT
    ]
    dup = " / ".join(f"{rows[a]['duplicated_share']:.3f}" for a in THREE)
    lost = " / ".join(str(rows[a]["crossings"]["lost"]) for a in THREE)
    rounds = ", ".join(map(str, check["failed_by_round"])) + (
        "" if check["kept"] else " (main stands)"
    )
    return (f"| `{cube}` | {' | '.join(erl)} | {unc['repaired']['uncovered']} / {unc['checked']['uncovered']} | "
            f"{rounds} | {dup} | {lost} | {r['seconds']['main']:.1f} / {r['seconds']['checked']:.1f} |")  # fmt: skip


def a3_uncovered_line(label: str, runs: list[dict]) -> str:
    """main's fibers that no single fiber of #2711's head covers to within 3 voxels, over a set of runs."""
    u = [r["uncovered"]["repaired"] for r in runs]
    length = sum(x["uncovered_length"] for x in u)
    main_length = sum(r["rows"]["main"]["length"] if "length" in r["rows"]["main"] else r["rows"]["main"]["zone"]["length"]
                      for r in runs)  # fmt: skip
    off = " / ".join(
        str(sum(x["off"][k] for x in u)) for k in ("<=4", "<=6", "<=10", ">10", "none")
    )
    return (f"| {label} | {sum(x['fibers'] for x in u):,} | {sum(x['uncovered'] for x in u)} | "
            f"{sum(x['uncovered'] > 0 for x in u)} of {len(u)} | {100 * length / main_length:.1f}% | {off} | "
            f"{sum(r['uncovered']['checked']['uncovered'] for r in runs)} |")  # fmt: skip


def a3_figures(d: dict) -> dict[str, tuple[str, str, str]]:
    """Each figure villa #2711's body quotes, for main, #2711's head and the checked trim ("—" where it is a gain)."""
    s3, cf = d["cubes"]["scroll3"], d["cubes"]["confirm"]
    big = {c: r for c, r in cf.items() if r["size"] == 512}
    zc = {a: d["zone"]["rows"][a]["cube"] for a in THREE}
    zw = {a: d["zone"]["rows"][a]["zone"] for a in THREE}
    med = statistics.median

    def three(f):
        return tuple(f(a) for a in THREE)

    def gains(f):
        return ("—", *(f(a) for a in CUT))

    def spread_up(cs, tol):
        def one(a):
            x = [gain(r["rows"], a, "main", tol) for r in cs.values()]
            return f"{pct(med(x))} ({pct(min(x))} to {pct(max(x))}), up on {sum(v > 0 for v in x)} of {len(x)}"

        return gains(one)

    def med_gain(cs, tol):
        return gains(
            lambda a: pct(med(gain(r["rows"], a, "main", tol) for r in cs.values()))
        )

    def total(cs, f):
        return three(lambda a: f"{sum(f(r['rows'][a]) for r in cs.values()):,}")

    def median_of(cs, f, form):
        return three(lambda a: format(med(f(r["rows"][a]) for r in cs.values()), form))

    def zgain(a, t):
        return pct(gain(zc, a, "main", t))

    def cov(cs, a):
        return [
            r["rows"][a]["tol4"]["coverage"] / r["rows"]["main"]["tol4"]["coverage"] - 1
            for r in cs.values()
        ]

    def beyond(a):
        return [r["rows"][a]["crossings"]["lost"] - r["rows"]["main"]["crossings"]["lost"]
                for s in (s3, cf) for r in s.values()]  # fmt: skip

    four, ten = "Scrolls 1 and 5, the four 512³ cubes", "Scrolls 1 and 5, all ten"
    return {
        "zone: written-twice share": three(lambda a: f"{zw[a]['duplicated_share']:.3f}"),
        "zone: fibers written": three(lambda a: f"{zw[a]['written']:,}"),
        "zone's cube: ERLpen gain, τ = 4 and τ = 2": gains(lambda a: f"{zgain(a, 'tol4')} and {zgain(a, 'tol2')}"),
        "zone's cube: merges, τ = 2": three(lambda a: str(zc[a]["tol2"]["merges"])),
        "zone's cube: coverage, τ = 4": gains(lambda a: pct(zc[a]["tol4"]["coverage"] / zc["main"]["tol4"]["coverage"] - 1)),
        "Scroll 3: ERLpen gain, τ = 4": spread_up(s3, "tol4"),
        "Scroll 3: ERLpen gain, τ = 2": spread_up(s3, "tol2"),
        "Scroll 3: merges, τ = 2, summed": total(s3, lambda r: r["tol2"]["merges"]),
        "Scroll 3: written-twice share, median": median_of(s3, lambda r: r["duplicated_share"], ".3f"),
        "Scroll 3: face crossings whole / broken / lost": three(lambda a: " / ".join(
            str(sum(r["rows"][a]["crossings"][k] for r in s3.values())) for k in ("whole", "broken", "lost"))),
        "Scroll 3: coverage, τ = 4, median": median_of(s3, lambda r: r["tol4"]["coverage"], ".4f"),
        "Scroll 3: fibers written, summed": total(s3, lambda r: r["written"]),
        f"{four}: ERLpen gain, τ = 4": spread_up(big, "tol4"),
        f"{four}: ERLpen gain, τ = 2, median": med_gain(big, "tol2"),
        f"{four}: merges, τ = 2, summed": total(big, lambda r: r["tol2"]["merges"]),
        f"{four}: written-twice share, median": median_of(big, lambda r: r["duplicated_share"], ".3f"),
        f"{ten}: ERLpen gain, τ = 4": spread_up(cf, "tol4"),
        f"{ten}: ERLpen gain, τ = 2, median": med_gain(cf, "tol2"),
        f"{ten}: merges, τ = 2, summed": total(cf, lambda r: r["tol2"]["merges"]),
        f"{ten}: face crossings lost": total(cf, lambda r: r["crossings"]["lost"]),
        f"{ten}: coverage, τ = 4, largest change": gains(lambda a: f"{100 * max(abs(v) for v in cov(cf, a)):.1f}%"),
        "all eighteen: most crossings lost beyond main's, per cube": gains(lambda a: str(max(beyond(a)))),
    }  # fmt: skip


def a3_predictions(d: dict) -> list[tuple[str, str, bool]]:
    runs = a3_runs(d)
    cubes = {c: r for c, r in runs.items() if c != "zone"}
    s3 = d["scroll3"]
    ratio = statistics.median(
        r["seconds"]["checked"] / r["seconds"]["main"] for r in cubes.values()
    )
    kept = sum(r["check"]["kept"] for r in cubes.values())
    return [
        ("P1", f"{d['uncovered_with_checked_anywhere']} on the eighteen cubes and the zone",
         d["uncovered_with_checked_anywhere"] == 0),
        ("P2", f"{s3['cubes_with_uncovered']['repaired']} of 8 ({s3['uncovered_main_fibers']['repaired']} fibers)",
         s3["cubes_with_uncovered"]["repaired"] >= 6),
        ("P3", f"{kept} of 18", kept >= 16),
        ("P4", f"`{d['verdict']}`, {pct(a3_median_gain(d, 'scroll3'))}",
         d["verdict"] == "CHECKED_PARTLY" and 0.03 <= s3["median_gain_tol4"] <= s3["repaired_median_gain_tol4"]),
        ("P5", f"{s3['duplicated_share_median']['checked']:.3f}",
         s3["duplicated_share_median"]["repaired"] <= s3["duplicated_share_median"]["checked"]
         <= s3["duplicated_share_median"]["main"]),
        ("P6", f"{ratio:.2f}×", ratio <= 2),
    ]  # fmt: skip


def test_addendum_3_verdict_is_the_registered_rule_applied_to_its_record():
    d, t = checked_record(), addendum3()
    assert (d["finding"], d["addendum"]) == (140, 3)
    assert d["problems"] == [] and d["missing"] == []
    runs = a3_runs(d)
    anywhere = sum(r["uncovered"]["checked"]["uncovered"] for r in runs.values())
    assert d["uncovered_with_checked_anywhere"] == anywhere == 0
    assert (
        d["verdict"]
        == sr.verdict_checked(d["scroll3"], anywhere)
        == "CHECKED_KEEPS_THE_GAIN"
    )
    for s in ("scroll3", "confirm"):
        assert set(d["cubes"][s]) == set(sr.SETS[s][0])
        assert d[s] == sr.summary_checked(d["cubes"][s])
    assert d["lines"] == {
        "up": 7,
        "keep_median": 0.06,
        "lose_median": 0.03,
        "lost_margin": 18,
        "cover_radius": 3.0,
    }
    package = {"repaired_stitch": sr.REPAIRED_HEAD_SHA256, "checked_stitch": sr.CHECKED_STITCH_SHA256,
               **sr.PACKAGE_2434_SHA256}  # fmt: skip
    assert d["sha256"] == {"patch_2434": sr.PATCH_2434_SHA256, **package}
    for s in d["cubes"].values():
        for r in s.values():
            assert r["addendum"] == 3 and r["reproduced"] and r["sha256"] == package
    assert all(r["check"]["main_identical"] for r in runs.values())
    for short in (sr.CHECKED_STITCH_SHA256, sr.REPAIRED_HEAD_SHA256):
        assert f"`{short[:8]}…`" in t
    s3 = d["scroll3"]
    assert f"**Decision `{d['verdict']}`.**" in t
    assert (f"ERLpen at τ = 4 rose over main on {s3['up_tol4']} of 8 cubes, by a median {pct(a3_median_gain(d, 'scroll3'))} "
            f"(the line: +6%), and {s3['lost_crossings']['checked']} crossings were lost against main's "
            f"{s3['lost_crossings']['main']} (the line: {s3['lost_crossings']['main'] + sr.LOST_MARGIN})") in t  # fmt: skip
    m = a3_median_gain(d, "scroll3")
    assert round(m, 4) == s3["median_gain_tol4"]
    assert f"cleared the +6% line by {100 * (m - 0.06):.2f} percentage points" in t
    assert f"(+{100 * m:.2f}%)" in t


def test_addendum_3_gates_are_addendum_2s_rows():
    """main's and the head's rows are addendum 2's on every cube and on the zone, so only the trim differs."""
    d, a2 = checked_record(), after()
    for s, cubes in d["cubes"].items():
        for c, r in cubes.items():
            assert all(r["rows"][a] == a2["cubes"][s][c]["rows"][a] for a in PAIR), c
    assert all(d["zone"]["rows"][a] == a2["zone"][a] for a in PAIR)
    t = addendum3()
    assert "main and #2711's head each reproduced addendum 2's row exactly" in t


def test_addendum_3_per_cube_table_is_the_record():
    d, t = checked_record(), addendum3()
    for s in d["cubes"].values():
        for c, r in s.items():
            assert a3_cube_line(c, r) in t, c
    z = d["zone"]
    assert f"the zone took {', '.join(map(str, z['check']['failed_by_round']))}" in t
    assert (
        f"{z['seconds']['checked']:.1f} s against main's {z['seconds']['main']:.1f} s"
        in t
    )


def test_addendum_3_uncovered_table_is_the_record():
    d, t = checked_record(), addendum3()
    s3, cf = list(d["cubes"]["scroll3"].values()), list(d["cubes"]["confirm"].values())
    for label, runs in (
        ("Scroll 3", s3),
        ("Scrolls 1 and 5", cf),
        ("the zone", [d["zone"]]),
    ):
        assert a3_uncovered_line(label, runs) in t, label
    off = [sum(r["uncovered"]["repaired"]["off"][">10"] + r["uncovered"]["repaired"]["off"]["none"] for r in s3),
           sum(r["uncovered"]["repaired"]["uncovered"] for r in s3)]  # fmt: skip
    assert off == [179, 319] and "179 of Scroll 3's 319" in t


def test_addendum_3_figure_table_is_the_record_and_addendum_2s():
    d, t = checked_record(), addendum3()
    mine = a3_figures(d)
    a2 = after()
    theirs = body_figures(a2["cubes"], a2["zone"])
    assert set(mine) == set(theirs)
    for label, (m, h, c) in mine.items():
        # The head's column is addendum 2's figure: its rows are addendum 2's.
        assert (h if m == "—" else f"{m} → {h}") == theirs[label], label
        assert f"| {label} | {m} | {h} | {c} |" in t, label


def test_addendum_3_what_it_shows_is_the_record():
    d, t = checked_record(), addendum3()
    runs = a3_runs(d)
    cubes = {c: r for c, r in runs.items() if c != "zone"}
    first = {c: r["check"]["failed_by_round"][0] for c, r in runs.items()}
    assert all(
        first[c] == r["uncovered"]["repaired"]["uncovered"] for c, r in runs.items()
    )
    assert (min(first[c] for c in cubes), max(first[c] for c in cubes)) == (10, 57)
    assert "on all nineteen runs (10 to 57 a cube, 150 on the zone)" in t
    rounds = sorted(r["check"]["rounds"] for r in cubes.values())
    assert rounds.count(2) == 17 and rounds.count(3) == 1
    fewer, more, up = [], [], []
    for s in ("scroll3", "confirm"):
        cs = d["cubes"][s]
        kept = [
            gain(r["rows"], "checked", "main") / gain(r["rows"], "repaired", "main")
            for r in cs.values()
        ]
        assert (f"{statistics.median(kept):.2f} of the head's gain ({min(kept):.2f} to {max(kept):.2f})".replace("-", "−")
                in t), s  # fmt: skip
        lost = [
            r["rows"]["checked"]["crossings"]["lost"]
            - r["rows"]["main"]["crossings"]["lost"]
            for r in cs.values()
        ]
        fewer.append(f"{sum(x < 0 for x in lost)} of {len(cs)}")
        more.append(sum(x > 0 for x in lost))
        up.append(f"{sum(r['rows']['checked']['tol4']['coverage'] > r['rows']['main']['tol4']['coverage'] for r in cs.values())}"
                  f" of {len(cs)}")  # fmt: skip
    assert (
        more == [0, 0]
        and fewer == ["8 of 8", "5 of 10"]
        and up == ["8 of 8", "10 of 10"]
    )
    assert (f"lost fewer crossings than main on {fewer[0]} Scroll-3 cubes and on {fewer[1]} on Scrolls 1 and 5 "
            "(as many on the other five), and more on none") in t  # fmt: skip
    assert f"coverage at τ = 4 rose over main's on {up[0]} and on {up[1]}" in t
    ratio = [r["seconds"]["checked"] / r["seconds"]["main"] for r in cubes.values()]
    assert (f"{statistics.median(ratio):.2f} times main's at the median ({min(ratio):.2f} to {max(ratio):.2f})"
            in t)  # fmt: skip
    worst = min(
        d["cubes"]["confirm"],
        key=lambda c: gain(d["cubes"]["confirm"][c]["rows"], "checked", "main"),
    )
    assert worst == "s5_16997_03497_03997_256" and f"`{worst}`" in t


def test_addendum_3_predictions_table_is_the_registration_applied_to_the_record():
    reg, t, d = flat(REGISTRATION), addendum3(), checked_record()
    for claim in ("1. With `checked`, no fiber main writes is uncovered anywhere. High confidence",
                  "at least one fiber main writes is uncovered on at least 6 of the 8 Scroll-3 cubes",
                  "3. The trims stand on at least 16 of the 18 cubes",
                  "4. `CHECKED_PARTLY`, with the median gain at tolerance 4 on Scroll 3 between +3% and `repaired`'s +9.0%",
                  "lies between `repaired`'s 0.176 and main's 0.246",
                  "6. `checked` takes at most twice `main`'s time at the median over the eighteen cubes"):  # fmt: skip
        assert claim in reg, claim
    rows = a3_predictions(d)
    for name, measured, held in rows:
        assert f"| {name} " in t
        assert f"| {measured} | {'yes' if held else 'no'} |" in t, name
    assert [name for name, _m, held in rows if not held] == ["P4"]


def test_the_strategy_paragraph_states_addendum_3():
    d = checked_record()
    t = (
        flat(ROOT / "docs/RESEARCH_STRATEGY.md")
        .split("[Finding 140]", 1)[1]
        .split("- [Finding", 1)[0]
    )
    s3 = d["scroll3"]
    assert f"`{d['verdict']}`" in t
    assert (f"median {pct(a3_median_gain(d, 'scroll3'))} on Scroll 3 (the head: "
            f"{pct(a3_median_gain(d, 'scroll3', 'repaired'))})") in t  # fmt: skip
    assert (f"#2711's head leaves {s3['uncovered_main_fibers']['repaired']} of main's fibers on Scroll 3 uncovered"
            in t)  # fmt: skip


def test_addendum_3_prose_figures_are_the_record():
    d, t = checked_record(), addendum3()
    head_more = [sum(r["rows"]["repaired"]["crossings"]["lost"] > r["rows"]["main"]["crossings"]["lost"]
                     for r in d["cubes"][s].values()) for s in ("scroll3", "confirm")]  # fmt: skip
    assert (
        f"The head lost more than main on {head_more[0]} of 8 and on {head_more[1]} of 10."
        in t
    )
    broken = {
        a: sum(
            r["rows"][a]["crossings"]["broken"] for r in d["cubes"]["scroll3"].values()
        )
        for a in THREE
    }
    assert (f"broke {broken['checked']} crossings against the head's {broken['repaired']} and main's "
            f"{broken['main']}") in t  # fmt: skip
    assert (
        f"(median {pct(d['scroll3']['coverage_tol4_median_change']['repaired'])} on Scroll 3)"
        in t
    )
    z = d["zone"]["seconds"]
    assert f"and {z['checked'] / z['main']:.2f} times on the zone" in t
    cf = d["confirm"]
    m = a3_median_gain(d, "confirm")
    assert round(m, 4) == cf["median_gain_tol4"]
    assert (m < 0.06 and f"the median was {pct(m)}, under the line, and one cube "
            f"of ten fell" in t and cf["up_tol4"] == 9)  # fmt: skip


JOINS = ROOT / "reports/afv_generator_seam_joins.json"
A4 = ("main", "checked", "joins")
A4_CUT = ("checked", "joins")


def joins_record() -> dict:
    return json.loads(JOINS.read_text())


def addendum4() -> str:
    return flat().split("## Addendum 4", 1)[1]


def a4_runs(d: dict) -> dict[str, dict]:
    """The nineteen runs: the eighteen cubes and the zone."""
    return {
        **{c: r for s in d["cubes"].values() for c, r in s.items()},
        "zone": d["zone"],
    }


def a4_cube_line(cube: str, r: dict) -> str:
    rows, kept, check = r["rows"], r["kept"], r["check"]["joins"]
    erl = [str(rows["main"]["tol4"]["erl_merge_penalized"])] + [
        f"{rows[a]['tol4']['erl_merge_penalized']} ({pct(gain(rows, a, 'main'))})"
        for a in A4_CUT
    ]
    dup = " / ".join(f"{rows[a]['duplicated_share']:.3f}" for a in A4)
    lost = " / ".join(str(rows[a]["crossings"]["lost"]) for a in A4)
    rounds = ", ".join(map(str, check["failed_by_round"])) + (
        "" if check["kept"] else " (main stands)"
    )
    return (f"| `{cube}` | {' | '.join(erl)} | {kept['checked']['absorbed']} / {kept['joins']['not_kept']} | "
            f"{rounds} | {dup} | {lost} | {r['seconds']['main']:.1f} / {r['seconds']['joins']:.1f} |")  # fmt: skip


def a4_figures(
    d: dict, arms: tuple[str, str, str] = A4
) -> dict[str, tuple[str, str, str]]:
    """Each figure villa #2711's body quotes, for main and two trims: by default the checked trim and the joins-only
    trim."""
    s3, cf = d["cubes"]["scroll3"], d["cubes"]["confirm"]
    big = {c: r for c, r in cf.items() if r["size"] == 512}
    zc = {a: d["zone"]["rows"][a]["cube"] for a in arms}
    zw = {a: d["zone"]["rows"][a]["zone"] for a in arms}
    med = statistics.median

    def three(f):
        return tuple(f(a) for a in arms)

    def gains(f):
        return ("—", *(f(a) for a in arms[1:]))

    def spread_up(cs, tol):
        def one(a):
            x = [gain(r["rows"], a, "main", tol) for r in cs.values()]
            return f"{pct(med(x))} ({pct(min(x))} to {pct(max(x))}), up on {sum(v > 0 for v in x)} of {len(x)}"

        return gains(one)

    def med_gain(cs, tol):
        return gains(
            lambda a: pct(med(gain(r["rows"], a, "main", tol) for r in cs.values()))
        )

    def total(cs, f):
        return three(lambda a: f"{sum(f(r['rows'][a]) for r in cs.values()):,}")

    def median_of(cs, f, form):
        return three(lambda a: format(med(f(r["rows"][a]) for r in cs.values()), form))

    def zgain(a, t):
        return pct(gain(zc, a, "main", t))

    def cov(cs, a):
        return [
            r["rows"][a]["tol4"]["coverage"] / r["rows"]["main"]["tol4"]["coverage"] - 1
            for r in cs.values()
        ]

    def beyond(a):
        return [
            r["rows"][a]["crossings"]["lost"] - r["rows"]["main"]["crossings"]["lost"]
            for s in (s3, cf)
            for r in s.values()
        ]

    four, ten = "Scrolls 1 and 5, the four 512³ cubes", "Scrolls 1 and 5, all ten"
    return {
        "zone: written-twice share": three(lambda a: f"{zw[a]['duplicated_share']:.3f}"),
        "zone: fibers written": three(lambda a: f"{zw[a]['written']:,}"),
        "zone's cube: ERLpen gain, τ = 4 and τ = 2": gains(lambda a: f"{zgain(a, 'tol4')} and {zgain(a, 'tol2')}"),
        "zone's cube: merges, τ = 2": three(lambda a: str(zc[a]["tol2"]["merges"])),
        "zone's cube: coverage, τ = 4": gains(lambda a: pct(zc[a]["tol4"]["coverage"] / zc["main"]["tol4"]["coverage"] - 1)),
        "Scroll 3: ERLpen gain, τ = 4": spread_up(s3, "tol4"),
        "Scroll 3: ERLpen gain, τ = 2": spread_up(s3, "tol2"),
        "Scroll 3: merges, τ = 2, summed": total(s3, lambda r: r["tol2"]["merges"]),
        "Scroll 3: written-twice share, median": median_of(s3, lambda r: r["duplicated_share"], ".3f"),
        "Scroll 3: face crossings whole / broken / lost": three(lambda a: " / ".join(
            str(sum(r["rows"][a]["crossings"][k] for r in s3.values())) for k in ("whole", "broken", "lost"))),
        "Scroll 3: coverage, τ = 4, median": median_of(s3, lambda r: r["tol4"]["coverage"], ".4f"),
        "Scroll 3: fibers written, summed": total(s3, lambda r: r["written"]),
        f"{four}: ERLpen gain, τ = 4": spread_up(big, "tol4"),
        f"{four}: ERLpen gain, τ = 2, median": med_gain(big, "tol2"),
        f"{four}: merges, τ = 2, summed": total(big, lambda r: r["tol2"]["merges"]),
        f"{four}: written-twice share, median": median_of(big, lambda r: r["duplicated_share"], ".3f"),
        f"{ten}: ERLpen gain, τ = 4": spread_up(cf, "tol4"),
        f"{ten}: ERLpen gain, τ = 2, median": med_gain(cf, "tol2"),
        f"{ten}: merges, τ = 2, summed": total(cf, lambda r: r["tol2"]["merges"]),
        f"{ten}: face crossings lost": total(cf, lambda r: r["crossings"]["lost"]),
        f"{ten}: coverage, τ = 4, largest change": gains(lambda a: f"{100 * max(abs(v) for v in cov(cf, a)):.1f}%"),
        "all eighteen: most crossings lost beyond main's, per cube": gains(lambda a: str(max(beyond(a)))),
    }  # fmt: skip


def a4_absorbed_by_checked(d: dict) -> int:
    return sum(r["kept"]["checked"]["absorbed"] for r in a4_runs(d).values())


def a4_predictions(d: dict) -> list[tuple[str, str, bool]]:
    runs = a4_runs(d)
    cubes = {c: r for c, r in runs.items() if c != "zone"}
    s3 = d["scroll3"]
    ratio = statistics.median(
        r["seconds"]["joins"] / r["seconds"]["main"] for r in cubes.values()
    )
    with_absorbed = sum(r["kept"]["checked"]["absorbed"] > 0 for r in cubes.values())
    zone_absorbed = runs["zone"]["kept"]["checked"]["absorbed"] > 0
    return [
        ("P1", f"{d['not_kept_with_joins_anywhere']} on the eighteen cubes and the zone",
         d["not_kept_with_joins_anywhere"] == 0),
        ("P2", f"{with_absorbed} of 18 cubes{' and the zone' if zone_absorbed else ''} ({a4_absorbed_by_checked(d)} fibers)",
         with_absorbed + zone_absorbed >= 1),
        ("P3", f"`{d['verdict']}`, {pct(statistics.median(gain(r['rows'], 'joins', 'main') for r in d['cubes']['scroll3'].values()))}",
         d["verdict"] == "JOINS_PARTLY" and 0.03 <= s3["median_gain_tol4"] <= s3["checked_median_gain_tol4"]),
        ("P4", f"{ratio:.2f}×", ratio <= 2),
    ]  # fmt: skip


def test_addendum_4_verdict_is_the_registered_rule_applied_to_its_record():
    d, t = joins_record(), addendum4()
    assert (d["finding"], d["addendum"]) == (140, 4)
    assert d["problems"] == [] and d["missing"] == []
    runs = a4_runs(d)
    anywhere = sum(r["kept"]["joins"]["not_kept"] for r in runs.values())
    assert d["not_kept_with_joins_anywhere"] == anywhere == 0
    assert all(
        r["kept"]["joins"]["lost"] == r["kept"]["joins"]["absorbed"] == 0
        for r in runs.values()
    )
    assert d["verdict"] == sr.verdict_joins(d["scroll3"], anywhere) == "JOINS_PARTLY"
    for s in ("scroll3", "confirm"):
        assert set(d["cubes"][s]) == set(sr.SETS[s][0])
        assert d[s] == sr.summary_joins(d["cubes"][s])
    assert d["lines"] == {"up": 7, "keep_median": 0.06, "lose_median": 0.03, "lost_margin": 18,
                          "cover_radius": 3.0, "apart": 16.0}  # fmt: skip
    package = {"checked_stitch": sr.CHECKED_STITCH_SHA256, "joins_stitch": sr.JOINS_STITCH_SHA256,
               **sr.PACKAGE_2434_SHA256}  # fmt: skip
    assert d["sha256"] == {"patch_2434": sr.PATCH_2434_SHA256, **package}
    for s in d["cubes"].values():
        for r in s.values():
            assert r["addendum"] == 4 and r["reproduced"] and r["sha256"] == package
    assert all(r["check"][a]["main_identical"] for r in runs.values() for a in A4_CUT)
    for short in (sr.CHECKED_STITCH_SHA256, sr.JOINS_STITCH_SHA256):
        assert f"`{short[:8]}…`" in t
    s3 = d["scroll3"]
    m = statistics.median(
        gain(r["rows"], "joins", "main") for r in d["cubes"]["scroll3"].values()
    )
    assert round(m, 4) == s3["median_gain_tol4"]
    assert f"**Decision `{d['verdict']}`.**" in t
    assert (f"ERLpen at τ = 4 rose over main on {s3['up_tol4']} of 8 cubes, by a median {pct(m)} (the line for "
            f"keeping the gain: +6%; for losing it: +3%), and {s3['lost_crossings']['joins']} crossings were lost "
            f"against main's {s3['lost_crossings']['main']} (the line: {s3['lost_crossings']['main'] + sr.LOST_MARGIN})"
            ) in t  # fmt: skip


def test_addendum_4_gates_are_addendum_3s_rows():
    """main's and the checked trim's rows are addendum 3's on every cube and on the zone, so only the trim differs."""
    d, a3 = joins_record(), checked_record()
    for s, cubes in d["cubes"].items():
        for c, r in cubes.items():
            assert all(
                r["rows"][a] == a3["cubes"][s][c]["rows"][a]
                for a in ("main", "checked")
            ), c
    assert all(
        d["zone"]["rows"][a] == a3["zone"]["rows"][a] for a in ("main", "checked")
    )
    assert (
        "main and the checked trim each reproduced addendum 3's row exactly"
        in addendum4()
    )


def test_addendum_4_per_cube_table_is_the_record():
    d, t = joins_record(), addendum4()
    for s in d["cubes"].values():
        for c, r in s.items():
            assert a4_cube_line(c, r) in t, c
    z = d["zone"]
    assert (f"the joins-only trim's failing fibers went {', '.join(map(str, z['check']['joins']['failed_by_round']))} "
            f"over three rounds (the checked trim's: {', '.join(map(str, z['check']['checked']['failed_by_round']))})"
            ) in t  # fmt: skip
    assert (f"the checked trim absorbed {z['kept']['checked']['absorbed']} of main's "
            f"{z['kept']['checked']['fibers']:,} fibers and the joins-only trim none") in t  # fmt: skip
    assert (
        z["kept"]["joins"]["not_kept"] == 0
        and len(z["check"]["joins"]["failed_by_round"]) == 3
    )
    assert (
        f"ran {z['seconds']['joins']:.1f} s against main's {z['seconds']['main']:.1f} s"
        in t
    )


def test_addendum_4_figure_table_is_the_record_and_addendum_3s():
    d, t = joins_record(), addendum4()
    mine = a4_figures(d)
    theirs = a3_figures(checked_record())
    assert set(mine) == set(theirs)
    for label, (m, c, j) in mine.items():
        # The checked trim's column is addendum 3's figure: its rows are addendum 3's.
        assert (m, c) == (theirs[label][0], theirs[label][2]), label
        assert f"| {label} | {m} | {c} | {j} |" in t, label


def test_addendum_4_review_rounds_table_is_the_three_records():
    d, t = joins_record(), addendum4()
    a2, a3 = after(), checked_record()
    s3 = "scroll3"

    def spread(cubes, arm):
        x = [gain(r["rows"], arm, "main") for r in cubes.values()]
        return f"{pct(statistics.median(x))} ({pct(min(x))} to {pct(max(x))})"

    def dup(cubes, arm):
        return f"{statistics.median(r['rows'][arm]['duplicated_share'] for r in cubes.values()):.3f}"

    def lost(cubes, arm):
        return sum(r["rows"][arm]["crossings"]["lost"] for r in cubes.values())

    head, checked, joins = a2["cubes"][s3], d["cubes"][s3], d["cubes"][s3]
    main = lost(joins, "main")
    assert (
        main == lost(head, "main") == 172
        and dup(joins, "main") == dup(head, "main") == "0.246"
    )
    uncovered = a3["scroll3"]["uncovered_main_fibers"]["repaired"]
    absorbed = d["scroll3"]["not_kept"]["checked"]["absorbed"]
    assert (a3["scroll3"]["uncovered_main_fibers"]["checked"], d["scroll3"]["not_kept"]["joins"]) == (
        0, {"lost": 0, "absorbed": 0})  # fmt: skip
    for line in (
        f"| #2711's head `8a7f76803` (addendum 2) | {spread(head, 'repaired')} | {lost(head, 'repaired')} | "
        f"{dup(head, 'repaired')} | {uncovered} uncovered |",
        f"| checked, `c8c642293` (addendum 3) | {spread(checked, 'checked')} | {lost(checked, 'checked')} | "
        f"{dup(checked, 'checked')} | 0 uncovered; {absorbed} absorbed |",
        f"| joins only, `a18fa07c1` (this addendum) | {spread(joins, 'joins')} | {lost(joins, 'joins')} | "
        f"{dup(joins, 'joins')} | 0 lost or absorbed |",
    ):
        assert line in t, line
    assert f"(main: {main})" in t and f"(main: {dup(joins, 'main')})" in t


def test_addendum_4_what_it_shows_is_the_record():
    d, t = joins_record(), addendum4()
    runs = a4_runs(d)
    cubes = {c: r for c, r in runs.items() if c != "zone"}
    first = {
        a: [r["check"][a]["failed_by_round"][0] for r in cubes.values()] for a in A4_CUT
    }
    zf = {a: runs["zone"]["check"][a]["failed_by_round"][0] for a in A4_CUT}
    assert (f"({min(first['joins'])} to {max(first['joins'])} a cube against {min(first['checked'])} to "
            f"{max(first['checked'])}, and {zf['joins']} on the zone against {zf['checked']})") in t  # fmt: skip
    rounds = {c: r["check"]["joins"]["rounds"] for c, r in cubes.items()}
    assert (
        sorted(rounds.values()).count(2) == 17
        and rounds["s1_02494_01494_03994_512"] == 3
    )
    assert runs["zone"]["check"]["joins"]["rounds"] == 3 and all(
        r["check"]["joins"]["kept"] for r in runs.values()
    )
    s3, cf = d["cubes"]["scroll3"], d["cubes"]["confirm"]
    kept = [
        gain(r["rows"], "joins", "main") / gain(r["rows"], "checked", "main")
        for r in s3.values()
    ]
    assert (
        f"keeps a median {statistics.median(kept):.2f} of the checked trim's gain on Scroll 3 ({min(kept):.2f} to {max(kept):.2f})"
        in t
    )
    cm = {
        a: pct(statistics.median(gain(r["rows"], a, "main") for r in cf.values()))
        for a in A4_CUT
    }
    fell = sorted(
        gain(r["rows"], "joins", "main")
        for r in cf.values()
        if gain(r["rows"], "joins", "main") < 0
    )
    assert (f"On Scrolls 1 and 5 its median is {cm['joins']} against the checked trim's {cm['checked']}, and two cubes "
            f"fell ({pct(fell[1])} and {pct(fell[0])})") in t  # fmt: skip
    worst = min(cf, key=lambda c: gain(cf[c]["rows"], "checked", "main"))
    assert worst == "s5_16997_03497_03997_256"
    assert (
        f"on `{worst}`, where the checked trim fell, it rose ({pct(gain(cf[worst]['rows'], 'joins', 'main'))})"
        in t
    )
    dup = d["scroll3"]["duplicated_share_median"]
    assert (f"Its written-twice share on Scroll 3 (median {dup['joins']:.3f}) is nearer main's ({dup['main']:.3f}) than "
            f"the checked trim's ({dup['checked']:.3f})") in t  # fmt: skip
    per = [r["kept"]["checked"]["absorbed"] for r in s3.values()]
    assert (f"It absorbed {d['scroll3']['not_kept']['checked']['absorbed']} of main's fibers on Scroll 3 ({min(per)} to "
            f"{max(per)} a cube), {d['confirm']['not_kept']['checked']['absorbed']} on Scrolls 1 and 5 (every cube) and "
            f"{runs['zone']['kept']['checked']['absorbed']} on the zone") in t  # fmt: skip
    assert d["confirm"]["cubes_with_absorbed"]["checked"] == 10
    m = d["scroll3"]["merges_tol2"]
    assert (f"merges at τ = 2 were {m['main']} for main, {m['checked']} for the checked trim and {m['joins']} for the "
            "joins-only trim") in t  # fmt: skip
    same = all(
        r["rows"]["joins"]["crossings"]["lost"]
        == r["rows"]["checked"]["crossings"]["lost"]
        for r in cubes.values()
    )
    assert (
        same
        and "On every one of the eighteen cubes the joins-only trim lost as many crossings as the checked trim"
        in t
    )
    fewer, more, up = [], [], []
    for cs in (s3, cf):
        diff = [
            r["rows"]["joins"]["crossings"]["lost"]
            - r["rows"]["main"]["crossings"]["lost"]
            for r in cs.values()
        ]
        fewer.append(f"{sum(x < 0 for x in diff)} of {len(cs)}")
        more.append(sum(x > 0 for x in diff))
        up.append(
            f"{sum(r['rows']['joins']['tol4']['coverage'] > r['rows']['main']['tol4']['coverage'] for r in cs.values())} of {len(cs)}"
        )
    assert more == [0, 0]
    assert (
        f"fewer than main on {fewer[0]} Scroll-3 cubes and on {fewer[1]} on Scrolls 1 and 5, and more on none"
        in t
    )
    assert f"rose over main's on {up[0]} and on {up[1]}" in t
    ratio = [r["seconds"]["joins"] / r["seconds"]["main"] for r in cubes.values()]
    vs = statistics.median(
        r["seconds"]["joins"] / r["seconds"]["checked"] for r in cubes.values()
    )
    z = runs["zone"]["seconds"]
    assert (f"took {statistics.median(ratio):.2f} times main's time at the median ({min(ratio):.2f} to "
            f"{max(ratio):.2f}) over the eighteen cubes, {vs:.2f} times the checked trim's, and "
            f"{z['joins'] / z['main']:.2f} times main's on the zone") in t  # fmt: skip
    assert (
        f"Whether the checked trim's {a4_absorbed_by_checked(d)} absorptions were losses is not measured"
        in t
    )


def test_addendum_4_predictions_table_is_the_registration_applied_to_the_record():
    reg, t, d = flat(REGISTRATION), addendum4(), joins_record()
    for claim in ("1. With `joins`, no fiber main writes is lost or absorbed anywhere. High confidence.",
                  "2. With `checked`, at least one fiber main writes is absorbed on at least one of the eighteen "
                  "cubes or the zone",
                  "3. `JOINS_PARTLY`, with the median gain at tolerance 4 on Scroll 3 between +3% and `checked`'s +6.3%",
                  "4. `joins` takes at most twice `main`'s time at the median over the eighteen cubes"):  # fmt: skip
        assert claim in reg, claim
    rows = a4_predictions(d)
    for name, measured, held in rows:
        assert f"| {measured} | {'yes' if held else 'no'} |" in t, name
    assert all(held for _n, _m, held in rows)


def test_the_strategy_paragraph_states_addendum_4():
    d = joins_record()
    t = (
        flat(ROOT / "docs/RESEARCH_STRATEGY.md")
        .split("[Finding 140]", 1)[1]
        .split("- [Finding", 1)[0]
    )
    s3, cf = d["cubes"]["scroll3"], d["cubes"]["confirm"]

    def m(cs, arm):
        return pct(statistics.median(gain(r["rows"], arm, "main") for r in cs.values()))

    assert f"`{d['verdict']}`" in t
    assert (f"ERLpen at τ = 4 rose on {d['scroll3']['up_tol4']} of 8 Scroll-3 cubes by a median {m(s3, 'joins')} "
            f"(checked: {m(s3, 'checked')}), with the checked trim's {d['scroll3']['lost_crossings']['joins']} "
            f"crossings lost; on Scrolls 1 and 5, {m(cf, 'joins')} ({d['confirm']['up_tol4']} of 10 up)") in t  # fmt: skip
    assert (
        d["scroll3"]["lost_crossings"]["joins"]
        == d["scroll3"]["lost_crossings"]["checked"]
    )
    assert (
        f"The checked trim absorbed {d['scroll3']['not_kept']['checked']['absorbed']} of main's fibers on Scroll 3"
        in t
    )


COPIES = ROOT / "reports/afv_generator_seam_copies.json"
A6 = ("main", "joins", "copies")
A6_CUT = ("joins", "copies")


def copies_record() -> dict:
    return json.loads(COPIES.read_text())


def addendum6() -> str:
    return flat().split("## Addendum 6", 1)[1]


def a6_recovered(rows: dict, a4_rows: dict) -> float | None:
    """The share of the checked trim's lead over the joins-only trim that the fold-copies trim reaches, where the
    checked trim leads."""
    g, gj, gc = (
        gain(rows, "copies", "main"),
        gain(rows, "joins", "main"),
        gain(a4_rows, "checked", "main"),
    )
    return (g - gj) / (gc - gj) if gc > gj else None


def a6_cube_line(cube: str, r: dict, a4_rows: dict) -> str:
    rows, kept, check = r["rows"], r["kept"], r["check"]["copies"]
    erl = [str(rows["main"]["tol4"]["erl_merge_penalized"])] + [
        f"{rows[a]['tol4']['erl_merge_penalized']} ({pct(gain(rows, a, 'main'))})"
        for a in A6_CUT
    ]
    erl.append(
        f"{a4_rows['checked']['tol4']['erl_merge_penalized']} ({pct(gain(a4_rows, 'checked', 'main'))})"
    )
    share = a6_recovered(rows, a4_rows)
    dup = " / ".join(f"{rows[a]['duplicated_share']:.3f}" for a in A6)
    lost = " / ".join(str(rows[a]["crossings"]["lost"]) for a in A6)
    rounds = ", ".join(map(str, check["failed_by_round"])) + (
        "" if check["kept"] else " (main stands)"
    )
    return (f"| `{cube}` | {' | '.join(erl)} | {'—' if share is None else f'{share:.2f}'} | "
            f"{kept['copies']['copies']} / {kept['copies']['not_kept']} | {rounds} | {dup} | {lost} | "
            f"{r['seconds']['main']:.1f} / {r['seconds']['copies']:.1f} |")  # fmt: skip


def a6_predictions(d: dict) -> list[tuple[str, str, bool]]:
    cubes = {c: r for s in d["cubes"].values() for c, r in s.items()}
    s3 = d["scroll3"]
    ratio = statistics.median(
        r["seconds"]["copies"] / r["seconds"]["main"] for r in cubes.values()
    )
    return [
        ("P1", f"{d['not_kept_with_copies_anywhere']} on the eighteen cubes and the zone",
         d["not_kept_with_copies_anywhere"] == 0),
        ("P2", f"{s3['cubes_with_copies']} of 8", s3["cubes_with_copies"] >= 7),
        ("P3", f"{s3['recovered_median']:.2f}", s3["recovered_median"] >= 0.5),
        ("P4", f"`{d['verdict']}`", d["verdict"] == "COPIES_PARTLY"),
        ("P5", f"{ratio:.2f}×", ratio <= 2),
    ]  # fmt: skip


def test_addendum_6_verdict_is_the_registered_rule_applied_to_its_record():
    d, t, a4 = copies_record(), addendum6(), joins_record()
    assert (d["finding"], d["addendum"]) == (140, 6)
    assert d["problems"] == [] and d["missing"] == []
    runs = a4_runs(d)
    anywhere = sum(r["kept"]["copies"]["not_kept"] for r in runs.values())
    assert d["not_kept_with_copies_anywhere"] == anywhere == 0
    assert all(
        r["kept"][a]["lost"] == r["kept"][a]["absorbed"] == 0
        for r in runs.values()
        for a in A6_CUT
    )
    assert all(r["kept"]["joins"]["copies"] == 0 for r in runs.values())
    assert d["verdict"] == sr.verdict_copies(d["scroll3"], anywhere)
    for s in ("scroll3", "confirm"):
        assert set(d["cubes"][s]) == set(sr.SETS[s][0])
        assert d[s] == sr.summary_copies(d["cubes"][s], a4["cubes"][s])
    assert d["lines"] == {"up": 7, "keep_median": 0.06, "lose_median": 0.03, "lost_margin": 18,
                          "cover_radius": 3.0, "apart": 16.0}  # fmt: skip
    package = {"joins_stitch": sr.JOINS_STITCH_SHA256, "copies_stitch": sr.COPIES_STITCH_SHA256,
               **sr.PACKAGE_2434_SHA256}  # fmt: skip
    assert d["sha256"] == {"patch_2434": sr.PATCH_2434_SHA256, **package}
    for s in d["cubes"].values():
        for r in s.values():
            assert r["addendum"] == 6 and r["reproduced"] and r["sha256"] == package
    assert all(r["check"][a]["main_identical"] for r in runs.values() for a in A6_CUT)
    assert f"`{sr.COPIES_STITCH_SHA256[:8]}…`" in t
    s3 = d["scroll3"]
    m = statistics.median(
        gain(r["rows"], "copies", "main") for r in d["cubes"]["scroll3"].values()
    )
    assert round(m, 4) == s3["median_gain_tol4"]
    assert f"**Decision `{d['verdict']}`.**" in t
    assert (f"ERLpen at τ = 4 rose over main on {s3['up_tol4']} of 8 cubes, by a median {pct(m)} (the line for "
            f"keeping the gain: +6%; for losing it: +3%), and {s3['lost_crossings']['copies']} crossings were lost "
            f"against main's {s3['lost_crossings']['main']} (the line: {s3['lost_crossings']['main'] + sr.LOST_MARGIN})"
            ) in t  # fmt: skip


def test_addendum_6_gates_are_addendum_4s_rows():
    """main's and the joins-only trim's rows are addendum 4's on every cube and on the zone, so only the trim differs."""
    d, a4 = copies_record(), joins_record()
    for s, cubes in d["cubes"].items():
        for c, r in cubes.items():
            assert all(
                r["rows"][a] == a4["cubes"][s][c]["rows"][a] for a in ("main", "joins")
            ), c
    assert all(d["zone"]["rows"][a] == a4["zone"]["rows"][a] for a in ("main", "joins"))
    assert (
        "main and the joins-only trim each reproduced addendum 4's row exactly"
        in addendum6()
    )


def test_addendum_6_per_cube_table_is_the_record():
    d, t, a4 = copies_record(), addendum6(), joins_record()
    for s, cubes in d["cubes"].items():
        for c, r in cubes.items():
            assert a6_cube_line(c, r, a4["cubes"][s][c]["rows"]) in t, c
    z = d["zone"]
    assert (f"the fold-copies trim's failing fibers went {', '.join(map(str, z['check']['copies']['failed_by_round']))} "
            f"(the joins-only trim's: {', '.join(map(str, z['check']['joins']['failed_by_round']))})") in t  # fmt: skip
    assert (f"it folded {z['kept']['copies']['copies']} of main's {z['kept']['copies']['fibers']:,} fibers as copies "
            "and lost or absorbed none") in t  # fmt: skip
    assert z["kept"]["copies"]["not_kept"] == 0 and z["check"]["copies"]["kept"]
    assert (
        f"ran {z['seconds']['copies']:.1f} s against main's {z['seconds']['main']:.1f} s"
        in t
    )


def test_addendum_6_figure_table_is_the_record_and_addendum_4s():
    d, t = copies_record(), addendum6()
    mine, theirs = a4_figures(d, A6), a4_figures(joins_record())
    assert set(mine) == set(theirs)
    for label, (m, j, c) in mine.items():
        # main's and the joins-only trim's columns are addendum 4's figures: their rows are addendum 4's.
        assert (m, j) == (theirs[label][0], theirs[label][2]), label
        assert f"| {label} | {m} | {j} | {c} |" in t, label


def test_addendum_6_review_rounds_table_is_the_four_records():
    d, t = copies_record(), addendum6()
    a2, a3, a4 = after(), checked_record(), joins_record()
    s3 = "scroll3"

    def spread(cubes, arm):
        x = [gain(r["rows"], arm, "main") for r in cubes.values()]
        return f"{pct(statistics.median(x))} ({pct(min(x))} to {pct(max(x))})"

    def dup(cubes, arm):
        return f"{statistics.median(r['rows'][arm]['duplicated_share'] for r in cubes.values()):.3f}"

    def lost(cubes, arm):
        return sum(r["rows"][arm]["crossings"]["lost"] for r in cubes.values())

    head, checked, copies = a2["cubes"][s3], a4["cubes"][s3], d["cubes"][s3]
    main = lost(copies, "main")
    assert (
        main == lost(head, "main") == 172
        and dup(copies, "main") == dup(head, "main") == "0.246"
    )
    uncovered = a3["scroll3"]["uncovered_main_fibers"]["repaired"]
    absorbed = a4["scroll3"]["not_kept"]["checked"]["absorbed"]
    folded = d["scroll3"]["kept"]["copies"]["copies"]
    assert (
        d["scroll3"]["kept"]["copies"]["lost"]
        == d["scroll3"]["kept"]["copies"]["absorbed"]
        == 0
    )
    for line in (
        f"| #2711's head `8a7f76803` (addendum 2) | {spread(head, 'repaired')} | {lost(head, 'repaired')} | "
        f"{dup(head, 'repaired')} | {uncovered} uncovered |",
        f"| checked, `c8c642293` (addendum 3) | {spread(checked, 'checked')} | {lost(checked, 'checked')} | "
        f"{dup(checked, 'checked')} | 0 uncovered; {absorbed} absorbed |",
        f"| joins only, `a18fa07c1` (addendum 4) | {spread(copies, 'joins')} | {lost(copies, 'joins')} | "
        f"{dup(copies, 'joins')} | 0 lost or absorbed |",
        f"| fold copies, `a82e0db02` (this addendum) | {spread(copies, 'copies')} | {lost(copies, 'copies')} | "
        f"{dup(copies, 'copies')} | 0 lost or absorbed; {folded} folded as copies |",
    ):
        assert line in t, line
    assert f"(main: {main})" in t and f"(main: {dup(copies, 'main')})" in t


def test_addendum_6_predictions_table_is_the_registration_applied_to_the_record():
    reg, t, d = flat(REGISTRATION), addendum6(), copies_record()
    for claim in ("1. With `copies`, no fiber main writes is lost or absorbed anywhere. High confidence",
                  "2. The fold-copies trim folds at least one copy on at least 7 of the 8 Scroll-3 cubes. Moderate.",
                  "3. It reaches at least half of the checked trim's lead over the joins-only trim: median share at "
                  "least 0.5 on Scroll 3. Low.",
                  "4. `COPIES_PARTLY`. Low",
                  "5. `copies` takes at most twice `main`'s time at the median over the eighteen cubes. Moderate."):  # fmt: skip
        assert claim in reg, claim
    for name, measured, held in a6_predictions(d):
        assert (
            f"| {name} " in t and f"| {measured} | {'yes' if held else 'no'} |" in t
        ), name


def test_addendum_6_what_it_shows_is_the_record():
    d, t, a4 = copies_record(), addendum6(), joins_record()
    runs, runs4 = a4_runs(d), a4_runs(a4)
    cubes = {c: r for c, r in runs.items() if c != "zone"}
    s3, cf = d["cubes"]["scroll3"], d["cubes"]["confirm"]
    s3_4, cf_4 = a4["cubes"]["scroll3"], a4["cubes"]["confirm"]
    med = statistics.median

    folded = {
        s: [r["kept"]["copies"]["copies"] for r in cs.values()]
        for s, cs in (("s3", s3), ("cf", cf))
    }
    zone_folded = runs["zone"]["kept"]["copies"]["copies"]
    assert (sum(folded["s3"]), sum(folded["cf"])) == (
        d["scroll3"]["kept"]["copies"]["copies"], d["confirm"]["kept"]["copies"]["copies"])  # fmt: skip
    assert (f"The trim folded {sum(folded['s3'])} of main's fibers as copies on Scroll 3 ({min(folded['s3'])} to "
            f"{max(folded['s3'])} a cube), {sum(folded['cf'])} on Scrolls 1 and 5 ({min(folded['cf'])} to "
            f"{max(folded['cf'])} a cube) and {zone_folded} on the zone") in t  # fmt: skip
    first = {
        a: [r["check"][a]["failed_by_round"][0] for r in cubes.values()] for a in A6_CUT
    }
    zf = {a: runs["zone"]["check"][a]["failed_by_round"][0] for a in A6_CUT}
    assert (f"({min(first['copies'])} to {max(first['copies'])} a cube against {min(first['joins'])} to "
            f"{max(first['joins'])}, and {zf['copies']} on the zone against {zf['joins']})") in t  # fmt: skip
    rounds = {c: r["check"]["copies"]["rounds"] for c, r in cubes.items()}
    assert (
        sorted(rounds.values()).count(2) == 17
        and rounds["s1_02494_01494_03994_512"] == 3
    )
    assert runs["zone"]["check"]["copies"]["rounds"] == 3 and all(
        r["check"]["copies"]["kept"] for r in runs.values()
    )

    shares = [a6_recovered(r["rows"], s3_4[c]["rows"]) for c, r in s3.items()]
    share = [x for x in shares if x is not None]
    assert (
        len(share) == len(s3)
        and round(med(share), 4) == d["scroll3"]["recovered_median"]
    )
    assert (f"reaches a median {med(share):.2f} of the checked trim's lead over the joins-only trim "
            f"({min(share):.2f} to {max(share):.2f})") in t  # fmt: skip

    def m(cs, rows_of, arm):
        return pct(med(gain(rows_of(c, r), arm, "main") for c, r in cs.items()))

    own, theirs = (lambda c, r: r["rows"]), (lambda c, r: cf_4[c]["rows"])
    assert (f"On Scrolls 1 and 5 its median is {m(cf, own, 'copies')} against the checked trim's "
            f"{m(cf, theirs, 'checked')} and the joins-only trim's {m(cf, own, 'joins')}, and no cube fell") in t  # fmt: skip
    assert all(gain(r["rows"], "copies", "main") > 0 for r in cubes.values())
    assert all(
        gain(r["rows"], "copies", "main") > gain(r["rows"], "joins", "main")
        for r in cubes.values()
    )
    assert "It rose over the joins-only trim on every one of the eighteen cubes" in t
    zc = {a: runs["zone"]["rows"][a]["cube"] for a in A6}
    zc4 = {a: runs4["zone"]["rows"][a]["cube"] for a in ("main", "checked")}
    assert (f"On the zone's cube it gained {pct(gain(zc, 'copies', 'main'))}, against the checked trim's "
            f"{pct(gain(zc4, 'checked', 'main'))} and the joins-only trim's {pct(gain(zc, 'joins', 'main'))}") in t  # fmt: skip

    absorbed = [a4["scroll3"]["not_kept"]["checked"]["absorbed"], a4["confirm"]["not_kept"]["checked"]["absorbed"],
                runs4["zone"]["kept"]["checked"]["absorbed"]]  # fmt: skip
    assert (
        f"It folded {sum(folded['s3'])} on Scroll 3, {sum(folded['cf'])} on Scrolls 1 and 5 and {zone_folded} on the zone"
        in t
    )
    assert (
        f"Addendum 4 counted the checked trim absorbing {absorbed[0]}, {absorbed[1]} and {absorbed[2]} there"
        in t
    )
    dup = med(r["rows"]["copies"]["duplicated_share"] for r in s3.values())
    dup4 = med(r["rows"]["checked"]["duplicated_share"] for r in s3_4.values())
    merges = sum(r["rows"]["copies"]["tol2"]["merges"] for r in s3.values())
    assert merges == sum(r["rows"]["checked"]["tol2"]["merges"] for r in s3_4.values())
    assert (f"its written-twice share on Scroll 3 (median {dup:.3f}) is the checked trim's ({dup4:.3f}), and its "
            f"merges at τ = 2, summed over Scroll 3, are the checked trim's {merges}") in t  # fmt: skip

    same = all(r["rows"]["copies"]["crossings"]["lost"] == r["rows"]["joins"]["crossings"]["lost"]
               for r in cubes.values())  # fmt: skip
    assert (
        same
        and "On every one of the eighteen cubes the fold-copies trim lost as many crossings as the joins-only trim"
        in t
    )
    fewer, more, up = [], [], []
    for cs in (s3, cf):
        diff = [
            r["rows"]["copies"]["crossings"]["lost"]
            - r["rows"]["main"]["crossings"]["lost"]
            for r in cs.values()
        ]
        fewer.append(f"{sum(x < 0 for x in diff)} of {len(cs)}")
        more.append(sum(x > 0 for x in diff))
        up.append(f"{sum(r['rows']['copies']['tol4']['coverage'] > r['rows']['main']['tol4']['coverage'] for r in cs.values())} of {len(cs)}")  # fmt: skip
    assert more == [0, 0]
    assert (
        f"fewer than main on {fewer[0]} Scroll-3 cubes and on {fewer[1]} on Scrolls 1 and 5, and more on none"
        in t
    )
    assert f"rose over main's on {up[0]} and on {up[1]}" in t

    ratio = [r["seconds"]["copies"] / r["seconds"]["main"] for r in cubes.values()]
    vs = med(r["seconds"]["copies"] / r["seconds"]["joins"] for r in cubes.values())
    z = runs["zone"]["seconds"]
    assert (f"took {med(ratio):.2f} times main's time at the median ({min(ratio):.2f} to {max(ratio):.2f}) over the "
            f"eighteen cubes, {vs:.2f} times the joins-only trim's, and {z['copies'] / z['main']:.2f} times main's on "
            "the zone") in t  # fmt: skip

    g = med(gain(r["rows"], "copies", "main") for r in s3.values())
    assert d["lines"]["keep_median"] == sr.KEEP_MEDIAN
    over = 100 * (g - sr.KEEP_MEDIAN)
    low = min(s3, key=lambda c: gain(s3[c]["rows"], "copies", "main"))
    assert f"The median, +{100 * g:.2f}%, is {over:.2f} points over +6%" in t
    assert f"The median, +{100 * g:.2f}%, clears the line by {over:.2f} points" in t
    assert (
        f"One cube, `{low}`, gained {pct(gain(s3[low]['rows'], 'copies', 'main'))}" in t
    )
    assert f"The keep line is cleared by {over:.2f} points on eight cubes" in t
    assert t.count("Prediction 4 (`COPIES_PARTLY`) failed") == 1


def test_addendum_6_table_notes_are_the_records():
    d, t, a4 = copies_record(), addendum6(), joins_record()
    z = d["zone"]
    assert z["rows"]["joins"] == a4["zone"]["rows"]["joins"]
    assert "The joins-only trim's row is this run's, and equals addendum 4's" in t
    assert (f"The checked trim's {a4['scroll3']['not_kept']['checked']['absorbed']} absorbed fibers are addendum 4's "
            "count, which has no copy rule") in t  # fmt: skip
    assert "## Addendum 6: the fold-copies trim (decided)" in REPORT.read_text()


def test_the_strategy_paragraph_states_addendum_6():
    d, a4 = copies_record(), joins_record()
    t = (
        flat(ROOT / "docs/RESEARCH_STRATEGY.md")
        .split("[Finding 140]", 1)[1]
        .split("- [Finding", 1)[0]
    )
    s3, cf = d["cubes"]["scroll3"], d["cubes"]["confirm"]
    s3_4 = a4["cubes"]["scroll3"]
    med = statistics.median

    def m(cs, arm):
        return pct(med(gain(r["rows"], arm, "main") for r in cs.values()))

    g = med(gain(r["rows"], "copies", "main") for r in s3.values())
    assert f"`{d['verdict']}`" in t
    assert (f"ERLpen at τ = 4 rose on {d['scroll3']['up_tol4']} of 8 Scroll-3 cubes by a median {m(s3, 'copies')} "
            f"(joins only: {m(s3, 'joins')}; checked: {m(s3_4, 'checked')}), clearing the +6% line by "
            f"{100 * (g - d['lines']['keep_median']):.2f} points, with {d['scroll3']['lost_crossings']['copies']} "
            f"crossings lost; on Scrolls 1 and 5, {m(cf, 'copies')} ({d['confirm']['up_tol4']} of 10 up)") in t  # fmt: skip
    assert (
        f"It folded {d['scroll3']['kept']['copies']['copies']} of main's fibers on Scroll 3 as copies"
        in t
    )


GUARD = ROOT / "reports/afv_generator_join_guard.json"
DISTANCES = ROOT / "reports/afv_generator_trim_join_distances.json"
A8 = ("main", "joins", "guard")


def guard_record() -> dict:
    return json.loads(GUARD.read_text())


def addendum8() -> str:
    return flat().split("## Addendum 8", 1)[1]


def a8_merged(d: dict, a6: dict) -> dict:
    """Addendum 8's record with addendum 6's joins-only rows beside the guard's: the joins-only trim was not run again."""
    cubes = {
        s: {
            c: {
                **r,
                "rows": {**r["rows"], "joins": a6["cubes"][s][c]["rows"]["joins"]},
            }
            for c, r in cs.items()
        }
        for s, cs in d["cubes"].items()
    }
    zone = {
        **d["zone"],
        "rows": {**d["zone"]["rows"], "joins": a6["zone"]["rows"]["joins"]},
    }
    return {**d, "cubes": cubes, "zone": zone}


def a8_over_line(a7: dict, s: str, c: str) -> list[float]:
    """Addendum 7's distances of the joins-only trim's last-round overlap joins over its 1.0-voxel line."""
    return [j["median"] for j in a7["cubes"][s][c]["trim_joins"]
            if j["kind"] == "overlap" and j["median"] > a7["line"]]  # fmt: skip


def a8_cube_line(cube: str, r: dict, a6_check: dict, over: list[float]) -> str:
    rows, check = r["rows"], r["check"]
    erl = [str(rows["main"]["tol4"]["erl_merge_penalized"])] + [
        f"{rows[a]['tol4']['erl_merge_penalized']} ({pct(gain(rows, a, 'main'))})"
        for a in ("joins", "guard")
    ]
    failed = " / ".join(
        ", ".join(map(str, x["failed_by_round"])) for x in (a6_check, check)
    )
    dup = " / ".join(f"{rows[a]['duplicated_share']:.3f}" for a in A8)
    lost = " / ".join(str(rows[a]["crossings"]["lost"]) for a in A8)
    return (f"| `{cube}` | {' | '.join(erl)} | {', '.join(f'{x:.2f}' for x in over) or 'none'} | "
            f"{', '.join(map(str, check['restored_by_stitch']))} | {'yes' if rows['guard'] == rows['joins'] else 'no'} | "
            f"{failed} | {dup} | {lost} | {r['seconds']['main']:.1f} / {r['seconds']['guard']:.1f} |")  # fmt: skip


def a8_predictions(d: dict, m: dict) -> list[tuple[str, str, bool]]:
    cubes = {c: r for s in m["cubes"].values() for c, r in s.items()}
    s3 = m["cubes"]["scroll3"]
    ratio = statistics.median(
        r["seconds"]["guard"] / r["seconds"]["main"] for r in cubes.values()
    )
    g = statistics.median(gain(r["rows"], "guard", "main") for r in s3.values())
    j = statistics.median(gain(r["rows"], "joins", "main") for r in s3.values())
    same = sum(r["rows"]["guard"] == r["rows"]["joins"] for r in s3.values())
    return [
        ("P1", f"{d['not_kept_with_guard_anywhere']} on the eighteen cubes and the zone",
         d["not_kept_with_guard_anywhere"] == 0),
        ("P2", f"`{d['verdict']}`", d["verdict"] == "GUARD_KEEPS_THE_GAIN"),
        ("P3", f"+{100 * g:.2f}% against +{100 * j:.2f}%", abs(g - j) <= 0.002),
        ("P4", f"{same} of 8", same >= 2),
        ("P5", f"{ratio:.2f}×", ratio <= 2),
    ]  # fmt: skip


def test_addendum_8_verdict_is_the_registered_rule_applied_to_its_record():
    d, t, a6 = guard_record(), addendum8(), copies_record()
    assert (d["finding"], d["addendum"]) == (140, 8)
    assert d["problems"] == [] and d["missing"] == []
    runs = a4_runs(d)
    anywhere = sum(r["kept"]["guard"]["not_kept"] for r in runs.values())
    assert d["not_kept_with_guard_anywhere"] == anywhere == 0
    assert all(
        r["kept"]["guard"]["lost"] == r["kept"]["guard"]["absorbed"] == 0
        for r in runs.values()
    )
    assert d["verdict"] == sr.verdict_guard(d["scroll3"], anywhere)
    for s in ("scroll3", "confirm"):
        assert set(d["cubes"][s]) == set(sr.SETS[s][0])
        assert d[s] == sr.summary_guard(d["cubes"][s], a6["cubes"][s])
    assert d["lines"] == {
        "up": 7,
        "guard_margin": 0.005,
        "lost_margin": 18,
        "cover_radius": 3.0,
        "apart": 16.0,
    }
    package = {"guard_stitch": sr.GUARD_STITCH_SHA256, **sr.PACKAGE_2434_SHA256}
    assert d["sha256"] == {"patch_2434": sr.PATCH_2434_SHA256, **package}
    for s in d["cubes"].values():
        for r in s.values():
            assert r["addendum"] == 8 and r["reproduced"] and r["sha256"] == package
    assert all(r["check"]["main_identical"] for r in runs.values())
    assert f"`{sr.GUARD_STITCH_SHA256[:8]}…`" in t and f"`{sr.GUARD_COMMIT}`" in t
    s3 = d["scroll3"]
    cubes = a8_merged(d, a6)["cubes"]["scroll3"]
    g = statistics.median(gain(r["rows"], "guard", "main") for r in cubes.values())
    j = statistics.median(gain(r["rows"], "joins", "main") for r in cubes.values())
    assert (round(g, 4), round(j, 4)) == (
        s3["median_gain_tol4"],
        s3["joins_median_gain_tol4"],
    )
    assert f"**Decision `{d['verdict']}`.**" in t
    assert (f"ERLpen at τ = 4 rose over main on {s3['up_tol4']} of 8 cubes, by a median {pct(g)} (the joins-only "
            f"trim's: {pct(j)}; the line: {pct(j - sr.GUARD_MARGIN)}), and {s3['lost_crossings']['guard']} crossings "
            f"were lost against main's {s3['lost_crossings']['main']} (the line: "
            f"{s3['lost_crossings']['main'] + sr.LOST_MARGIN})") in t  # fmt: skip


def test_addendum_8_gates_are_addendum_6s_rows():
    """main's rows are addendum 6's on every cube and on the zone, so only the trim differs from addendum 6's."""
    d, a6 = guard_record(), copies_record()
    for s, cubes in d["cubes"].items():
        for c, r in cubes.items():
            assert r["rows"]["main"] == a6["cubes"][s][c]["rows"]["main"], c
    assert d["zone"]["rows"]["main"] == a6["zone"]["rows"]["main"]
    assert "main reproduced addendum 6's row exactly" in addendum8()


def test_addendum_8_per_cube_table_is_the_records():
    d, t, a6, a7 = (
        guard_record(),
        addendum8(),
        copies_record(),
        json.loads(DISTANCES.read_text()),
    )
    m = a8_merged(d, a6)
    for s, cubes in m["cubes"].items():
        for c, r in cubes.items():
            line = a8_cube_line(
                c, r, a6["cubes"][s][c]["check"]["joins"], a8_over_line(a7, s, c)
            )
            assert line in t, c
    z, zj = d["zone"], a6["zone"]
    restored = z["check"]["restored_by_stitch"]
    assert restored[0] > 0 and not any(restored[1:])
    assert (
        f"On the zone, the guard restored {restored[0]} trimmed splines at its first stitch and none after"
        in t
    )
    assert z["check"]["failed_by_round"] == zj["check"]["joins"]["failed_by_round"]
    assert (
        f"Its check's failing fibers went {', '.join(map(str, z['check']['failed_by_round']))}, as the joins-only"
        in t
    )
    assert z["kept"]["guard"]["not_kept"] == 0 and z["check"]["kept"]
    assert (f"It lost or absorbed none of main's {z['kept']['guard']['fibers']:,} fibers and wrote "
            f"{z['rows']['guard']['zone']['written']:,} (the joins-only trim: {zj['rows']['joins']['zone']['written']:,})"
            ) in t  # fmt: skip
    assert (
        f"ran {z['seconds']['guard']:.1f} s against main's {z['seconds']['main']:.1f} s"
        in t
    )


def test_addendum_8_figure_table_is_the_record_and_addendum_6s():
    d, t, a6 = guard_record(), addendum8(), copies_record()
    mine, theirs = a4_figures(a8_merged(d, a6), A8), a4_figures(a6, A6)
    assert set(mine) == set(theirs)
    for label, (m, j, g) in mine.items():
        # main's and the joins-only trim's columns are addendum 6's figures: main reproduced, and joins is its rows.
        assert (m, j) == theirs[label][:2], label
        assert f"| {label} | {m} | {j} | {g} |" in t, label


def test_addendum_8_predictions_table_is_the_registration_applied_to_the_record():
    reg, t, d = flat(REGISTRATION), addendum8(), guard_record()
    for claim in ("1. With the guard, no fiber main writes is lost or absorbed anywhere. High",
                  "2. `GUARD_KEEPS_THE_GAIN`. Moderate",
                  "3. The guard's median gain at tolerance 4 on Scroll 3 is within 0.2 points of the joins-only "
                  "trim's. Moderate.",
                  "4. The guard writes the joins-only trim's row exactly on at least 2 of the 8 Scroll-3 cubes, the "
                  "two where addendum 7 found no trim overlap join over the line.",
                  "5. The guard takes at most twice `main`'s time at the median over the eighteen cubes. Moderate."):  # fmt: skip
        assert claim in reg, claim
    for name, measured, held in a8_predictions(d, a8_merged(d, copies_record())):
        assert (
            f"| {name} " in t and f"| {measured} | {'yes' if held else 'no'} |" in t
        ), name


def test_addendum_8_what_it_shows_is_the_record():
    d, t, a6 = guard_record(), addendum8(), copies_record()
    a7 = json.loads(DISTANCES.read_text())
    m = a8_merged(d, a6)
    s3, cf = m["cubes"]["scroll3"], m["cubes"]["confirm"]
    cubes = {c: r for cs in m["cubes"].values() for c, r in cs.items()}
    med = statistics.median

    def restored(r):
        return sum(r["check"]["restored_by_stitch"])

    # 1. Where the guard acts.
    assert all(not any(r["check"]["restored_by_stitch"][1:]) for r in cubes.values())
    acted = {c for c, r in s3.items() if restored(r)}
    over = {c for c in s3 if a8_over_line(a7, "scroll3", c)}
    assert acted == over
    assert all(
        s3[c]["rows"]["guard"] == s3[c]["rows"]["joins"] for c in set(s3) - acted
    )
    assert (f"On Scroll 3 it restored {sum(restored(r) for r in s3.values())} trimmed splines, all at its first "
            f"stitch, on the {len(acted)} cubes where addendum 7 found the trim's overlap joins over 1.0 voxel. On the "
            f"other {len(s3) - len(acted)} it restored none and wrote the joins-only trim's row exactly") in t  # fmt: skip
    cf_acted = {c for c, r in cf.items() if restored(r)}
    cf_over = [c for c in cf_acted if a8_over_line(a7, "confirm", c)]
    assert len(cf_over) == 1
    (seen,) = cf_over
    assert (f"On Scrolls 1 and 5 it restored {sum(restored(r) for r in cf.values())} on {len(cf_acted)} cubes, and "
            f"addendum 7 found a join over the line on one of them (`{seen}`, "
            f"{a8_over_line(a7, 'confirm', seen)[0]:.2f} voxels)") in t  # fmt: skip
    unseen = [c for c in sr.SETS["confirm"][0] if c in cf_acted and c != seen]
    first = [(cf[c]["check"]["failed_by_round"][0], a6["cubes"]["confirm"][c]["check"]["joins"]["failed_by_round"][0])
             for c in unseen]  # fmt: skip
    assert all(g == j - 1 for g, j in first)
    assert (f"({', '.join(str(g) for g, _ in first[:-1])} and {first[-1][0]} against "
            f"{', '.join(str(j) for _, j in first[:-1])} and {first[-1][1]})") in t  # fmt: skip
    same_unseen = sum(cf[c]["rows"]["guard"] == cf[c]["rows"]["joins"] for c in unseen)
    assert (
        same_unseen == 2
        and "and on two of them the guard wrote the joins-only trim's row exactly" in t
    )
    for s, cs in m["cubes"].items():
        for c, r in cs.items():
            assert len(r["check"]["failed_by_round"]) == len(
                a6["cubes"][s][c]["check"]["joins"]["failed_by_round"]
            )
    # The registration named "the two" Scroll-3 cubes with no trim overlap join over the line; the record has three.
    without = sum(not a8_over_line(a7, "scroll3", c) for c in s3)
    assert without == 3 and "Addendum 7's record has three" in t

    # 2. The gain.
    diff = [
        abs(gain(r["rows"], "guard", "main") - gain(r["rows"], "joins", "main"))
        for r in cubes.values()
    ]
    assert (
        0.0008 < max(diff) < 0.0009
        and "its gain at τ = 4 is within 0.09 points of" in t
    )
    g = med(gain(r["rows"], "guard", "main") for r in s3.values())
    j = med(gain(r["rows"], "joins", "main") for r in s3.values())
    assert f"on Scroll 3 the median is +{100 * g:.2f}% against +{100 * j:.2f}%" in t
    assert all(r["rows"]["guard"]["crossings"]["lost"] == r["rows"]["joins"]["crossings"]["lost"]
               for r in cubes.values())  # fmt: skip
    g2 = {c: gain(r["rows"], "guard", "main", "tol2") for c, r in s3.items()}
    j2 = {c: gain(r["rows"], "joins", "main", "tol2") for c, r in s3.items()}
    moved = [c for c in s3 if pct(g2[c]) != pct(j2[c])]
    assert len(moved) == 1
    (c2,) = moved
    middle = sorted(j2, key=j2.get)[3:5]
    assert c2 in middle and sorted(g2, key=g2.get)[3:5] == middle
    assert (f"At τ = 2 the Scroll-3 median fell from {pct(med(j2.values()))} to {pct(med(g2.values()))}. On `{c2}`, "
            f"one of the two cubes the median is taken between, the guard gained {pct(g2[c2])} at τ = 2 against "
            f"{pct(j2[c2])}; the other seven are unchanged") in t  # fmt: skip
    zc = {a: m["zone"]["rows"][a]["cube"] for a in A8}
    assert all(
        pct(gain(zc, "guard", "main", tol)) == pct(gain(zc, "joins", "main", tol))
        for tol in ("tol4", "tol2")
    )
    assert (f"On the zone's cube its gains, {pct(gain(zc, 'guard', 'main'))} at τ = 4 and "
            f"{pct(gain(zc, 'guard', 'main', 'tol2'))} at τ = 2, are the joins-only trim's") in t  # fmt: skip

    # 3. The time.
    ratio = [r["seconds"]["guard"] / r["seconds"]["main"] for r in cubes.values()]
    vs = med(r["seconds"]["guard"] / a6["cubes"][s][c]["seconds"]["joins"]
             for s, cs in m["cubes"].items() for c, r in cs.items())  # fmt: skip
    z, z6 = d["zone"]["seconds"], a6["zone"]["seconds"]
    assert (f"took {med(ratio):.2f} times main's time at the median ({min(ratio):.2f} to {max(ratio):.2f}) over the "
            f"eighteen cubes, {vs:.2f} times the joins-only trim's in addendum 6's run, and "
            f"{z['guard'] / z['main']:.2f} times main's on the zone (the joins-only trim's, in addendum 6's run: "
            f"{z6['joins'] / z6['main']:.2f})") in t  # fmt: skip


def test_the_strategy_paragraph_states_addendum_8():
    d, a6 = guard_record(), copies_record()
    t = (
        flat(ROOT / "docs/RESEARCH_STRATEGY.md")
        .split("[Finding 140]", 1)[1]
        .split("- [Finding", 1)[0]
    )
    s3 = a8_merged(d, a6)["cubes"]["scroll3"]
    g = statistics.median(gain(r["rows"], "guard", "main") for r in s3.values())
    j = statistics.median(gain(r["rows"], "joins", "main") for r in s3.values())
    restored = [sum(r["check"]["restored_by_stitch"]) for r in s3.values()]
    assert f"`{d['verdict']}`" in t and f"`{sr.GUARD_COMMIT}`" in t
    assert (f"ERLpen at τ = 4 rose on {d['scroll3']['up_tol4']} of 8 Scroll-3 cubes by a median +{100 * g:.2f}% "
            f"(joins only: +{100 * j:.2f}%), with {d['scroll3']['lost_crossings']['guard']} crossings lost; it "
            f"restored {sum(restored)} trimmed splines on {sum(x > 0 for x in restored)} of the 8 cubes") in t  # fmt: skip
    assert "## Addendum 8: the join-distance guard (decided)" in REPORT.read_text()


IDENTITY = ROOT / "reports/afv_generator_join_identity.json"
_ji_spec = importlib.util.spec_from_file_location(
    "afv_generator_join_identity", ROOT / "scripts/afv_generator_join_identity.py"
)
assert _ji_spec and _ji_spec.loader
ji = importlib.util.module_from_spec(_ji_spec)
_ji_spec.loader.exec_module(ji)
LABELS = ("same", "different", "unassigned")


def identity_record() -> dict:
    return json.loads(IDENTITY.read_text())


def addendum9() -> str:
    return flat().split("## Addendum 9", 1)[1]


def a9_stage1() -> str:
    return addendum9().split("### Stage 2", 1)[0]


def a9_joins(cubes: dict, kind: str = "trim_overlaps") -> list[dict]:
    return [j for r in cubes.values() for j in r[kind]]


def a9_stage1_line(name: str, cubes: dict, bound: float) -> str:
    trim, main = a9_joins(cubes), a9_joins(cubes, "main_overlaps")
    by = [str(sum(j["label"] == lab for j in trim)) for lab in LABELS]
    over = [j for j in trim if j["crossing"] > bound + 1e-9]
    within = sum(j["median"] <= ji.tjd.LINE for j in over)
    different = sum(j["label"] == "different" for j in main)
    return (f"| {name} | {len(trim)} | {' | '.join(by)} | {len(over)} | {within} | {len(main)} | "
            f"{different} |")  # fmt: skip


def test_addendum_9_stage_1_verdict_is_the_registered_rule_applied_to_its_record():
    d, t, reg = identity_record(), a9_stage1(), flat(REGISTRATION)
    assert (d["finding"], d["addendum"]) == (140, 9)
    assert d["problems"] == [] and d["missing"] == []
    assert d["zone_run"]["reproduced"] and all(
        r["reproduced"] for cs in d["cubes"].values() for r in cs.values()
    )
    assert {s: set(cs) for s, cs in d["cubes"].items()} == {
        s: set(sr.SETS[s][0]) for s in ("scroll3", "confirm")
    }
    same = [j for j in a9_joins(d["cubes"]["scroll3"]) if j["label"] == "same"]
    assert d["gate"] == ji.choose(same)
    assert d["verdict"] == ji.verdict(d["gate"]) == "GATE_SEPARATES"
    for s in ("scroll3", "confirm"):
        assert d[s] == ji.summary(d["cubes"][s], d["gate"])
    assert d["zone"] == ji.summary({"zone": d["zone_run"]}, d["gate"])
    assert d["sha256"] == {
        "joins_stitch": sr.JOINS_STITCH_SHA256,
        **sr.PACKAGE_2434_SHA256,
    }
    lines = d["lines"]
    assert (lines["step"], lines["end"], lines["budget"], lines["grid"]) == (
        1.0,
        4.0,
        0.01,
        0.05,
    )
    assert (lines["floor"], lines["margin"], lines["side"]) == (0.25, 1.25, 48.0)
    assert (lines["gt_radius"], lines["gt_margin"], lines["side_share"], lines["side_min"]) == (2.0, 0.5, 0.6, 8)  # fmt: skip
    r = lines["replay"]
    assert (f"On the replay's join: max {r['max']}, drift {r['drift']} and crossing {r['crossing']}") in reg  # fmt: skip
    assert ("its bound is the smallest multiple of 0.05 voxels, at least 0.25 (the catalogue's own quarter-voxel "
            "jitter tolerance), that at most 1% of Scroll 3's `same` trim joins exceed") in reg  # fmt: skip
    assert "where the replay's value is at least 1.25 times its bound" in reg
    for s, v in d["gate"]["by_statistic"].items():
        word = ("yes, chosen" if s == d["gate"]["chosen"] else "yes") if v["separates"] else "no"  # fmt: skip
        assert (f"| {s} | {v['bound']:.2f} | {v['replay']:.2f} | {v['ratio']:.2f} | {word} |") in t, s  # fmt: skip
    assert (f"at most 1% of Scroll 3's {len(same)} `same` trim joins above it") in t
    chosen = d["gate"]["by_statistic"][d["gate"]["chosen"]]
    assert f"**Decision `{d['verdict']}`.**" in t
    assert f"an overlap whose ends cross by more than {chosen['bound']:g} voxels" in t
    trim = a9_joins(d["cubes"]["scroll3"])
    labelled = [j for j in trim if j["label"] != "unassigned"]
    different = sum(j["label"] == "different" for j in labelled)
    assert (f"Of Scroll 3's {len(trim)} trim joins, {len(labelled)} are labelled "
            f"({100 * len(labelled) / len(trim):.1f}%), and {different} of those are `different` "
            f"({100 * different / len(labelled):.2f}%)") in t  # fmt: skip


def test_addendum_9_stage_1_per_cube_table_is_the_record():
    d, t = identity_record(), a9_stage1()
    b = d["gate"]["by_statistic"]["crossing"]["bound"]
    for c, r in d["cubes"]["scroll3"].items():
        name = f"`{c}` (the review's cube)" if c == "s3_03494_01494_00494_512" else f"`{c}`"  # fmt: skip
        assert a9_stage1_line(name, {c: r}, b) in t, c
    assert a9_stage1_line("Scrolls 1 and 5, ten cubes", d["cubes"]["confirm"], b) in t
    assert a9_stage1_line("finding 107's zone", {"zone": d["zone_run"]}, b) in t
    # The per-cube counts are the record's own summary of what the gate refuses.
    for s, cs in d["cubes"].items():
        assert d[s]["refused"]["by_cube"] == {c: sum(j["crossing"] > b + 1e-9 for j in r["trim_overlaps"]) for c, r in cs.items()}  # fmt: skip


def test_addendum_9_stage_1_text_is_the_record():
    d, t = identity_record(), a9_stage1()
    s3 = d["scroll3"]
    ref = s3["refused"]
    assert ref["trim"]["different"] == 0
    total = sum(ref["trim"].values())
    assert (f"crossing over 0.7 refuses {total} of the {len(a9_joins(d['cubes']['scroll3']))} trim joins "
            f"({ref['trim']['same']} `same`, {ref['trim']['unassigned']} `unassigned`, no `different`); the median "
            f"guard already refuses {total - ref['trim_not_by_median']} of them") in t  # fmt: skip
    cr, mx = s3["trim"]["same"]["crossing"], s3["trim"]["same"]["max"]
    assert cr["q50"] == 0
    assert (f"The `same` joins' crossing is 0 at the median, {cr['q90']:.2f} at the 90th percentile and "
            f"{cr['q99']:.2f} at the 99th; their max distance reaches {mx['q95']:.2f} at the 95th percentile and "
            f"{mx['max']:.2f} at most") in t  # fmt: skip
    diff = s3["different_trim"] + d["zone"]["different_trim"]
    assert len(s3["different_trim"]) == 4 and len(d["zone"]["different_trim"]) == 1
    assert d["confirm"]["different_trim"] == []
    assert all(j["crossing"] == 0 for j in diff)

    def span(k):
        return f"{min(j[k] for j in diff):.2f} to {max(j[k] for j in diff):.2f}"

    assert (f"their crossing is 0, their median {span('median')} voxels, their max {span('max')}") in t  # fmt: skip
    in_main = sum(j["in_main"] for j in s3["different_trim"])
    assert in_main == 2 and "main makes two of the four Scroll-3 joins itself" in t
    m = s3["main"]
    labelled = m["same"]["n"] + m["different"]["n"]
    assert (f"({m['different']['n']} of {labelled} labelled on Scroll 3, "
            f"{100 * m['different']['n'] / labelled:.2f}%)") in t  # fmt: skip
    assert f"the unassigned joins ({s3['trim']['unassigned']['n']} on Scroll 3)" in t


GATE = ROOT / "reports/afv_generator_join_identity_gate.json"
_jg_spec = importlib.util.spec_from_file_location(
    "afv_generator_join_identity_gate",
    ROOT / "scripts/afv_generator_join_identity_gate.py",
)
assert _jg_spec and _jg_spec.loader
jg = importlib.util.module_from_spec(_jg_spec)
_jg_spec.loader.exec_module(jg)
A9 = ("main", "guard", "gate")


def gate_record() -> dict:
    return json.loads(GATE.read_text())


def a9_stage2() -> str:
    return addendum9().split("### Stage 2", 1)[1]


def a9_plain(row: dict) -> dict:
    """A row without the switching-fiber count, which addenda 6 and 8 did not measure."""
    return {k: v for k, v in row.items() if k != "switches"}


def a9_runs(d: dict) -> dict:
    """Each stage-2 run, the zone's included, by cube."""
    return {
        **{c: r for cs in d["cubes"].values() for c, r in cs.items()},
        "zone": d["zone"],
    }


def a9_beyond_guard(joins: list[dict], bound: float) -> list[dict]:
    """Stage 1's trim joins that cross by more than the bound within the guard's 1 voxel: the gate refuses them and the
    guard does not."""
    return [j for j in joins if j["crossing"] > bound + 1e-9 and j["median"] <= ji.tjd.LINE]  # fmt: skip


def a9_stage1_joins(d1: dict, s: str, c: str) -> list[dict]:
    return (d1["zone_run"] if c == "zone" else d1["cubes"][s][c])["trim_overlaps"]


def a9_restored(r: dict, arm: str) -> int:
    return sum(r["checks"][arm]["restored_by_stitch"])


def a9_cube_line(cube: str, r: dict, beyond: int) -> str:
    rows, ck = r["rows"], r["checks"]
    erl = [str(rows["main"]["tol4"]["erl_merge_penalized"])] + [
        f"{rows[a]['tol4']['erl_merge_penalized']} ({pct(gain(rows, a, 'main'))})"
        for a in ("guard", "gate")
    ]

    def both(k):
        return " / ".join(", ".join(map(str, ck[a][k])) for a in ("guard", "gate"))

    same = a9_plain(rows["gate"]) == a9_plain(rows["guard"])
    dup = " / ".join(f"{rows[a]['duplicated_share']:.3f}" for a in A9)
    lost = " / ".join(str(rows[a]["crossings"]["lost"]) for a in A9)
    switching = " / ".join(str(rows[a]["switches"]) for a in A9)
    seconds = " / ".join(f"{r['seconds'][a]:.1f}" for a in A9)
    return (f"| `{cube}` | {' | '.join(erl)} | {beyond} | {both('restored_by_stitch')} | {'yes' if same else 'no'} | "
            f"{both('failed_by_round')} | {dup} | {lost} | {switching} | {seconds} |")  # fmt: skip


def a9_predictions(d1: dict, d: dict) -> list[tuple[str, str, bool]]:
    trim = a9_joins(d1["cubes"]["scroll3"])
    labelled = [j for j in trim if j["label"] != "unassigned"]
    different = sum(j["label"] == "different" for j in labelled)
    sw = d["scroll3"]["switches"]
    return [
        ("P1", f"`{d1['verdict']}`", d1["verdict"] == "GATE_SEPARATES"),
        ("P2", d1["gate"]["chosen"], d1["gate"]["chosen"] in ("drift", "crossing")),
        ("P3", f"{100 * different / len(labelled):.2f}% ({different} of {len(labelled)})",
         different / len(labelled) <= 0.02),
        ("P4", f"{100 * len(labelled) / len(trim):.1f}% ({len(labelled)} of {len(trim)})",
         len(labelled) / len(trim) >= 0.6),
        ("P5", f"`{d['verdict']}`", d["verdict"] == "GATE_KEEPS_THE_GAIN"),
        ("P6", f"{sw['gate']} against {sw['main']}", sw["gate"] <= sw["main"]),
    ]  # fmt: skip


def test_addendum_9_stage_2_verdict_is_the_registered_rule_applied_to_its_record():
    d, t, a8, d1 = gate_record(), a9_stage2(), guard_record(), identity_record()
    assert (d["finding"], d["addendum"], d["stage"]) == (140, 9, 2)
    assert d["problems"] == [] and d["missing"] == []
    runs = a9_runs(d)
    anywhere = sum(r["kept"]["gate"]["not_kept"] for r in runs.values())
    assert d["not_kept_with_gate_anywhere"] == anywhere == 0
    assert all(r["kept"][a]["lost"] == r["kept"][a]["absorbed"] == 0 for r in runs.values() for a in ("guard", "gate"))  # fmt: skip
    assert d["verdict"] == jg.verdict(d["scroll3"], anywhere) == "GATE_KEEPS_THE_GAIN"
    for s in ("scroll3", "confirm"):
        assert set(d["cubes"][s]) == set(sr.SETS[s][0])
        assert d[s] == jg.summary(d["cubes"][s], a8["cubes"][s])
    assert d["lines"] == {
        "up": 7,
        "guard_margin": 0.005,
        "lost_margin": 18,
        "switch_run": 15,
    }
    package = {
        "guard_stitch": sr.GUARD_STITCH_SHA256,
        "gate_stitch": jg.GATE_STITCH_SHA256,
        **sr.PACKAGE_2434_SHA256,
    }
    assert d["sha256"] == package
    for s in d["cubes"].values():
        for r in s.values():
            assert (r["addendum"], r["stage"]) == (9, 2)
            assert r["reproduced"] and r["problems"] == [] and r["sha256"] == package
    assert all(r["checks"][a]["main_identical"] for r in runs.values() for a in ("guard", "gate"))  # fmt: skip
    assert (
        f"`{jg.GATE_COMMIT}`" in t and f"(sha256 `{jg.GATE_STITCH_SHA256[:8]}…`)" in t
    )
    bound = d1["gate"]["by_statistic"][d1["gate"]["chosen"]]["bound"]
    assert f"`JOIN_CROSSING` ({bound:g} voxels, stage 1's bound)" in t
    s3 = d["scroll3"]
    g, gd = s3["median_gain_tol4"], s3["guard_median_gain_tol4"]
    assert f"**Decision `{d['verdict']}`.**" in t
    assert (f"ERLpen at τ = 4 rose over main on {s3['up_tol4']} of 8 cubes, by a median +{100 * g:.2f}% (the guard's: "
            f"+{100 * gd:.2f}%; the line: +{100 * (gd - sr.GUARD_MARGIN):.2f}%), and {s3['lost_crossings']['gate']} "
            f"crossings were lost against main's {s3['lost_crossings']['main']} (the line: "
            f"{s3['lost_crossings']['main'] + sr.LOST_MARGIN})") in t  # fmt: skip


def test_addendum_9_stage_2_gates_are_addendum_6s_and_8s_rows():
    """main is addendum 6's row and the guard addendum 8's on every cube and the zone, so only the gate is new."""
    d, a6, a8 = gate_record(), copies_record(), guard_record()
    for s, cubes in d["cubes"].items():
        for c, r in cubes.items():
            assert a9_plain(r["rows"]["main"]) == a6["cubes"][s][c]["rows"]["main"], c
            assert a9_plain(r["rows"]["guard"]) == a8["cubes"][s][c]["rows"]["guard"], c
    for a, rec in (("main", a6), ("guard", a8)):
        assert a9_plain(d["zone"]["rows"][a]) == rec["zone"]["rows"][a]
    assert ("main wrote addendum 6's row and the guard addendum 8's row exactly (the switching-fiber counts aside, "
            "which neither addendum measured)") in a9_stage2()  # fmt: skip


def test_addendum_9_stage_2_per_cube_table_is_the_record():
    d, t, d1 = gate_record(), a9_stage2(), identity_record()
    bound = d1["gate"]["by_statistic"]["crossing"]["bound"]
    for s, cubes in d["cubes"].items():
        for c, r in cubes.items():
            beyond = len(a9_beyond_guard(a9_stage1_joins(d1, s, c), bound))
            assert a9_cube_line(c, r, beyond) in t, c
            # The table's yes or no is the record's own: the switching-fiber counts are the guard's on every cube.
            assert r["rows"]["gate"]["switches"] == r["rows"]["guard"]["switches"]
    assert sum(a9_plain(r["rows"]["gate"]) == a9_plain(r["rows"]["guard"])
               for r in d["cubes"]["scroll3"].values()) == d["scroll3"]["same_as_guard"]  # fmt: skip
    z = d["zone"]
    ck = z["checks"]
    assert not any(ck["gate"]["restored_by_stitch"][1:]) and not any(ck["guard"]["restored_by_stitch"][1:])  # fmt: skip
    zb = len(a9_beyond_guard(a9_stage1_joins(d1, "zone", "zone"), bound))
    assert (f"On the zone, the gate restored {ck['gate']['restored_by_stitch'][0]} trimmed splines at its first stitch "
            f"and none after (the guard: {ck['guard']['restored_by_stitch'][0]}), where stage 1 found {zb} trim joins "
            f"crossing over 0.7 within the guard's 1 voxel") in t  # fmt: skip
    assert (f"Its check's failing fibers went {', '.join(map(str, ck['gate']['failed_by_round']))} (the guard's: "
            f"{', '.join(map(str, ck['guard']['failed_by_round']))})") in t  # fmt: skip
    rows = z["rows"]
    assert z["kept"]["gate"]["not_kept"] == 0 and ck["gate"]["kept"]
    assert (f"It lost or absorbed none of main's {z['kept']['gate']['fibers']:,} fibers and wrote "
            f"{rows['gate']['zone']['written']:,} (the guard: {rows['guard']['zone']['written']:,})") in t  # fmt: skip
    assert rows["gate"]["cube"] == rows["guard"]["cube"]
    assert rows["gate"]["switches"] == rows["guard"]["switches"]
    assert (f"Its row on the zone's cube is the guard's, and both write {rows['gate']['switches']} switching fibers "
            f"there against main's {rows['main']['switches']}") in t  # fmt: skip
    sec = z["seconds"]
    assert (f"The gate arm ran {sec['gate']:.1f} s, the guard {sec['guard']:.1f} s and main {sec['main']:.1f} s") in t  # fmt: skip


def test_addendum_9_stage_2_figure_table_is_the_record_and_addendum_8s():
    d, t, a8, a6 = gate_record(), a9_stage2(), guard_record(), copies_record()
    mine, theirs = a4_figures(d, A9), a4_figures(a8_merged(a8, a6), A8)
    assert set(mine) == set(theirs)
    for label, (m, g, x) in mine.items():
        # main's and the guard's columns are addendum 8's figures: both reproduced.
        assert (m, g) == (theirs[label][0], theirs[label][2]), label
        assert f"| {label} | {m} | {g} | {x} |" in t, label


def test_addendum_9_predictions_table_is_the_registration_applied_to_the_records():
    reg, t = flat(REGISTRATION), a9_stage2()
    for claim in ("1. `GATE_SEPARATES`. Moderate.",
                  "2. The chosen statistic is drift or crossing, not max. Moderate",
                  "3. At most 2% of Scroll 3's labelled trim joins are `different`. Moderate",
                  "4. At least 60% of Scroll 3's trim joins are labelled (`same` or `different`). Low",
                  "5. Stage 2: `GATE_KEEPS_THE_GAIN`. Moderate.",
                  "6. Stage 2: on Scroll 3 the gate writes no more switching fibers in total than main. Low."):  # fmt: skip
        assert claim in reg, claim
    for name, measured, held in a9_predictions(identity_record(), gate_record()):
        assert (
            f"| {name} " in t and f"| {measured} | {'yes' if held else 'no'} |" in t
        ), name


def test_addendum_9_stage_2_what_it_shows_is_the_record():
    d, t, d1 = gate_record(), a9_stage2(), identity_record()
    bound = d1["gate"]["by_statistic"]["crossing"]["bound"]
    med = statistics.median
    runs = a9_runs(d)
    where = {c: ("zone" if c == "zone" else s) for s, cs in d["cubes"].items() for c in cs} | {"zone": "zone"}  # fmt: skip
    beyond = {c: a9_beyond_guard(a9_stage1_joins(d1, where[c], c), bound) for c in runs}  # fmt: skip

    # 1. Where the gate acts: exactly where stage 1 found joins beyond the guard's.
    acts = {c for c, r in runs.items() if a9_restored(r, "gate") > a9_restored(r, "guard")}  # fmt: skip
    assert acts == {c for c, b in beyond.items() if b}
    assert all(a9_restored(r, "gate") >= a9_restored(r, "guard") for r in runs.values())
    s3, cf = d["cubes"]["scroll3"], d["cubes"]["confirm"]

    def acted(cs):
        return sum(c in acts for c in cs)

    def total(cs, arm):
        return sum(a9_restored(r, arm) for r in cs.values())

    z = d["zone"]
    assert (f"3 on Scroll 3 ({total(s3, 'gate')} restored against the guard's {total(s3, 'guard')}), 5 on Scrolls 1 "
            f"and 5 ({total(cf, 'gate')} against {total(cf, 'guard')}), and the zone ({a9_restored(z, 'gate')} against "
            f"{a9_restored(z, 'guard')})") in t and (acted(s3), acted(cf)) == (3, 5)  # fmt: skip
    rest = [r for c, r in runs.items() if c not in acts]
    assert len(rest) == 10 and "zone" in acts
    assert all(r["checks"]["gate"]["restored_by_stitch"] == r["checks"]["guard"]["restored_by_stitch"] for r in rest)  # fmt: skip
    assert all(r["rows"]["gate"] == r["rows"]["guard"] for r in rest)
    assert (
        f"On the other {len(rest)} cubes it restored what the guard restored and wrote the guard's row exactly"
        in t
    )
    assert all(
        not any(r["checks"]["gate"]["restored_by_stitch"][1:]) for r in runs.values()
    )
    assert all(len(r["checks"]["gate"]["failed_by_round"]) == len(r["checks"]["guard"]["failed_by_round"])
               for r in runs.values())  # fmt: skip

    # 2. What it changes where it acts.
    cubes = {c: r for c, r in runs.items() if c != "zone"}
    differ = sorted(c for c in acts - {"zone"} if cubes[c]["rows"]["gate"] != cubes[c]["rows"]["guard"])  # fmt: skip
    assert len(acts - {"zone"}) == 8 and len(differ) == 4
    assert z["rows"]["gate"]["cube"] == z["rows"]["guard"]["cube"]
    assert (
        "Of the 8 cubes where it acts, its row is the guard's on 4 and on the zone's cube"
        in t
    )
    rows = {c: cubes[c]["rows"] for c in differ}
    a, b, c5, c6 = differ[0], differ[1], differ[2], differ[3]
    assert a == "s3_00994_01994_00494_512" and b == "s3_00994_02494_01494_512"
    assert (c5, c6) == ("s5_08997_02497_04997_256", "s5_11497_05497_03997_256")
    merges = [rows[a][x]["tol2"]["merges"] for x in ("gate", "guard")]
    assert merges[0] == merges[1] - 1
    assert (
        f"on `{a}` it makes one fewer merge at τ = 2 ({merges[0]} against {merges[1]})"
        in t
    )

    def pts(c):
        return 100 * (gain(rows[c], "gate", "main") - gain(rows[c], "guard", "main"))

    def broke_one(c):
        g, h = rows[c]["gate"]["crossings"], rows[c]["guard"]["crossings"]
        return (g["whole"], g["broken"], g["lost"]) == (
            h["whole"] - 1,
            h["broken"] + 1,
            h["lost"],
        )

    assert (
        broke_one(b) and rows[b]["gate"]["written"] == rows[b]["guard"]["written"] + 1
    )
    assert (f"on `{b}` it writes one more fiber and breaks one face crossing the guard keeps whole, "
            f"{pts(b):.2f} points at τ = 4").replace("-", "−") in t  # fmt: skip
    assert broke_one(c5) and rows[c5]["gate"]["written"] == rows[c5]["guard"]["written"]
    assert (f"on `{c5}` it breaks one crossing the guard keeps whole, {pts(c5):.2f} points at τ = 4 "
            f"({pct(gain(rows[c5], 'gate', 'main'))} against {pct(gain(rows[c5], 'guard', 'main'))})").replace("-", "−") in t  # fmt: skip
    t2 = [rows[c6][x]["tol2"]["erl_merge_penalized"] for x in ("gate", "guard")]
    assert (
        rows[c6]["gate"]["tol4"]["erl_merge_penalized"]
        == rows[c6]["guard"]["tol4"]["erl_merge_penalized"]
    )
    assert (
        f"on `{c6}` ERLpen at τ = 2 is {t2[0]} against {t2[1]}, and at τ = 4 unchanged"
        in t
    )
    assert all(r["rows"]["gate"]["crossings"]["lost"] == r["rows"]["guard"]["crossings"]["lost"] for r in cubes.values())  # fmt: skip
    s3sum = d["scroll3"]
    assert s3sum["median_gain_tol4"] == s3sum["guard_median_gain_tol4"]
    assert (
        f"On Scroll 3 its median gain at τ = 4 is the guard's, +{100 * s3sum['median_gain_tol4']:.2f}%"
        in t
    )
    g2 = {x: {c: gain(r["rows"], x, "main", "tol2") for c, r in s3.items()} for x in ("guard", "gate")}  # fmt: skip
    middle = {x: sorted(g2[x], key=g2[x].get)[3:5] for x in g2}
    assert middle["guard"] == middle["gate"] and b in middle["gate"]
    assert all(g2["gate"][c] == g2["guard"][c] for c in middle["gate"] if c != b)
    assert (f"At τ = 2 the median fell from +{100 * med(g2['guard'].values()):.2f}% to "
            f"+{100 * med(g2['gate'].values()):.2f}%: `{b}` is one of the two cubes the median is taken between") in t  # fmt: skip

    def labels(cs):
        found = [j["label"] for c in cs for j in beyond[c]]
        return {lab: found.count(lab) for lab in LABELS}

    l3, l15 = labels(s3), labels(cf)
    assert l3["different"] == l15["different"] == labels(["zone"])["different"] == 0
    assert (f"on Scroll 3, {l3['same']} `same` and {l3['unassigned']} `unassigned`; on Scrolls 1 and 5, "
            f"{l15['same']} `same` and {l15['unassigned']} `unassigned`; none `different`") in t  # fmt: skip
    # Stage 1's own count of what the gate refuses beyond the median guard on Scroll 3.
    ref = d1["scroll3"]["refused"]
    assert l3["same"] + l3["unassigned"] == ref["trim_not_by_median"]

    # 3. The time.
    over_guard = [r["seconds"]["gate"] / r["seconds"]["guard"] for r in cubes.values()]
    over_main = [r["seconds"]["gate"] / r["seconds"]["main"] for r in cubes.values()]
    zs = z["seconds"]
    assert (f"The gate arm took {med(over_guard):.2f} times the guard's time at the median over the eighteen cubes "
            f"({min(over_guard):.2f} to {max(over_guard):.2f}) and {zs['gate'] / zs['guard']:.2f} times on the zone; "
            f"against main, {med(over_main):.2f} times ({min(over_main):.2f} to {max(over_main):.2f})") in t  # fmt: skip

    # 4. Switching fibers.
    assert all(r["rows"]["gate"]["switches"] == r["rows"]["guard"]["switches"] for r in runs.values())  # fmt: skip
    more = {
        c
        for c, r in runs.items()
        if r["rows"]["gate"]["switches"] > r["rows"]["main"]["switches"]
    }
    assert all(
        runs[c]["rows"]["gate"]["switches"] == runs[c]["rows"]["main"]["switches"] + 1
        for c in more
    )
    assert sum(c in s3 for c in more) == 2 and more - set(s3) == {
        "s1_08994_02494_03494_512",
        "zone",
    }
    assert all(
        r["rows"]["gate"]["switches"] >= r["rows"]["main"]["switches"]
        for r in runs.values()
    )
    sw = s3sum["switches"]
    assert sw["gate"] - sw["main"] == 2 and "So prediction 6 failed by two" in t


def test_the_strategy_paragraph_states_addendum_9():
    d, d1 = gate_record(), identity_record()
    t = (
        flat(ROOT / "docs/RESEARCH_STRATEGY.md")
        .split("[Finding 140]", 1)[1]
        .split("- [Finding", 1)[0]
    )
    chosen = d1["gate"]["by_statistic"][d1["gate"]["chosen"]]
    assert (f"`{d1['verdict']}`, by {d1['gate']['chosen']} (bound {chosen['bound']:g} voxels; the replay: "
            f"{chosen['replay']:.2f})") in t  # fmt: skip
    trim = a9_joins(d1["cubes"]["scroll3"])
    labelled = [j for j in trim if j["label"] != "unassigned"]
    different = [j for j in labelled if j["label"] == "different"]
    assert all(j["crossing"] == 0 for j in different)
    assert (f"Of Scroll 3's {len(labelled)} labelled trim joins, {len(different)} are `different`, and none of those "
            "crosses") in t  # fmt: skip
    s3 = d["scroll3"]
    same = s3["same_as_guard"] + d["confirm"]["same_as_guard"]
    assert f"`{jg.GATE_COMMIT}`" in t and f"`{d['verdict']}`" in t
    assert (f"ERLpen at τ = 4 rose on {s3['up_tol4']} of 8 Scroll-3 cubes by a median +{100 * s3['median_gain_tol4']:.2f}% "
            f"(the guard: +{100 * s3['guard_median_gain_tol4']:.2f}%), with {s3['lost_crossings']['gate']} crossings "
            f"lost, and the gate wrote the guard's row on {same} of the eighteen cubes") in t  # fmt: skip
    assert "### Stage 2 (decided): `GATE_KEEPS_THE_GAIN`" in REPORT.read_text()


LINE_RECORD = ROOT / "reports/afv_generator_join_line.json"
PAIRS_RECORD = ROOT / "reports/afv_generator_join_line_pairs.json"
_jl_spec = importlib.util.spec_from_file_location(
    "afv_generator_join_line", ROOT / "scripts/afv_generator_join_line.py"
)
assert _jl_spec and _jl_spec.loader
jl = importlib.util.module_from_spec(_jl_spec)
_jl_spec.loader.exec_module(jl)
A10 = ("main", "gate", "line")


def line_record() -> dict:
    return json.loads(LINE_RECORD.read_text())


def pairs_record() -> dict:
    return json.loads(PAIRS_RECORD.read_text())


def addendum10() -> str:
    return flat().split("## Addendum 10", 1)[1]


def a10_merged(d: dict, a9: dict) -> dict:
    """Addendum 10's record with addendum 9's gate rows, checks and time beside the line's: the gate was not run
    again."""

    def merged(r: dict, g: dict) -> dict:
        return {
            **r,
            "rows": {**r["rows"], "gate": g["rows"]["gate"]},
            "checks": {**r["checks"], "gate": g["checks"]["gate"]},
            "seconds": {**r["seconds"], "gate": g["seconds"]["gate"]},
        }

    cubes = {
        s: {c: merged(r, a9["cubes"][s][c]) for c, r in cs.items()}
        for s, cs in d["cubes"].items()
    }
    return {**d, "cubes": cubes, "zone": merged(d["zone"], a9["zone"])}


def a10_newly(joins: list[dict], bound: float) -> list[dict]:
    """Addendum 9's stage-1 trim joins over the line and within the guard's 1 voxel that do not cross by more than
    the bound: the joins the line refuses and the gate does not."""
    return [j for j in joins if jl.JOIN_MEDIAN < j["median"] <= ji.tjd.LINE and j["crossing"] <= bound + 1e-9]  # fmt: skip


def a10_cube_line(cube: str, r: dict, newly: int) -> str:
    """One per-cube row of the line beside the gate, from the merged record."""
    rows, ck = r["rows"], r["checks"]
    erl = [str(rows["main"]["tol4"]["erl_merge_penalized"])] + [
        f"{rows[a]['tol4']['erl_merge_penalized']} ({pct(gain(rows, a, 'main'))})"
        for a in ("gate", "line")
    ]

    def both(k):
        return " / ".join(", ".join(map(str, ck[a][k])) for a in ("gate", "line"))

    same = rows["line"] == rows["gate"]
    dup = " / ".join(f"{rows[a]['duplicated_share']:.3f}" for a in A10)
    lost = " / ".join(str(rows[a]["crossings"]["lost"]) for a in A10)
    switching = " / ".join(str(rows[a]["switches"]) for a in A10)
    seconds = f"{r['seconds']['main']:.1f} / {r['seconds']['line']:.1f}"
    return (f"| `{cube}` | {' | '.join(erl)} | {newly} | {both('restored_by_stitch')} | {'yes' if same else 'no'} | "
            f"{both('failed_by_round')} | {dup} | {lost} | {switching} | {seconds} |")  # fmt: skip


def a10_pair_line(p: dict) -> str:
    a, b = p["pair"]
    return (f"| `{p['cube']}` | {a} and {b} | {p['closest']:.3f} | {p['within_1_vx']:g} | {p['placements']} | "
            f"{p['main_joins']} | {p['spliced']['1.0']} | {p['spliced']['0.8']} |")  # fmt: skip


def a10_runs(m: dict) -> dict:
    return {
        **{c: r for cs in m["cubes"].values() for c, r in cs.items()},
        "zone": m["zone"],
    }


def a10_newly_by_run(d1: dict, bound: float) -> dict:
    out = {
        c: a10_newly(r["trim_overlaps"], bound)
        for cs in d1["cubes"].values()
        for c, r in cs.items()
    }
    return {**out, "zone": a10_newly(d1["zone_run"]["trim_overlaps"], bound)}


def test_addendum_10_verdict_is_the_registered_rule_applied_to_its_record():
    d, a9, t = line_record(), gate_record(), addendum10()
    assert (d["finding"], d["addendum"]) == (140, 10)
    assert d["problems"] == [] and d["missing"] == []
    runs = {**{c: r for cs in d["cubes"].values() for c, r in cs.items()}}
    anywhere = (
        sum(r["kept"]["line"]["not_kept"] for r in runs.values())
        + d["zone"]["kept"]["line"]["not_kept"]
    )
    assert d["not_kept_with_line_anywhere"] == anywhere == 0
    assert d["verdict"] == jl.verdict(d["scroll3"], anywhere) == "LINE_KEEPS_THE_GAIN"
    for s in ("scroll3", "confirm"):
        assert set(d["cubes"][s]) == set(sr.SETS[s][0])
        assert d[s] == jl.summary(d["cubes"][s], a9["cubes"][s])
    assert d["lines"] == {
        "join_median": 0.8,
        "up": 7,
        "gate_margin": 0.005,
        "lost_margin": 18,
        "switch_run": 15,
    }
    package = {"line_stitch": jl.LINE_STITCH_SHA256, **sr.PACKAGE_2434_SHA256}
    assert d["sha256"] == package
    for r in runs.values():
        assert (
            r["addendum"] == 10
            and r["reproduced"]
            and r["problems"] == []
            and r["sha256"] == package
        )
        assert r["checks"]["line"]["main_identical"]
    assert d["zone"]["checks"]["line"]["main_identical"]
    s3 = d["scroll3"]
    assert (
        f"`{jl.LINE_COMMIT}`" in t and f"(sha256 `{jl.LINE_STITCH_SHA256[:8]}…`)" in t
    )
    assert f"**Decision `{d['verdict']}`.**" in t
    g = s3["gate_median_gain_tol4"]
    assert (f"ERLpen at τ = 4 rose over main on {s3['up_tol4']} of 8 cubes, by a median +{100 * s3['median_gain_tol4']:.2f}% "
            f"(the gate's: +{100 * g:.2f}%; the rule's bar: +{100 * (g - sr.GUARD_MARGIN):.2f}%), and "
            f"{s3['lost_crossings']['line']} crossings were lost against main's {s3['lost_crossings']['main']} (the bar: "
            f"{s3['lost_crossings']['main'] + sr.LOST_MARGIN})") in t  # fmt: skip
    reg = flat(REGISTRATION)
    quoted = ("the numbers and `a3ada154c` go to the owner. A push, a reply to the eighth review and a body edit on "
              "#2711 are the owner's decision. This is the last revision: if villa's review blocks it, #2711 is closed.")  # fmt: skip
    assert quoted in reg and f'"{quoted}"' in t


def test_addendum_10_main_is_addendum_9s_row_switches_and_all():
    d, a9 = line_record(), gate_record()
    for s, cubes in d["cubes"].items():
        for c, r in cubes.items():
            assert r["rows"]["main"] == a9["cubes"][s][c]["rows"]["main"], c
    assert d["zone"]["rows"]["main"] == a9["zone"]["rows"]["main"]
    assert ("main wrote addendum 9's row exactly, its switching-fiber count included, and the line's own stitch of "
            "main wrote main's fibers exactly") in addendum10()  # fmt: skip


def test_addendum_10_switch_shares_use_each_arms_written_paths():
    merged = a10_merged(line_record(), gate_record())
    report = (ROOT / "reports/afv_generator_seam_cost.md").read_text()

    def counts(row):
        # The zone scorer clips only for the inner cube metrics.
        return row["switches"], row.get("zone", row)["written"]

    for label, cases in (
        ("Scroll 3", merged["cubes"]["scroll3"].values()),
        ("Scrolls 1 and 5", merged["cubes"]["confirm"].values()),
        ("Default zone", [merged["zone"]]),
    ):
        totals = []
        for arm in A10:
            switches, written = zip(
                *(counts(c["rows"][arm]) for c in cases), strict=True
            )
            n, d = sum(switches), sum(written)
            totals.append(f"{n}/{d} ({100 * n / d:.3f}%)")

        up = tied = down = unchanged = 0
        for case in cases:
            a = counts(case["rows"]["main"])
            b = counts(case["rows"]["line"])
            delta = Fraction(*b) - Fraction(*a)
            up += delta > 0
            tied += delta == 0
            down += delta < 0
            unchanged += delta > 0 and a[0] == b[0]
        fields = [label, *totals, f"{up} / {tied} / {down}", str(unchanged)]
        assert "| " + " | ".join(fields) + " |" in report


def test_addendum_10_per_cube_table_and_zone_are_the_records():
    d, a9, d1, t = line_record(), gate_record(), identity_record(), addendum10()
    m = a10_merged(d, a9)
    bound = d1["gate"]["by_statistic"]["crossing"]["bound"]
    newly = a10_newly_by_run(d1, bound)
    for s, cubes in m["cubes"].items():
        for c, r in cubes.items():
            assert a10_cube_line(c, r, len(newly[c])) in t, c
    z = m["zone"]
    ck = z["checks"]
    assert not any(ck["line"]["restored_by_stitch"][1:]) and not any(
        ck["gate"]["restored_by_stitch"][1:]
    )
    assert (f"On the zone, the line restored {ck['line']['restored_by_stitch'][0]} trimmed splines at its first stitch "
            f"and none after (the gate: {ck['gate']['restored_by_stitch'][0]}), where stage 1 found {len(newly['zone'])} "
            "trim joins it refuses and the gate does not") in t  # fmt: skip
    assert (f"Its check's failing fibers went {', '.join(map(str, ck['line']['failed_by_round']))} (the gate's: "
            f"{', '.join(map(str, ck['gate']['failed_by_round']))})") in t  # fmt: skip
    rows = z["rows"]
    assert z["kept"]["line"]["not_kept"] == 0 and ck["line"]["kept"]
    assert (f"It lost or absorbed none of main's {z['kept']['line']['fibers']:,} fibers and wrote "
            f"{rows['line']['zone']['written']:,} (the gate: {rows['gate']['zone']['written']:,})") in t  # fmt: skip
    assert (
        rows["line"]["cube"] == rows["gate"]["cube"]
        and rows["line"]["switches"] == rows["gate"]["switches"]
    )
    assert (f"Its row on the zone's cube is the gate's, and both write {rows['line']['switches']} switching fibers "
            f"there against main's {rows['main']['switches']}") in t  # fmt: skip
    sec, a9z = z["seconds"], a9["zone"]["seconds"]
    assert (f"The line arm ran {sec['line']:.1f} s and main {sec['main']:.1f} s (in addendum 9's run, the gate "
            f"{a9z['gate']:.1f} s and main {a9z['main']:.1f} s)") in t  # fmt: skip


def test_addendum_10_figure_table_is_the_records():
    d, a9, t = line_record(), gate_record(), addendum10()
    mine = a4_figures(a10_merged(d, a9), A10)
    theirs = a4_figures(a9, A9)
    for label, (m, g, x) in mine.items():
        assert (m, g) == (theirs[label][0], theirs[label][2]), (
            label
        )  # main reproduced; the gate is addendum 9's
        assert f"| {label} | {m} | {g} | {x} |" in t, label


def a10_predictions(d: dict, a9: dict, d1: dict) -> list[tuple[str, str, bool]]:
    m = a10_merged(d, a9)
    bound = d1["gate"]["by_statistic"]["crossing"]["bound"]
    newly = a10_newly_by_run(d1, bound)
    cubes = {c: r for cs in m["cubes"].values() for c, r in cs.items()}
    predicted = [c for c in cubes if not newly[c]]
    same = [
        c for c in predicted if cubes[c]["rows"]["line"] == cubes[c]["rows"]["gate"]
    ]
    s3 = d["scroll3"]
    over = statistics.median(
        r["seconds"]["line"] / r["seconds"]["main"] for r in cubes.values()
    )
    return [
        ("P1", str(d["not_kept_with_line_anywhere"]), d["not_kept_with_line_anywhere"] == 0),
        ("P2", f"`{d['verdict']}`", d["verdict"] == "LINE_KEEPS_THE_GAIN"),
        ("P3", f"+{100 * s3['median_gain_tol4']:.2f}% against +{100 * s3['gate_median_gain_tol4']:.2f}%",
         abs(s3["median_gain_tol4"] - s3["gate_median_gain_tol4"]) <= 0.002),
        ("P4", f"{len(same)} of {len(predicted)}", len(same) == len(predicted) == 8),
        ("P5", str(s3["switches"]["line"]), s3["switches"]["line"] <= s3["switches"]["gate"] == 79),
        ("P6", f"{over:.2f} times", over <= 2),
    ]  # fmt: skip


def test_addendum_10_predictions_table_is_the_registration_applied_to_the_records():
    reg, t = flat(REGISTRATION), addendum10()
    for claim in ("1. With the line, no fiber main writes is lost or absorbed anywhere. High",
                  "2. `LINE_KEEPS_THE_GAIN`. Moderate to high",
                  "3. The line's median gain at tolerance 4 on Scroll 3 is within 0.2 points of the gate's (+4.01%). Moderate.",
                  "4. The line writes the gate's row exactly on at least the 3 Scroll-3 cubes and the 5 Scroll-1 and 5 cubes",
                  "5. On Scroll 3 the line writes no more switching fibers in total than the gate's 79. Low.",
                  "6. The line takes at most twice `main`'s time at the median over the eighteen cubes. Moderate to high"):  # fmt: skip
        assert claim in reg, claim
    for name, measured, held in a10_predictions(
        line_record(), gate_record(), identity_record()
    ):
        assert (
            f"| {name} " in t and f"| {measured} | {'yes' if held else 'no'} |" in t
        ), name


def test_addendum_10_what_it_shows_is_the_record():
    d, a9, d1, t = line_record(), gate_record(), identity_record(), addendum10()
    m = a10_merged(d, a9)
    bound = d1["gate"]["by_statistic"]["crossing"]["bound"]
    newly = a10_newly_by_run(d1, bound)
    runs = a10_runs(m)
    acts = {
        c for c, r in runs.items() if a9_restored(r, "line") > a9_restored(r, "gate")
    }
    assert acts == {c for c, j in newly.items() if j}
    assert all(a9_restored(r, "line") >= a9_restored(r, "gate") for r in runs.values())
    s3, cf = m["cubes"]["scroll3"], m["cubes"]["confirm"]

    def total(cs, arm):
        return sum(a9_restored(r, arm) for r in cs.values())

    z = m["zone"]
    assert (f"{sum(c in acts for c in s3)} on Scroll 3 ({total(s3, 'line')} restored against the gate's "
            f"{total(s3, 'gate')}), {sum(c in acts for c in cf)} on Scrolls 1 and 5 ({total(cf, 'line')} against "
            f"{total(cf, 'gate')}), and the zone ({a9_restored(z, 'line')} against {a9_restored(z, 'gate')})") in t  # fmt: skip
    rest = [r for c, r in runs.items() if c not in acts]
    assert len(rest) == 8 and all(r["checks"]["line"]["restored_by_stitch"] == r["checks"]["gate"]["restored_by_stitch"] for r in rest)  # fmt: skip
    assert all(r["rows"]["line"] == r["rows"]["gate"] for r in rest)
    assert all(
        not any(r["checks"]["line"]["restored_by_stitch"][1:]) for r in runs.values()
    )
    assert all(len(r["checks"]["line"]["failed_by_round"]) == len(r["checks"]["gate"]["failed_by_round"]) for r in runs.values())  # fmt: skip
    cubes = {c: r for c, r in runs.items() if c != "zone"}
    same = [
        c
        for c in acts - {"zone"}
        if cubes[c]["rows"]["line"] == cubes[c]["rows"]["gate"]
    ]
    assert (
        len(acts - {"zone"}) == 10
        and len(same) == 2
        and z["rows"]["line"]["cube"] == z["rows"]["gate"]["cube"]
    )
    assert (
        "Of the 10 cubes where it acts, its row is the gate's on 2 and on the zone's cube"
        in t
    )
    for r in cubes.values():
        a, b = r["rows"]["line"], r["rows"]["gate"]
        assert (a["written"], a["crossings"], a["switches"], a["tol2"]["merges"], a["tol4"]["merges"]) == (
            b["written"], b["crossings"], b["switches"], b["tol2"]["merges"], b["tol4"]["merges"])  # fmt: skip
    moved = [c for c, r in cubes.items() if r["rows"]["line"]["tol4"]["erl_merge_penalized"] != r["rows"]["gate"]["tol4"]["erl_merge_penalized"]]  # fmt: skip
    (c,) = moved
    e = [cubes[c]["rows"][a]["tol4"]["erl_merge_penalized"] for a in ("gate", "line")]
    assert f"ERLpen at τ = 4 moves on one cube, `{c}`, from {e[0]} to {e[1]}" in t
    zw = {a: z["rows"][a]["zone"] for a in ("gate", "line")}
    assert zw["line"]["written"] - zw["gate"]["written"] == 2
    assert (f"the written-twice share goes from {zw['gate']['duplicated_share']} to {zw['line']['duplicated_share']}") in t  # fmt: skip

    def labels(cs):
        found = [j["label"] for c in cs for j in newly[c]]
        return {lab: found.count(lab) for lab in LABELS}

    l3, l15, lz = labels(s3), labels(cf), labels(["zone"])
    assert l3["different"] == l15["different"] == lz["different"] == 0
    assert (f"on Scroll 3, {l3['same']} `same` and {l3['unassigned']} `unassigned`; on Scrolls 1 and 5, "
            f"{l15['same']} `same` and {l15['unassigned']} `unassigned`; on the zone, {lz['unassigned']} `unassigned`; "
            "none `different`") in t and lz["same"] == 0  # fmt: skip
    over = [r["seconds"]["line"] / r["seconds"]["main"] for r in cubes.values()]
    gate_over = [r["seconds"]["gate"] / a9r["seconds"]["main"] for r, a9r in
                 ((r, a9["cubes"][s][c]) for s, cs in m["cubes"].items() for c, r in cs.items())]  # fmt: skip
    zs, a9z = z["seconds"], a9["zone"]["seconds"]
    assert (f"The line arm took {statistics.median(over):.2f} times main's time at the median over the eighteen cubes "
            f"({min(over):.2f} to {max(over):.2f}) and {zs['line'] / zs['main']:.2f} times on the zone; addendum 9's gate "
            f"took {statistics.median(gate_over):.2f} times ({min(gate_over):.2f} to {max(gate_over):.2f}) and "
            f"{a9z['gate'] / a9z['main']:.2f} times") in t  # fmt: skip


def test_addendum_10_pair_sweep_is_its_record():
    p, t = pairs_record(), addendum10()
    assert (p["finding"], p["addendum"], p["part"], p["line_commit"]) == (
        140,
        10,
        "pairs",
        jl.LINE_COMMIT,
    )
    assert p["sha256"]["stitch"] == jl.LINE_STITCH_SHA256 and len(p["cubes"]) == 21
    near = sum(v["within_near"] for v in p["pairs_by_cube"].values())
    close = sum(v["at_most_1.0"] for v in p["pairs_by_cube"].values())
    assert close == p["totals"]["pairs"] == len(p["swept"])
    assert (f"ScrollGT's {len(p['cubes'])} fiber cubes hold {near} pairs of distinct annotated fibers that come within 1.5 "
            f"voxels of each other, and {close} whose closest 24-voxel stretch lies within 1.0 voxel") in t  # fmt: skip
    assert f"{p['totals']['placements']:,} placements in all" in t
    for row in p["swept"]:
        assert a10_pair_line(row) in t, row["pair"]
        assert row["placements"] == len(row["rows"])
        assert row["spliced"] == {
            k: sum(x[k]["spliced"] for x in row["rows"]) for k in ("0.8", "1.0")
        }
    (pair,) = [r for r in p["swept"] if sorted(r["pair"]) == [261, 777]]
    spliced = sorted(
        (x["seam"], x["roles"], x["bend"]) for x in pair["rows"] if x["1.0"]["spliced"]
    )
    assert (
        spliced == [(s, "a|b", 1.6) for s in (347, 348, 349, 350)]
        and pair["pair"][0] == 777
    )
    joins = sorted({x["seam"] for x in pair["rows"] if x["main_joins"]})
    assert joins == [308, *range(345, 356), 368]
    assert (f"the trim spliced the pair at {pair['spliced']['1.0']} of {pair['placements']} placements, the eighth "
            f"review's seams 347 to 350 with its bend order; at 0.8, at none. main itself joins the pair at "
            f"{pair['main_joins']} placements, with the seam at x 308, 345 to 355 and 368") in t  # fmt: skip
    retraces = [r for r in p["swept"] if r["cube"] == "s1_00497_02497_02997_256"]
    others = [r for r in p["swept"] if r not in retraces and r is not pair]
    assert len(retraces) == 5 and all(
        r["spliced"] == {"0.8": 0, "1.0": 0} and r["main_joins"] == 0 for r in others
    )
    s1, s8 = (sum(r["spliced"][k] for r in retraces) for k in ("1.0", "0.8"))
    mj = [r["main_joins"] for r in retraces]
    assert (f"({s1} placements at 1 voxel, {s8} at 0.8), and main joins them itself at {min(mj)} to {max(mj)} "
            "placements each") in t  # fmt: skip
    w = [r["within_1_vx"] for r in retraces]
    assert (
        f"with {min(w):g} to {max(w):g} voxels of them within 1 voxel of each other"
        in t
    )
    assert p["totals"]["pairs_spliced"] == {"0.8": 5, "1.0": 6}


def test_the_strategy_paragraph_states_addendum_10():
    d, a9, p = line_record(), gate_record(), pairs_record()
    t = (
        flat(ROOT / "docs/RESEARCH_STRATEGY.md")
        .split("[Finding 140]", 1)[1]
        .split("- [Finding", 1)[0]
    )
    s3, cf = d["scroll3"], d["confirm"]
    assert f"`{jl.LINE_COMMIT}`" in t and f"`{d['verdict']}`" in t
    assert (f"ERLpen at τ = 4 rose on {s3['up_tol4']} of 8 Scroll-3 cubes by a median +{100 * s3['median_gain_tol4']:.2f}% "
            f"(the gate: +{100 * s3['gate_median_gain_tol4']:.2f}%), with {s3['lost_crossings']['line']} crossings lost, "
            f"and the line wrote the gate's row on {s3['same_as_gate'] + cf['same_as_gate']} of the eighteen cubes") in t  # fmt: skip
    (pair,) = [r for r in p["swept"] if sorted(r["pair"]) == [261, 777]]
    assert (f"({p['totals']['pairs']} pairs, {p['totals']['placements']:,} placements), the review's construction splices "
            f"777/261 at {pair['spliced']['1.0']} placements at 1 voxel and at none at 0.8") in t and pair["spliced"]["0.8"] == 0  # fmt: skip
    assert (
        p["totals"]["pairs_spliced"]["0.8"] == 5
        and "at 0.8 only five pairs in one Scroll-1 cube" in t
    )
