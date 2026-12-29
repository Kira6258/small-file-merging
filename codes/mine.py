"""Step 4: mine the HDFS audit log -> sessions -> co-access counts -> clusters of sensors.
   python mine.py            -> static mining of the training history (sensor_sets.json)
   online_clusters(...)      -> used by build_layouts.py to re-mine before each new batch is merged"""
import json, re, itertools, collections
from datetime import datetime
from common import *

LINE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d+).*?\bcmd=open\s+src=(\S+)")
SENSOR = re.compile(r"/s(\d+)/t\d+\.\w+$")

def read_opens(t_lo, t_hi):
    """(time, sensor) of every raw-file open between t_lo and t_hi (unix seconds)"""
    opens = []
    for fn in audit_files():
        for line in open(fn, errors="ignore"):
            m = LINE.match(line)
            if not m or not m.group(2).startswith(RAW_DIR + "/"):
                continue
            s = SENSOR.search(m.group(2))
            if not s:
                continue
            ts = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S,%f").timestamp()
            if t_lo <= ts <= t_hi:
                opens.append((ts, int(s.group(1))))
    opens.sort()
    return opens

def sessionize(opens):
    sessions, cur, last = [], set(), None
    for ts, s in opens:
        if last is not None and ts - last > GAP:
            sessions.append(cur); cur = set()
        cur.add(s); last = ts
    if cur: sessions.append(cur)
    return sessions

def pair_counts(sessions):
    pair = collections.Counter()
    for ses in sessions:
        if 2 <= len(ses) <= 60:
            for a, b in itertools.combinations(sorted(ses), 2):
                pair[(a, b)] += 1
    return pair

def cluster(stages):
    """greedy union of the strongest pairs, capped at MAX_SET sensors.
       stages = [(pair_counts, min_support, allowed(a,b)), ...] applied in order of priority"""
    parent = list(range(S)); size = [1] * S
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for pair, sup, allowed in stages:
        for (a, b), w in pair.most_common():
            if w < sup: break
            if not allowed(a, b): continue
            ra, rb = find(a), find(b)
            if ra != rb and size[ra] + size[rb] <= MAX_SET:
                parent[rb] = ra; size[ra] += size[rb]
    groups = collections.defaultdict(list)
    for s in range(S): groups[find(s)].append(s)
    return sorted(groups.values(), key=lambda g: g[0])

def score(sets, truth_file):
    """pair precision / recall against the hidden truth (report only; the merger never sees it)"""
    def pairs(sets_): return {p for g in sets_ for p in itertools.combinations(sorted(g), 2)}
    truth, got = pairs(json.load(open(PLAN / truth_file))), pairs(sets)
    tp = len(truth & got)
    return round(tp / max(1, len(got)), 3), round(tp / max(1, len(truth)), 3)

def training_window():
    return (float((PLAN / "train_start.txt").read_text()) - 2,
            float((PLAN / "train_end.txt").read_text()))

def online_clusters(hist_pairs, recent_sessions):
    """Online re-mining. Evidence from recent sessions (reads of the newest data) has priority.
       Sensors that were not seen recently keep the grouping learned from older history.
       Sealed archives are never touched: the new grouping is used only for the batch being merged."""
    recent = pair_counts(recent_sessions)
    seen = set().union(*recent_sessions) if recent_sessions else set()
    return cluster([(recent, LIVE_MIN_SUP, lambda a, b: True),
                    (hist_pairs, MIN_SUP, lambda a, b: a not in seen and b not in seen)])

if __name__ == "__main__":
    opens = read_opens(*training_window())
    print(f"audit 'open' events used: {len(opens)}")
    sessions = sessionize(opens)
    print(f"sessions (jobs) found: {len(sessions)}")
    pair = pair_counts(sessions)
    sets = cluster([(pair, MIN_SUP, lambda a, b: True)])
    json.dump(sets, open(PLAN / "sensor_sets.json", "w"))
    json.dump([[a, b, w] for (a, b), w in pair.items()], open(PLAN / "train_pairs.json", "w"))
    p, r = score(sets, "hidden_sets.json")
    json.dump({"opens": len(opens), "sessions": len(sessions), "clusters": len(sets),
               "largest": max(map(len, sets)), "precision": p, "recall": r},
              open(RES / "mining_static.json", "w"), indent=1)
    print(f"clusters: {len(sets)}  (largest {max(map(len,sets))})")
    print(f"pair precision {p:.3f}   pair recall {r:.3f}")
