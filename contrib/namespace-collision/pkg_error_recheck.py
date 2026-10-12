#!/usr/bin/env python3
"""Re-look-up the package keys that were ERROR in the 2 Sep union snapshot.

981 of 1,866 package lookups in union_status.json returned neither EXISTS nor
ABSENT. hazard() classes an ERROR as CLEAN, so any free name among them never
reached the claimable census: the census is a LOWER BOUND by however many of
these are ABSENT. This measures that, read-only, against registry metadata.
It does not adjudicate anything.   -> pkg_error_recheck.json
"""
import collections, json, pathlib
from claimable import Registry
HERE = pathlib.Path(__file__).resolve().parent
u = json.loads((HERE / "union_status.json").read_text("utf-8"))["status"]
keys = sorted(k for k, v in u.items() if not k.startswith("dns:") and v == "ERROR")
reg = Registry(cache_path=None, qps=3.0)  # 8 qps produced 460 client timeouts on 12 Oct
now = {}
for i, k in enumerate(keys, 1):
    ns, ident = k.split(":", 1)
    now[k] = reg.lookup(ns, ident)
    if i % 200 == 0:
        print(f"  {i}/{len(keys)}", flush=True)
for attempt in range(2):                      # serial retries of errors only
    for k in [k for k, v in now.items() if v["status"] == "ERROR"]:
        reg.cache.pop(k, None)
        ns, ident = k.split(":", 1)
        now[k] = reg.lookup(ns, ident)
c = collections.Counter(v["status"] for v in now.values())
codes = collections.Counter(v.get("code") for v in now.values())
st1 = json.loads((HERE / "scale_stage1.json").read_text("utf-8"))
corpora = collections.defaultdict(set)
for x in st1["hazardous"] + st1.get("clean", []):
    corpora[f"{x['ns']}:{x['id']}"].add(x["corpus"])
absent = sorted(k for k, v in now.items() if v["status"] == "ABSENT")
out = {"n_error_in_snapshot": len(keys), "now": dict(c),
       "http_codes": {str(k): v for k, v in codes.items()},
       "absent_now": absent, "per_key": now,
       "note": "ABSENT here = free to claim today; NOT adjudicated (could be "
               "stdlib, prose, typo, or invented). Excluded from every census "
               "number in the paper; reported as the size of the lower-bound gap."}
(HERE / "pkg_error_recheck.json").write_text(json.dumps(out, indent=1), "utf-8")
print(dict(c), dict(codes)); print("absent now:", len(absent))
