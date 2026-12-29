#!/usr/bin/env bash
# Runs one complete experiment.  usage: ./run_experiment.sh <scale> [tag] [locality] [drift]
# example: ./run_experiment.sh small loc0 0.0 0.5
set -euo pipefail
cd "$(dirname "$0")/.."   # project root
source ~/bd18env/bin/activate
export BD18_SCALE=$1 BD18_TAG=${2:-} BD18_LOCALITY=${3:-0.3} BD18_DRIFT=${4:-0.5}
RUN=$1${2:+_$2}
mkdir -p outputs/logs
exec > >(tee -a "outputs/logs/$RUN.log") 2>&1
echo "===== $(date) run=$RUN locality=$BD18_LOCALITY drift=$BD18_DRIFT ====="
python codes/gen_data.py
if ! hdfs dfs -test -d /bd18_$1/raw; then
  echo "loading raw files into HDFS ..."
  hdfs dfs -mkdir -p /bd18_$1
  time hdfs dfs -put -t 8 data/$1/raw /bd18_$1/
fi
hdfs dfs -count /bd18_$1/raw
PYTHONPATH=codes python -c "from common import *; import json; s=nn_stats(); print(s); json.dump(s, open(RES/'namenode_after_raw_load.json','w'))"
python codes/workload.py train
python codes/workload.py evalgen
python codes/mine.py
python codes/build_layouts.py
python codes/evaluate.py
python codes/plot.py
echo "===== finished $RUN $(date) ====="
