"""Step 11: check in the HDFS audit log that sealed containers were never written again (R = 0).
   batch layouts: each container must be put in place exactly once.
   cpe2024: no archive may be appended to after a later archive has been created."""
import collections, json, re
from common import *

P_ = re.compile(r"^(\S+ \S+) .*?allowed=true.*?cmd=(\w+)\s+src=(\S+)\s+dst=(\S+)")
ev = []
for fn in audit_files():
    for l in open(fn, errors="ignore"):
        if "/layout_" not in l or "cmd=open" in l: continue
        m = P_.match(l)
        if m: ev.append(m.groups())
ev.sort(key=lambda e: e[0])
out = {}
for m in MERGED:
    d = hdfs_dir(m)
    start = max((i for i, e in enumerate(ev) if e[1] == "delete" and e[2] == d), default=-1)
    start = max(start, max((i for i, e in enumerate(ev) if e[1] == "mkdirs" and e[2] == d), default=-1))
    puts, late, newest = collections.Counter(), 0, -1
    for _, cmd, src, dst in ev[start + 1:]:
        tgt = dst if cmd == "rename" else src
        if not tgt.startswith(d + "/") or not tgt.endswith(".bin"): continue
        if cmd == "rename": puts[tgt] += 1
        if cmd == "delete": late += 1
        if m == "cpe2024" and cmd in ("rename", "append"):
            k = int(tgt[-8:-4]); late += k < newest; newest = max(newest, k)
    out[m] = {"containers_written": len(puts), "written_more_than_once": sum(v > 1 for v in puts.values()),
              "writes_to_sealed_files": late}
json.dump(out, open(RES / "sealed_check.json", "w"), indent=1)
print(RUN, out)
