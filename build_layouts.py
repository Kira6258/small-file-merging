"""Step 5: ingest the data in micro-batches and build every merged layout on HDFS.
   cpe2024  = base paper (Liu et al., CPE 2024): files appended in arrival order to ONE writable archive
              file that is sealed at ARCHIVE_CAP; metadata in dynamically hashed bucket files
   arrival  = static archive per batch, files packed in arrival order  (SequenceFile-like)
   path     = static archive per batch, files packed in path order     (HAR / directory-like)
   coaccess = co-access clusters mined ONCE from the training history (static mining)
   online   = YOUR method: co-access clusters RE-MINED from recent reads before every batch
   Old containers are NEVER rewritten (R(x) = 0 for every sealed archive)."""
import json, time, zlib
from common import *
import mine, workload

manifest = json.load(open(PLAN / "manifest.json"))
static_sets = json.load(open(PLAN / "sensor_sets.json"))
import collections
hist_pairs = collections.Counter({(a, b): w for a, b, w in json.load(open(PLAN / "train_pairs.json"))})

def set_map(sets): return {s: i for i, g in enumerate(sets) for s in g}
maps = {"coaccess": set_map(static_sets), "online": set_map(static_sets)}

ORDER = {
    "cpe2024":  lambda f: (f[3], f[2]),
    "arrival":  lambda f: (f[3], f[2]),
    "path":     lambda f: (f[2], f[3]),
    "coaccess": lambda f: (maps["coaccess"][f[2]], f[3] // BUCKET, f[3], f[2]),
    "online":   lambda f: (maps["online"][f[2]], f[3] // BUCKET, f[3], f[2]),
}
edges = [0, T_INIT] + [T_INIT + BATCH * i for i in range(1, (T - T_INIT) // BATCH + 1)]
batches = [[f for f in manifest if edges[i] <= f[3] < edges[i + 1]] for i in range(len(edges) - 1)]

json.dump({f[0]: [f"{RAW_DIR}/{f[0]}", 0, f[1]] for f in manifest}, open(PLAN / "index_raw.json", "w"))
for m in MERGED:
    sh(f"hdfs dfs -rm -r -f -skipTrash {hdfs_dir(m)}")
    sh(f"hdfs dfs -mkdir -p {hdfs_dir(m)}")
    (BUILD / m).mkdir(parents=True, exist_ok=True)

index = {m: {} for m in MERGED}
st = {m: {"plan_s": 0.0, "upload_s": 0.0, "bytes_written": 0, "containers": 0, "per_batch_s": [],
          "sealed_rewritten_bytes": 0} for m in MERGED}
cpe = {"active": -1, "size": 0, "buckets": 4, "meta_bytes": 0, "rehash": 0}
recent_sessions, online_log, live_s = [], [], 0.0

def put(local, hpath):
    sh(f"hdfs dfs -D dfs.blocksize={BLOCK} -put -f {local} {hpath}")

def write_local(path, files, idx, hpath, base):
    off = base
    with open(path, "wb") as out:
        for f in files:
            data = (DATA / f[0]).read_bytes()
            out.write(data)
            idx[f[0]] = [hpath, off, len(data)]
            off += len(data)
    return off - base

def build_cpe(bi, files):
    """append to the writable archive; seal it and open a new one when it reaches ARCHIVE_CAP"""
    segs, cur = [], []                        # (archive id, files, offset inside that archive)
    if cpe["active"] < 0: cpe["active"] = 0
    base = cpe["size"]
    for f in files:
        if cpe["size"] > 0 and cpe["size"] + f[1] > ARCHIVE_CAP:   # seal the full file, open a new one
            if cur: segs.append((cpe["active"], cur, base))
            cpe["active"] += 1; cpe["size"] = 0; cur = []; base = 0
        cur.append(f); cpe["size"] += f[1]
    if cur: segs.append((cpe["active"], cur, base))
    plan = up = 0.0; written = 0
    for a, seg, base in segs:
        t1 = time.time()
        hpath = f"{hdfs_dir('cpe2024')}/archive_{a:04d}.bin"
        local = BUILD / "cpe2024" / f"b{bi:02d}_a{a:04d}.bin"
        written += write_local(local, seg, index["cpe2024"], hpath, base)
        t2 = time.time()
        if base == 0: put(local, hpath)                                  # new writable file
        else: sh(f"hdfs dfs -appendToFile {local} {hpath}")              # append to the open file
        up += time.time() - t2; plan += t2 - t1
    # dynamic hash: metadata entries spread over buckets; bucket count doubles when buckets get full
    t1 = time.time()
    n = len(index["cpe2024"])
    while n / cpe["buckets"] > META_CAP:
        cpe["buckets"] *= 2; cpe["rehash"] += 1
    buckets = collections.defaultdict(dict)
    for name, v in index["cpe2024"].items():
        buckets[zlib.crc32(name.encode()) % cpe["buckets"]][name] = v
    mdir = BUILD / "cpe2024" / "meta"; mdir.mkdir(exist_ok=True)
    sh(f"hdfs dfs -rm -r -f -skipTrash {hdfs_dir('cpe2024')}/meta")
    for k in range(cpe["buckets"]):
        (mdir / f"meta_{k:03d}.json").write_text(json.dumps(buckets.get(k, {})))
        cpe["meta_bytes"] += (mdir / f"meta_{k:03d}.json").stat().st_size
    t2 = time.time()
    sh(f"hdfs dfs -put -f {mdir} {hdfs_dir('cpe2024')}/meta")
    up += time.time() - t2; plan += t2 - t1
    return plan, up, written

for bi, files in enumerate(batches):
    if bi > 0:
        # ---- online step: new raw files were read by live jobs; re-mine before merging this batch ----
        print(f"batch {bi}: running {N_LIVE} live jobs on the newest raw files ...", flush=True)
        a, b = workload.run_live(bi, edges[bi + 1])
        live_s += b - a
        t0 = time.time()
        recent_sessions += mine.sessionize(mine.read_opens(a, b))
        new_sets = mine.online_clusters(hist_pairs, recent_sessions)
        maps["online"] = set_map(new_sets)
        mine_s = time.time() - t0
        st["online"]["plan_s"] += mine_s
        p, r = mine.score(new_sets, "hidden_sets_v2.json")
        ps, rs = mine.score(static_sets, "hidden_sets_v2.json")
        online_log.append({"batch": bi, "recent_sessions": len(recent_sessions), "clusters": len(new_sets),
                           "online_precision": p, "online_recall": r,
                           "static_precision": ps, "static_recall": rs, "mine_s": round(mine_s, 2)})
        print(f"  re-mined: {len(new_sets)} clusters | vs drifted truth: online P={p} R={r}   static P={ps} R={rs}")
    for m in MERGED:
        t0 = time.time()
        files_m = sorted(files, key=ORDER[m])
        if m == "cpe2024":
            plan, up, off = build_cpe(bi, files_m)
        else:
            hpath = f"{hdfs_dir(m)}/b{bi:02d}.bin"
            local = BUILD / m / f"b{bi:02d}.bin"
            off = write_local(local, files_m, index[m], hpath, 0)
            t1 = time.time(); put(local, hpath); up = time.time() - t1; plan = t1 - t0
        st[m]["plan_s"] += plan; st[m]["upload_s"] += up; st[m]["bytes_written"] += off
        st[m]["per_batch_s"].append(round(time.time() - t0, 2))
        print(f"{m:9s} batch {bi}: {len(files)} files, {off/1e6:.1f} MB, {time.time()-t0:.1f}s", flush=True)

for m in MERGED:
    json.dump(index[m], open(PLAN / f"index_{m}.json", "w"))
    st[m]["containers"] = hdfs_count(hdfs_dir(m))[1]
    st[m]["index_bytes"] = (PLAN / f"index_{m}.json").stat().st_size
    st[m]["plan_s"] = round(st[m]["plan_s"], 2); st[m]["upload_s"] = round(st[m]["upload_s"], 2)
st["cpe2024"]["metadata_bytes_written"] = cpe["meta_bytes"]
st["cpe2024"]["hash_buckets"] = cpe["buckets"]
st["cpe2024"]["rehashes"] = cpe["rehash"]

# what a 'rebuild everything on every batch' archive would write (merge-overhead comparison)
cum, rewrite = 0, 0
for files in batches:
    cum += sum(f[1] for f in files); rewrite += cum
st["rebuild_each_batch_bytes"] = rewrite
st["live_jobs_seconds"] = round(live_s, 1)
st["online_mining"] = online_log
json.dump(st, open(RES / "build_stats.json", "w"), indent=1)
print("done. build stats saved.")
