"""Finding 158's report says what its record holds, and its verdict is the registered rule's."""

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def words(path: str) -> str:
    return " ".join((ROOT / path).read_text().split()).replace("−", "-")


RECORD = json.loads((ROOT / "reports/new_reconstruction_ink.json").read_text())
REPORT = words("reports/new_reconstruction_ink.md")
REGISTRATION = words(RECORD["registration"])
INK, V3 = RECORD["readers"]["ink9um"], RECORD["readers"]["reader_v3"]
SHARP = RECORD["sharpness"]


def compare_module():
    before = sys.modules.pop("compare", None)
    sys.path.insert(0, str(ROOT / "repro/new_reconstruction"))
    try:
        import compare

        return compare
    finally:
        sys.path.pop(0)
        sys.modules.pop("compare", None)
        if before is not None:
            sys.modules["compare"] = before


def signed(x: float) -> str:
    return f"{x:+.4f}"


def test_the_verdict_is_the_registered_rule_s():
    c = compare_module()
    for reader in (INK, V3):
        assert c.verdict(reader["all"]["change"], reader["all"]["interval_95"]) == reader["verdict"]  # fmt: skip
    assert RECORD["verdict"] == INK["verdict"] == "NEW_READS_BETTER"
    assert all(RECORD["checks"].values()) and len(RECORD["checks"]) == 4
    assert "**Verdict: `NEW_READS_BETTER`.** I had given that 20%." in REPORT
    assert "`NEW_READS_BETTER` 20%" in REGISTRATION
    assert "change of +0.02 or more, interval above 0" in REGISTRATION and c.GAIN == 0.02  # fmt: skip
    assert f"commit `{RECORD['registration_commit'][:8]}`" in REPORT


def test_every_row_of_the_main_table():
    rows = [("**`ink_9um`, all 26**", INK["all"]), ("PHerc. 0009B", INK["by_scroll"]["PHerc0009B"]), ("PHerc. 0343P", INK["by_scroll"]["PHerc0343P"]),
            ("Reader V3, all 26 (described)", V3["all"]), ("PHerc. 0009B", V3["by_scroll"]["PHerc0009B"]), ("PHerc. 0343P", V3["by_scroll"]["PHerc0343P"])]  # fmt: skip
    plain = REPORT.replace("**", "")
    for label, r in rows:
        ci = r["interval_95"]
        row = (f"| {label.replace('**', '')} | {r['mean_r']['old']:.4f} | {r['mean_r']['new']:.4f} | {signed(r['change'])} | "
               f"{signed(ci['low'])} to {signed(ci['high'])} | {r['surfaces_better']} of {r['surfaces']} |")  # fmt: skip
        assert row in plain, row
    ratio = INK["all"]["mean_r"]["new"] / INK["all"]["mean_r"]["old"]
    assert f"The gain is {round(100 * (ratio - 1))}% of `ink_9um`'s old score" in REPORT


def test_the_means_come_from_the_surfaces():
    for r in (INK, V3):
        assert len(r["by_surface"]) == r["all"]["surfaces"] == 26
        for arm in ("old", "new"):
            assert np.isclose(np.mean([w[arm] for w in r["by_surface"]]), r["all"]["mean_r"][arm], atol=1e-4)  # fmt: skip
        assert sum(w["change"] > 0 for w in r["by_surface"]) == r["all"]["surfaces_better"]  # fmt: skip


def test_the_sharpness_table_and_its_reading():
    m, s = SHARP["all"]["mean_r"], SHARP["all"]["share_of_the_gain"]
    assert (
        SHARP["surfaces"] == 14 and SHARP["reading"] == "SHARPNESS_DOES_NOT_EXPLAIN_IT"
    )
    gain = m["new"] - m["old"]
    for arm in ("S", "B"):
        assert np.isclose((m[arm] - m["old"]) / gain, s[arm], atol=2e-3)
    assert s["S"] <= 1 / 3 and s["B"] >= 2 / 3
    ci = SHARP["interval_S_less_old"]
    assert f"| {m['S']:.4f} | **{s['S']}** (interval on the change {signed(ci['low'])} to {signed(ci['high'])}) |" in REPORT  # fmt: skip
    assert f"| {m['B']:.4f} | **{s['B']}** |" in REPORT
    assert f"| old volume | {m['old']:.4f} | 0 |" in REPORT and f"| new volume | {m['new']:.4f} | 1 |" in REPORT  # fmt: skip
    assert f"on 0343P alone it is {SHARP['by_scroll']['PHerc0343P']['share_of_the_gain']['B']}" in REPORT  # fmt: skip


def test_how_much_crisper_the_new_layers_are():
    f = SHARP["filter"]
    gain = dict(zip(np.round(f["shell_centres"], 4), f["gain_by_shell"], strict=True))
    assert 1.6 < np.interp(0.25, list(gain), list(gain.values())) < 1.75
    assert max(gain.values()) > 3
    assert "1.7 times as strong as the old ones' at a quarter of a cycle per voxel, and over 3 times" in REPORT  # fmt: skip


def test_the_alignment_table():
    for scroll, short in (("PHerc0343P", "0343P"), ("PHerc0009B", "0009B")):
        h = RECORD["alignment"][scroll]["held_out"]
        row = re.search(
            rf"\| {short} \| ([\d.]+), ([\d.]+) \| ([\d.]+), ([\d.]+) \|", REPORT
        )
        said = [float(v) for v in row.groups()]
        held = [
            h["median_absolute"][0],
            h["p95_absolute"][0],
            *h["median_absolute"][1:],
        ]
        assert np.allclose(said, held, atol=0.0051)
        assert len(RECORD["alignment"][scroll]["coefficients"]) == 20


def test_the_others_are_named():
    for name in ("campbelltron1", "LynnHenry", "#3139", "#3026"):
        assert name in REPORT and name in REGISTRATION
    for name in ("AndreasHad04", "HARMOS", "keethesh", "scroll-relink", "scan-bridge", "carryover"):  # fmt: skip
        assert name in REPORT


def test_the_alignment_on_places_another_project_measured():
    checked = RECORD["alignment_checked_on_harmos_places"]
    for scroll, short in (("PHerc0343P", "0343P"), ("PHerc0009B", "0009B")):
        c, held = checked[scroll], RECORD["alignment"][scroll]["held_out"]
        across, every, none = c["across_the_sheet"], c["in_all"], c["in_all_with_no_mapping"]  # fmt: skip
        row = (f"| {short} | {c['points']} | {across['median']:.3f}, {across['p95']:.3f} "
               f"| {every['median']:.3f}, {every['p95']:.3f} | {none['median']:.3f} |")  # fmt: skip
        assert row in REPORT
        # the depth error we measured ourselves is the one they find
        assert abs(across["median"] - held["median_absolute"][0]) < 0.03
        assert abs(across["p95"] - held["p95_absolute"][0]) < 0.05


def test_the_score_of_a_mapping_that_is_right_and_of_one_that_is_a_voxel_deep():
    before = {n: sys.modules.pop(n, None) for n in ("align", "ct_store", "surface", "check_alignment")}  # fmt: skip
    sys.path.insert(0, str(ROOT / "repro/new_reconstruction"))
    try:
        import check_alignment as c

        k = np.zeros((20, 3))
        place = {"z_old": 5000, "y_old": 4000, "x_old": 3000, "z_new_block": 5010, "y_new_block": 4000, "x_new_block": 3000, "nz": 0, "ny": 1, "nx": 0}  # fmt: skip
        k[0] = [10, 0, 0]  # the constant term
        assert c.score([place] * 3, k)["in_all"]["median"] == 0
        k[0] = [10, 1, 0]  # one voxel along the normal
        got = c.score([place] * 3, k)
        assert got["across_the_sheet"]["median"] == got["in_all"]["median"] == 1
        assert got["in_all_with_no_mapping"]["median"] == 10 and got["points"] == 3
    finally:
        sys.path.pop(0)
        for n, m in before.items():
            sys.modules.pop(n, None)
            if m is not None:
                sys.modules[n] = m


def test_the_correction_s_table_and_reading():
    c, m = RECORD["corrected"], compare_module()
    ink, v3, plain = c["readers"]["ink9um"], c["readers"]["reader_v3"], REPORT.replace("**", "")  # fmt: skip
    rows = [("`ink_9um`, all 26", ink["all"]), ("PHerc. 0009B", ink["by_scroll"]["PHerc0009B"]), ("PHerc. 0343P", ink["by_scroll"]["PHerc0343P"]), ("Reader V3, all 26 (described)", v3["all"])]  # fmt: skip
    for label, r in rows:
        ci = r["interval_95"]
        assert (f"| {label} | {r['mean_r']['old']:.4f} | {r['mean_r']['new']:.4f} | {signed(r['change'])} | "
                f"{signed(ci['low'])} to {signed(ci['high'])} | {r['surfaces_better']} of {r['surfaces']} |") in plain  # fmt: skip
    assert m.verdict(ink["all"]["change"], ink["all"]["interval_95"]) == c["verdict"] == RECORD["verdict"]  # fmt: skip
    assert m.verdict(v3["all"]["change"], v3["all"]["interval_95"]) == V3["verdict"]
    sharp, ci = c["sharpness"], c["sharpness"]["interval_S_less_old"]
    share = sharp["all"]["share_of_the_gain"]
    assert sharp["reading"] == "IN_BETWEEN" and share["S"] <= 1 / 3 < share["B"] < 2 / 3
    assert f"{share['S']} of the gain (interval on the change {signed(ci['low'])} to {signed(ci['high'])})" in REPORT  # fmt: skip
    assert f"keeps {share['B']} of it" in REPORT
    assert f"On 0343P alone it keeps {sharp['by_scroll']['PHerc0343P']['share_of_the_gain']['B']}" in REPORT  # fmt: skip


def test_how_far_the_key_was_out_of_place():
    c = RECORD["corrected"]
    low, high = c["displaced_pixels"]
    left = c["left_over_pixels_by_ct"]
    assert f"{low:.1f} to {high:.1f} pixels too far down" in REPORT
    assert "{:.1f} pixels down and {:.1f} across are left in the median".format(*left["median_rows_cols"]) in REPORT  # fmt: skip
    assert f"{left['largest']} at most" in REPORT
