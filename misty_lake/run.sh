#!/bin/bash
# Misty mountain lake at dawn. Usage: run.sh <out.png> <width> <height> <samples>
# Assets are downloaded once into $CACHE (default: misty_lake/.cache).
# Needs: blender 4.5, python3 with numpy, pillow, scipy.
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd); export ASSETS=${CACHE:-$D/.cache}/assets LIBS=${CACHE:-$D/.cache}/libs
OUT=$(realpath -m "$1"); mkdir -p "$ASSETS" "$LIBS" "$(dirname "$OUT")"
[ -d "$LIBS/scipy" ] || python3 -m pip install -q --target "$LIBS" --python-version 3.11 --only-binary=:all: --no-deps scipy==1.14.1 pillow
if [ ! -f "$ASSETS/scene.blend" ]; then
  python3 "$D/get.py" "$ASSETS/ph" 1k fir_tree_01 fir_sapling_medium grass_medium_01
  python3 "$D/get.py" "$ASSETS/ph" 2k rock_moss_set_01 rock_moss_set_02
  python3 "$D/tex.py" "$ASSETS/tex" ganges_river_pebbles:4k forest_ground_04:2k rock_face_03:2k qwantani_dawn_puresky:4k
  [ -f "$ASSETS/dem.npz" ] || python3 "$D/dem.py" "$ASSETS/dem.npz" "$ASSETS/dem.png"
  python3 "$D/terrain.py" "$ASSETS" "$ASSETS/terrain.npz"
  blender -b --python-exit-code 1 --python "$D/mist.py"
  blender -b --python-exit-code 1 --python "$D/build.py" -- "$ASSETS" "$ASSETS/scene.blend"
fi
blender -b "$ASSETS/scene.blend" --python-exit-code 1 --python "$D/render.py" -- "$OUT" "$2" "$3" "$4" 0
