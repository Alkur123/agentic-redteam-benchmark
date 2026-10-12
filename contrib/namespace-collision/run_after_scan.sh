#!/usr/bin/env bash
# Wait for the frame scan to drain, then run everything that does not need a
# human judgement: recover throttled fetches, resolve the global union once,
# and produce stage 1 plus the adjudication packet.
#
# Chained rather than run by hand because the steps have a required ORDER and
# one of them is order-sensitive for a reason that matters: resolution has to
# happen after every corpus is extracted, so that every corpus gets the same
# snapshot of DNS and the registries. Resolving early would make a site's
# hazard class a function of when its corpus happened to be scanned.
set -u
cd "$(dirname "$0")" || exit 1
LOG=scan_results/pipeline.log
NWORKERS=${NWORKERS:-6}
: > "$LOG"

say() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }

# Detect completion from each worker's own log, not from a process listing:
# `ps -W` on this shell shows the interpreter path without the script name, so
# grepping it for "scan_frame" returns 0 while six workers are running, and the
# wait would have fallen through instantly. phase_scan prints "ledger: <path>"
# as its last line, so six such lines means six drained workers.
say "waiting for the final scan workers to drain"
while true; do
  done_n=$(grep -c "^ledger: " scan_results/final*.log 2>/dev/null | grep -c ":1$" || true)
  uniq=$(cat scan_results/*.jsonl 2>/dev/null | python -c "
import sys,json
s=set()
for l in sys.stdin:
    try: s.add(json.loads(l)['id'])
    except Exception: pass
print(len(s))")
  say "  workers finished: ${done_n}/${NWORKERS}   unique corpora: ${uniq}/1143"
  [ "$done_n" -ge "$NWORKERS" ] && break
  # Guards, because a hung wait is indistinguishable from a slow one and this
  # is the shape of failure the whole study is about. Break if the frame is
  # effectively drained even though a worker never wrote its marker (it
  # crashed), or if nothing has moved for 40 minutes (everything is stuck).
  [ "$uniq" -ge 1138 ] && { say "  frame drained; proceeding without all markers"; break; }
  if [ "$uniq" = "${last_uniq:-}" ]; then
    stalled=$(( ${stalled:-0} + 1 ))
  else
    stalled=0
  fi
  last_uniq=$uniq
  if [ "$stalled" -ge 20 ]; then
    say "  STALLED: no progress in 40 minutes; proceeding with what exists"
    break
  fi
  sleep 120
done
say "scan workers done; ledger rows: $(cat scan_results/*.jsonl | wc -l)"

# Recover fetches our own concurrency throttled. Selects on a recorded STATE,
# never an outcome, so it cannot bias a rate. Serial and polite, since
# impatience is what caused the failures being retried.
say "retry pass: github"
python -u retry_failed.py --scan-dir scan_results --kind gh --ledger retry_gh2.jsonl >> "$LOG" 2>&1
say "retry pass: huggingface"
python -u retry_failed.py --scan-dir scan_results --kind hf --ledger retry_hf.jsonl >> "$LOG" 2>&1

say "resolving the global union (one snapshot for every corpus)"
python -u resolve_union.py --scan-dir scan_results --out union_status.json \
  --cache union_cache.json >> "$LOG" 2>&1
say "resolve done"

say "stage 1: mechanical analysis"
python -u analyze_scale.py --scan-dir scan_results --status union_status.json \
  --out scale_stage1.json >> "$LOG" 2>&1

say "building the adjudication packet"
python -u build_scale_packet.py --stage1 scale_stage1.json \
  --out scale_packet.json >> "$LOG" 2>&1

say "PIPELINE COMPLETE"
echo "=================================================================="
tail -70 "$LOG"
