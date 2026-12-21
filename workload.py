"""Spark-style 'jobs' (each job = a group of files read together).
   python workload.py train   -> runs training jobs on the RAW files (fills the audit log = history)
   python workload.py evalgen -> writes the fixed evaluation job list (used by evaluate.py)
   live jobs (run_live) are started by build_layouts.py while new files are arriving."""
import json, random, sys, time
from common import *

def load_sets(v):
    return json.load(open(PLAN / ("hidden_sets.json" if v == 1 else "hidden_sets_v2.json")))

def make_jobs(n, lo, hi, seed, version):
    """n jobs whose windows start in [lo, hi-WIN]; version(t0) says which task grouping is active"""
    rng = random.Random(seed)
    sets = {1: load_sets(1), 2: load_sets(2)}
    w = [1 / (i + 1) ** 0.8 for i in range(len(sets[1]))]           # some tasks are far more popular
    jobs = []
    for _ in range(n):
        t0 = rng.randint(lo, hi - WIN)
        v = version(t0)
        st = sets[v][rng.choices(range(len(w)), weights=w)[0]]
        files = [rel_path(s, t) for s in st for t in range(t0, t0 + WIN)]
        files = [f for f in files if rng.random() > 0.10]           # 10% of files skipped (realistic noise)
        if rng.random() < 0.05:                                     # 5% of jobs touch one stray file
            files.append(rel_path(rng.randrange(S), rng.randrange(hi)))
        jobs.append({"files": files, "t0": t0, "new": v == 2})
    return jobs

def run_jobs(jobs, label):
    t0 = time.time()
    for i, job in enumerate(jobs, 1):
        for rel in job["files"]:
            read_range(f"{RAW_DIR}/{rel}")
        time.sleep(JOB_PAUSE)                                       # silence marks the end of the job in the log
        if i % 25 == 0:
            print(f"  {label} job {i}/{len(jobs)}  elapsed {time.time()-t0:.0f}s", flush=True)

def run_live(bi, hi):
    """jobs that read the newest raw files (after drift) while batch bi waits to be merged"""
    lo = max(0, hi - BATCH - WIN)
    jobs = make_jobs(N_LIVE, lo, hi, SEED + 100 + bi, lambda t0: 2)
    start = time.time() - 1
    run_jobs(jobs, f"live b{bi}")
    time.sleep(GAP + 0.5)
    return start, time.time()

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "train"
    if mode == "train":
        jobs = make_jobs(N_TRAIN, 0, T_INIT, SEED + 1, lambda t0: 1)  # history only covers the INITIAL time slices
        (PLAN / "train_start.txt").write_text(str(time.time()))
        run_jobs(jobs, "train")
        time.sleep(GAP + 0.5)
        (PLAN / "train_end.txt").write_text(str(time.time()))
        print("training workload finished")
    else:
        # evaluation covers OLD and NEW time slices; windows that touch new data follow the drifted grouping
        jobs = make_jobs(N_EVAL, 0, T, SEED + 2, lambda t0: 2 if t0 + WIN > T_INIT else 1)
        json.dump(jobs, open(PLAN / "eval_jobs.json", "w"))
        n_new = sum(j["new"] for j in jobs)
        print(f"wrote {len(jobs)} evaluation jobs ({n_new} on new data), "
              f"avg {sum(len(j['files']) for j in jobs)/len(jobs):.1f} files/job")
