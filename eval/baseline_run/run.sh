#!/usr/bin/env bash
# Single-agent baseline (skill quote-mechanism-baseline) on one batch of the rerun IDs.
# One fresh `codex exec` call per batch, with the same binary, flags, IDs and numbering map
# as eval/rerun_v4/run.sh. No validator or reviewer: that is the baseline.
#
# Usage:  bash eval/baseline_run/run.sh BATCH [label]
#         label defaults to "a" -> results in eval/baseline_run/run_a/batch_BATCH/mechanisms.jsonl
#         DRY_RUN=1 fills the prompt and stops; CODEX=/path/to/codex  CODEX_MODEL=<model>  optional overrides
set -euo pipefail
ROOT=/home/surui-wsl/code/codex
HERE=$ROOT/eval/baseline_run
SKILL=$ROOT/.codex/skills/mutation-skills/baseline/SKILL.md
CSV="$ROOT/parsed data/CLEANED_id_quote_mutation_pdb.csv"
CODEX=${CODEX:-$ROOT/codex-rs/target/debug/codex}
N=$1; LABEL=${2:-a}
RUN=$HERE/run_$LABEL; B=$RUN/batch_$N
MODEL_ARGS=(); [ -n "${CODEX_MODEL:-}" ] && MODEL_ARGS=(-m "$CODEX_MODEL")
mkdir -p "$B" "$RUN/logs"
cp "$ROOT/eval/rerun_v4/ids/batch_$N.txt" "$B/ids.txt"
[ -f "$RUN/numbering_map.csv" ] || cp "$ROOT/eval/rerun_v4/numbering_map.csv" "$RUN/"
log() { echo "[$(date -u +%FT%TZ)] $*" | tee -a "$RUN/run.log"; }
if [ -s "$B/mechanisms.jsonl" ]; then log "batch $N already has mechanisms.jsonl, skipping"; exit 0; fi
out="$RUN/logs/b${N}.$(date -u +%Y%m%dT%H%M%SZ)"
python3 -I "$ROOT/eval/rerun_v4/helper.py" fill "$HERE/prompt.md" N="$N" RUN="$RUN" SKILL="$SKILL" CSV="$CSV" > "$out.prompt.md"
if [ -n "${DRY_RUN:-}" ]; then log "DRY_RUN: prompt is $out.prompt.md"; exit 0; fi
log "start baseline batch $N, skill sha256 $(sha256sum "$SKILL" | cut -c1-16), codex: $CODEX"
"$CODEX" exec "${MODEL_ARGS[@]}" -s workspace-write -c approval_policy='"never"' -C "$RUN" \
    --json -o "$out.last.txt" - < "$out.prompt.md" > "$out.events.jsonl" 2> "$out.stderr.txt" \
  || { log "codex exited non-zero; see $out.stderr.txt"; exit 1; }
log "done baseline batch $N: $(tail -n 1 "$out.last.txt" 2>/dev/null || true)"
