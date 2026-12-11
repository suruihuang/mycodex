# Rules v4 rerun (curator standard, always a mechanism)

Reruns the 146 records of runs/full_v1 batches 1-6 with the draft skills in eval/skills_v4,
then scores the result against the curator Mechanism column (CLEANED!D).

Each role is a fresh `codex exec` call: extractor (round 0), reviewer, then up to two rounds of
extractor revision and re-review. No subagents, no reflections file, no orchestrating session.

    cd /home/surui-wsl/code/codex
    DRY_RUN=1 bash eval/rerun_v4/run.sh     # fill the first prompt and stop; no model call
    bash eval/rerun_v4/run.sh a 1 1          # batch 1 only, to check the setup
    bash eval/rerun_v4/run.sh a              # all six batches; resumes where it stopped
    bash eval/rerun_v4/run.sh b              # optional second run for stability

Overrides: CODEX=/path/to/codex (default codex-rs/target/debug/codex), CODEX_MODEL=<model>.
Outputs in run_<label>/: batch_N/{extract_r*,review_r*,revisions_r*,final}.jsonl, logs/ (prompt,
events, last message per step), run.log, mechanisms.jsonl, score.md.
Stops on: a STOP file written by an agent, an invalid output, codex exiting non-zero, or more
than 20% needs_human in a batch. Never touches runs/ or the installed skills.

Files: prompts/*.md (role prompts with {{placeholders}}), helper.py, score_rerun.py,
ids/ (copied from runs/full_v1/batch_*/ids.txt), numbering_map.csv (frozen copy, same sha256
as runs/full_v1/numbering_map.csv).
