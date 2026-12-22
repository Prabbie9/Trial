#!/bin/bash
# Resumable 4K render. Usage: render_4k.sh <scene.blend> <pass dir> <offset>...   (32 samples per pass, 128 total)
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd); B=$1; P=$2; shift 2; mkdir -p "$P"
for o in "$@"; do
  [ -f "$P/p$o.exr" ] && { echo "pass $o already done"; continue; }
  blender -b "$B" --python-exit-code 1 --python "$D/render_pass.py" -- "$P/p$o.exr" 3840 2160 128 "$o" 32 > "$P/p$o.log" 2>&1
  grep PASS_SECONDS "$P/p$o.log"
done
