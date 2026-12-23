"""Finding 153: a trace corrected by eye. villa's patch tracer grows it, ten rings at a time; after every growth it is
looked at in CT sections straightened along the trace, and where it has left its sheet, points on the right sheet are
given to the tracer's own correction solver (vc_grow_seg_from_seed --resume --correct).

A section runs along one row or column of the trace's grid: across, 10 samples a node; down, the trace's normal, 1 voxel
a sample. The trace is the green centre line, papyrus is bright, and orange outlines the published surface prediction.
Up is against the normal. A trace that stays on its sheet has one bright band at the centre line; where it jumps, bands
cross that line. Nothing else is shown: no flattened view, no ink map, no winners' surface, no reach.

The budget is fixed here and not at the keyboard: RINGS a round, ROUNDS, PASSES of corrections a round, COLLECTIONS a
pass. Every step is written to T/log.json with what was asked and what came out. After `freeze` the trace cannot change.

    corrected_trace.py seed    T --finals READ_DIR --at w053:97       prints the start point, from our winding alone
    corrected_trace.py start   T --seed X Y Z
    corrected_trace.py look    T [--rows 5,10] [--cols 5,10] [--span 0:60]
    corrected_trace.py correct T '{"points": [[[ROW, COL, OFFSET], ...], ...], "drop": [[R0, R1, C0, C1], ...]}'
    corrected_trace.py grow    T
    corrected_trace.py freeze  T '[[R0, R1, C0, C1], ...]'      the rectangles that are left out of the trace
    corrected_trace.py twin    T OTHER                         after the freeze: the same growths, uncorrected
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import trace_seeds as ts  # noqa: E402

analysis = ts.analysis
FL = Path(os.environ.get("FL_ROOT", "/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters"))  # fmt: skip
CT_URL = (
    "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0358/volumes/"
    "20250821151737-9.362um-1.2m-113keV-masked.zarr"
)
IMAGE = "vc-render:tracer-75c79ac5f"
RINGS, ROUNDS, PASSES, COLLECTIONS, POINTS = 10, 8, 2, 12, 6
HALF = 24  # voxels shown each side of the trace
PER_NODE = 10  # samples of a section between two nodes
ZOOM = 2


class Volume:
    """The scan at full resolution, one raw chunk at a time, kept in a cache folder."""

    def __init__(self, cache: Path, url: str = CT_URL, size: int = 128):
        self.cache, self.url, self.size = cache, url, size
        self.chunks: dict[tuple[int, ...], np.ndarray | None] = {}
        cache.mkdir(parents=True, exist_ok=True)

    def chunk(self, key: tuple[int, ...]) -> np.ndarray | None:
        if key not in self.chunks:
            path = self.cache / ".".join(map(str, key))
            if not path.exists():
                try:
                    with urllib.request.urlopen(f"{self.url}/0/{'/'.join(map(str, key))}", timeout=120) as r:  # fmt: skip
                        data = r.read()
                except urllib.error.HTTPError as error:
                    if error.code != 404:
                        raise
                    data = b""
                part = path.with_name(f"{path.name}.{threading.get_ident()}.part")
                part.write_bytes(data)
                part.rename(path)
            data = path.read_bytes()
            self.chunks[key] = np.frombuffer(data, np.uint8).reshape((self.size,) * 3) if data else None  # fmt: skip
        return self.chunks[key]


def sample(chunk, size: int, points: np.ndarray) -> np.ndarray:
    """A volume at the voxels nearest (x, y, z) points; zero where it has no chunk."""
    at = np.rint(points).astype(int)[..., ::-1].reshape(-1, 3)
    keys, which = np.unique(at // size, axis=0, return_inverse=True)
    which = which.ravel()
    names = [tuple(int(v) for v in k) for k in keys]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(chunk, names))
    out = np.zeros(len(at))
    for i, name in enumerate(names):
        block = chunk(name)
        if block is not None:
            m = which == i
            q = at[m] % size
            out[m] = block[q[:, 0], q[:, 1], q[:, 2]]
    return out.reshape(points.shape[:-1])


def section(xyz: np.ndarray, valid: np.ndarray, line: str, index: int, span: tuple[int, int] | None = None, half: int = HALF) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """The sample points of one section, (2 half + 1, samples, 3), and which samples lie on the trace."""
    n, ok = analysis.grid_normals(xyz, valid)
    ok = ok & valid
    p, m, k = (xyz[index], n[index], ok[index]) if line == "row" else (xyz[:, index], n[:, index], ok[:, index])  # fmt: skip
    a0, a1 = span or (0, len(p))
    u = np.arange(max(a0, 0), min(a1, len(p)) - 1, 1 / PER_NODE)
    i = np.floor(u + 1e-9).astype(int)
    f = (u - i)[:, None]
    good = k[i] & k[i + 1]
    centre = p[i] * (1 - f) + p[i + 1] * f
    normal = np.where(good[:, None], m[i] * (1 - f) + m[i + 1] * f, 0.0)
    normal = normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
    off = np.arange(-half, half + 1)[:, None, None]
    return np.where(good[None, :, None], centre[None] + off * normal[None], 0.0), good


def draw(sections: list[tuple[str, int, int, np.ndarray, np.ndarray, np.ndarray]], out: Path) -> None:  # fmt: skip
    """The sections under each other: name on the left, node numbers below, offsets of 10 voxels marked on the left."""
    from PIL import Image, ImageDraw

    tall = sections[0][3].shape[0]
    wide = max(s[3].shape[1] for s in sections)
    bright = np.concatenate([s[3][s[3] > 0] for s in sections] or [np.ones(1)])
    lo, hi = np.percentile(bright, [2, 99.5]) if bright.size else (0.0, 1.0)
    step = tall * ZOOM + 14
    image = Image.new("RGB", (wide * ZOOM + 44, step * len(sections)), (20, 20, 20))
    pen = ImageDraw.Draw(image)
    for k, (line, index, first, ct, on, good) in enumerate(sections):
        grey = np.clip((ct - lo) / max(hi - lo, 1e-9), 0, 1) * 255 * good
        rgb = np.stack([grey] * 3, -1)
        edge = on & ~(np.roll(on, 1, 0) & np.roll(on, -1, 0)) & good
        rgb[edge] = rgb[edge] * 0.5 + np.array([255, 140, 0]) * 0.5
        y = k * step
        image.paste(Image.fromarray(rgb.astype(np.uint8)).resize((ct.shape[1] * ZOOM, tall * ZOOM), Image.Resampling.BILINEAR), (44, y))  # fmt: skip
        middle = y + (tall // 2) * ZOOM + ZOOM // 2
        pen.text((2, middle - 6), f"{line[0]}{index}", fill=(255, 255, 0))
        for o in range(-20, 21, 10):
            pen.line(
                [(38, middle + o * ZOOM), (43, middle + o * ZOOM)], fill=(0, 255, 255)
            )
        for x in range(0, ct.shape[1] * ZOOM, 24):
            pen.line([(44 + x, middle), (50 + x, middle)], fill=(0, 255, 0))
        for node in range(-(-first // 5) * 5, first + ct.shape[1] // PER_NODE + 1, 5):
            x = 44 + (node - first) * PER_NODE * ZOOM
            pen.line(
                [(x, y + tall * ZOOM), (x, y + tall * ZOOM + 4)], fill=(0, 255, 255)
            )
            pen.text((x + 2, y + tall * ZOOM + 1), str(node), fill=(0, 255, 255))
    image.save(out)


def off_by(xyz: np.ndarray, valid: np.ndarray, points: np.ndarray) -> list[float]:
    """How far points lie from a trace, along its normal at the nearest node."""
    from scipy.spatial import cKDTree

    n, ok = analysis.grid_normals(xyz, valid)
    ok = ok & valid
    _, i = cKDTree(xyz[ok]).query(points)
    return [round(float(v), 1) for v in np.abs(((points - xyz[ok][i]) * n[ok][i]).sum(1))]  # fmt: skip


def inside(shape: tuple[int, int], rectangles: list[list[int]]) -> np.ndarray:
    """The nodes in any of the rectangles [first row, last row, first column, last column], ends included."""
    out = np.zeros(shape, bool)
    for r0, r1, c0, c1 in rectangles:
        if r0 > r1 or c0 > c1:
            raise ValueError(f"an empty rectangle: {[r0, r1, c0, c1]}")
        out[max(r0, 0) : r1 + 1, max(c0, 0) : c1 + 1] = True
    return out


class Trace:
    def __init__(self, folder: Path):
        self.folder = folder
        self.path = folder / "log.json"
        self.log: list[dict] = json.loads(self.path.read_text()) if self.path.exists() else []  # fmt: skip

    def add(self, **event) -> None:
        self.log.append({"at": datetime.datetime.now().isoformat(timespec="seconds"), **event})  # fmt: skip
        self.path.write_text(json.dumps(self.log, indent=1) + "\n")

    @property
    def surfaces(self) -> list[dict]:
        return [e for e in self.log if "surface" in e]

    @property
    def last(self) -> dict:
        return self.surfaces[-1]

    @property
    def rounds(self) -> int:
        """Growths made, the start included."""
        return sum(e["step"] in ("start", "grow") for e in self.log)

    @property
    def passes(self) -> int:
        """Correction passes since the last growth."""
        n = 0
        for e in reversed(self.log):
            if e["step"] in ("start", "grow"):
                break
            n += e["step"] == "correct"
        return n

    def load(self) -> tuple[np.ndarray, np.ndarray]:
        return analysis.load_tifxyz(self.folder / self.last["surface"])

    def must_be_open(self) -> None:
        if any(e["step"] == "freeze" for e in self.log):
            raise SystemExit("the trace is frozen")


def collections(groups: list[np.ndarray]) -> dict:
    """The tracer's correction file: one collection per place, its first point on the good part of the trace."""
    out = {}
    for k, group in enumerate(groups):
        points = {str(100 * k + i + 1): {"p": [float(v) for v in p], "creation_time": i + 1, "wind_a": None} for i, p in enumerate(group)}  # fmt: skip
        out[str(k + 1)] = {"name": f"c{k + 1}", "color": [1, 0, 0], "metadata": {"winding_is_absolute": False}, "points": points}  # fmt: skip
    return {"vc_pointcollections_json_version": "1", "collections": out}


def tracer(folder: Path, name: str, rings: int, grids: Path, seed=None, resume: str | None = None, groups=None) -> dict:  # fmt: skip
    """One call of the tracer with the pilot's settings (run_trace.sh): step 20, one thread, a fixed random seed."""
    params = {"mode": "seed", "step_size": 20, "min_area_cm": 0, "generations": rings, "thread_limit": 1,
              "normal_grid_path": str(grids), "voxelsize": 9.362, "use_cuda": False}  # fmt: skip
    (folder / f"{name}.params.json").write_text(json.dumps(params, indent=1) + "\n")
    call = ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "--memory", "6g", "--cpus", "1",
            "-e", "HOME=/tmp", "-e", "QT_QPA_PLATFORM=offscreen", "-e", "OMP_NUM_THREADS=1", "-e", "OPENBLAS_NUM_THREADS=1",
            "-e", "VC_GROWPATCH_RNG_SEED=153", "-e", "LD_LIBRARY_PATH=/opt/vctracer/lib", "-v", f"{folder}:{folder}",
            "-v", f"{grids}:{grids}", "--entrypoint", "/opt/vctracer/bin/vc_grow_seg_from_seed", IMAGE,
            "-v", ts.SURFACE_URL, "-t", str(folder / name), "-p", str(folder / f"{name}.params.json"), "--segment-name", name]  # fmt: skip
    call += ["--resume", str(folder / resume)] if resume else ["--seed", *(str(int(v)) for v in seed)]  # fmt: skip
    if groups:
        (folder / f"{name}.corrections.json").write_text(json.dumps(collections(groups), indent=1) + "\n")  # fmt: skip
        call += ["--correct", str(folder / f"{name}.corrections.json")]
    t0 = time.time()
    run = subprocess.run(call, capture_output=True, text=True)
    text = run.stdout + run.stderr
    (folder / f"{name}.log").write_text(text)
    if run.returncode or not (folder / name / "x.tif").exists() or "normal-grid fetch" in text:  # fmt: skip
        raise SystemExit(
            f"the tracer failed on {name} (exit {run.returncode}): {text[-600:]}"
        )
    return {"surface": name, "rings": rings, "seconds": round(time.time() - t0)}


def start_point(finals: Path, at: str, value) -> list[int]:
    """The node of a winding nearest the middle of its height at one column, where the prediction is on (finding 152's
    seed rule, trace_seeds.seed_of)."""
    winding, column = at.split(":")
    xyz, valid = analysis.load_tifxyz(finals / f"{winding}.tifxyz")
    node = ts.seed_of((valid.shape[0] // 2, int(column)), xyz, valid, value)
    if node is None:
        raise SystemExit(f"no node with the prediction on near {at}")
    return [int(v) for v in np.rint(xyz[node])]


def name_of(t: Trace) -> str:
    return f"s{len(t.surfaces):03d}"


def start(t: Trace, seed: list[int], grids: Path) -> None:
    if t.log:
        raise SystemExit("the trace has been started")
    t.folder.mkdir(parents=True, exist_ok=True)
    done = tracer(t.folder, name_of(t), RINGS, grids, seed=seed)
    t.add(step="start", seed=[int(v) for v in seed], **done)


def grow(t: Trace, grids: Path) -> None:
    t.must_be_open()
    if t.rounds >= ROUNDS:
        raise SystemExit(f"the budget of {ROUNDS} rounds is used")
    last = t.last
    done = tracer(t.folder, name_of(t), last["rings"] + RINGS, grids, resume=last["surface"])  # fmt: skip
    t.add(step="grow", **done)


def twin(t: Trace, out: Trace, grids: Path) -> None:
    """After the freeze: the same start and the same growths with no correction, for comparison."""
    if t.log[-1]["step"] != "freeze":
        raise SystemExit("the trace is not frozen")
    start(out, t.log[0]["seed"], grids)
    while out.rounds < t.rounds:
        grow(out, grids)


def correct(t: Trace, asked: dict, grids: Path) -> None:
    t.must_be_open()
    points, drop = asked.get("points", []), asked.get("drop", [])
    if t.passes >= PASSES:
        raise SystemExit(f"{PASSES} passes were made since the last growth")
    if not points or len(points) > COLLECTIONS or any(not 2 <= len(g) <= POINTS for g in points):  # fmt: skip
        raise SystemExit(f"a pass has 1 to {COLLECTIONS} places of 2 to {POINTS} points")  # fmt: skip
    xyz, valid = t.load()
    n, ok = analysis.grid_normals(xyz, valid)
    if any(not (ok & valid)[r, c] for g in points for r, c, _ in g):
        raise SystemExit("a point's node is not on the trace")
    groups = [np.array([xyz[r, c] + o * n[r, c] for r, c, o in g]) for g in points]
    before = [off_by(xyz, valid, g) for g in groups]
    last = t.last
    source = last["surface"]
    if drop:
        source = f"{name_of(t)}.source"
        leave_out(t.folder / last["surface"], t.folder / source, inside(valid.shape, drop))  # fmt: skip
    done = tracer(t.folder, name_of(t), last["rings"], grids, resume=source, groups=groups)  # fmt: skip
    new, new_valid = analysis.load_tifxyz(t.folder / done["surface"])
    after = [off_by(new, new_valid, g) for g in groups]
    t.add(step="correct", of=last["surface"], points=points, drop=drop, off_before=before, off_after=after, **done)  # fmt: skip


def leave_out(source: Path, out: Path, gone: np.ndarray) -> int:
    """A copy of a trace without some of its nodes, its other files kept as they are."""
    import shutil

    import tifffile

    shutil.copytree(source, out)
    for axis in "xyz":
        a = tifffile.imread(out / f"{axis}.tif")
        a[gone] = -1
        tifffile.imwrite(out / f"{axis}.tif", a)
    return int(analysis.load_tifxyz(out)[1].sum())


def look(t: Trace, rows: list[int], cols: list[int], span, ct: Volume, prediction: ts.Prediction) -> Path:  # fmt: skip
    t.must_be_open()
    xyz, valid = t.load()
    sections = []
    for line, indices in (("row", rows), ("col", cols)):
        for i in indices:
            points, good = section(xyz, valid, line, i, span)
            on = sample(prediction.chunk, ts.CHUNK, points) >= ts.ON
            sections.append((line, i, max((span or (0, 0))[0], 0), sample(ct.chunk, ct.size, points), on, good))  # fmt: skip
    (t.folder / "looks").mkdir(exist_ok=True)
    out = t.folder / "looks" / f"{sum(e['step'] == 'look' for e in t.log):03d}_{t.last['surface']}.png"  # fmt: skip
    draw(sections, out)
    t.add(step="look", of=t.last["surface"], rows=rows, cols=cols, span=span, image=out.name,
          sha256=hashlib.sha256(out.read_bytes()).hexdigest())  # fmt: skip
    return out


def freeze(t: Trace, rectangles: list[list[int]]) -> None:
    t.must_be_open()
    last = t.last
    _, valid = t.load()
    gone = inside(valid.shape, rectangles)
    kept = leave_out(t.folder / last["surface"], t.folder / "frozen", gone)
    digest = {a: hashlib.sha256((t.folder / "frozen" / f"{a}.tif").read_bytes()).hexdigest() for a in "xyz"}  # fmt: skip
    t.add(step="freeze", of=last["surface"], left_out=rectangles, nodes=int(valid.sum()), kept=kept, sha256=digest)  # fmt: skip


def numbers(text: str | None) -> list[int]:
    return [int(v) for v in text.split(",")] if text else []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument(
        "step", choices=["seed", "start", "look", "correct", "grow", "freeze", "twin"]
    )
    ap.add_argument("trace", type=Path)
    ap.add_argument("what", nargs="?")
    ap.add_argument("--seed", type=int, nargs=3)
    ap.add_argument("--finals", type=Path)
    ap.add_argument("--at")
    ap.add_argument("--rows")
    ap.add_argument("--cols")
    ap.add_argument("--span")
    ap.add_argument("--grids", type=Path, default=FL / "pherc0358_winner_f153/grids")
    ap.add_argument("--ct", type=Path, default=FL / "pherc0358_winner_f153/ct_l0")
    ap.add_argument("--prediction", type=Path, default=FL / "pherc0358_winner_f152/prediction_l0")  # fmt: skip
    a = ap.parse_args(argv)
    if a.step == "seed":
        print(*start_point(a.finals, a.at, ts.Prediction(a.prediction).at))
        return 0
    t = Trace(a.trace.resolve())
    if a.step == "start":
        start(t, a.seed or ap.error("start needs --seed"), a.grids)
    elif a.step == "grow":
        grow(t, a.grids)
    elif a.step == "correct":
        correct(t, json.loads(a.what), a.grids)
    elif a.step == "freeze":
        freeze(t, json.loads(a.what or "[]"))
    elif a.step == "twin":
        other = Trace(Path(a.what).resolve())
        twin(t, other, a.grids)
        t = other
    else:
        span = tuple(int(v) for v in a.span.split(":")) if a.span else None
        print(look(t, numbers(a.rows), numbers(a.cols), span, Volume(a.ct), ts.Prediction(a.prediction)))  # fmt: skip
        return 0
    e = t.log[-1]
    xyz, valid = analysis.load_tifxyz(t.folder / ("frozen" if a.step == "freeze" else e["surface"]))  # fmt: skip
    print(json.dumps({k: v for k, v in e.items() if k not in ("points", "sha256")}), f"grid {valid.shape} nodes {int(valid.sum())}")  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
