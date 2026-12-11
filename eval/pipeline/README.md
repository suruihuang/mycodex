# MutMech pipeline runner

`mutmech.py` runs the baseline, rules v3 and rules v4 on one dataset, with or without the reviewer, and compares them against the curators' Mechanism column. Use `python3 -I`; it needs no installs.

## Quick start

```bash
# See the plan, the cost estimate and the first prompt of each method; no model calls
python3 -I eval/pipeline/mutmech.py run --dataset dev --batches 1-2 --dry-run

# Run all three methods on dev batches 1-4, then compare (resume by rerunning the same command)
python3 -I eval/pipeline/mutmech.py run --dataset dev --batches 1-4 --name dev_b1-4

# Extractor only for v3 and v4
python3 -I eval/pipeline/mutmech.py run --dataset dev --batches 1-4 --reviewer off --name dev_b1-4_norev

# Pick exact variants, e.g. the reviewer ablation for v4 next to the baseline
python3 -I eval/pipeline/mutmech.py run --dataset dev --batches 1-4 --methods baseline,v4,v4-norev --name dev_b1-4

# Compare an existing run again
python3 -I eval/pipeline/mutmech.py compare --name dev_b1-4

# Final, once rules are frozen
python3 -I eval/pipeline/mutmech.py run --dataset test --final --name test_final
```

Long runs: start them in tmux. If Codex hits its usage limit, that method stops and says so; rerun the same command after the reset and it continues from the last finished step.

## Datasets

| `--dataset` | Records | Batches |
| --- | --- | --- |
| `fullrun` | the old full-run batches 1–6 (146), as in `eval/rerun_v4/ids/` | 6, named 1–6 |
| `dev` | `eval/testset/dev_ids.txt` (573) | 24 of at most 25, named d01… |
| `test` | `eval/testset/test_ids.txt` (234); needs `--final` | 10, named t01… |
| `reserve` | `eval/testset/reserve_ids.txt` (326) | named r01… |
| `ids:PATH` | one ID per line | named c01… |

`--batches 1-3,6` picks batches by position. Records the curators flagged as data problems (`[skipped]`, `[wrong mutation]`, `[error]`, `[tcr/pmhc]`) are left out unless `--keep-flagged`; `--skip-unscorable` also leaves out records with only notes. Quote groups are never split across batches.

## Methods

| Variant | Calls per batch | What it is |
| --- | --- | --- |
| `baseline` | 1 | `.codex/skills/mutation-skills/baseline/SKILL.md`; same prompt as `eval/baseline_run/` |
| `v4` | extract, review, up to two revise and re-review rounds | `eval/skills_v4`; prompts identical to `eval/rerun_v4/prompts/` |
| `v4-norev` | 1 | v4 extractor only |
| `v3` | as v4, plus one call that merges the reviewer's proposed rules into `reflections.md` for later batches | `eval/skills_v3` (snapshot of the installed skills used by `runs/full_v1`) |
| `v3-nolessons` | as v4 | v3 with the reviewer, no lessons file |
| `v3-norev` | 1 | v3 extractor only |

`--reviewer off` maps v3 and v4 to their `-norev` variants; `--lessons off` maps v3 to `v3-nolessons`. Methods run in parallel (`--sequential` to run one at a time); batches within a method run in order, which v3's lessons file needs.

v3 here is driven by the script, one fresh call per role. The original full run used an orchestrating agent with subagents, so v3 results from this runner are comparable with v4 but not identical to `runs/full_v1`.

## Output

`eval/pipeline/runs/NAME/`
- `config.json`: dataset, batches and their IDs, records left out, Codex binary and model, SHA-256 of every skill, rule, prompt, the input CSV and the numbering map. Resuming warns if any of them changed.
- `METHOD/batch_X/`: `ids.txt`, the role outputs (`extract_r0.jsonl`, `review_r1.jsonl`, …), `final.jsonl`, `summary.json`.
- `METHOD/logs/`: for every call the prompt, Codex events (token counts), stderr and final message. `METHOD/run.log`: the step log.
- `compare.md`, `compare.json`: written at the end of every run.

## What the comparison reports

- Accuracy three ways, until the rule for curator-none records is chosen: **A** records with a curator mechanism, primary label in the curator set; **B** all scorable records with weak_inference counted as no mechanism; **C** all scorable records, any label on a curator-none record counted wrong.
- Pairwise differences with paired, quote-clustered bootstrap intervals, and the records gained and lost.
- Label precision and coverage with intervals (`eval/gold_workbook/score_gold.py`, metrics from `tools/evaluate.py`).
- Reviewer effect: extractor-only against final for every reviewed method.
- Results by evidence basis, tokens by role, failed calls.
- A record-by-record table, except on the test set, where only aggregates are shown.

Only records that every method in the run has finished are compared. The keyword rule is always included as a reference.
