"""Tuning Reader V5 on one volume: which papyrus, which crops, which pixels count; the two arms differ in the CT alone."""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1] / "repro" / "new_reconstruction"


@pytest.fixture(scope="module")
def tools():
    names = ("ct_store", "surface", "align", "render", "more_surfaces", "read_v5", "train_equal", "tune_v5")  # fmt: skip
    before, path = {n: sys.modules.get(n) for n in names}, list(sys.path)
    sys.path.insert(0, str(HERE))
    loaded = {}
    try:
        for n in names:
            spec = importlib.util.spec_from_file_location(n, HERE / f"{n}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[n] = module
            spec.loader.exec_module(module)
            loaded[n] = module
        yield types.SimpleNamespace(**loaded)
    finally:
        sys.path[:] = path
        for n, m in before.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m


def pack(tools, folder, layers):
    tools.render.write_group(folder, layers.shape[1:], len(layers))
    for r in range(0, layers.shape[1], 128):
        tools.render.write_block(folder, r, 0, layers[:, r : r + 128])


def row(scroll, name, cm2):
    return {"scroll": scroll, "segment": name[:14], "name": name, "cm2": str(cm2), "ink_map_2um": "u"}  # fmt: skip


def test_no_two_taken_windings_are_neighbours(tools):
    rows = [row("PHerc0139", f"{20260100000000 + w}-w{w:03d}_x", 40) for w in range(23, 60)]  # fmt: skip
    rows += [row("PHerc0139", "20260422000000-title_x", 7), row("PHerc0814", "20250925161630-a", 30),
             row("PHerc0814", "20260226123353-b", 4.2), row("PHerc1447", "20260226123354-c", 30)]  # fmt: skip
    got = tools.more_surfaces.taken(rows)
    windings = sorted(int(r["name"][16:19]) for r in got if r["scroll"] == "PHerc0139")
    assert windings == list(range(23, 60, 2))
    assert {int(r["name"][16:19]): r["role"] for r in got if r["role"] != "train"} == {47: "test", 35: "choice"}  # fmt: skip
    assert [r["segment"] for r in got if r["scroll"] == "PHerc0814"] == ["20250925161630"]  # fmt: skip


@pytest.mark.parametrize("depth", [28, 31])
def test_a_cut_and_the_whole_are_the_same_layers(tools, tmp_path, depth):
    pytest.importorskip("numcodecs")
    layers = np.random.default_rng(0).integers(1, 255, (depth, 500, 420)).astype(np.uint8)  # fmt: skip
    layers[:, 128:256, 256:384] = 0
    pack(tools, tmp_path / "a", layers)
    stack = tools.tune_v5.Stack(tmp_path / "a")
    assert stack.shape == layers.shape
    first = depth // 2 - 10
    assert np.array_equal(stack.whole(), layers[first : first + 21])
    assert np.array_equal(stack.cut(60, 90, first + 2, 256), layers[first + 2 : first + 23, 60:316, 90:346])  # fmt: skip
    edge = stack.cut(300, 200, first, 256)  # runs off the canvas
    assert np.array_equal(edge[:, :200, :220], layers[first : first + 21, 300:, 200:]) and edge[:, 200:].sum() == 0  # fmt: skip
    # whatever the depth is shifted by, the cut stays inside the stack
    assert first - tools.tune_v5.JITTER >= 0 and first + 21 + tools.tune_v5.JITTER <= depth  # fmt: skip


def test_crops_hold_enough_papyrus_and_the_inked_ones_ink(tools):
    t, rng = tools.tune_v5, np.random.default_rng(1)
    use = np.zeros((200, 180), bool)
    use[30:150, 20:170] = rng.random((120, 150)) < 0.9
    at = t.crops_on(use, 256, step=8)
    want = [(r, c) for r in range(0, 200 - 63, 8) for c in range(0, 180 - 63, 8) if use[r : r + 64, c : c + 64].mean() >= 0.5]  # fmt: skip
    assert [tuple(a) for a in at] == want and len(want) > 5
    ink = np.zeros((800, 720), np.uint8)
    ink[200:300, 200:400] = 200
    share = t.ink_share(ink, at, 256)
    for (r, c), s in zip(at, share, strict=True):
        assert s == pytest.approx((ink[4 * r : 4 * r + 256, 4 * c : 4 * c + 256] > 127).mean())  # fmt: skip


def study(tools, tmp_path):
    rng = np.random.default_rng(2)
    (tmp_path / "labels").mkdir()
    layers = rng.integers(1, 255, (28, 512, 512)).astype(np.uint8)
    ink = rng.integers(0, 255, (512, 512)).astype(np.uint8)
    use = np.ones((128, 128), bool)
    use[:20] = False
    np.savez(tmp_path / "labels" / "s.npz", ink=ink, use=use, z=np.zeros((128, 128)))
    for arm, folder, stack in (("old", "old_layers", layers), ("new", "layers", 255 - layers)):  # fmt: skip
        (tmp_path / folder).mkdir()
        pack(tools, tmp_path / folder / "s.zarr", stack)
    return {a: tools.tune_v5.Papyrus(tmp_path, a, 256, ["s"]) for a in ("old", "new")}


def test_the_arms_see_the_same_places_and_labels(tools, tmp_path):
    pytest.importorskip("numcodecs")
    arms = study(tools, tmp_path)
    drawn = [p.draw(np.random.default_rng([7, 3]), 6) for p in arms.values()]
    assert np.array_equal(*drawn)
    x, y, w = zip(*(p.batch(drawn[0], lambda a: a.astype(np.float32)) for p in arms.values()), strict=True)  # fmt: skip
    assert np.array_equal(y[0], y[1]) and np.array_equal(w[0], w[1])
    assert np.array_equal(x[0], 255 - x[1]) and x[0].shape == (6, 1, 21, 256, 256)
    # labels turn with the layers, and what the fine map is unsure of, or does not cover, is left out
    k, r, c, shift, turn, mirror = drawn[0][0]
    back = np.rot90(y[0][0][..., ::-1] if mirror else y[0][0], -turn)
    assert np.array_equal(back, arms["old"].ink[0][r : r + 256, c : c + 256])
    sure = np.rot90(w[0][0][..., ::-1] if mirror else w[0][0], -turn)
    use = np.repeat(np.repeat(arms["old"].use[0], 4, 0), 4, 1)[r : r + 256, c : c + 256]
    assert np.array_equal(sure, use & ((back >= 128) | (back <= 64)))


def test_the_loss_ignores_unsure_pixels_and_falls_for_a_right_map(tools):
    torch = pytest.importorskip("torch")
    t = tools.tune_v5
    ink = torch.zeros(2, 32, 32, dtype=torch.uint8)
    ink[:, 8:20] = 255
    sure = torch.ones(2, 32, 32, dtype=torch.bool)
    sure[:, :, 16:] = False
    right = (ink.float() / 255 - 0.5) * 8
    wrong_where_unsure = torch.where(sure, right, -right)
    assert t.loss_of(right, ink, sure) == t.loss_of(wrong_where_unsure, ink, sure)
    assert t.loss_of(right, ink, sure) < 0.1 < 1 < t.loss_of(-right, ink, sure)


def test_the_rate_warms_up_and_dies_away(tools):
    r = [tools.tune_v5.rate(s, 2000, 1e-4) for s in range(2000)]
    assert r[0] < 1e-6 and max(r) == pytest.approx(1e-4) and r[-1] < 1e-7
    assert r.index(max(r)) in (199, 200)


def test_only_what_is_for_training_is_trained_on(tools, tmp_path):
    for s, names in (("PHerc0009B", ["b", "a"]), ("PHerc0343P", ["c"])):
        for n in names:
            (tmp_path / "published" / s / "segments" / n).mkdir(parents=True)
    folder = tmp_path / "harmos" / "vctomo-align-x"
    folder.mkdir(parents=True)
    rows = [row("PHerc0139", f"{20260100000000 + w}-w{w:03d}_x", 40) for w in (33, 34, 35, 47)]  # fmt: skip
    text = ",".join(rows[0]) + "\n" + "".join(",".join(r.values()) + "\n" for r in rows)
    (folder / "segments.csv").write_text(text)
    assert tools.tune_v5.training_surfaces(tmp_path) == ["a", "b", "c", "20260100000033"]  # fmt: skip


def test_a_group_says_how_many_layers_it_has(tools, tmp_path):
    tools.render.write_group(tmp_path / "a", (256, 128), 28)
    tools.render.write_group(tmp_path / "b", (256, 128))
    shapes = [json.loads((tmp_path / n / "0" / ".zarray").read_text())["shape"][0] for n in "ab"]  # fmt: skip
    assert shapes == [28, 31]


def test_the_mean_of_readers_keeps_who_made_them(tools, tmp_path):
    torch = pytest.importorskip("torch")
    kind = {"format": "reader-v5", "author": "A", "license": "L", "w_volumetric": 0.8, "w_plain": 0.55}  # fmt: skip
    for n, v, dtype in (("a", 1.0, torch.float16), ("b", 3.0, torch.float32)):
        torch.save({**kind, "state_dict": {"w": torch.full((2, 3), v, dtype=dtype)}}, tmp_path / f"{n}.pt")  # fmt: skip
    args = types.SimpleNamespace(out=tmp_path / "m.pt", weights=[tmp_path / "a.pt", tmp_path / "b.pt"])  # fmt: skip
    tools.tune_v5.mean_cmd(args)
    got = torch.load(tmp_path / "m.pt", weights_only=True)
    assert torch.equal(got.pop("state_dict")["w"], torch.full((2, 3), 2.0)) and got == kind  # fmt: skip
    torch.save({**kind, "w_plain": 0.5, "state_dict": {"w": torch.zeros(2, 3)}}, tmp_path / "c.pt")  # fmt: skip
    args.out, args.weights = tmp_path / "n.pt", [tmp_path / "a.pt", tmp_path / "c.pt"]
    with pytest.raises(SystemExit, match="one kind"):
        tools.tune_v5.mean_cmd(args)
