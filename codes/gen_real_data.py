"""Generate real datasets (split Wikipedia pages & CIFAR-10 PNG images) in BD-18 layout."""
import io, json, pickle, random, tarfile, time, urllib.request
from pathlib import Path
import requests
from PIL import Image
from common import *

CACHE = HOME / "cache"
CACHE.mkdir(exist_ok=True)

WIKI_CATEGORIES = [
    "Category:Distributed_computing",
    "Category:Machine_learning",
    "Category:Solar_System",
    "Category:Genetics",
    "Category:Ancient_history",
    "Category:Quantum_mechanics",
    "Category:Organic_chemistry",
    "Category:Classical_music",
    "Category:Rivers_of_India",
    "Category:Macroeconomics",
]

def fetch_wiki_articles():
    wt_file = CACHE / "wikitext2_train.txt"
    if not wt_file.exists():
        print("downloading WikiText-2 (real Wikipedia articles, ~10.8 MB)...", flush=True)
        urllib.request.urlretrieve(
            "https://raw.githubusercontent.com/pytorch/examples/main/word_language_model/data/wikitext-2/train.txt",
            wt_file,
        )
    text = wt_file.read_text(encoding="utf-8")
    # Top-level Wikipedia article headers in WikiText-2 have the form: " = Title = " (single '=')
    raw_articles, cur_title, cur_lines = [], "Intro", []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("= ") and s.endswith(" =") and not s.startswith("= ="):
            body = "\n".join(cur_lines).strip()
            if len(body) >= 3000:
                raw_articles.append((cur_title, body))
            cur_title = s.strip("= ").strip()
            cur_lines = []
        else:
            cur_lines.append(line)
    body = "\n".join(cur_lines).strip()
    if len(body) >= 3000:
        raw_articles.append((cur_title, body))
    raw_articles.sort(key=lambda x: len(x[1]), reverse=True)
    chosen = raw_articles[:S]
    assert len(chosen) == S, f"Expected {S} articles, got {len(chosen)}"
    return [(i // SET_SIZE, title, txt) for i, (title, txt) in enumerate(chosen)]

def build_wiki():
    articles = fetch_wiki_articles()
    rng = random.Random(SEED)
    manifest, written = [], 0
    sets = [[] for _ in range(len(WIKI_CATEGORIES))]
    for s, (ci, title, txt) in enumerate(articles):
        sets[ci].append(s)
        d = DATA / f"s{s:05d}"
        d.mkdir(parents=True, exist_ok=True)
        # split article text into T real chunks (1-10 KB each)
        raw_bytes = txt.encode("utf-8")
        chunk_sz = max(1024, min(8192, len(raw_bytes) // T))
        for t in range(T):
            start = (t * chunk_sz) % len(raw_bytes)
            part = raw_bytes[start:start + chunk_sz]
            while len(part) < 1024:
                part += b"\n" + raw_bytes[:1024 - len(part)]
            header = f"# {title} [part {t+1}/{T}]\n".encode("utf-8")
            body = (header + part)[:10240]
            p = d / f"t{t:04d}.{EXT}"
            if not p.exists() or p.stat().st_size != len(body):
                p.write_bytes(body); written += 1
            manifest.append([rel_path(s, t), len(body), s, t])
    return manifest, sets, written

def build_images():
    tgz = CACHE / "cifar-10-python.tar.gz"
    if not tgz.exists():
        print("downloading cifar-10-python.tar.gz (~170 MB)...", flush=True)
        urllib.request.urlretrieve("https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz", tgz)
    with tarfile.open(tgz, "r:gz") as tf:
        b1 = pickle.load(tf.extractfile("cifar-10-batches-py/data_batch_1"), encoding="bytes")
        b2 = pickle.load(tf.extractfile("cifar-10-batches-py/data_batch_2"), encoding="bytes")
    imgs = list(b1[b"data"]) + list(b2[b"data"])
    lbls = list(b1[b"labels"]) + list(b2[b"labels"])
    by_cls = {c: [] for c in range(10)}
    for img, lbl in zip(imgs, lbls):
        if len(by_cls[lbl]) < 200:
            by_cls[lbl].append(img)
        if all(len(v) >= 200 for v in by_cls.values()):
            break
    manifest, written = [], 0
    sets = [[] for _ in range(10)]
    s = 0
    for c in range(10):
        for album in range(10):  # 10 albums per class = 100 albums total
            sets[c].append(s)
            d = DATA / f"s{s:05d}"
            d.mkdir(parents=True, exist_ok=True)
            for t in range(T):
                arr = by_cls[c][album * T + t].reshape(3, 32, 32).transpose(1, 2, 0)
                buf = io.BytesIO()
                Image.fromarray(arr).save(buf, format="PNG")
                body = buf.getvalue()
                p = d / f"t{t:04d}.{EXT}"
                if not p.exists() or p.stat().st_size != len(body):
                    p.write_bytes(body); written += 1
                manifest.append([rel_path(s, t), len(body), s, t])
            s += 1
    return manifest, sets, written

if DATASET == "wiki":
    manifest, sets, written = build_wiki()
elif DATASET == "images":
    manifest, sets, written = build_images()
else:
    raise SystemExit(f"Use gen_data.py for DATASET={DATASET}")

json.dump(manifest, open(PLAN / "manifest.json", "w"))
json.dump(sets, open(PLAN / "hidden_sets.json", "w"))

drng = random.Random(SEED + 7)
k = SET_SIZE
n_drift = int(round(DRIFT * len(sets)))
idx = sorted(drng.sample(range(len(sets)), n_drift)) if n_drift > 1 else []
pool = [s for i in idx for s in sets[i]]; drng.shuffle(pool)
sets2 = [list(g) for g in sets]
for j, i in enumerate(idx):
    sets2[i] = sorted(pool[j * k:(j + 1) * k])
json.dump(sets2, open(PLAN / "hidden_sets_v2.json", "w"))

tot = sum(m[1] for m in manifest)
print(f"dataset={DATASET} run={RUN}: {len(manifest)} files ({written} newly written), "
      f"{tot/1e6:.2f} MB total, {len(sets)} sets, {len(idx)} drift -> {DATA}")
