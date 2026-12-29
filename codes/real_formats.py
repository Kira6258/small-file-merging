"""Step 9: REAL Hadoop formats as baselines (hadoop archive = HAR, and SequenceFile).
   Reads the same evaluation jobs from every format through one native Java HDFS client.
   Needs the layouts of the run to exist (build_layouts.py). Writes outputs/results/<run>/real_formats.csv"""
import collections, csv, json, statistics, subprocess, time, urllib.parse
from common import *

ROOT = f"{HDFS_ROOT}/{RUN}/formats"
W = BUILD / "formats"; W.mkdir(exist_ok=True)
manifest = json.load(open(PLAN / "manifest.json"))
jobs = json.load(open(PLAN / "eval_jobs.json"))
size = {f[0]: f[1] for f in manifest}
edges = [0, T_INIT] + [T_INIT + BATCH * i for i in range(1, (T - T_INIT) // BATCH + 1)]
def batch_of(rel):
    t = int(rel.split("/t")[1].split(".")[0])
    return next(i for i in range(len(edges) - 1) if edges[i] <= t < edges[i + 1])

def run(args, log):
    r = subprocess.run(args, text=True, capture_output=True)
    (W / log).write_text(r.stdout + r.stderr)
    if r.returncode: raise SystemExit(f"{args[:3]} failed, see {W/log}\n" + r.stderr[-1500:])
    return r.stdout

CP = sh("hadoop classpath").stdout.strip() + ":" + str(W)
run(["javac", "-cp", CP, "-d", str(W), str(CODE / "FormatBench.java")], "javac.log")
JAVA = ["java", "-Dlog4j.logger.org.apache.hadoop=ERROR", "-cp", CP, "FormatBench"]
sh(f"hdfs dfs -rm -r -f -skipTrash {ROOT}"); sh(f"hdfs dfs -mkdir -p {ROOT}/har {ROOT}/seqfile")

# ---- real HAR: archives are immutable, so every micro-batch becomes its own .har ----
t0 = time.time()
for b in range(len(edges) - 1):
    names = ",".join(f"t{t:04d}" for t in range(edges[b], edges[b + 1]))
    run(["hadoop", "archive", "-Dmapreduce.framework.name=local", f"-Dhar.block.size={BLOCK}",
         "-archiveName", f"b{b:02d}.har", "-p", RAW_DIR, "-r", "1", f"s*/{{{names}}}.{EXT}", f"{ROOT}/har"], f"har{b}.log")
    print(f"HAR batch {b} done, {time.time()-t0:.0f}s", flush=True)
merge = {"har": time.time() - t0}
har = {}
for b in range(len(edges) - 1):
    for line in sh(f"hdfs dfs -cat {ROOT}/har/b{b:02d}.har/_index").stdout.splitlines():
        p = line.split(" ")
        if p[1] == "file":
            har[urllib.parse.unquote(p[0]).lstrip("/")] = (f"b{b:02d}/{p[2]}", int(p[3]), int(p[4]), b)
assert len(har) == len(manifest) and all(har[r][2] == size[r] for r in size), "HAR index does not match the manifest"

# ---- real SequenceFile: one per micro-batch, records in arrival order ----
with open(W / "seqlist.tsv", "w") as fh:
    for f in sorted(manifest, key=lambda f: (f[3], f[2])): fh.write(f"b{batch_of(f[0]):02d}\t{f[0]}\n")
t0 = time.time()
print(run(JAVA + ["build", str(W / "seqlist.tsv"), str(DATA), f"{ROOT}/seqfile", str(W / "seqindex.tsv")], "seq.log"))
merge["seqfile"] = time.time() - t0
seq = {}
for l in open(W / "seqindex.tsv"):
    r, c, o, n = l.rstrip("\n").split("\t"); seq[r] = (c, int(o), int(n))

# ---- one read plan for all formats ----
LAY = {m: json.load(open(PLAN / f"index_{m}.json")) for m in METHODS}
ORDER = ["raw", "har", "seqfile_scan", "seqfile_indexed", "cpe2024", "arrival", "path", "coaccess", "online"]
blocks = collections.defaultdict(list)
def span(c, o, n): return {(c, k) for k in range(o // BLOCK, (o + n - 1) // BLOCK + 1)}
with open(W / "plan.tsv", "w") as fh:
    def w(*x): fh.write("\t".join(map(str, x)) + "\n")
    for ji, job in enumerate(jobs):
        files = list(dict.fromkeys(job["files"]))
        for r in files:
            w("raw", ji, "file", f"{RAW_DIR}/{r}", size[r])
            w("har", ji, "file", f"har://{ROOT}/har/b{har[r][3]:02d}.har/{r}", size[r])
        blocks["raw"].append(len(files))
        blocks["har"].append(len(set().union(*(span(*har[r][:3]) for r in files))))
        by = collections.defaultdict(list)
        for r in files: by[seq[r][0]].append(r)
        scan = set()
        for c, rs in by.items():
            rs.sort(key=lambda r: seq[r][1])
            w("seqfile_scan", ji, "scan", c, *rs)
            w("seqfile_indexed", ji, "seek", c, *(f"{seq[r][1]}:{r}" for r in rs))
            scan |= span(c, 0, seq[rs[-1]][1] + seq[rs[-1]][2])
        blocks["seqfile_scan"].append(len(scan))
        blocks["seqfile_indexed"].append(len(set().union(*(span(*seq[r]) for r in files))))
        for m in MERGED:
            by, bl = collections.defaultdict(list), set()
            for r in files:
                c, o, n = LAY[m][r]; by[c].append([o, n]); bl |= span(c, o, n)
            for c, it in by.items():
                it.sort(); runs = []
                for o, n in it:
                    if runs and sum(runs[-1]) == o: runs[-1][1] += n
                    else: runs.append([o, n])
                w(m, ji, "range", c, *(f"{o}:{n}" for o, n in runs))
            blocks[m].append(len(bl))
run(JAVA + ["bench", str(W / "plan.tsv"), str(W / "bench.tsv"), "3"], "bench.log")

ms, by_ = collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(int)
for l in open(W / "bench.tsv"):
    m, p, j, t, n = l.split("\t"); ms[m][p].append(float(t))
    if p == "1": by_[m] += int(n)
assert len(set(by_.values())) == 1, f"methods returned different byte totals {dict(by_)}"
st = json.load(open(RES / "build_stats.json")); rows = []
for m in ORDER:
    d = {"har": f"{ROOT}/har", "seqfile_scan": f"{ROOT}/seqfile", "seqfile_indexed": f"{ROOT}/seqfile"}.get(m) or hdfs_dir(m)
    dd, ff, _ = hdfs_count(d); bb = hdfs_blocks(d)
    per = sorted(statistics.mean(v) for v in ms[m].values())
    secs = merge.get(m.split("_")[0]) if m.startswith(("har", "seq")) else st.get(m, {}).get("plan_s", 0) + st.get(m, {}).get("upload_s", 0)
    rows.append({"method": m, "namenode_objects": dd + ff + bb, "blocks_per_job": round(statistics.mean(blocks[m]), 2),
                 "latency_ms_median_pass": round(per[1], 2), "latency_ms_min": round(per[0], 2),
                 "latency_ms_max": round(per[-1], 2), "merge_seconds": round(secs, 1)})
    print(rows[-1], flush=True)
with open(RES / "real_formats.csv", "w", newline="") as fh:
    cw = csv.DictWriter(fh, fieldnames=rows[0].keys()); cw.writeheader(); cw.writerows(rows)
