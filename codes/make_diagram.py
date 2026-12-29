"""Draws the methodology block diagram (documents/block_diagram.png)."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(12, 6.6)); ax.set_xlim(0, 120); ax.set_ylim(0, 66); ax.axis("off")
C = {"data": "#e8eef7", "hdfs": "#fdf0e0", "mine": "#e6f4ea", "merge": "#fce8e8", "eval": "#efe9f6"}
def box(x, y, w, h, title, body, c):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=C[c], ec="#444", lw=1.1))
    ax.text(x + w / 2, y + h - 2.6, title, ha="center", va="top", fontsize=10.5, weight="bold")
    ax.text(x + w / 2, y + h - 6.4, body, ha="center", va="top", fontsize=8.6, linespacing=1.35)
def arrow(a, b, label=None, rad=0.0, lx=0, ly=0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=14, lw=1.3, color="#333", connectionstyle=f"arc3,rad={rad}"))
    if label: ax.text((a[0] + b[0]) / 2 + lx, (a[1] + b[1]) / 2 + ly, label, ha="center", fontsize=8.3, style="italic", color="#333")

box(1, 44, 22, 19, "1. Datasets", "Synthetic IoT (1–10 KB JSON)\nWikiText-2 article chunks\nCIFAR-10 PNG images\n→ small files, arriving\nin time batches", "data")
box(30, 44, 26, 19, "2. HDFS (raw small files)", "every file = 1 file object\n+ 1 block in NameNode RAM\n\nAudit log records every\nfile open (cmd=open)", "hdfs")
box(63, 44, 25, 19, "3. Jobs read files", "simulated analytics jobs\nread ~27 related files\n(WebHDFS / Java client)\n\nno prefetching", "hdfs")
box(95, 44, 24, 19, "4. Audit-log mining", "split opens into sessions\n(0.6 s gap = new job)\ncount co-read pairs\ngreedy clustering\n(support ≥ 3, size ≤ 20)", "mine")
box(95, 13, 24, 22, "5. Online re-mining", "before every new batch:\nread the newest log,\nupdate clusters\n(recent evidence first)\n\nhandles workload drift", "mine")
box(56, 13, 30, 22, "6. Incremental merge", "new batch → ONE new container\nfiles ordered by cluster, time\nindex: file → (container,\noffset, length)\n\nsealed containers never\nrewritten (R = 0)", "merge")
box(1, 13, 46, 22, "7. Evaluation (same jobs for all methods)", "methods: raw, HAR, SequenceFile, cpe2024 (base paper),\narrival, path, coaccess (static), online (proposed)\n\nmetrics: NameNode objects & measured heap,\nblocks read per job, latency, throughput,\nmerge time & bytes, cost J = w1·M + w2·L + w3·R", "eval")

arrow((24.2, 53.5), (29.2, 53.5), "upload", ly=1.6)
arrow((57.2, 53.5), (62.2, 53.5))
arrow((89.2, 53.5), (94.2, 53.5), "audit log", ly=1.6)
arrow((107, 43.2), (107, 36.2), "clusters", lx=5)
arrow((94.2, 24), (87.2, 24), "cluster map", ly=1.6)
arrow((55.2, 24), (48.2, 24), "layouts", ly=1.6)
arrow((71, 36.2), (71, 43.2), "new files are read →\nlog grows", lx=-9.5, ly=-1)
ax.text(60, 4.5, "Loop: each arriving batch is first read as raw files, then re-mined and merged; old containers stay untouched",
        ha="center", fontsize=9, color="#555")
plt.tight_layout(); plt.savefig(Path(__file__).resolve().parent.parent / "documents" / "block_diagram.png", dpi=180)
print("saved documents/block_diagram.png")
