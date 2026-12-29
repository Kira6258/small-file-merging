#!/usr/bin/env bash
# Runs a real-dataset experiment: ./run_real.sh wiki   or   ./run_real.sh images
set -euo pipefail
export HADOOP_HOME=/usr/local/hadoop
export PATH="/usr/local/hadoop/bin:/usr/local/hadoop/sbin:/usr/local/bin:/usr/bin:/bin"
cd "$(dirname "$0")/.."   # project root
source ~/bd18env/bin/activate
DS=$1
export BD18_SCALE=tiny BD18_DATASET=$DS BD18_DRIFT=0.5
mkdir -p outputs/logs
exec > >(tee -a "outputs/logs/${DS}.log") 2>&1
echo "===== $(date) dataset=$DS ====="
python codes/gen_real_data.py
if ! hdfs dfs -test -d /bd18_${DS}/raw; then
  echo "loading $DS files into HDFS ..."
  hdfs dfs -mkdir -p /bd18_${DS}
  time hdfs dfs -put -t 8 data/${DS}/raw /bd18_${DS}/
fi
hdfs dfs -count /bd18_${DS}/raw
PYTHONPATH=codes python -c "from common import *; import json; s=nn_stats(); print(s); json.dump(s, open(RES/'namenode_after_raw_load.json','w'))"
python codes/workload.py train
python codes/workload.py evalgen
python codes/mine.py
python codes/build_layouts.py
python codes/evaluate.py
python codes/plot.py
echo "===== finished $DS $(date) ====="
