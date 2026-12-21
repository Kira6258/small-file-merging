"""Step 10: MEASURED NameNode heap per layout (not the 150-byte estimate).
   Copies each layout into an empty probe folder and takes a live-object histogram of the NameNode
   (jcmd forces a full GC) before and after the copy. Only the probe folder is ever deleted."""
import csv, re, time
from common import *

PROBE = "/bd18_probe"
META = re.compile(r"org\.apache\.hadoop\.hdfs\.server\.(namenode\.INode|blockmanagement\.BlockInfo)")
pid = next(l.split()[0] for l in sh("jps").stdout.splitlines() if l.endswith(" NameNode"))

def hist():
    meta = total = 0
    for l in sh(f"jcmd {pid} GC.class_histogram").stdout.splitlines():
        p = l.split()
        if len(p) >= 4 and p[0].endswith(":"):
            total += int(p[2])
            if META.search(p[3]): meta += int(p[2])
        elif p and p[0] == "Total": pass
    return meta, total

def stable():
    """wait until deleted/new blocks are fully processed: three equal metadata readings in a row"""
    last = []
    for _ in range(60):
        h = hist(); last.append(h)
        if len(last) >= 3 and len({x[0] for x in last[-3:]}) == 1: return h[0], sorted(x[1] for x in last[-3:])[1]
        time.sleep(10)
    raise SystemExit("NameNode heap did not settle")

fm = f"{HDFS_ROOT}/{RUN}/formats"
# raw last: deleting 20,000 files would disturb the next reading. Merged layouts are tiny, so copy them 20x.
dirs = {"har": f"{fm}/har", "seqfile": f"{fm}/seqfile", **{m: hdfs_dir(m) for m in MERGED}, "raw": RAW_DIR}
rows = []
sh(f"hdfs dfs -rm -r -f -skipTrash {PROBE}"); sh(f"hdfs dfs -mkdir -p {PROBE}")
for m, d in dirs.items():
    n = 1 if m == "raw" else 20
    sh(f"hdfs dfs -mkdir -p {PROBE}/{m}")
    m0, t0 = stable()
    for i in range(n): sh(f"hdfs dfs -D dfs.blocksize={BLOCK} -cp -t 8 {d} {PROBE}/{m}/x{i}")
    m1, t1 = stable()
    a, b, c = hdfs_count(f"{PROBE}/{m}/x0"); k = hdfs_blocks(f"{PROBE}/{m}/x0")
    rows.append({"method": m, "copies": n, "namenode_objects": a + b + k, "estimate_150B": (a + b + k) * 150,
                 "measured_inode_block_bytes": round((m1 - m0) / n), "measured_total_live_heap_delta": round((t1 - t0) / n)})
    print(rows[-1], flush=True)
sh(f"hdfs dfs -rm -r -f -skipTrash {PROBE}")
with open(RES / "namenode_heap_measured.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
