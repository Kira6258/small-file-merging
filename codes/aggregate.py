"""Step 8: collect every experiment into one table + cross-run charts (outputs/results/summary_all/)."""
import csv, json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HOME = Path(__file__).resolve().parent.parent
R = HOME / "outputs" / "results"; OUT = R / "summary_all"; OUT.mkdir(exist_ok=True)
RUNS = [d.name for d in sorted(R.iterdir()) if (d / "summary.csv").exists() and d.name != "tiny_original_run"]
METHODS = ["raw", "cpe2024", "arrival", "path", "coaccess", "online"]
COL = {"raw": "#999999", "cpe2024": "#9d755d", "arrival": "#4c78a8", "path": "#72b7b2",
       "coaccess": "#f58518", "online": "#e45756"}

data, extra = {}, {}
for run in RUNS:
    data[run] = {r["method"]: r for r in csv.DictReader(open(R / run / "summary.csv"))}
    e = {}
    for fn in ("mining_static.json", "build_stats.json", "eval_info.json", "namenode_after_raw_load.json"):
        if (R / run / fn).exists(): e[fn] = json.load(open(R / run / fn))
    extra[run] = e

keys = ["namenode_objects", "blocks_per_job", "blocks_per_job_new", "requests_per_job",
        "latency_ms_per_job", "throughput_MBps", "merge_seconds", "merge_bytes_written", "cost_J"]
with open(OUT / "all_runs.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["run", "method"] + keys)
    for run in RUNS:
        for m in METHODS:
            if m in data[run]: w.writerow([run, m] + [data[run][m][k] for k in keys])

md = []
for run in RUNS:
    md.append(f"\n### Run `{run}`\n")
    ms = extra[run].get("mining_static.json", {})
    om = extra[run].get("build_stats.json", {}).get("online_mining", [])
    md.append(f"Static mining: {ms.get('sessions')} sessions, {ms.get('clusters')} clusters, "
              f"precision {ms.get('precision')}, recall {ms.get('recall')}.  ")
    if om:
        last = om[-1]
        md.append(f"Online mining (last batch, vs drifted truth): precision {last['online_precision']}, "
                  f"recall {last['online_recall']}; static map: precision {last['static_precision']}, "
                  f"recall {last['static_recall']}.\n")
    md.append("| method | NN objects | blocks/job | blocks/job (new data) | requests/job | latency ms | MB/s | merge s | cost J |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for m in METHODS:
        r = data[run].get(m)
        if r: md.append(f"| {m} | {r['namenode_objects']} | {r['blocks_per_job']} | {r['blocks_per_job_new']} | "
                        f"{r['requests_per_job']} | {r['latency_ms_per_job']} | {r['throughput_MBps']} | "
                        f"{r['merge_seconds']} | {r['cost_J']} |")
(OUT / "tables.md").write_text("\n".join(md))

def group_chart(runs, labels, key, title, fname, ylab="blocks per job"):
    runs = [r for r in runs if r in data]
    if not runs: return
    fig, ax = plt.subplots(figsize=(9, 4))
    width = 0.8 / len(METHODS)
    for i, m in enumerate(METHODS):
        ax.bar([x + i * width for x in range(len(runs))], [float(data[r][m][key]) for r in runs],
               width, label=m, color=COL[m])
    ax.set_xticks([x + 0.4 - width / 2 for x in range(len(runs))])
    ax.set_xticklabels([labels[r] for r in runs]); ax.set_title(title); ax.set_ylabel(ylab)
    ax.legend(fontsize=9, ncol=6, loc="upper center", bbox_to_anchor=(0.5, -0.1), frameon=False)
    plt.tight_layout(); plt.savefig(OUT / fname, dpi=150); plt.close()

scale = {"tiny": "tiny (2k files)", "small": "small (20k)", "large": "large (100k)"}
group_chart(list(scale), scale, "blocks_per_job", "Blocks read per job vs scale", "scale_blocks.png")
group_chart(list(scale), scale, "latency_ms_per_job", "Latency per job vs scale (WebHDFS reader)", "scale_latency.png", "ms per job")
loc = {"small_loc0": "locality 0.0", "small": "locality 0.3", "small_loc08": "locality 0.8"}
group_chart(list(loc), loc, "blocks_per_job", "Blocks per job vs path locality (small scale)", "locality_blocks.png")
dr = {"small_nodrift": "no drift", "small": "50% of tasks drift"}
group_chart(list(dr), dr, "blocks_per_job_new", "Blocks per job on NEW data vs workload drift (small)", "drift_blocks_new.png")
# real Hadoop formats, same native Java client (real_formats.py)
fr = [r for r in ("small", "large") if (R / r / "real_formats.csv").exists()]
if fr:
    fig, axs = plt.subplots(1, len(fr), figsize=(4.8 * len(fr), 4), squeeze=False)
    for a, r in zip(axs[0], fr):
        rows = list(csv.DictReader(open(R / r / "real_formats.csv")))[::-1]
        v = [float(x["latency_ms_median_pass"]) for x in rows]
        b = a.barh([x["method"] for x in rows], v, color=[COL.get(x["method"], "#b8b0ac") for x in rows])
        a.bar_label(b, fmt="%.1f", padding=3, fontsize=8); a.margins(x=0.15)
        a.set_title(scale[r]); a.set_xlabel("ms per job (median of 3 passes)")
    plt.tight_layout(); plt.savefig(OUT / "real_formats_latency.png", dpi=150); plt.close()
print("runs:", RUNS); print("saved", OUT)
