"""Step 7: draw the result charts of one run from summary.csv"""
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from common import *

rows = list(csv.DictReader(open(RES / "summary.csv")))
names = [r["method"] for r in rows]
COL = {"raw": "#999999", "cpe2024": "#9d755d", "arrival": "#4c78a8", "path": "#72b7b2",
       "coaccess": "#f58518", "online": "#e45756"}
panels = [("namenode_objects", "NameNode objects (files+dirs+blocks)", True),
          ("blocks_per_job", "Blocks read per job (all jobs)", False),
          ("blocks_per_job_new", "Blocks read per job (new data)", False),
          ("latency_ms_per_job", "Latency per job (ms)", False),
          ("merge_seconds", "Merge time (s)", False)]
fig, ax = plt.subplots(1, len(panels), figsize=(20, 3.8))
for a, (key, title, log) in zip(ax, panels):
    a.bar(names, [float(r[key]) for r in rows], color=[COL[n] for n in names])
    a.set_title(title, fontsize=10)
    if log: a.set_yscale("log")
    a.tick_params(axis="x", rotation=30)
fig.suptitle(f"BD-18 results - run {RUN}", fontsize=11)
plt.tight_layout(); plt.savefig(RES / "results.png", dpi=150)
print("saved", RES / "results.png")
