# Finding 143 (3D ink student): paths, pins and the Python environment, sourced by every step.
#
# villa's stos runs from the source of a pinned villa checkout (VILLA_WT at VILLA_REF) in a Python 3.14 venv with
# villa's lock pins (torch 2.12.1+cu130, numpy 2.4.6, pyarrow 26.0.1, zarr 3.2.1), with two things on PYTHONPATH:
# a two-line `vesuvius` package whose __path__ is villa's vesuvius/src/vesuvius (villa's own package __init__ imports
# extras stos does not need), and the pure-Python vc_reader stand-in (shim/). DataLoader workers start fresh
# interpreters, so the import route has to be PYTHONPATH, not an in-process hook.
set -u
INK3D_HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
INK3D=${INK3D_DIR:-/home/jon/openclaw-workspace/Neo-VM/spiral_out/ink3d}
VILLA_WT=${INK3D_VILLA:-/home/jon/openclaw-workspace/Neo-VM/projects/villa-wt-ink3d}
VILLA_REF=20d3626e9ef32ce2cb0be3f75a157c4375d815a9
PY=$INK3D/venv/bin/python
FL=/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters
S3=https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com
# The training scroll: PHerc. 0125, the Grand Prize volume 20250821151825 (9.362 um). Its reserved region for the
# 3D ink prize starts at z 13893 (two thirds of 20840); nothing here reads at or above RESERVED_Z.
TRAIN_SCROLL=PHerc0125
TRAIN_VOLUME_URL=$S3/PHerc0125/volumes/20250821151825-9.362um-1.2m-113keV-masked.zarr
TRAIN_SHAPE_Z=20840
RESERVED_Z=13893
BAND=$FL/pherc0125_band
# The benchmark scan (villa #2877): PHerc0841's 9.366 um scan, not a Grand Prize volume.
BENCH_VOLUME_URL=$S3/PHerc0841/volumes/20250821151531-9.366um-1.2m-113keV-masked.zarr
STOS_CKPT=$INK3D/inputs/stos/stos-25.57m-linear-fs4.pt
STOS_SHA256=6f6e11ce85b8f0fa744e4d1630354747669bd83b2e9136248b095184558f94ba
# villa #2877's benchmark at its head 50f8c08a (fetched, checked against this hash, never edited).
BENCH_REF=50f8c08abb7d54591c480c5f530b42198c31b09a
BENCH_PY=$INK3D/inputs/surface_benchmark_50f8c08a.py

ink3d_pythonpath() {
  # Writes the `vesuvius` pointer package once and prints the PYTHONPATH to use.
  local pkg=$INK3D/pkgs/vesuvius
  local want="__path__ = [\"$VILLA_WT/vesuvius/src/vesuvius\"]
import ink3d_guard  # noqa: F401  (a sparse local volume refuses chunks outside its plan)"
  mkdir -p "$pkg"
  if [ "$(cat "$pkg/__init__.py" 2>/dev/null)" != "$want" ]; then printf '%s' "$want" > "$pkg/__init__.py"; fi
  printf '%s:%s' "$INK3D/pkgs" "$INK3D_HERE/shim"
}

ink3d_check_villa() {
  local head
  head=$(git -C "$VILLA_WT" rev-parse HEAD) || return 1
  case "$head" in
    "$VILLA_REF") ;;
    *) echo "villa checkout $VILLA_WT is at $head, not $VILLA_REF" >&2; return 1 ;;
  esac
  [ -z "$(git -C "$VILLA_WT" status --porcelain)" ] || { echo "villa checkout $VILLA_WT has local changes" >&2; return 1; }
}

ink3d_check_ckpt() {
  echo "$STOS_SHA256  $STOS_CKPT" | sha256sum -c --quiet - || { echo "stos checkpoint hash differs" >&2; return 1; }
}

villa_py() {
  # villa_py ARGS...: the venv's python with villa's stos importable and the stand-in for vc_reader.
  ink3d_check_villa || return 1
  env -u PYTHONHOME PYTHONNOUSERSITE=1 PYTHONPATH="$(ink3d_pythonpath)" "$PY" "$@"
}
