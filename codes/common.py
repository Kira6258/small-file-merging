"""Shared settings and helpers for the BD-18 project."""
import glob, json, os, re, subprocess, getpass
from pathlib import Path
import requests

# ---------- scale presets (pick with: export BD18_SCALE=tiny|small|large) ----------
PRESETS = {
    "tiny":  dict(S=100,  T=20,  T_INIT=14, BATCH=2,  TRAIN=150,  EVAL=60,  LIVE=30),   # 2,000 files   (smoke test)
    "small": dict(S=400,  T=50,  T_INIT=35, BATCH=5,  TRAIN=600,  EVAL=300, LIVE=80),   # 20,000 files
    "large": dict(S=1000, T=100, T_INIT=70, BATCH=10, TRAIN=1500, EVAL=500, LIVE=150),  # 100,000 files
}
SCALE = os.environ.get("BD18_SCALE", "tiny")
P = PRESETS[SCALE]
S, T, T_INIT, BATCH = P["S"], P["T"], P["T_INIT"], P["BATCH"]
N_TRAIN, N_EVAL, N_LIVE = P["TRAIN"], P["EVAL"], P["LIVE"]

SET_SIZE = 10          # sensors per hidden analytics task ("set")
WIN = 3                # a job reads WIN consecutive time slices
BUCKET = 12            # co-access layout groups BUCKET time slices of a set together
LOCALITY = float(os.environ.get("BD18_LOCALITY", "0.3"))  # share of sets that are contiguous sensor ranges
DRIFT = float(os.environ.get("BD18_DRIFT", "0.5"))        # share of tasks whose sensor groups change when new data arrives
SEED = 42
BLOCK = 1 << 20        # 1 MiB HDFS block (scaled-down so a small dataset still spans many blocks)
GAP = 0.6              # seconds of silence that ends a "session" (one job)
JOB_PAUSE = 1.0        # pause between jobs (must be > GAP)
MIN_SUP = 3            # a sensor pair must co-occur in >= MIN_SUP training sessions
LIVE_MIN_SUP = 2       # support needed in the (shorter) recent window used by online re-mining
MAX_SET = 2 * SET_SIZE # largest cluster the miner may build

# CPE-2024 baseline (Liu et al.): append to one writable data file, seal it at a size threshold,
# metadata spread over hash buckets whose number grows dynamically.
ARCHIVE_CAP = 4 * BLOCK   # seal the writable archive file when it reaches this size
META_CAP = 2000           # entries per metadata bucket before the bucket count doubles

# experiment name: results of different settings never overwrite each other
DATASET = os.environ.get("BD18_DATASET", "iot")
EXT = {"iot": "json", "wiki": "txt", "images": "png"}[DATASET]
TAG = os.environ.get("BD18_TAG", "")
RUN = DATASET if DATASET != "iot" else SCALE + (f"_{TAG}" if TAG else "")

CODE = Path(__file__).resolve().parent   # the codes/ folder
HOME = CODE.parent                       # project root: codes/, outputs/, documents/, website/
DATA = HOME / "data" / (SCALE if DATASET == "iot" else DATASET) / "raw"
PLAN = HOME / "plan" / RUN
RES = HOME / "outputs" / "results" / RUN
BUILD = HOME / "build" / RUN
for d in (PLAN, RES, BUILD):
    d.mkdir(parents=True, exist_ok=True)

HDFS_ROOT = f"/bd18_{SCALE}" if DATASET == "iot" else f"/bd18_{DATASET}"
RAW_DIR = f"{HDFS_ROOT}/raw"
METHODS = ["raw", "cpe2024", "arrival", "path", "coaccess", "online"]
MERGED = METHODS[1:]
def hdfs_dir(m): return RAW_DIR if m == "raw" else f"{HDFS_ROOT}/{RUN}/layout_{m}"

NN = "http://localhost:9870"
USER = getpass.getuser()
HADOOP_HOME = os.environ.get("HADOOP_HOME", "/usr/local/hadoop")
AUDIT_LOG = os.path.join(HADOOP_HOME, "logs", "hdfs-audit.log")

def rel_path(s, t): return f"s{s:05d}/t{t:04d}.{EXT}"

# ---------- WebHDFS read (this is what creates 'cmd=open' lines in the audit log) ----------
_sess = requests.Session()
def read_range(path, offset=None, length=None):
    url = f"{NN}/webhdfs/v1{path}?op=OPEN&user.name={USER}"
    if offset is not None: url += f"&offset={offset}"
    if length is not None: url += f"&length={length}"
    r = _sess.get(url, timeout=120)      # follows the redirect to the DataNode
    r.raise_for_status()
    return r.content

# ---------- NameNode statistics ----------
def _jmx(qry):
    r = requests.get(f"{NN}/jmx", params={"qry": qry}, timeout=10)
    r.raise_for_status()
    return r.json()["beans"]

def nn_stats():
    heap = _jmx("java.lang:type=Memory")[0]["HeapMemoryUsage"]["used"]
    b = _jmx("Hadoop:service=NameNode,name=FSNamesystem")[0]
    return {"heap_used_bytes": heap, "files_total": b["FilesTotal"], "blocks_total": b["BlocksTotal"]}

def sh(cmd, check=True):
    return subprocess.run(cmd, shell=True, check=check, text=True, capture_output=True)

def hdfs_count(path):
    """returns (directories, files, bytes) under path"""
    o = sh(f"hdfs dfs -count {path}").stdout.split()
    return int(o[0]), int(o[1]), int(o[2])

def hdfs_blocks(path):
    out = sh(f"hdfs fsck {path}", check=False).stdout
    m = re.search(r"Total blocks \(validated\):\s+(\d+)", out)
    return int(m.group(1)) if m else -1

def audit_files():
    """current audit log plus any rolled-over copies (hdfs-audit.log.1, .2, ...)"""
    return sorted(glob.glob(AUDIT_LOG + "*"), key=os.path.getmtime)
