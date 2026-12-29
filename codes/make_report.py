"""Builds BD18_Final_Report_Team37.docx and .md. Every table value is read from outputs/results/*/ files."""
import csv, json, os
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

H = Path(__file__).resolve().parent.parent; R = H / "outputs" / "results"; DOC = H / "documents"
FMT = {"blocks_per_job": ".2f", "blocks_per_job_new": ".2f", "cost_J": ".4f", "merge_seconds": ".1f", "latency_ms_per_job": ".1f", "throughput_MBps": ".2f"}
def rows(run, f="summary.csv"):
    return {r["method"]: {k: format(float(x), FMT[k]) if k in FMT else x for k, x in r.items()} for r in csv.DictReader(open(R / run / f))}
def js(run, f): return json.load(open(R / run / f))
S = {r: rows(r) for r in ("tiny", "small", "small_loc0", "small_loc08", "small_nodrift", "large", "wiki", "images")}
F = {r: rows(r, "real_formats.csv") for r in ("tiny", "small", "large", "wiki", "images")}
HEAP = rows("small", "namenode_heap_measured.csv")
v = lambda run, m, k: float(S[run][m][k])
f = lambda run, m, k: float(F[run][m][k])
cut = lambda new, old: f"{100 * (1 - new / old):.1f}%"
MET = ["raw", "cpe2024", "arrival", "path", "coaccess", "online"]
REAL = ["raw", "har", "seqfile_scan", "seqfile_indexed", "cpe2024", "arrival", "path", "coaccess", "online"]

d = Document(); md = []
sec = d.sections[0]; sec.page_width, sec.page_height = Cm(21), Cm(29.7)
for a in ("left_margin", "right_margin", "top_margin", "bottom_margin"): setattr(sec, a, Cm(2.54))
def font(st, size, bold=None, before=0, after=6):
    s = d.styles[st]; s.font.name = "Times New Roman"; s.font.size = Pt(size); s.font.color.rgb = RGBColor(0, 0, 0)
    s.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Times New Roman")
    for k in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"): s.element.rPr.rFonts.attrib.pop(qn("w:" + k), None)
    if bold is not None: s.font.bold = bold
    s.font.italic = False
    s.paragraph_format.space_before, s.paragraph_format.space_after = Pt(before), Pt(after)
font("Normal", 12); font("Heading 1", 14, True, 16, 6); font("Heading 2", 12, True, 10, 4)
font("Caption", 10, True, 4, 6); font("List Bullet", 12, None, 0, 4); font("List Number", 12, None, 0, 4)

def h(t, l=1): d.add_heading(t, l); md.append("\n" + "#" * (l + 1) + " " + t + "\n")
def p(t, style=None):
    q = d.add_paragraph(t, style); q.alignment = AL.JUSTIFY if style is None else AL.LEFT
    md.append({"List Bullet": "- ", "List Number": "1. "}.get(style, "") + t + ("\n" if style is None else "")); return q
nt = nf = 0
def cell(c, t, bold=False, left=False):
    c.text = ""; q = c.paragraphs[0]; q.paragraph_format.space_after = Pt(0); q.alignment = AL.LEFT if left else AL.RIGHT
    r = q.add_run(str(t)); r.font.size = Pt(9.5); r.bold = bold
def table(cap, head, body, widths, left=1, strong=()):
    global nt; nt += 1; cap = f"Table {nt}. {cap}"
    c = d.add_paragraph(cap, "Caption"); c.paragraph_format.keep_with_next = True
    t = d.add_table(1 + len(body), len(head)); t.style = "Table Grid"; t.autofit = False
    for j, x in enumerate(head):
        cell(t.cell(0, j), x, True, j < left or x == "Content"); pr = t.cell(0, j)._tc.get_or_add_tcPr()
        sh = OxmlElement("w:shd"); [sh.set(qn("w:" + k), z) for k, z in (("val", "clear"), ("color", "auto"), ("fill", "E7E6E6"))]; pr.append(sh)
    for i, r in enumerate(body, 1):
        for j, x in enumerate(r): cell(t.cell(i, j), x, r[0] in strong, j < left or head[j] == "Content")
    for i, r in enumerate(t.rows):
        tp = r._tr.get_or_add_trPr(); tp.append(OxmlElement("w:cantSplit"))
        if i == 0: tp.append(OxmlElement("w:tblHeader"))
        for j, w in enumerate(widths): r.cells[j].width = Cm(w)
        if i < len(t.rows) - 1:
            for c_ in r.cells: c_.paragraphs[0].paragraph_format.keep_with_next = True
    for j, w in enumerate(widths): t.columns[j].width = Cm(w)
    if cap.find("Project files") < 0: d.add_paragraph().paragraph_format.space_after = Pt(2)
    md.extend([f"\n**{cap}**\n", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)])
    md.extend("| " + " | ".join(map(str, r)) + " |" for r in body); md.append("")
def fig(img, cap, w=15.5, base=None):
    global nf; nf += 1
    q = d.add_paragraph(); q.alignment = AL.CENTER; q.paragraph_format.keep_with_next = True
    pic = q.add_run().add_picture(str((base or R / "summary_all") / img), width=Cm(w)); pic._inline.docPr.set("descr", cap)
    c = d.add_paragraph(f"Figure {nf}. {cap}", "Caption"); c.alignment = AL.CENTER
    md.append(f"\n![{cap}]({'' if base else '../outputs/results/summary_all/'}{img})\n\n*Figure {nf}. {cap}*\n")
def n(x): return f"{int(float(x)):,}"

# ------------------------------------------------------------------ title page
TITLE = "Online Co-Access-Driven Small-File Merging in HDFS"
md.append(f"# BD-18: {TITLE}\n\n**Team 37:** BJ Kiranesh (CH.SC.U4AIE24006), Parinitha Kandula (CH.SC.U4AIE24052)  \n**Course:** Big Data Analytics (22AIE312)\n")
for t, s, sp in (("BD-18", 16, 150), (TITLE, 20, 6), ("Project Report", 16, 6)):
    q = d.add_paragraph(); q.alignment = AL.CENTER; q.paragraph_format.space_before = Pt(sp); r = q.add_run(t); r.bold = True; r.font.size = Pt(s)
for i, t in enumerate(("Team 37", "BJ Kiranesh (CH.SC.U4AIE24006)", "Parinitha Kandula (CH.SC.U4AIE24052)", "Course: Big Data Analytics (22AIE312)")):
    q = d.add_paragraph(); q.alignment = AL.CENTER; r = q.add_run(t); r.font.size = Pt(14); r.bold = i == 0
    if i == 0: q.paragraph_format.space_before = Pt(120)
d.add_page_break()

# ------------------------------------------------------------------ abstract
REPO = os.environ.get("BD18_REPO", "https://github.com/Kira6258/small-file-merging")
h("1. Problem ID")
table("Problem summary", ["Item", "Details"], [
    ["Problem ID", "BD-18"],
    ["Title", "Online Co-Access-Driven Small-File Merging"],
    ["Base paper", "Liu, Jin, Wang & Li (2024), An Archive-Based Method for Efficiently Handling Small File Problems in HDFS, Concurrency and Computation: Practice and Experience (Wiley). https://doi.org/10.1002/cpe.8260"],
    ["Limitation of the base paper", "Files are merged in a separate archiving step that does not consider which files are read together, and continuously arriving files (IoT, logs) need re-archiving."],
    ["Novelty", "Mine HDFS audit logs for co-access patterns and cluster newly arriving small files incrementally, so that files read together share a block and old archives are never rebuilt."],
    ["Metrics", "NameNode memory, blocks read per job, merge overhead (also latency and throughput)"],
    ["Scope rule", "Read performance is measured without prefetching"],
    ["Syllabus unit", "Unit 1: HDFS, processing data with Hadoop"]], [4.2, 11.7], left=2)
p("HDFS keeps the metadata of every file and block in NameNode memory. A small file costs at least one file object and one block object whatever its size, about 300 bytes by the usual rule of thumb, so millions of 1–10 KB files exhaust the NameNode long before the disks are full. Reading them is also slow, because every file needs its own open request and block read.")
p("Archives such as [1] reduce the number of objects, but they pack files by arrival order or directory and ignore which files are read together. A job that needs 30 related files may still open many archives. Static archives must also be rebuilt as new files arrive. This project addresses both problems.")
p("The objectives were:")
for t in ("Reproduce the CPE 2024 archive as a baseline.", "Mine HDFS audit logs for co-access patterns.", "Merge newly arriving files incrementally, using the mined clusters.", "Evaluate NameNode memory, blocks read per job and merge overhead, without prefetching."): p(t, "List Number")
h("1.1 Related work", 2)
p("Our literature survey covers 21 papers published between 2024 and 2026. The base paper by Liu et al. [1] merges small files into larger data files and spreads their metadata over several files with a dynamic hash function. New files go into one writable file, which becomes read-only when it reaches a size limit.")
p("Four papers deal with merging or indexing. CHAC [2] is the closest to our work. It groups small HDFS files by size, number of requests and requesting clients, using cosine similarity and hierarchical clustering. From what we could read, it is unclear whether it can take new files without rebuilding existing archives. Essameldin et al. [3] train reinforcement learning agents to decide when to compact small files and how to partition them in a data lakehouse. Mao and Hristidis [4] split LSM-tree compactions into smaller parts so that less data is rewritten. MIFS [5] lowers the cost of the file index in a flash file system.")
p("Seven papers study where data should be placed. HALO [6] predicts which data will be hot and places related data using a graph. Anglano et al. [7] place erasure-coded data at the network edge by popularity. ADAPT [8] uses machine learning to choose storage locations across several clouds, and Adnan et al. [9] reduce transfer time and cost between distant data centres. SHC-DP [10] places data in hybrid storage and counts the overhead of moving it. ERT [11] uses estimated response time in peer-to-peer storage. Motta et al. [12] forecast access patterns to choose between storage tiers. These papers show that access behaviour is a useful signal, but none of them merges small files.")
p("Six papers improve metadata handling. MARS [13] keeps frequently used HDFS metadata in main memory and moves the rest to auxiliary storage. DirectFS [14] lets clients look up metadata over RDMA, and CrossFS [15] synchronises metadata across domains. Yousif et al. [16] replace the single NameNode with a Raft-based metadata service. Shao et al. [17] balance the metadata load in the Ceph file system, and SwiftKV [18] combines an LSM-tree with a learned index. They change how metadata is stored or served, while merging reduces the number of files that need metadata.")
p("The last three papers concern read performance. Gu et al. [19] improve shared file access on non-volatile memory. DITIS [20] simulates the full path of file requests through tiered storage. LocalityCache [21] caches local parity blocks to avoid slow nodes.")
p("CHAC [2] is the only surveyed paper that merges HDFS small files by access correlation. None of the 21 combines this kind of merging with incremental handling of new files and a joint report of NameNode memory and read performance. This project targets that gap.")

h("2. Methodology")
fig("block_diagram.png", "Block diagram of the proposed system", 16, base=DOC)
p("The system works in a loop (Figure 1). Small files arrive in batches and are first stored in HDFS as ordinary files. Analytics jobs read them, and HDFS writes every file open to its audit log. Before the next batch is merged, the miner turns the newest log entries into groups of files that are read together. The merger then writes the batch into one new container, with the files of each group next to each other. Older containers are never touched.")
h("2.1 Audit-log mining", 2)
p("The miner reads the cmd=open entries of the HDFS audit log. A silence of more than 0.6 seconds ends a session, which represents one job. Unlike CHAC [2], which uses request counts and requesting clients, it counts how often each pair of sensors appears in the same session, then joins the strongest pairs first (greedy union). A pair needs at least three sessions of support, and a cluster may hold at most 20 sensors. In the real-content datasets, a “sensor” is an article or an image album.")
h("2.2 Incremental merging with online re-mining", 2)
p("The first 70% of the time slices form the initial batch, and the rest arrive in three further batches. Before each new batch is merged, the miner reads the newest part of the audit log and updates the clusters. Recent evidence has priority; sensors not seen recently keep their older grouping. Files are then written to a new container, ordered by cluster and time, and an index records each file’s container, offset and length. Existing containers are left alone, which follows the aim of incremental compaction work [3], [4] to avoid rewriting data. The static variant, coaccess, mines the history once and never updates it, which shows what online re-mining adds.")
h("2.3 Problem formulation", 2)
p("Each small file is assigned to exactly one archive so as to minimise J = w1·M + w2·L + w3·R. In the evaluation, M is the number of NameNode objects relative to raw HDFS, L is the blocks read per job relative to raw HDFS, and R is the sealed bytes rewritten relative to an archive that is rebuilt for every batch. R is included because moving data has a cost of its own [10]. We use equal weights of 1/3. Sealed archives may not be rewritten, placement may use only past information, and prefetching is not allowed.")
h("2.4 Methods compared", 2)
table("Methods compared", ["Method", "Description"], [
    ["raw", "Every small file is its own HDFS file"],
    ["har", "Real Hadoop Archives built with the hadoop archive tool, one per batch"],
    ["seqfile_scan", "Real SequenceFile without an index; scanned until all requested files are found"],
    ["seqfile_indexed", "The same SequenceFile, read with an external index of record positions"],
    ["cpe2024", "Approximation of the base paper: append in arrival order, seal at 4 MiB, hashed metadata files"],
    ["arrival / path", "Plain containers in arrival order or path order"],
    ["coaccess", "Containers ordered by clusters mined once"],
    ["online", "Proposed method: clusters re-mined before every batch"]], [3.5, 12.4], left=2, strong=("online",))
p("The full text of the base paper [1] was not available to us. The cpe2024 baseline is built from the paper’s abstract, so its block limit, bucket size and other details are our own choices. It should be read as an approximation, and its results are not the authors’ published results.")

h("3. Dataset")
table("Datasets", ["Dataset", "Link", "Used in the project"], [
    ["Synthetic IoT sensor files", "Generated by gen_data.py in our repository", "100 to 1,000 sensors × 20 to 100 time slices; 2,000, 20,000 and 100,000 files"],
    ["WikiText-2 (Wikipedia articles)", "https://huggingface.co/datasets/Salesforce/wikitext (file used: https://raw.githubusercontent.com/pytorch/examples/main/word_language_model/data/wikitext-2/train.txt)", "100 articles × 20 chunks = 2,000 files"],
    ["CIFAR-10 images", "https://www.cs.toronto.edu/~kriz/cifar.html", "100 albums × 20 images = 2,000 files"]], [3.6, 7.5, 4.8], left=3)
h("3.1 Description", 2)
p("Synthetic IoT: each file is one reading of one sensor at one time slice, a JSON record of random size between 1 and 10 KB. This matches the problem statement’s synthetic IoT sensor files. Sensors are secretly grouped into analytics tasks of ten sensors that are always read together. The grouping is used only to create the workload and to score the miner, never by the merger. The share of tasks whose sensors are neighbours in the directory order (locality) is 0.3 by default.")
p("WikiText-2 is a standard language-modelling corpus of good-quality Wikipedia articles [22]. CIFAR-10 contains 60,000 colour images of 32 × 32 pixels in ten object classes [23]. We used them so the merged files contain real text and real images, as the problem statement asks for split Wikipedia pages and an image dataset.")
h("3.2 Preprocessing", 2)
for t in ("IoT: no preprocessing; files are generated with a fixed random seed (42), so every run produces identical files.",
          "Wikipedia: the training file is split into articles at top-level headings (“= Title =”). Articles shorter than 3,000 characters are dropped and the 100 longest are kept. Each article is cut into 20 consecutive chunks of 1–8 KB, and each chunk gets a one-line header with the title and part number. Groups of ten articles form the tasks (grouped by length rank, not topic).",
          "Images: the first two CIFAR-10 training batches are loaded, and the first 200 images of each class are kept. They are converted from raw pixel arrays to PNG files of about 2 KB, and stored as 10 albums of 20 images per class. The ten albums of one class form one task.",
          "All datasets: files are stored as s<sensor>/t<slice> so that every dataset uses the same pipeline. The first 70% of slices are the initial batch; the rest arrive in three batches.",
          "Workload: each job reads ten related sensors over three consecutive slices (about 27 files), skips 10% of them at random, and 5% of jobs read one unrelated file. When new data arrives, half of the tasks change their sensors (drift)."):
    p(t, "List Bullet")

h("4. Experimental Setup")
table("Software and hardware", ["Item", "Value"], [
    ["Hadoop", "3.5.0, single node (NameNode, DataNode, SecondaryNameNode)"], ["Java / Python", "OpenJDK 17 / Python 3.12 (requests, matplotlib)"],
    ["Operating system", "Ubuntu 24.04 on WSL2, Windows 11 laptop"], ["Machine", "12 logical CPU cores, 7 GB RAM available to WSL"],
    ["HDFS settings", "Block size 1 MiB (scaled down so the datasets span many blocks), replication 1, audit logging on"]], [4.2, 11.7], left=2)
table("Runs", ["Run", "Files", "Size (MB)", "Content"], [
    ["tiny", "2,000", "11.5", "Synthetic IoT, 1–10 KB"], ["small", "20,000", "112.5", "Synthetic IoT; also run with path locality 0 and 0.8, and without drift"],
    ["large", "100,000", "563.4", "Synthetic IoT, 1–10 KB"], ["wiki", "2,000", "4.5", "Text chunks from 100 WikiText-2 articles"], ["images", "2,000", "4.5", "CIFAR-10 images saved as PNG"]], [2.4, 2.2, 2.3, 9.0], left=1)
p("Training jobs see only the initial batch. Evaluation jobs cover old and new data and are identical for all methods. Adjacent files are fetched in one request only if both were requested, so nothing is read ahead. We also add no cache of our own. DirectFS [14] prefetches metadata and LocalityCache [21] depends on caching, so their gains cannot be credited to file layout alone.")
p("Two readers were used. The first is a Python WebHDFS client, which ran all eight experiments. The second is a native Java HDFS client, which can also open HAR and SequenceFile. It ran on five of the runs, with one discarded warm-up pass and three measured passes. Times from the two clients should not be compared with each other.")

h("5. Results and Discussion")
h("5.1 Mining accuracy", 2)
o = lambda r: js(r, "build_stats.json")["online_mining"][-1]
table("Clustering accuracy against the true task groups", ["Run", "Static, before drift (P / R)", "Static, after drift (P / R)", "Online, last batch (P / R)"],
      [[r, f"{js(r,'mining_static.json')['precision']:.3f} / {js(r,'mining_static.json')['recall']:.3f}", f"{o(r)['static_precision']:.3f} / {o(r)['static_recall']:.3f}", f"{o(r)['online_precision']:.3f} / {o(r)['online_recall']:.3f}"] for r in ("tiny", "small", "large", "wiki", "images")], [2.4, 4.5, 4.5, 4.5])
p(f"The miner recovered the original groups almost perfectly; recall was {js('large','mining_static.json')['recall']} on the large run and 1.000 on the others. After drift, the static clusters were only about half right, while re-mining recovered most of the new groups. It needs some recent jobs to do so: on the large run, recall was {js('large','build_stats.json')['online_mining'][0]['online_recall']:.3f} at the first new batch and {o('large')['online_recall']:.3f} at the last.")

h("5.2 Main results", 2)
for r, nm in (("small", "20,000 files"), ("large", "100,000 files")):
    table(f"Results with {nm} (WebHDFS reader)", ["Method", "NameNode objects", "Blocks / job", "Blocks / job, new data", "Latency (ms)", "MB/s", "Merge (s)", "Cost J"],
          [[m, n(S[r][m]["namenode_objects"])] + [S[r][m][k] for k in ("blocks_per_job", "blocks_per_job_new", "latency_ms_per_job", "throughput_MBps", "merge_seconds", "cost_J")] for m in MET], [2.2, 2.4, 1.9, 2.4, 1.9, 1.5, 1.8, 1.8], strong=("online",))
p(f"On the large run, online read {cut(v('large','online','blocks_per_job'), v('large','cpe2024','blocks_per_job'))} fewer blocks per job than cpe2024 and {cut(v('large','online','blocks_per_job'), v('large','coaccess','blocks_per_job'))} fewer than static coaccess. All merged layouts removed more than 99% of the NameNode objects, so the memory saving comes from merging itself and not from co-access ordering.")
fig("scale_blocks.png", "Blocks read per job at three dataset sizes")

h("5.3 Real HAR and SequenceFile baselines", 2)
for r, nm in (("small", "20,000 files"), ("large", "100,000 files")):
    table(f"All formats read with the same native Java client, {nm}", ["Method", "NameNode objects", "Blocks / job", "Latency, median (ms)", "Latency, range (ms)", "Build (s)"],
          [[m, n(F[r][m]["namenode_objects"]), F[r][m]["blocks_per_job"], f"{f(r,m,'latency_ms_median_pass'):.1f}", f"{f(r,m,'latency_ms_min'):.1f}–{f(r,m,'latency_ms_max'):.1f}", F[r][m]["merge_seconds"]] for m in REAL], [3.2, 2.7, 2.2, 2.9, 2.9, 2.0], strong=("online",))
p(f"HAR saved NameNode memory but not time: at 20,000 files it took {f('small','har','latency_ms_median_pass'):.1f} ms per job, compared with {f('small','raw','latency_ms_median_pass'):.1f} ms for raw files, because each file is still opened separately. SequenceFile was much faster with a position index than when scanned. The online method was the fastest at both sizes. Real HAR and path order read the same number of blocks at 20,000 files ({F['small']['har']['blocks_per_job']}), and indexed SequenceFile was close to arrival order ({F['small']['seqfile_indexed']['blocks_per_job']} and {F['small']['arrival']['blocks_per_job']}). This supports using the two plain orders as stand-ins in the other runs. HAR is read one file at a time through its own file system, while our containers combine adjacent requested files into one read, so part of the latency gap comes from the access method.")
fig("real_formats_latency.png", "Latency per job with the native Java client")

h("5.4 Effect of path locality and drift", 2)
table("Blocks per job at 20,000 files under different workloads", ["Method", "Locality 0", "Locality 0.3", "Locality 0.8", "No drift (locality 0.3)"],
      [[m] + [S[r][m]["blocks_per_job"] for r in ("small_loc0", "small", "small_loc08", "small_nodrift")] for m in MET], [3.2, 2.9, 2.9, 2.9, 4.0], strong=("online",))
p(f"Locality is the share of tasks whose sensors are neighbours in the directory order. Path order depends heavily on it, while online hardly changes. Without drift, static coaccess is slightly better than online ({S['small_nodrift']['coaccess']['blocks_per_job']} against {S['small_nodrift']['online']['blocks_per_job']} blocks), because the old clusters are still correct and recent logs contain less evidence. Online re-mining is therefore worthwhile only when access patterns change.")
fig("drift_blocks_new.png", "Blocks read per job on newly arrived data, with and without drift")

h("5.5 Wikipedia and image data", 2)
table("Real file content, 2,000 files each (latency from the native client)", ["Method", "Wiki blocks / job", "Wiki latency (ms)", "Wiki J", "Images blocks / job", "Images latency (ms)", "Images J"],
      [[m] + sum([[S[r][m]["blocks_per_job"], f"{f(r,m,'latency_ms_median_pass'):.1f}", S[r][m]["cost_J"]] for r in ("wiki", "images")], []) for m in MET], [2.3, 2.3, 2.3, 2.0, 2.5, 2.5, 2.0], strong=("online",))
p("The proposed method does not win on every metric here. Both cpe2024 and arrival read fewer blocks and have a lower cost J. Each dataset is only about 4.5 MB, so almost everything fits in a handful of blocks and ordering has little effect on the block count. Online was still the fastest, because files of one job are adjacent and need fewer separate reads.")
p("Only the file content is real in these runs. The jobs are simulated. Wikipedia articles are grouped by length, not topic, and images are grouped by object class.")

h("5.6 NameNode memory", 2)
p("The object counts above are often converted to memory at 150 bytes each. To check this, we copied each 20,000-file layout into an empty folder and compared the live objects in the NameNode heap before and after. Merged layouts were copied 20 times and averaged, because a single copy is too small to measure.")
table("Estimated and measured NameNode heap per layout, 20,000 files", ["Layout", "Objects", "Estimate at 150 B (KB)", "Measured: file, dir and block objects (KB)", "Measured: total live heap change (KB)"],
      [[m, n(r["namenode_objects"]), f"{float(r['estimate_150B'])/1000:,.1f}", f"{float(r['measured_inode_block_bytes'])/1000:,.1f}", f"{float(r['measured_total_live_heap_delta'])/1000:,.1f}"] for m, r in sorted(HEAP.items(), key=lambda x: ["raw","har","seqfile","cpe2024","arrival","path","coaccess","online"].index(x[0]))], [2.8, 2.3, 3.2, 4.0, 3.6], strong=("online",))
hb = lambda m, k: float(HEAP[m][k])
HEAPTEXT = (f"The file, directory and block objects of the raw layout took {hb('raw','measured_inode_block_bytes')/1e6:.2f} MB, against {hb('online','measured_inode_block_bytes')/1e3:.1f} KB for each batch layout, about {hb('raw','measured_inode_block_bytes')/hb('online','measured_inode_block_bytes'):.0f} times less. "
  f"The total heap change is larger because it includes names and other structures. For raw files it was {hb('raw','measured_total_live_heap_delta')/20000:.0f} bytes per file, which is more than the 300 bytes of the rule of thumb. For the merged layouts the total is too small to separate from background activity in the NameNode, so differences between them in the last column should be ignored. Online uses the same memory as arrival, path and coaccess. MARS [13] reports about 42% lower memory use than standard HDFS by moving metadata out of main memory. The two results come from different setups and cannot be compared directly, but the approaches could be combined.")
p(HEAPTEXT)
p("At 5 million files, the 150-byte rule gives about 1.5 GB for raw files, and our measured 421 bytes per file gives about 2.1 GB. Scaling the large run’s 544 objects linearly gives about 4.1 MB for the merged layout. All of these are extrapolations, not measurements. The raw files were also kept during the experiments so that every method could be tested; the saving is realised only after they are deleted.")

h("5.7 Merge overhead", 2)
bs = js("large", "build_stats.json"); mb = lambda x: f"{x/1e6:,.1f}"
p(f"On the large run, online wrote {mb(bs['online']['bytes_written'])} MB, which is each file once. An archive rebuilt for every batch would have written {mb(bs['rebuild_each_batch_bytes'])} MB. Online took {v('large','online','merge_seconds')} s to merge, against {v('large','coaccess','merge_seconds')} s for static coaccess; the difference is mainly the re-mining. The cpe2024 time of {v('large','cpe2024','merge_seconds')} s is inflated by our implementation, which starts a separate HDFS command for each archive segment, so it should not be taken as the cost of the original design.")
p("We also checked the NameNode audit log for all eight runs. Every batch container was written exactly once, and no sealed cpe2024 archive was appended to later. R is therefore zero for data containers. The cpe2024 metadata files are rewritten with each batch, and that is not counted in R.")

h("6. Limitations")
for t in ("All access patterns are simulated, and we did not find a public HDFS audit log to replay. Real clusters have overlapping jobs from many users, and sessions would also have to be split by client and user.",
          "The largest run has 100,000 files, not the 5 million in the problem statement, on a single node with 1 MiB blocks.",
          "The cpe2024 baseline is an approximation based on the abstract.",
          "Reads use WebHDFS and native Java clients. Spark readers were not implemented.",
          "Hadoop 3.5.0 was used instead of 3.3.",
          "The index that maps a file to its container is a local JSON file (about 8 MB for 100,000 files), and its lookup time is not included in the latency. Index cost matters at scale, as [5] and [18] show.",
          "New files must stay unmerged until enough jobs have read them. A new sensor with no history starts as its own cluster.",
          "Each configuration was built once, so the results do not show variation between builds."): p(t, "List Bullet")

h("7. Conclusion")
p(f"The project shows that audit logs contain enough information to place co-accessed small files together, and that this can be kept up to date without rewriting old archives. With 100,000 files and drifting access patterns, the online method read {S['large']['online']['blocks_per_job']} blocks per job, compared with {v('large','cpe2024','blocks_per_job')} for the cpe2024 approximation, and was the fastest format tested, including real HAR and SequenceFile. The benefit over other archives is in reading, not in NameNode memory. It is small or absent when the dataset fits in a few blocks, and static mining is enough when access patterns do not change.")
p("The next steps are to test with real audit logs, use Spark readers, implement the base paper from its full text, and store the index inside the containers.")

h("8. GitHub Repository")
p(f"Committed version: {REPO}")
p("The repository has four folders. The code is in codes, the result files, charts and logs of every run are in outputs, this report and the block diagram are in documents, and an interactive results website is in website (open index.html in any browser).")
p("With HDFS running, open the codes folder and use ./run_experiment.sh small for one full run, ./run_real.sh wiki or ./run_real.sh images for the real-content data, and ./run_final_checks.sh for the additional baselines and checks.")
table("Project files (codes folder)", ["File", "Purpose"], [["gen_data.py, gen_real_data.py", "Create the datasets"], ["workload.py", "Runs the simulated jobs"], ["mine.py", "Audit-log mining and online re-mining"], ["build_layouts.py", "Builds all merged layouts"], ["evaluate.py, plot.py, aggregate.py", "WebHDFS evaluation, tables and charts"], ["real_formats.py, FormatBench.java", "Real HAR and SequenceFile baselines"], ["measure_heap.py", "NameNode heap measurement"], ["verify_sealed.py", "Checks that sealed containers were not rewritten"], ["make_report.py", "Builds this report from the result files"]], [6.5, 9.4], left=2)

h("References")
REFS = """[1] Liu, J., Jin, S., Wang, D., & Li, H. (2024). An archive-based method for efficiently handling small file problems in HDFS. Concurrency and Computation: Practice and Experience, 36(24), Article e8260. https://doi.org/10.1002/cpe.8260
[2] Chettaoui, H., & Hkiri, F. (2025). Correlation aware solution for merging small files based on similarity and clustering in HDFS. The Journal of Supercomputing, 81(15), Article 1458. https://doi.org/10.1007/s11227-025-07946-9
[3] Essameldin, O., Karim, O., Shrief, O., & Zaky, A. B. (2026). Workload-aware data lakehouse maintenance using hierarchical deep reinforcement learning. Scientific Reports, 16, Article 40365. https://doi.org/10.1038/s41598-026-73588-3
[4] Mao, Q., & Hristidis, V. (2025). Enhancing LSM trees merge efficiency via coordinated sorted runs partitioning. Journal of Big Data, 12, Article 252. https://doi.org/10.1186/s40537-025-01298-0
[5] Jiang, J., Yang, M., Qiao, L., Wang, T., & Chen, X. (2025). MIFS: A low overhead and efficient mixture file index management method in flash file system. Journal of Systems Architecture, 162, Article 103387. https://doi.org/10.1016/j.sysarc.2025.103387
[6] Chen, J., Wang, N., Li, Z., Liu, Z., & Xiang, D. (2026). HALO: A scalable framework for hotness-aware coding and transformation-efficient placement. Future Generation Computer Systems, 183, Article 108562. https://doi.org/10.1016/j.future.2026.108562
[7] Anglano, C., Canonico, M., Gaeta, R., & Guazzone, M. (2025). Popularity-based data placement in erasure-coded edge storage systems. Cluster Computing, 28, Article 1047. https://doi.org/10.1007/s10586-025-05701-6
[8] Agyekum, J., Mazumdar, S., & Scheich, C. (2025). ADAPT: An effective data-aware multicloud data placement framework. Cluster Computing, 28, Article 825. https://doi.org/10.1007/s10586-025-05546-z
[9] Adnan, A. H., Al-Muqarm, A. M. A., & Abosinnee, A. S. (2025). Network-aware optimization for efficient data placement in geo-distributed cloud systems. Journal of Grid Computing, 23(4), Article 30. https://doi.org/10.1007/s10723-025-09818-1
[10] Wang, W., Peng, B., Yao, J., & Guan, H. (2025). SHC-DP: Software-hardware collaborative in-network data placement for hybrid storage systems. Journal of Systems Architecture, 168, Article 103564. https://doi.org/10.1016/j.sysarc.2025.103564
[11] Pakana, F., Sohrabi, N., Dong, H., Tari, Z., & Moustafa, N. (2025). ERT: Data placement based on estimated response time for P2P storage systems. Journal of Parallel and Distributed Computing, 197, Article 105022. https://doi.org/10.1016/j.jpdc.2024.105022
[12] Motta, F. A. A., Villela, S. M., Bernardino, H. S., Gonçalves, G. D., & Vieira, A. B. (2026). A multiclass cost-latency aware framework for multi-tiered cloud storage optimization via access pattern forecasting. Computer Communications, 249, Article 108437. https://doi.org/10.1016/j.comcom.2026.108437
[13] Baek, Y., & Park, J. K. (2026). MARS: Memory-aware metadata management for scalable Hadoop systems. WSEAS Transactions on Computer Research, 14, 208-214. https://doi.org/10.37394/232018.2026.14.18
[14] Jiang, L., Zhang, Z., Ni, R., & Cai, M. (2025). DirectFS: An RDMA-accelerated distributed file system with CPU-oblivious metadata indexing. Electronics, 14(19), Article 3778. https://doi.org/10.3390/electronics14193778
[15] Ke, Q., Lv, Y., Zhang, Z., Shen, Z., Yu, Y., Chen, H., Song, Z., Gan, X., Li, J., Li, D., Yao, X., Wang, M., & Zhang, Y. (2026). CrossFS: Improving cross-domain file system performance with CRDT-based metadata synchronization. ACM Transactions on Storage, 22(2), Article 16. https://doi.org/10.1145/3777470
[16] Yousif, M., Hadeed, W., & Sultan, N. (2026). Raft-consistent metadata with GPU-accelerated encryption for secure HDFS. Sakarya University Journal of Computer and Information Sciences, 9(4), 1012-1025. https://doi.org/10.35377/saucis.9.106882.1756660
[17] Shao, X., Wang, Y., Li, C., Liang, H., Wang, C., Yan, F., & Xu, Y. (2025). Towards agile and judicious metadata load balancing for Ceph file system via matrix-based modeling. ACM Transactions on Storage, 21(4), Article 34. https://doi.org/10.1145/3721483
[18] Wang, Z., Feng, J., Dun, L., Bao, Z., & Du, C. (2025). SwiftKV: A metadata indexing scheme integrating LSM-tree and learned index for distributed KV stores. Future Internet, 17(9), Article 398. https://doi.org/10.3390/fi17090398
[19] Gu, Q., Wu, C., Zhang, D., Yan, B., Zhou, J., & Yao, J. (2026). Scaling NVMM-based file system on intensive shared file access. Journal of Systems Architecture, 175, Article 103750. https://doi.org/10.1016/j.sysarc.2026.103750
[20] Lucas Filho, E. R., Efstathiou, A., Yang, L., Fu, K., Shen, J., & Herodotou, H. (2025). DITIS: An end-to-end system-level simulator and optimizer for distributed tiered storage. SN Computer Science, 6, Article 746. https://doi.org/10.1007/s42979-025-04275-9
[21] Chen, X., Wu, S., & Xu, Y. (2026). LocalityCache: Toward efficient straggler tolerance in LRC-coded storage via caching local parity blocks. High-Confidence Computing, 6(1), Article 100339. https://doi.org/10.1016/j.hcc.2025.100339
[22] Merity, S., Xiong, C., Bradbury, J., & Socher, R. (2016). Pointer sentinel mixture models. arXiv:1609.07843.
[23] Krizhevsky, A. (2009). Learning multiple layers of features from tiny images. University of Toronto."""
for t in REFS.splitlines():
    q = p(t); q.alignment = AL.LEFT; q.paragraph_format.space_after = Pt(4); q.runs[0].font.size = Pt(11)

# page numbers (not on the title page)
sec.different_first_page_header_footer = True
q = sec.footer.paragraphs[0]; q.alignment = AL.CENTER; r = q.add_run()
for typ, txt in (("begin", None), (None, "PAGE"), ("end", None)):
    e = OxmlElement("w:fldChar" if typ else "w:instrText")
    if typ: e.set(qn("w:fldCharType"), typ)
    else: e.text = txt
    r._r.append(e)
d.core_properties.title = TITLE; d.core_properties.author = "Team 37"
d.save(DOC / "BD18_Final_Report_Team37.docx")
(DOC / "BD18_Final_Report_Team37.md").write_text("\n".join(md), encoding="utf-8")
print("report written")
