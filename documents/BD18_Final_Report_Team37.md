# BD-18: Online Co-Access-Driven Small-File Merging in HDFS

**Team 37:** BJ Kiranesh (CH.SC.U4AIE24006), Parinitha Kandula (CH.SC.U4AIE24052)  
**Course:** Big Data Analytics (22AIE312)


## 1. Problem ID


**Table 1. Problem summary**

| Item | Details |
|---|---|
| Problem ID | BD-18 |
| Title | Online Co-Access-Driven Small-File Merging |
| Base paper | Liu, Jin, Wang & Li (2024), An Archive-Based Method for Efficiently Handling Small File Problems in HDFS, Concurrency and Computation: Practice and Experience (Wiley). https://doi.org/10.1002/cpe.8260 |
| Limitation of the base paper | Files are merged in a separate archiving step that does not consider which files are read together, and continuously arriving files (IoT, logs) need re-archiving. |
| Novelty | Mine HDFS audit logs for co-access patterns and cluster newly arriving small files incrementally, so that files read together share a block and old archives are never rebuilt. |
| Metrics | NameNode memory, blocks read per job, merge overhead (also latency and throughput) |
| Scope rule | Read performance is measured without prefetching |
| Syllabus unit | Unit 1: HDFS, processing data with Hadoop |

HDFS keeps the metadata of every file and block in NameNode memory. A small file costs at least one file object and one block object whatever its size, about 300 bytes by the usual rule of thumb, so millions of 1–10 KB files exhaust the NameNode long before the disks are full. Reading them is also slow, because every file needs its own open request and block read.

Archives such as [1] reduce the number of objects, but they pack files by arrival order or directory and ignore which files are read together. A job that needs 30 related files may still open many archives. Static archives must also be rebuilt as new files arrive. This project addresses both problems.

The objectives were:

1. Reproduce the CPE 2024 archive as a baseline.
1. Mine HDFS audit logs for co-access patterns.
1. Merge newly arriving files incrementally, using the mined clusters.
1. Evaluate NameNode memory, blocks read per job and merge overhead, without prefetching.

### 1.1 Related work

Our literature survey covers 21 papers published between 2024 and 2026. The base paper by Liu et al. [1] merges small files into larger data files and spreads their metadata over several files with a dynamic hash function. New files go into one writable file, which becomes read-only when it reaches a size limit.

Four papers deal with merging or indexing. CHAC [2] is the closest to our work. It groups small HDFS files by size, number of requests and requesting clients, using cosine similarity and hierarchical clustering. From what we could read, it is unclear whether it can take new files without rebuilding existing archives. Essameldin et al. [3] train reinforcement learning agents to decide when to compact small files and how to partition them in a data lakehouse. Mao and Hristidis [4] split LSM-tree compactions into smaller parts so that less data is rewritten. MIFS [5] lowers the cost of the file index in a flash file system.

Seven papers study where data should be placed. HALO [6] predicts which data will be hot and places related data using a graph. Anglano et al. [7] place erasure-coded data at the network edge by popularity. ADAPT [8] uses machine learning to choose storage locations across several clouds, and Adnan et al. [9] reduce transfer time and cost between distant data centres. SHC-DP [10] places data in hybrid storage and counts the overhead of moving it. ERT [11] uses estimated response time in peer-to-peer storage. Motta et al. [12] forecast access patterns to choose between storage tiers. These papers show that access behaviour is a useful signal, but none of them merges small files.

Six papers improve metadata handling. MARS [13] keeps frequently used HDFS metadata in main memory and moves the rest to auxiliary storage. DirectFS [14] lets clients look up metadata over RDMA, and CrossFS [15] synchronises metadata across domains. Yousif et al. [16] replace the single NameNode with a Raft-based metadata service. Shao et al. [17] balance the metadata load in the Ceph file system, and SwiftKV [18] combines an LSM-tree with a learned index. They change how metadata is stored or served, while merging reduces the number of files that need metadata.

The last three papers concern read performance. Gu et al. [19] improve shared file access on non-volatile memory. DITIS [20] simulates the full path of file requests through tiered storage. LocalityCache [21] caches local parity blocks to avoid slow nodes.

CHAC [2] is the only surveyed paper that merges HDFS small files by access correlation. None of the 21 combines this kind of merging with incremental handling of new files and a joint report of NameNode memory and read performance. This project targets that gap.


## 2. Methodology


![Block diagram of the proposed system](block_diagram.png)

*Figure 1. Block diagram of the proposed system*

The system works in a loop (Figure 1). Small files arrive in batches and are first stored in HDFS as ordinary files. Analytics jobs read them, and HDFS writes every file open to its audit log. Before the next batch is merged, the miner turns the newest log entries into groups of files that are read together. The merger then writes the batch into one new container, with the files of each group next to each other. Older containers are never touched.


### 2.1 Audit-log mining

The miner reads the cmd=open entries of the HDFS audit log. A silence of more than 0.6 seconds ends a session, which represents one job. Unlike CHAC [2], which uses request counts and requesting clients, it counts how often each pair of sensors appears in the same session, then joins the strongest pairs first (greedy union). A pair needs at least three sessions of support, and a cluster may hold at most 20 sensors. In the real-content datasets, a “sensor” is an article or an image album.


### 2.2 Incremental merging with online re-mining

The first 70% of the time slices form the initial batch, and the rest arrive in three further batches. Before each new batch is merged, the miner reads the newest part of the audit log and updates the clusters. Recent evidence has priority; sensors not seen recently keep their older grouping. Files are then written to a new container, ordered by cluster and time, and an index records each file’s container, offset and length. Existing containers are left alone, which follows the aim of incremental compaction work [3], [4] to avoid rewriting data. The static variant, coaccess, mines the history once and never updates it, which shows what online re-mining adds.


### 2.3 Problem formulation

Each small file is assigned to exactly one archive so as to minimise J = w1·M + w2·L + w3·R. In the evaluation, M is the number of NameNode objects relative to raw HDFS, L is the blocks read per job relative to raw HDFS, and R is the sealed bytes rewritten relative to an archive that is rebuilt for every batch. R is included because moving data has a cost of its own [10]. We use equal weights of 1/3. Sealed archives may not be rewritten, placement may use only past information, and prefetching is not allowed.


### 2.4 Methods compared


**Table 2. Methods compared**

| Method | Description |
|---|---|
| raw | Every small file is its own HDFS file |
| har | Real Hadoop Archives built with the hadoop archive tool, one per batch |
| seqfile_scan | Real SequenceFile without an index; scanned until all requested files are found |
| seqfile_indexed | The same SequenceFile, read with an external index of record positions |
| cpe2024 | Approximation of the base paper: append in arrival order, seal at 4 MiB, hashed metadata files |
| arrival / path | Plain containers in arrival order or path order |
| coaccess | Containers ordered by clusters mined once |
| online | Proposed method: clusters re-mined before every batch |

The full text of the base paper [1] was not available to us. The cpe2024 baseline is built from the paper’s abstract, so its block limit, bucket size and other details are our own choices. It should be read as an approximation, and its results are not the authors’ published results.


## 3. Dataset


**Table 3. Datasets**

| Dataset | Link | Used in the project |
|---|---|---|
| Synthetic IoT sensor files | Generated by gen_data.py in our repository | 100 to 1,000 sensors × 20 to 100 time slices; 2,000, 20,000 and 100,000 files |
| WikiText-2 (Wikipedia articles) | https://huggingface.co/datasets/Salesforce/wikitext (file used: https://raw.githubusercontent.com/pytorch/examples/main/word_language_model/data/wikitext-2/train.txt) | 100 articles × 20 chunks = 2,000 files |
| CIFAR-10 images | https://www.cs.toronto.edu/~kriz/cifar.html | 100 albums × 20 images = 2,000 files |


### 3.1 Description

Synthetic IoT: each file is one reading of one sensor at one time slice, a JSON record of random size between 1 and 10 KB. This matches the problem statement’s synthetic IoT sensor files. Sensors are secretly grouped into analytics tasks of ten sensors that are always read together. The grouping is used only to create the workload and to score the miner, never by the merger. The share of tasks whose sensors are neighbours in the directory order (locality) is 0.3 by default.

WikiText-2 is a standard language-modelling corpus of good-quality Wikipedia articles [22]. CIFAR-10 contains 60,000 colour images of 32 × 32 pixels in ten object classes [23]. We used them so the merged files contain real text and real images, as the problem statement asks for split Wikipedia pages and an image dataset.


### 3.2 Preprocessing

- IoT: no preprocessing; files are generated with a fixed random seed (42), so every run produces identical files.
- Wikipedia: the training file is split into articles at top-level headings (“= Title =”). Articles shorter than 3,000 characters are dropped and the 100 longest are kept. Each article is cut into 20 consecutive chunks of 1–8 KB, and each chunk gets a one-line header with the title and part number. Groups of ten articles form the tasks (grouped by length rank, not topic).
- Images: the first two CIFAR-10 training batches are loaded, and the first 200 images of each class are kept. They are converted from raw pixel arrays to PNG files of about 2 KB, and stored as 10 albums of 20 images per class. The ten albums of one class form one task.
- All datasets: files are stored as s<sensor>/t<slice> so that every dataset uses the same pipeline. The first 70% of slices are the initial batch; the rest arrive in three batches.
- Workload: each job reads ten related sensors over three consecutive slices (about 27 files), skips 10% of them at random, and 5% of jobs read one unrelated file. When new data arrives, half of the tasks change their sensors (drift).

## 4. Experimental Setup


**Table 4. Software and hardware**

| Item | Value |
|---|---|
| Hadoop | 3.5.0, single node (NameNode, DataNode, SecondaryNameNode) |
| Java / Python | OpenJDK 17 / Python 3.12 (requests, matplotlib) |
| Operating system | Ubuntu 24.04 on WSL2, Windows 11 laptop |
| Machine | 12 logical CPU cores, 7 GB RAM available to WSL |
| HDFS settings | Block size 1 MiB (scaled down so the datasets span many blocks), replication 1, audit logging on |


**Table 5. Runs**

| Run | Files | Size (MB) | Content |
|---|---|---|---|
| tiny | 2,000 | 11.5 | Synthetic IoT, 1–10 KB |
| small | 20,000 | 112.5 | Synthetic IoT; also run with path locality 0 and 0.8, and without drift |
| large | 100,000 | 563.4 | Synthetic IoT, 1–10 KB |
| wiki | 2,000 | 4.5 | Text chunks from 100 WikiText-2 articles |
| images | 2,000 | 4.5 | CIFAR-10 images saved as PNG |

Training jobs see only the initial batch. Evaluation jobs cover old and new data and are identical for all methods. Adjacent files are fetched in one request only if both were requested, so nothing is read ahead. We also add no cache of our own. DirectFS [14] prefetches metadata and LocalityCache [21] depends on caching, so their gains cannot be credited to file layout alone.

Two readers were used. The first is a Python WebHDFS client, which ran all eight experiments. The second is a native Java HDFS client, which can also open HAR and SequenceFile. It ran on five of the runs, with one discarded warm-up pass and three measured passes. Times from the two clients should not be compared with each other.


## 5. Results and Discussion


### 5.1 Mining accuracy


**Table 6. Clustering accuracy against the true task groups**

| Run | Static, before drift (P / R) | Static, after drift (P / R) | Online, last batch (P / R) |
|---|---|---|---|
| tiny | 1.000 / 1.000 | 0.596 / 0.596 | 1.000 / 1.000 |
| small | 1.000 / 1.000 | 0.518 / 0.518 | 1.000 / 0.925 |
| large | 1.000 / 0.978 | 0.509 / 0.497 | 0.997 / 0.809 |
| wiki | 1.000 / 1.000 | 0.596 / 0.596 | 1.000 / 1.000 |
| images | 1.000 / 1.000 | 0.596 / 0.596 | 1.000 / 1.000 |

The miner recovered the original groups almost perfectly; recall was 0.978 on the large run and 1.000 on the others. After drift, the static clusters were only about half right, while re-mining recovered most of the new groups. It needs some recent jobs to do so: on the large run, recall was 0.477 at the first new batch and 0.809 at the last.


### 5.2 Main results


**Table 7. Results with 20,000 files (WebHDFS reader)**

| Method | NameNode objects | Blocks / job | Blocks / job, new data | Latency (ms) | MB/s | Merge (s) | Cost J |
|---|---|---|---|---|---|---|---|
| raw | 40,401 | 27.09 | 26.99 | 93.4 | 1.64 | 0.0 | 0.6667 |
| cpe2024 | 169 | 4.63 | 5.48 | 58.3 | 2.63 | 63.3 | 0.0584 |
| arrival | 114 | 4.64 | 5.52 | 62.7 | 2.44 | 7.9 | 0.0580 |
| path | 114 | 5.19 | 5.91 | 51.4 | 2.97 | 8.4 | 0.0648 |
| coaccess | 114 | 2.28 | 4.82 | 29.9 | 5.11 | 8.3 | 0.0290 |
| online | 114 | 1.56 | 2.37 | 18.1 | 8.47 | 12.2 | 0.0201 |


**Table 8. Results with 100,000 files (WebHDFS reader)**

| Method | NameNode objects | Blocks / job | Blocks / job, new data | Latency (ms) | MB/s | Merge (s) | Cost J |
|---|---|---|---|---|---|---|---|
| raw | 201,001 | 27.11 | 27.13 | 92.3 | 1.66 | 0.0 | 0.6667 |
| cpe2024 | 803 | 6.57 | 8.41 | 58.0 | 2.65 | 264.1 | 0.0821 |
| arrival | 544 | 6.58 | 8.48 | 63.7 | 2.41 | 20.8 | 0.0818 |
| path | 544 | 6.07 | 6.28 | 56.0 | 2.74 | 20.6 | 0.0755 |
| coaccess | 544 | 2.65 | 5.36 | 31.7 | 4.84 | 19.6 | 0.0335 |
| online | 544 | 1.91 | 3.15 | 23.5 | 6.54 | 50.3 | 0.0244 |

On the large run, online read 70.9% fewer blocks per job than cpe2024 and 27.9% fewer than static coaccess. All merged layouts removed more than 99% of the NameNode objects, so the memory saving comes from merging itself and not from co-access ordering.


![Blocks read per job at three dataset sizes](../outputs/results/summary_all/scale_blocks.png)

*Figure 2. Blocks read per job at three dataset sizes*


### 5.3 Real HAR and SequenceFile baselines


**Table 9. All formats read with the same native Java client, 20,000 files**

| Method | NameNode objects | Blocks / job | Latency, median (ms) | Latency, range (ms) | Build (s) |
|---|---|---|---|---|---|
| raw | 40,401 | 27.09 | 25.4 | 23.2–31.1 | 0.0 |
| har | 138 | 5.19 | 31.2 | 31.2–36.5 | 134.2 |
| seqfile_scan | 114 | 33.53 | 41.9 | 41.8–42.3 | 12.0 |
| seqfile_indexed | 114 | 4.70 | 10.2 | 10.0–10.8 | 12.0 |
| cpe2024 | 169 | 4.63 | 6.5 | 6.4–6.7 | 63.3 |
| arrival | 114 | 4.64 | 5.9 | 5.8–6.0 | 7.9 |
| path | 114 | 5.19 | 5.2 | 5.0–5.3 | 8.4 |
| coaccess | 114 | 2.28 | 3.4 | 3.3–3.6 | 8.3 |
| online | 114 | 1.56 | 2.6 | 2.5–2.6 | 12.2 |


**Table 10. All formats read with the same native Java client, 100,000 files**

| Method | NameNode objects | Blocks / job | Latency, median (ms) | Latency, range (ms) | Build (s) |
|---|---|---|---|---|---|
| raw | 201,001 | 27.11 | 19.7 | 19.3–22.0 | 0.0 |
| har | 568 | 6.07 | 49.3 | 49.1–57.0 | 488.6 |
| seqfile_scan | 547 | 148.61 | 151.8 | 149.9–157.0 | 42.8 |
| seqfile_indexed | 547 | 6.58 | 11.7 | 11.5–13.7 | 42.8 |
| cpe2024 | 803 | 6.57 | 5.7 | 5.6–8.8 | 264.1 |
| arrival | 544 | 6.58 | 5.6 | 5.5–6.0 | 20.8 |
| path | 544 | 6.07 | 5.2 | 5.1–5.6 | 20.6 |
| coaccess | 544 | 2.65 | 3.8 | 3.7–4.2 | 19.6 |
| online | 544 | 1.91 | 3.4 | 3.1–3.8 | 50.3 |

HAR saved NameNode memory but not time: at 20,000 files it took 31.2 ms per job, compared with 25.4 ms for raw files, because each file is still opened separately. SequenceFile was much faster with a position index than when scanned. The online method was the fastest at both sizes. Real HAR and path order read the same number of blocks at 20,000 files (5.19), and indexed SequenceFile was close to arrival order (4.70 and 4.64). This supports using the two plain orders as stand-ins in the other runs. HAR is read one file at a time through its own file system, while our containers combine adjacent requested files into one read, so part of the latency gap comes from the access method.


![Latency per job with the native Java client](../outputs/results/summary_all/real_formats_latency.png)

*Figure 3. Latency per job with the native Java client*


### 5.4 Effect of path locality and drift


**Table 11. Blocks per job at 20,000 files under different workloads**

| Method | Locality 0 | Locality 0.3 | Locality 0.8 | No drift (locality 0.3) |
|---|---|---|---|---|
| raw | 27.09 | 27.09 | 27.09 | 27.09 |
| cpe2024 | 7.06 | 4.63 | 3.74 | 4.25 |
| arrival | 7.06 | 4.64 | 3.79 | 4.26 |
| path | 9.48 | 5.19 | 3.51 | 4.52 |
| coaccess | 2.29 | 2.28 | 2.24 | 1.31 |
| online | 1.57 | 1.56 | 1.49 | 1.40 |

Locality is the share of tasks whose sensors are neighbours in the directory order. Path order depends heavily on it, while online hardly changes. Without drift, static coaccess is slightly better than online (1.31 against 1.40 blocks), because the old clusters are still correct and recent logs contain less evidence. Online re-mining is therefore worthwhile only when access patterns change.


![Blocks read per job on newly arrived data, with and without drift](../outputs/results/summary_all/drift_blocks_new.png)

*Figure 4. Blocks read per job on newly arrived data, with and without drift*


### 5.5 Wikipedia and image data


**Table 12. Real file content, 2,000 files each (latency from the native client)**

| Method | Wiki blocks / job | Wiki latency (ms) | Wiki J | Images blocks / job | Images latency (ms) | Images J |
|---|---|---|---|---|---|---|
| raw | 26.92 | 25.7 | 0.6667 | 26.92 | 26.6 | 0.6667 |
| cpe2024 | 1.37 | 4.1 | 0.0183 | 1.43 | 3.9 | 0.0191 |
| arrival | 1.58 | 4.2 | 0.0205 | 1.60 | 4.0 | 0.0208 |
| path | 1.70 | 5.6 | 0.0219 | 1.82 | 5.3 | 0.0235 |
| coaccess | 1.63 | 3.7 | 0.0211 | 1.70 | 3.8 | 0.0220 |
| online | 1.63 | 2.5 | 0.0211 | 1.70 | 2.5 | 0.0220 |

The proposed method does not win on every metric here. Both cpe2024 and arrival read fewer blocks and have a lower cost J. Each dataset is only about 4.5 MB, so almost everything fits in a handful of blocks and ordering has little effect on the block count. Online was still the fastest, because files of one job are adjacent and need fewer separate reads.

Only the file content is real in these runs. The jobs are simulated. Wikipedia articles are grouped by length, not topic, and images are grouped by object class.


### 5.6 NameNode memory

The object counts above are often converted to memory at 150 bytes each. To check this, we copied each 20,000-file layout into an empty folder and compared the live objects in the NameNode heap before and after. Merged layouts were copied 20 times and averaged, because a single copy is too small to measure.


**Table 13. Estimated and measured NameNode heap per layout, 20,000 files**

| Layout | Objects | Estimate at 150 B (KB) | Measured: file, dir and block objects (KB) | Measured: total live heap change (KB) |
|---|---|---|---|---|
| raw | 40,401 | 6,060.1 | 3,225.7 | 8,416.6 |
| har | 139 | 20.9 | 9.7 | 0.6 |
| seqfile | 114 | 17.1 | 7.8 | 12.3 |
| cpe2024 | 169 | 25.4 | 12.4 | 29.3 |
| arrival | 114 | 17.1 | 7.8 | 12.5 |
| path | 114 | 17.1 | 7.8 | 12.8 |
| coaccess | 114 | 17.1 | 7.8 | 13.6 |
| online | 114 | 17.1 | 7.8 | 8.3 |

The file, directory and block objects of the raw layout took 3.23 MB, against 7.8 KB for each batch layout, about 411 times less. The total heap change is larger because it includes names and other structures. For raw files it was 421 bytes per file, which is more than the 300 bytes of the rule of thumb. For the merged layouts the total is too small to separate from background activity in the NameNode, so differences between them in the last column should be ignored. Online uses the same memory as arrival, path and coaccess. MARS [13] reports about 42% lower memory use than standard HDFS by moving metadata out of main memory. The two results come from different setups and cannot be compared directly, but the approaches could be combined.

At 5 million files, the 150-byte rule gives about 1.5 GB for raw files, and our measured 421 bytes per file gives about 2.1 GB. Scaling the large run’s 544 objects linearly gives about 4.1 MB for the merged layout. All of these are extrapolations, not measurements. The raw files were also kept during the experiments so that every method could be tested; the saving is realised only after they are deleted.


### 5.7 Merge overhead

On the large run, online wrote 563.4 MB, which is each file once. An archive rebuilt for every batch would have written 1,916.4 MB. Online took 50.3 s to merge, against 19.6 s for static coaccess; the difference is mainly the re-mining. The cpe2024 time of 264.1 s is inflated by our implementation, which starts a separate HDFS command for each archive segment, so it should not be taken as the cost of the original design.

We also checked the NameNode audit log for all eight runs. Every batch container was written exactly once, and no sealed cpe2024 archive was appended to later. R is therefore zero for data containers. The cpe2024 metadata files are rewritten with each batch, and that is not counted in R.


## 6. Limitations

- All access patterns are simulated, and we did not find a public HDFS audit log to replay. Real clusters have overlapping jobs from many users, and sessions would also have to be split by client and user.
- The largest run has 100,000 files, not the 5 million in the problem statement, on a single node with 1 MiB blocks.
- The cpe2024 baseline is an approximation based on the abstract.
- Reads use WebHDFS and native Java clients. Spark readers were not implemented.
- Hadoop 3.5.0 was used instead of 3.3.
- The index that maps a file to its container is a local JSON file (about 8 MB for 100,000 files), and its lookup time is not included in the latency. Index cost matters at scale, as [5] and [18] show.
- New files must stay unmerged until enough jobs have read them. A new sensor with no history starts as its own cluster.
- Each configuration was built once, so the results do not show variation between builds.

## 7. Conclusion

The project shows that audit logs contain enough information to place co-accessed small files together, and that this can be kept up to date without rewriting old archives. With 100,000 files and drifting access patterns, the online method read 1.91 blocks per job, compared with 6.57 for the cpe2024 approximation, and was the fastest format tested, including real HAR and SequenceFile. The benefit over other archives is in reading, not in NameNode memory. It is small or absent when the dataset fits in a few blocks, and static mining is enough when access patterns do not change.

The next steps are to test with real audit logs, use Spark readers, implement the base paper from its full text, and store the index inside the containers.


## 8. GitHub Repository

Committed version: https://github.com/Kira6258/small-file-merging

The repository has four folders. The code is in codes, the result files, charts and logs of every run are in outputs, this report and the block diagram are in documents, and an interactive results website is in website (open index.html in any browser).

With HDFS running, open the codes folder and use ./run_experiment.sh small for one full run, ./run_real.sh wiki or ./run_real.sh images for the real-content data, and ./run_final_checks.sh for the additional baselines and checks.


**Table 14. Project files (codes folder)**

| File | Purpose |
|---|---|
| gen_data.py, gen_real_data.py | Create the datasets |
| workload.py | Runs the simulated jobs |
| mine.py | Audit-log mining and online re-mining |
| build_layouts.py | Builds all merged layouts |
| evaluate.py, plot.py, aggregate.py | WebHDFS evaluation, tables and charts |
| real_formats.py, FormatBench.java | Real HAR and SequenceFile baselines |
| measure_heap.py | NameNode heap measurement |
| verify_sealed.py | Checks that sealed containers were not rewritten |
| make_report.py | Builds this report from the result files |


## References

[1] Liu, J., Jin, S., Wang, D., & Li, H. (2024). An archive-based method for efficiently handling small file problems in HDFS. Concurrency and Computation: Practice and Experience, 36(24), Article e8260. https://doi.org/10.1002/cpe.8260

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

[23] Krizhevsky, A. (2009). Learning multiple layers of features from tiny images. University of Toronto.
