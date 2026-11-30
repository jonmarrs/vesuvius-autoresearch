#!/usr/bin/env bash
# villa's vc_gen_umbilicus on the published xy normal grids that fetch_grids.py downloaded: one estimate per slice
# present, three repeats, seed 1 (so a run repeats exactly). The binary was built from villa ccb431818's
# volume-cartographer in ghcr.io/scrollprize/villa/volume-cartographer:builder-ubuntu-24.04 (with libsqlite3-dev)
# and runs in the local render image, which carries its libraries.
#
# usage: run_vc_gen_umbilicus.sh GRIDS_DIR...      writes GRIDS_DIR/umbilicus_est.json, estimates.csv, umbilicus.log
set -u
TOOLS=${FL_AXIS_TOOLS:-/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters/axis_tools}
IMG=${FL_AXIS_IMAGE:-vc-render:sampler-f637f3b35}
for d in "$@"; do
  d=$(readlink -f "$d")
  t0=$(date +%s)
  docker run --rm --cpus 3 --user "$(id -u):$(id -g)" -v "$TOOLS:$TOOLS" -v "$d:$d" \
    --entrypoint "$TOOLS/build/bin/vc_gen_umbilicus" "$IMG" \
    -i "$d/xy" -o "$d/umbilicus_est.json" --csv "$d/estimates.csv" --seed 1 --repeats 3 --threads 3 \
    > "$d/umbilicus.log" 2>&1
  echo "$(basename "$d") exit $? $(( $(date +%s) - t0 )) s"
done
