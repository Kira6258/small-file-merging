"""Step 6: run the same evaluation jobs on every layout and measure the metrics.
   No prefetching: only exactly-adjacent byte ranges that were BOTH requested are fetched in one read."""
import csv, json, statistics, time
from common import *

jobs = json.load(open(PLAN / "eval_jobs.json"))
stats = json.load(open(RES / "build_stats.json")) if (RES / "build_stats.json").exists() else {}
REPS = 2   # first pass warms caches and is discarded
W1 = W2 = W3 = 1 / 3   # weights of the problem formulation  min w1*M + w2*L + w3*R

def run_job(job, idx):
    by, blocks = {}, set()
    for rel in job["files"]:
        c, o, l = idx[rel]
        by.setdefault(c, []).append((o, l))
        for b in range(o // BLOCK, (o + l - 1) // BLOCK + 1):
            blocks.add((c, b))
    t0 = time.perf_counter(); nreq = nbytes = 0
    for c, items in by.items():
        items.sort(); runs = []
        for o, l in items:
            if runs and runs[-1][0] + runs[-1][1] == o: runs[-1][1] += l
            else: runs.append([o, l])
        for o, l in runs:
            assert len(read_range(c, o, l)) == l, "short read"
            nreq += 1; nbytes += l
    return {"blocks": len(blocks), "containers": len(by), "req": nreq, "bytes": nbytes,
            "sec": time.perf_counter() - t0, "new": job["new"]}

def mean(xs, k): return round(statistics.mean(x[k] for x in xs), 2) if xs else 0

rows = []
for m in METHODS:
    idx = json.load(open(PLAN / f"index_{m}.json"))
    for r in range(REPS):
        res = [run_job(j, idx) for j in jobs]
    new, old = [x for x in res if x["new"]], [x for x in res if not x["new"]]
    d, f, _ = hdfs_count(hdfs_dir(m)); b = hdfs_blocks(hdfs_dir(m))
    secs = sum(x["sec"] for x in res); byts = sum(x["bytes"] for x in res)
    s = stats.get(m, {})
    rows.append({
        "method": m, "hdfs_dirs": d, "hdfs_files": f, "hdfs_blocks": b,
        "namenode_objects": d + f + b,
        "namenode_bytes_est": (d + f + b) * 150,
        "blocks_per_job": mean(res, "blocks"),
        "blocks_per_job_old": mean(old, "blocks"),
        "blocks_per_job_new": mean(new, "blocks"),
        "containers_per_job": mean(res, "containers"),
        "requests_per_job": mean(res, "req"),
        "latency_ms_per_job": round(1000 * statistics.mean(x["sec"] for x in res), 1),
        "latency_ms_new": round(1000 * statistics.mean(x["sec"] for x in new), 1) if new else 0,
        "throughput_MBps": round(byts / 1e6 / secs, 2),
        "merge_seconds": round(s.get("plan_s", 0) + s.get("upload_s", 0), 1),
        "merge_bytes_written": s.get("bytes_written", 0) + s.get("metadata_bytes_written", 0),
        "sealed_rewritten_bytes": s.get("sealed_rewritten_bytes", 0),
        "index_bytes": s.get("index_bytes", 0),
    })
    print({k: rows[-1][k] for k in ("method", "namenode_objects", "blocks_per_job", "blocks_per_job_new",
                                    "requests_per_job", "latency_ms_per_job", "throughput_MBps")}, flush=True)

# normalised cost of the problem formulation: M and L relative to raw HDFS, R relative to the
# bytes a 'rebuild every batch' archive would rewrite (sealed bytes rewritten / that amount)
raw = rows[0]; rebuild = stats.get("rebuild_each_batch_bytes", 1)
for r in rows:
    M = r["namenode_objects"] / raw["namenode_objects"]
    L = r["blocks_per_job"] / raw["blocks_per_job"]
    R = r["sealed_rewritten_bytes"] / rebuild
    r["cost_M"], r["cost_L"], r["cost_R"] = round(M, 4), round(L, 4), round(R, 4)
    r["cost_J"] = round(W1 * M + W2 * L + W3 * R, 4)

with open(RES / "summary.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
nn = nn_stats()
json.dump({"namenode_now": nn, "rebuild_each_batch_bytes": rebuild, "n_eval_jobs": len(jobs),
           "n_eval_jobs_new": sum(j["new"] for j in jobs)}, open(RES / "eval_info.json", "w"), indent=1)
print("\nNameNode right now:", nn)
print("cost J (lower is better):", {r["method"]: r["cost_J"] for r in rows})
print("saved:", RES / "summary.csv")
