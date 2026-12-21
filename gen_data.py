"""Step 1: create synthetic IoT sensor files (1-10 KB) + the HIDDEN task groups.
   hidden_sets.json    = which sensors are read together while the history is recorded
   hidden_sets_v2.json = the same after workload drift: DRIFT share of the tasks change their sensors
                         (used for reads of NEWLY arriving data)."""
import json, random
from common import *

rng = random.Random(SEED)
manifest, written = [], 0
for s in range(S):
    d = DATA / f"s{s:05d}"
    d.mkdir(parents=True, exist_ok=True)
    for t in range(T):
        size = rng.randint(1024, 10240)
        head = f'{{"sensor":{s},"t":{t},"pad":"'.encode()
        body = head + b"x" * (size - len(head) - 2) + b'"}'
        p = d / f"t{t:04d}.json"
        if not p.exists() or p.stat().st_size != len(body):   # files are identical for every experiment
            p.write_bytes(body); written += 1
        manifest.append([rel_path(s, t), len(body), s, t])
json.dump(manifest, open(PLAN / "manifest.json", "w"))

# hidden sets: which sensors are always read together by the same analytics task.
# Used ONLY by the workload generator and for scoring. The merger never reads these files.
ids = list(range(S)); k = SET_SIZE
n_contig = int(LOCALITY * S) // k * k
sets = [ids[i:i + k] for i in range(0, n_contig, k)]
rest = ids[n_contig:]; rng.shuffle(rest)
sets += [rest[i:i + k] for i in range(0, len(rest), k)]
json.dump(sets, open(PLAN / "hidden_sets.json", "w"))

# workload drift: pick DRIFT share of the tasks, pool their sensors and regroup them at random
drng = random.Random(SEED + 7)
n_drift = int(round(DRIFT * len(sets)))
idx = sorted(drng.sample(range(len(sets)), n_drift)) if n_drift > 1 else []
pool = [s for i in idx for s in sets[i]]; drng.shuffle(pool)
sets2 = [list(g) for g in sets]
for j, i in enumerate(idx):
    sets2[i] = sorted(pool[j * k:(j + 1) * k])
json.dump(sets2, open(PLAN / "hidden_sets_v2.json", "w"))

tot = sum(m[1] for m in manifest)
print(f"run={RUN}: {len(manifest)} files ({written} newly written), {tot/1e6:.1f} MB total, "
      f"{len(sets)} hidden sets, {len(idx)} of them drift -> {DATA}")
