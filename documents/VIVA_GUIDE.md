# BD-18 Viva Guide

## 1. The 60-second explanation

> "HDFS stores the details of every file and every block in the NameNode's memory. When you have millions of tiny files, like IoT sensor readings, the NameNode runs out of memory even though the data itself is small, and reading the files is slow because each one needs its own request.
>
> The usual fix is to pack small files into big archive files. Our base paper does that. But it packs files in the order they arrive and doesn't care which files are actually read together. So a job that needs 30 related files may still have to open many archives.
>
> Our idea: HDFS already writes an audit log of every file that is opened. We mine that log to find which files are read together, and when new files arrive we pack those files next to each other. We re-learn the groups before every new batch, so it adapts when usage changes, and we never rewrite old archives.
>
> Result at 100,000 files: NameNode objects went from 201,001 to 544, and a job reads 1.91 blocks instead of 6.57 with the base-paper method, and it is the fastest of all the formats we tested, including real HAR and SequenceFile."

## 2. Key ideas in simple words

| Term | Meaning |
|---|---|
| **NameNode** | The "master" of HDFS. Keeps the list of all files and blocks in RAM. |
| **Small-file problem** | Each file costs ~150 bytes per object (file + block ≈ 300 B) in NameNode RAM regardless of size. 5 million tiny files ≈ 1.5 GB of RAM just for names. |
| **Block** | HDFS stores data in blocks (normally 128 MB; we used 1 MB because our data is smaller). Fewer blocks read = less I/O. |
| **Archive / container** | One big file holding many small files, plus an index (file → container, offset, length). |
| **Audit log** | HDFS log of every operation; `cmd=open` lines tell us who read which file and when. |
| **Session** | One job's reads. We cut the log wherever there is a silence of more than 0.6 s. |
| **Co-access** | Two files appearing in the same session. If it happens in ≥ 3 sessions, they belong together. |
| **Clustering** | Greedy: join the strongest pairs first, max 20 sensors per cluster. |
| **Online / incremental** | New files arrive in batches. Before merging a batch we re-mine the newest log and put each batch into a NEW container; old containers are never touched. |
| **Drift** | When usage patterns change. We simulate 50% of tasks changing their files when new data arrives. |
| **No prefetching** | We only read the bytes a job asked for, so any speed-up comes from the layout alone. |
| **Cost J** | Our formula from the literature survey: J = w1·M (memory) + w2·L (blocks read) + w3·R (rewriting); lower is better. |

## 3. The pipeline (follow the block diagram)

1. **Datasets.** Synthetic IoT JSON files (1–10 KB), WikiText-2 text chunks, CIFAR-10 PNG images. Stored as `s<sensor>/t<time>`.
2. **Load to HDFS.** Every file is a separate HDFS file (the "raw" situation).
3. **Jobs read files.** Simulated analytics jobs each read ~27 related files. HDFS logs every open.
4. **Mine.** `mine.py` reads the audit log → sessions → pair counts → clusters.
5. **Online re-mining.** Before every new batch, re-mine the latest log; recent evidence wins.
6. **Merge.** Write the batch into one new container, ordered by cluster then time. Record an index.
7. **Evaluate.** Run the same jobs on every method; measure NameNode objects/heap, blocks per job, latency, throughput, merge time, cost J.

## 4. Methods we compared

| Method | What it is |
|---|---|
| raw | No merging |
| HAR | Real `hadoop archive` tool |
| SequenceFile | Real Hadoop SequenceFile (scan, and with an index) |
| cpe2024 | Our version of the base paper (from its abstract) |
| arrival / path | Pack by arrival time / by folder |
| coaccess | Our idea, but mined only once |
| **online** | **Our method: re-mined before every batch** |

## 5. Numbers to remember

| | Value |
|---|---|
| NameNode objects, 100k files | raw 201,001 → online 544 (99.7% fewer) |
| Measured NameNode memory, 20k files | raw 3.23 MB → merged 7.8 KB (≈411× less) |
| Blocks per job, 100k files | raw 27.11 · cpe2024 6.57 · coaccess 2.65 · **online 1.91** |
| Latency per job, native client, 100k | raw 19.7 ms · HAR 49.3 · SequenceFile indexed 11.7 · cpe2024 5.7 · **online 3.4** |
| Mining accuracy | precision 1.000, recall 0.978–1.000 |
| After drift | mined-once ≈ 0.5 accuracy; online recovers to 0.81–1.00 recall |
| Sealed archives rewritten | 0 (checked in the audit log, all 8 runs) |
| Merge write, 100k | 563 MB once vs 1,916 MB if rebuilt every batch |

## 6. Questions you may be asked

**Q. Why does merging save NameNode memory?**
Each HDFS file and block is an object in NameNode RAM (~150 B each). 100,000 files = 100,000 files + 100,000 blocks + 1,000 folders. After merging there are only 4 container files and about 540 blocks.

**Q. Then why is your method better than any other archive?**
It isn't better on memory, since all archives save about the same. It is better on **reading**: the files a job needs are next to each other, so it reads fewer blocks and makes fewer requests.

**Q. What is new in your project?**
Merging small files is not new. What's new is choosing the groups from the audit log and keeping them up to date as new files arrive, without rebuilding old archives.

**Q. Why re-mine every batch? Isn't mining once enough?**
Only if usage doesn't change. In our "no drift" run, mining once was slightly better (1.31 vs 1.40 blocks). With drift, the old groups were only ~50% right and online re-mining was clearly better (2.37 vs 4.82 blocks on new data, 20k files).

**Q. How do new files get grouped if nobody has read them yet?**
New files are first stored as normal files. Jobs read them, which fills the audit log, and then we re-mine and merge. A completely new sensor with no history starts as its own group.

**Q. Did you implement the base paper exactly?**
No. The full paper is behind a paywall, so we built it from the published description: files appended in arrival order to a writable archive that is sealed at a size limit, with metadata in hash buckets. The settings are ours, so we call it an approximation.

**Q. Why didn't you use 5 million files like the problem statement says?**
On one laptop, uploading alone would take ~29 hours and the full run ~3 days, with 150–200 GB of disk. We ran 2k, 20k and 100k files and extrapolated; memory grows linearly with the number of files.

**Q. Why 1 MB blocks instead of 128 MB?**
Our datasets are small (up to 563 MB). With 128 MB blocks everything would fit in a few blocks and no method could show a difference. Scaling the block down keeps the same ratio as real data on real blocks.

**Q. Why is HAR slower than raw files?**
HAR saves memory, but each file is still opened separately through an extra index lookup. It was designed for archiving, not fast reading.

**Q. Is your data real?**
The Wikipedia and image file contents are real. Who reads which files is simulated in every run, because we had no real production audit log.

**Q. Where does your method NOT win?**
(1) On the tiny real datasets (4.5 MB), cpe2024 and arrival read slightly fewer blocks, though ours is still fastest. (2) Without drift, mining once is as good. (3) It doesn't save more memory than other archives.

**Q. What is the cost J?**
J = w1·M + w2·L + w3·R from our problem formulation. M = memory relative to raw, L = blocks per job relative to raw, R = rewritten bytes. Equal weights 1/3. Online had the lowest J on every IoT run.

**Q. How did you measure NameNode memory?**
Copied each layout into an empty HDFS folder and used `jcmd GC.class_histogram` on the NameNode to count the live file and block objects before and after.

**Q. How did you prove old archives are never rewritten?**
`verify_sealed.py` reads the HDFS audit log: every container was written exactly once, and no sealed archive was appended to later.

## 7. Demo plan for the teacher (about 5 minutes)

1. **Open the results website**: `website/index.html` (double-click, works offline) or the GitHub Pages link.
2. **Headline tiles** (top): memory 201,001 → 544; blocks 1.91 vs 6.57; latency 3.4 ms vs HAR 49.3 ms; 0 rewrites.
3. **How it works**: walk through the block diagram, boxes 1 → 7.
4. **Live block view**: click ▶ a few times. Show how the blue blocks (what a job must read) are fewer and closer together for *online*. Point to the "avg" numbers: online 1.83 vs arrival 2.70, path 3.68.
5. **Compare methods**: switch Experiment to "scattered groups (locality 0)": path order gets much worse (9.48) and online stays ~1.6. Switch to "no drift": coaccess wins slightly, so be honest about it.
6. **HAR & SequenceFile**: real Hadoop formats; HAR is slowest.
7. **Optional live run** (only if HDFS is set up and you have ~10 min):
   ```bash
   start-dfs.sh
   cd ~/bigdata/project/codes && ./run_experiment.sh tiny
   ```
   Show the audit log lines: `grep cmd=open $HADOOP_HOME/logs/hdfs-audit.log | tail -3`, and the HDFS layout folders: `hdfs dfs -ls -R /bd18_tiny/tiny`.
8. **GitHub**: show the repository and the commit.
