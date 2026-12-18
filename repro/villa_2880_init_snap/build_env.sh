#!/usr/bin/env bash
# A Python environment for villa's lasagna at 801e4cc82 (villa #2880's merge): villa's vc_reader built CPU-only
# into a new venv whose other packages (torch, numpy, zarr, ...) come from the PHerc. 343 mesh step's venv_spiral
# through a .pth file, so that venv is read and never changed.
set -euo pipefail
D=/home/jon/openclaw-workspace/Neo-VM/spiral_out/init_snap_2880
V=/home/jon/openclaw-workspace/Neo-VM/projects/villa-wt-init-snap
BASE=/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters/pherc343_mesh/venv_spiral
[ "$(git -C "$V" rev-parse HEAD)" = 801e4cc82219847d8b44e7860317e9594b74e9c9 ] || { echo "villa worktree moved" >&2; exit 2; }
[ -z "$(git -C "$V" status --porcelain)" ] || { echo "villa worktree has local changes" >&2; exit 2; }
echo "BUILD_START $(date -Is)"
[ -d "$D/venv" ] || uv venv -q --python "$BASE/bin/python" "$D/venv"
SP=$("$D/venv/bin/python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
echo "$BASE/lib/python3.14/site-packages" > "$SP/zz_venv_spiral.pth"
"$D/venv/bin/python" -c 'import torch, numpy, zarr; print("base packages:", torch.__version__, numpy.__version__, zarr.__version__)'
# Header-only build dependencies absent from the system, fetched into deps/ (build_env.log records their versions):
# Boost 1.83.0's headers (archives.boost.io tarball, sha256 6478edfe...8c3b8e) and moodycamel concurrentqueue
# v1.0.4 (6dd38b8a), installed to deps/prefix. Also built there from source, at the versions of the system's runtime
# libraries whose dev packages are absent: lz4 v1.9.4 (5ff83968) and libpng v1.6.43 (ed217e3e).
export PKG_CONFIG_PATH=$D/deps/prefix/lib/pkgconfig
CMAKE_BUILD_PARALLEL_LEVEL=4 nice -n 19 uv pip install --python "$D/venv/bin/python" -v \
  --config-settings=cmake.define.VC_READER_ENABLE_CUDA=OFF \
  --config-settings=cmake.define.Boost_INCLUDE_DIR="$D/deps/boost_1_83_0" \
  --config-settings=cmake.define.CMAKE_PREFIX_PATH="$D/deps/prefix" \
  "$V/vc_reader" 2>&1 | tail -40
"$D/venv/bin/python" -c 'import vc_reader.reader as r; print("vc_reader OK", r.__file__)'
echo "BUILD_EXIT 0 $(date -Is)"
