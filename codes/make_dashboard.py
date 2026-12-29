"""Builds website/index.html: one self-contained results website (no internet needed).
   Data: outputs/results/*/ files, plus the tiny run's layout indexes for the block-level demo
   (read from plan/tiny when available, otherwise reused from website/demo_data.json)."""
import base64, csv, json, os
from pathlib import Path

H = Path(__file__).resolve().parent.parent; R = H / "outputs" / "results"; OUT = H / "website"; OUT.mkdir(exist_ok=True)
RUNS = ["tiny", "small", "small_loc0", "small_loc08", "small_nodrift", "large", "wiki", "images"]
def rows(p): return list(csv.DictReader(open(p)))
data = {"runs": {}, "formats": {}, "heap": rows(R / "small" / "namenode_heap_measured.csv")}
for r in RUNS:
    b = json.load(open(R / r / "build_stats.json"))
    data["runs"][r] = {"summary": rows(R / r / "summary.csv"), "mining": json.load(open(R / r / "mining_static.json")),
                       "online": b["online_mining"], "rebuild": b["rebuild_each_batch_bytes"],
                       "sealed": json.load(open(R / r / "sealed_check.json"))}
    if (R / r / "real_formats.csv").exists(): data["formats"][r] = rows(R / r / "real_formats.csv")

# block-level demo from the tiny run: where each requested file sits, per layout
plan = Path(os.environ.get("BD18_PLAN", r"\\wsl.localhost\Ubuntu-24.04\home\kira\bigdata\project\plan\tiny"))
cache = OUT / "demo_data.json"
if (plan / "index_online.json").exists():
    jobs = json.load(open(plan / "eval_jobs.json"))
    demo = {"block": 1 << 20, "layouts": {}, "jobs": [{"new": j["new"], "n": len(j["files"])} for j in jobs]}
    for m in ["arrival", "path", "cpe2024", "coaccess", "online"]:
        idx = json.load(open(plan / f"index_{m}.json"))
        conts = sorted({v[0] for v in idx.values()})
        size = {c: max(o + n for cc, o, n in idx.values() if cc == c) for c in conts}
        demo["layouts"][m] = {"containers": [[c.rsplit("/", 1)[1], size[c]] for c in conts],
                              "jobs": [[[conts.index(idx[f][0]), idx[f][1], idx[f][2]] for f in j["files"]] for j in jobs]}
    cache.write_text(json.dumps(demo, separators=(",", ":")))
data["demo"] = json.loads(cache.read_text())

html = (OUT / "template.html").read_text(encoding="utf-8")
(OUT / "index.html").write_text(html.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))).replace("/*DIAGRAM*/", "data:image/png;base64," + base64.b64encode((H / "documents" / "block_diagram.png").read_bytes()).decode()), encoding="utf-8")
print("saved", OUT / "index.html", f"{(OUT / 'index.html').stat().st_size/1e3:.0f} KB")
