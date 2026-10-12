#!/usr/bin/env python3
"""Scan the frozen frame. Registration 3, sections "Population" and "Evaluability".

TWO PHASES, DELIBERATELY SEPARATED.

  --sizes   metadata only. Lists each repository's files and their byte sizes.
            Reads no corpus CONTENT, so it may be run and inspected before any
            outcome exists, which is what makes a cap amendment legitimate
            rather than a result-driven choice.
  --scan    fetches, scans, deletes, and records one terminal state per corpus.

EVERY CORPUS ENDS IN EXACTLY ONE STATE, and all five are reported:

  SCANNED        read, and its sites are in the results
  SKIPPED_GATED  needs authentication we do not have
  SKIPPED_FETCH  two fetch attempts failed
  SKIPPED_EMPTY  no file in a scannable container
  SKIPPED_SIZE   scannable payload over the per-repo cap

A corpus that could not be read looks exactly like a corpus with nothing in it.
That is R3's fail-open shape applied to a study rather than a gate, and the
ledger is the only thing standing between this measurement and that error.

RESUMABLE. Results append to a JSONL file and completed corpora are skipped on
restart, so a long run can be interrupted without losing work or double-counting.

THE LOOKUP CACHE IS SHARED ACROSS CORPORA and this matters for more than speed:
identical identifiers recur across corpora, and resolving one of them twice at
different times could give two answers and make the same site both a hazard and
clean depending on scan order.

Usage:
    python scan_frame.py --sizes --out frame_sizes.json
    python scan_frame.py --scan  --out-dir scan_results [--limit N]
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

import claimable
from ns_collide import load_tlds, registrable

HERE = pathlib.Path(__file__).parent
UA = {"User-Agent": "namespace-collision-study/1.0 (academic research)"}

SCANNABLE = {".json", ".jsonl", ".ndjson", ".parquet", ".csv", ".tsv",
             ".yaml", ".yml", ".eval"}
PER_REPO_CAP = 200 * 1024 * 1024          # Registration 3
PER_FILE_CAP = 120 * 1024 * 1024


def hf_tree(repo: str) -> list[dict] | None:
    url = f"https://huggingface.co/api/datasets/{repo}/tree/main?recursive=true"
    for _ in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                        timeout=60) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(1.5)
    return None


def scannable_files(tree: list[dict]) -> list[dict]:
    out = []
    for e in tree:
        if e.get("type") != "file":
            continue
        if pathlib.Path(e.get("path", "")).suffix.lower() not in SCANNABLE:
            continue
        out.append({"path": e["path"], "size": e.get("size") or 0})
    return out


def hf_download(repo: str, path: str, dest: pathlib.Path,
                deadline: float | None = None) -> bool:
    if deadline is not None and time.monotonic() > deadline:
        return False
    # Bound a file already in flight too. Checking the deadline only on entry
    # let one slow file overrun the budget by its own full timeout, twice.
    per_file = 180.0
    if deadline is not None:
        per_file = max(15.0, min(180.0, deadline - time.monotonic()))
    url = (f"https://huggingface.co/datasets/{repo}/resolve/main/"
           f"{urllib.parse.quote(path)}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                        timeout=per_file) as r, dest.open("wb") as fh:
                shutil.copyfileobj(r, fh, 1 << 20)
            return True
        except Exception:
            time.sleep(1.0)
    return False


def gh_tarball(slug: str, dest: pathlib.Path,
               timeout: float = 300.0) -> bool:
    """Fetch a GitHub repo as a tarball and extract ONLY scannable members.

    Replaces `git clone --depth 1`, which spent minutes on large repositories
    fetching history and binaries this study cannot read. One HTTP stream, and
    non-scannable members are never written to disk at all.
    """
    import io
    import tarfile
    for branch in ("main", "master"):
        url = f"https://codeload.github.com/{slug}/tar.gz/refs/heads/{branch}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                        timeout=timeout) as r:
                blob = r.read()
        except Exception:
            continue
        try:
            dest.mkdir(parents=True, exist_ok=True)
            got = 0
            with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
                for m in tf:
                    if not m.isfile():
                        continue
                    if pathlib.Path(m.name).suffix.lower() not in SCANNABLE:
                        continue
                    if m.size > PER_FILE_CAP:
                        continue
                    # Path traversal in a downloaded archive is a real hazard
                    # and this study is not the place to relearn it. The
                    # leading `repo-sha/` component is dropped, any traversal
                    # component rejects the member outright, and the result is
                    # re-checked to be inside dest before anything is written.
                    parts = [q for q in pathlib.PurePosixPath(m.name).parts[1:]
                             if q not in ("", ".", "..")]
                    if not parts or len(parts) != len(
                            pathlib.PurePosixPath(m.name).parts) - 1:
                        continue
                    safe = dest.joinpath(*parts)
                    if not safe.resolve().is_relative_to(dest.resolve()):
                        continue
                    fh = tf.extractfile(m)
                    if fh is None:
                        continue
                    safe.parent.mkdir(parents=True, exist_ok=True)
                    safe.write_bytes(fh.read())
                    got += 1
            return got > 0
        except Exception:
            continue
    return False


def gh_clone(url: str, dest: pathlib.Path) -> bool:
    try:
        p = subprocess.run(
            ["git", "clone", "--depth", "1", "--quiet", url, str(dest)],
            capture_output=True, timeout=600,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0",
                 "GIT_LFS_SKIP_SMUDGE": "1"})
        return p.returncode == 0
    except Exception:
        return False


def dir_scannable_bytes(root: pathlib.Path) -> int:
    tot = 0
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in SCANNABLE and ".git" not in p.parts:
            try:
                tot += p.stat().st_size
            except OSError:
                pass
    return tot


# --------------------------------------------------------------------------- #
def phase_sizes(frame, out, limit):
    rows = []
    todo = [c for c in frame["corpora"] if c["kind"] == "hf"][:limit]
    for i, c in enumerate(todo, 1):
        if c["gated"]:
            rows.append({**c, "state": "SKIPPED_GATED", "n_files": 0, "bytes": 0})
            continue
        tree = hf_tree(c["repo"])
        if tree is None:
            rows.append({**c, "state": "SKIPPED_FETCH", "n_files": 0, "bytes": 0})
        else:
            fs = scannable_files(tree)
            tot = sum(f["size"] for f in fs)
            state = ("SKIPPED_EMPTY" if not fs else
                     "SKIPPED_SIZE" if tot > PER_REPO_CAP else "ELIGIBLE")
            rows.append({**c, "state": state, "n_files": len(fs), "bytes": tot})
        if i % 25 == 0:
            print(f"  {i}/{len(todo)}  {collections.Counter(r['state'] for r in rows)}")
            pathlib.Path(out).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    pathlib.Path(out).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    cnt = collections.Counter(r["state"] for r in rows)
    print(f"\n{dict(cnt)}")
    elig = [r for r in rows if r["state"] == "ELIGIBLE"]
    if elig:
        b = sorted(r["bytes"] for r in elig)
        print(f"eligible {len(elig)}  median {b[len(b)//2]/1e6:.1f} MB  "
              f"total {sum(b)/1e9:.2f} GB")
    over = [r for r in rows if r["state"] == "SKIPPED_SIZE"]
    if over:
        print(f"over cap {len(over)}  "
              f"({100*len(over)/max(1,len(rows)):.1f}% of frame A sample)")
    print(f"wrote {out}")


def phase_scan(frame, out_dir, limit, cache, skip_pilot=True,
               extract_only=False, shard=None, ledger_name="ledger.jsonl",
               reverse=False, pause=0.0, force=False,
               fetch_budget=0.0):
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = out_dir / ledger_name
    # Resume reads EVERY ledger in the directory, not just this worker's own.
    # That lets extra workers be added to a run in progress without
    # re-processing what is finished; the only cost is that two workers can
    # start the same corpus in the same instant, which duplicates a row and
    # changes no result, because the analysis takes one row per corpus id.
    done = set()
    for lp in sorted(out_dir.glob("*.jsonl")):
        for line in lp.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                done.add(json.loads(line)["id"])
            except Exception:
                pass
    print(f"resume: {len(done)} corpora already recorded")

    tlds = load_tlds()
    reg = claimable.Registry(pathlib.Path(cache))

    # `force` exists because the two features fight: cross-ledger resume lets
    # extra workers join a run in progress, and it also makes the retry path a
    # no-op, since a corpus that failed IS recorded. The retry passes force and
    # supplies its own list, which it has already filtered by state.
    todo = [c for c in frame["corpora"]
            if (force or c["id"] not in done)
            and not (skip_pilot and c.get("is_pilot"))]
    # Frame B first, then Frame A by downloads descending. The named benchmarks
    # are the corpora a reader will care most about, and a run interrupted part
    # way then covers the most-used corpora rather than an arbitrary slice.
    todo.sort(key=lambda c: (0 if c["kind"] == "gh" else 1,
                             -(c.get("downloads") or 0)))
    if shard:
        i, n = shard
        todo = [c for k, c in enumerate(todo) if k % n == i]
        print(f"shard {i}/{n}")
    if reverse:
        todo.reverse()
    if limit:
        todo = todo[:limit]
    print(f"to process: {len(todo)}")

    for i, c in enumerate(todo, 1):
        t0 = time.time()
        rec = {"id": c["id"], "kind": c["kind"], "repo": c["repo"],
               "downloads": c.get("downloads"), "state": None,
               "files": 0, "bytes": 0, "sites": 0, "rows": []}
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="nsfr_"))
        try:
            if c["kind"] == "hf":
                if c.get("gated"):
                    rec["state"] = "SKIPPED_GATED"
                else:
                    tree = hf_tree(c["repo"])
                    if tree is None:
                        rec["state"] = "SKIPPED_FETCH"
                    else:
                        fs = scannable_files(tree)
                        tot = sum(f["size"] for f in fs)
                        if not fs:
                            rec["state"] = "SKIPPED_EMPTY"
                        elif tot > PER_REPO_CAP:
                            rec["state"] = "SKIPPED_SIZE"
                            rec["bytes"] = tot
                        else:
                            want = [f for f in fs if f["size"] <= PER_FILE_CAP]
                            dl = (time.monotonic() + fetch_budget
                                  if fetch_budget else None)
                            with cf.ThreadPoolExecutor(max_workers=6) as ex:
                                oks = list(ex.map(
                                    lambda f: hf_download(c["repo"], f["path"],
                                                          tmp / f["path"], dl),
                                    want))
                            got = sum(1 for o in oks if o)
                            if fetch_budget and got < len(want):
                                # Partial fetch under budget is NOT a scan. A
                                # corpus read halfway would under-report its
                                # sites while looking like a clean pass, which
                                # is the exact fail-open shape this study is
                                # about. Record it as unfetched and let the
                                # serial retry, which runs with no budget and
                                # no competition, have it.
                                rec["error"] = (f"fetch budget {fetch_budget}s "
                                                f"exceeded: {got}/{len(want)} files")
                                got = 0
                            rec["files"], rec["bytes"] = got, tot
                            rec["state"] = "SCANNED" if got else "SKIPPED_FETCH"
            else:
                if not c.get("resolves", True):
                    rec["state"] = "SKIPPED_FETCH"
                elif not gh_tarball(c["repo"], tmp / "r",
                                    timeout=fetch_budget or 300.0):
                    rec["state"] = "SKIPPED_FETCH"
                else:
                    nb = dir_scannable_bytes(tmp / "r")
                    rec["bytes"] = nb
                    if nb == 0:
                        rec["state"] = "SKIPPED_EMPTY"
                    elif nb > PER_REPO_CAP:
                        rec["state"] = "SKIPPED_SIZE"
                    else:
                        rec["state"] = "SCANNED"

            if rec["state"] == "SCANNED":
                root = tmp / "r" if c["kind"] == "gh" else tmp
                files, cls, occ, where = claimable.extract(root, tlds)
                rec["files"] = len(files)
                rec["position_classes"] = dict(cls)
                rows = [{"ns": ns, "id": ident, "n": n,
                         "files": sorted(where[(ns, ident)])[:3]}
                        for (ns, ident), n in sorted(occ.items())]
                rec["rows"] = rows
                rec["sites"] = len(rows)
                if not extract_only:
                    jobs = sorted(set(list(occ) +
                                      [("dns", registrable(h)) for ns, h in occ
                                       if ns == "dns"]))
                    with cf.ThreadPoolExecutor(max_workers=16) as ex:
                        list(ex.map(lambda j: reg.lookup(*j), jobs))
                    for r in rows:
                        res = reg.lookup(r["ns"], r["id"])
                        par = registrable(r["id"]) if r["ns"] == "dns" else None
                        pres = reg.lookup("dns", par) if par else None
                        r["status"] = res["status"]
                        r["parent"] = par
                        r["parent_status"] = pres["status"] if pres else None
                        r["hazard"] = claimable.hazard(r["ns"], r["id"], res,
                                                       pres, None)
                    rec["hazards"] = dict(collections.Counter(
                        f"{r['ns']}:{r['hazard']}" for r in rows))
                    reg.save()
        except Exception as e:
            rec["state"] = rec["state"] or "SKIPPED_FETCH"
            rec["error"] = f"{type(e).__name__}: {e}"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

        rec["secs"] = round(time.time() - t0, 1)
        # Spacing between fetches. Needed on the retry path: hammering
        # codeload without it earned a hard refusal, after which every
        # request failed in under 50ms and looked exactly like a dead
        # repository. A fetch failure we manufactured is worse than a slow
        # pass, because it lands in the evaluability ledger as if it were a
        # property of the corpus.
        if pause:
            time.sleep(pause)
        with ledger_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
        nh = sum(v for k, v in (rec.get("hazards") or {}).items()
                 if not k.endswith("CLEAN"))
        print(f"[{i}/{len(todo)}] {rec['state']:14s} {c['id'][:56]:56s} "
              f"sites={rec['sites']:<5} haz={nh:<4} {rec['secs']}s")

    reg.save()
    print(f"\nledger: {ledger_path}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frame", default=str(HERE / "corpus_frame.json"))
    ap.add_argument("--sizes", action="store_true")
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--out", default="frame_sizes.json")
    ap.add_argument("--out-dir", default="scan_results")
    ap.add_argument("--cache", default=str(HERE / "lookup_cache.json"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--include-pilot", action="store_true")
    ap.add_argument("--extract-only", action="store_true",
                    help="record candidates without resolving. Resolution then "
                         "happens once over the global union (resolve_union.py), "
                         "which is faster and, more importantly, gives every "
                         "corpus the SAME point in time.")
    ap.add_argument("--shard", default=None, metavar="I/N")
    ap.add_argument("--ledger", default="ledger.jsonl")
    ap.add_argument("--fetch-budget", type=float, default=0.0,
                    help="seconds of wall clock a single corpus may spend "
                         "fetching before it is abandoned as unfetched. 0 = no "
                         "budget. The serial retry runs with no budget.")
    ap.add_argument("--force", action="store_true",
                    help="re-process corpora already in a ledger; the caller "
                         "supplies the worklist")
    ap.add_argument("--reverse", action="store_true",
                    help="work the shard from the far end, so an added worker "
                         "meets the forward one in the middle instead of "
                         "racing it from the start")
    args = ap.parse_args()

    frame = json.loads(pathlib.Path(args.frame).read_text(encoding="utf-8"))
    if args.sizes:
        phase_sizes(frame, args.out, args.limit or None)
    elif args.scan:
        sh = None
        if args.shard:
            i, n = args.shard.split("/")
            sh = (int(i), int(n))
        phase_scan(frame, args.out_dir, args.limit, args.cache,
                   skip_pilot=not args.include_pilot,
                   extract_only=args.extract_only, shard=sh,
                   ledger_name=args.ledger, reverse=args.reverse,
                   fetch_budget=args.fetch_budget, force=args.force)
    else:
        ap.error("pass --sizes or --scan")
    return 0


if __name__ == "__main__":
    sys.exit(main())
