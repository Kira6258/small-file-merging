#!/usr/bin/env bash
# Real HAR / SequenceFile baselines, measured heap and rewrite check for finished runs
set -uo pipefail
cd "$(dirname "$0")"; source ~/bd18env/bin/activate
v() { unset BD18_SCALE BD18_TAG BD18_DATASET; for kv in "$@"; do export "$kv"; done; }
for r in "BD18_SCALE=tiny" "BD18_SCALE=small" "BD18_SCALE=small BD18_TAG=loc0" "BD18_SCALE=small BD18_TAG=loc08" \
         "BD18_SCALE=small BD18_TAG=nodrift" "BD18_SCALE=large" "BD18_DATASET=wiki" "BD18_DATASET=images"; do
  v $r; python verify_sealed.py; done
for r in "BD18_SCALE=small" "BD18_DATASET=wiki" "BD18_DATASET=images"; do v $r; echo "== formats $r"; python real_formats.py; done
v BD18_SCALE=small; echo "== heap"; python measure_heap.py
v BD18_SCALE=large; echo "== formats large"; python real_formats.py
echo ALLDONE
