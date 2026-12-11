#!/usr/bin/env bash
# MutMech rules-v4 rerun on the same 146 records as runs/full_v1 batches 1-6.
# Each role (extractor, reviewer, revision, re-review) is a fresh `codex exec` call,
# so roles stay isolated and no orchestrating context builds up.
#
# Usage:  bash eval/rerun_v4/run.sh [label] [first_batch] [last_batch]
#         label defaults to "a" -> results in eval/rerun_v4/run_a/
#         DRY_RUN=1 bash eval/rerun_v4/run.sh   fills the first prompt and stops, no model call
#         CODEX=/path/to/codex  CODEX_MODEL=<model>   optional overrides
# Resumable: rerunning skips every step whose output already validates and covers its IDs.
set -euo pipefail
ROOT=/home/surui-wsl/code/codex
HERE=$ROOT/eval/rerun_v4
V4=$ROOT/eval/skills_v4
CSV="$ROOT/parsed data/CLEANED_id_quote_mutation_pdb.csv"
CODEX=${CODEX:-$ROOT/codex-rs/target/debug/codex}
LABEL=${1:-a}; FIRST=${2:-1}; LAST=${3:-6}
RUN=$HERE/run_$LABEL
MODEL_ARGS=(); [ -n "${CODEX_MODEL:-}" ] && MODEL_ARGS=(-m "$CODEX_MODEL")
mkdir -p "$RUN/logs"
[ -f "$RUN/numbering_map.csv" ] || cp "$HERE/numbering_map.csv" "$RUN/"
log() { echo "[$(date -u +%FT%TZ)] $*" | tee -a "$RUN/run.log"; }
H() { python3 -I "$HERE/helper.py" "$@"; }

step() {  # step NAME TEMPLATE KEY=VALUE...
  local name=$1 tpl=$2; shift 2
  local out="$RUN/logs/$name.$(date -u +%Y%m%dT%H%M%SZ)"   # one set of logs per attempt
  H fill "$HERE/prompts/$tpl" RUN="$RUN" V4="$V4" CSV="$CSV" "$@" > "$out.prompt.md"
  if [ -n "${DRY_RUN:-}" ]; then log "DRY_RUN: prompt for $name is $out.prompt.md"; exit 0; fi
  log "start $name"
  "$CODEX" exec "${MODEL_ARGS[@]}" -s workspace-write -c approval_policy='"never"' -C "$RUN" \
      --json -o "$out.last.txt" - < "$out.prompt.md" > "$out.events.jsonl" 2> "$out.stderr.txt" \
    || { log "codex exited non-zero in $name; see $out.stderr.txt"; exit 1; }
  log "done $name: $(tail -n 1 "$out.last.txt" 2>/dev/null || true)"
  if [ -f "$RUN/batch_$N/STOP" ]; then log "STOP in batch $N: $(cat "$RUN/batch_$N/STOP")"; exit 1; fi
}

log "rerun $LABEL, batches $FIRST-$LAST, codex: $CODEX"
for N in $(seq "$FIRST" "$LAST"); do
  B="$RUN/batch_$N"; mkdir -p "$B"; cp "$HERE/ids/batch_$N.txt" "$B/ids.txt"
  if [ -f "$B/final.jsonl" ]; then log "batch $N already final, skipping"; continue; fi
  H done extract "$RUN" "$N" 0 || step "b${N}_extract_r0" extract.md N="$N"
  H done extract "$RUN" "$N" 0 || { log "batch $N: extract_r0 missing or invalid"; exit 1; }
  H done review "$RUN" "$N" 1 || step "b${N}_review_r1" review.md N="$N"
  H done review "$RUN" "$N" 1 || { log "batch $N: review_r1 missing or invalid"; exit 1; }
  for K in 1 2; do
    IDS=$(H revise-ids "$RUN" "$N" "$K")
    [ -z "$IDS" ] && break
    H done extract "$RUN" "$N" "$K" "$IDS" || step "b${N}_revise_r$K" revise.md N="$N" K="$K" KM1="$((K-1))" IDS="$IDS"
    H done extract "$RUN" "$N" "$K" "$IDS" || { log "batch $N: extract_r$K missing or invalid"; exit 1; }
    H done review "$RUN" "$N" "$((K+1))" "$IDS" || step "b${N}_review_r$((K+1))" rereview.md N="$N" K="$K" KP1="$((K+1))" IDS="$IDS"
    H done review "$RUN" "$N" "$((K+1))" "$IDS" || { log "batch $N: review_r$((K+1)) missing or invalid"; exit 1; }
  done
  H finalize "$RUN" "$N" | tee -a "$RUN/run.log" || { log "batch $N stopped at finalize"; exit 1; }
done
H merge "$RUN" | tee -a "$RUN/run.log"
H usage "$RUN" | tee -a "$RUN/run.log"
python3 -I "$HERE/score_rerun.py" "$RUN" > "$RUN/score.md" && log "scores written to $RUN/score.md"
