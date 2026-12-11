# Evidence routing, version 0

`routing.py` implements the routing in the "MutMech Evidence Routing" diagram: it routes each record from its quote, assembles the labels of each route, and scores them against the curators' Mechanism column with the A and C views of `eval/pipeline/mutmech.py`.

| Route | Taken when the quote has | Labels | LLM |
| --- | --- | --- | --- |
| A | one keyword class; "aromatic" is dropped when another class is present | the keyword class; a suspected negation is flagged, its LLM check is not built | none |
| B | several keyword classes | the class the PDB contacts confirm, when exactly one is confirmed; otherwise the single-agent LLM's first label among the candidates; otherwise keyword order | when the structure does not settle it |
| C | no keyword, but a cue word such as contact, charge or pocket | the single-agent LLM labels; PDB disagreement is flagged, never applied | every record |
| D | no keyword and no cue word | paper gate not built; fallback `--d-fallback structure` (default: the primary PDB contact type), `llm` or `abstain` | only with `llm` |

## Dev results, 2026-11-05

LLM labels come from `eval/pipeline/runs/dev_routing_bcd`: the single-agent baseline skill on the 215 scorable dev records of routes B, C and D, 11 calls, 2,175,408 input tokens, no failed calls.

| System | A | C |
| --- | --- | --- |
| routing v0 | 398/450 (88.4%) [84.7, 92.1] | 405/511 (79.3%) [74.4, 83.9] |
| keyword rule | 286/450 (63.6%) [55.0, 71.4] | 323/511 (63.2%) [56.1, 70.6] |
| routing v0, D fallback llm | 403/450 (89.6%) | 403/511 (78.9%) |
| routing v0, D fallback abstain | 358/450 (79.6%) | 384/511 (75.1%) |
| routing v0, B without the LLM pick | 391/450 (86.9%) | 398/511 (77.9%) |

C difference against the keyword rule: +16.0 points [+7.4, +24.5], paired quote-clustered bootstrap. On the 72 dev records that v4 and the earlier single-agent run also labelled, C: routing v0 59, v4 58, single agent 54, keyword rule 54. Full tables in `dev_v0/results.md`, one row per record in `dev_v0/per_record.csv`.

## Before a test run

- The router and the route rules were designed on dev errors, so the dev scores are optimistic.
- Choose the route D fallback. In route D, structure and the LLM tie under C (47/74 and 45/74); the LLM is better under A (45/48 against 40/48) but costs a call per record. The default is structure.
- Choose which view is primary, A or C. The route D choice depends on it.
- The test set is scored once per frozen method (`eval/testset/README.md`). With route D on structure, only routes B and C need the LLM:

```bash
python3 -I eval/routing/routing.py ids test eval/routing/test_bc_ids.txt --routes BC
python3 -I eval/pipeline/mutmech.py run --dataset ids:/home/surui-wsl/code/codex/eval/routing/test_bc_ids.txt \
    --methods baseline --skip-unscorable --no-compare --name test_routing_bc
python3 -I eval/routing/routing.py score test --final --llm /home/surui-wsl/code/codex/eval/pipeline/runs/test_routing_bc
```

Keep `--no-compare`: for an `ids:` dataset the runner's own comparison prints record-level results. On test, `routing.py score` reports only the chosen version against the keyword rule and writes no per-record file.

## Version 1, 2026-11-05

`routing_v1.py` keeps routes A, B and C of v0 and changes route D, both changes fixed before the first v1 run:
quotes with atom-contact notation (route D-table) are typed by the structure, and the rest (route D-empty) pass a
SKEMPI gate, where a binding-energy change below 1.0 kcal/mol gives no mechanism and the structure types the
others. SKEMPI comes from `eval/skempi/mutmech_skempi.csv`. Route D needs no LLM call.

| System, dev | A | C |
| --- | --- | --- |
| routing v1 | 397/450 (88.2%) [84.4, 91.9] | 416/511 (81.4%) [76.6, 85.7] |
| routing v0 | 398/450 (88.4%) [84.7, 92.1] | 405/511 (79.3%) [74.4, 83.9] |
| keyword rule | 286/450 (63.6%) [55.0, 71.4] | 323/511 (63.2%) [56.1, 70.6] |
| v1, D-empty abstains | 393/450 (87.3%) | 419/511 (82.0%) |
| v1, SKEMPI gate on every route | 252/450 (56.0%) | 299/511 (58.5%) |

C differences: v1 minus v0 +2.2 points [+0.4, +4.2]; v1 minus the keyword rule +18.2 [+10.0, +26.1]. In route D-empty
the gate is right on 23 of 38 against 26 for plain abstention, because most curator none there means "not
documented" rather than a small effect. Gating every route loses most mechanism labels: curator none is not
defined by binding energy. Full tables: `dev_v1/results.md`.

Test commands for v1, once frozen (route D needs no LLM):

```bash
python3 -I eval/routing/routing.py ids test eval/routing/test_bc_ids.txt --routes BC
python3 -I eval/pipeline/mutmech.py run --dataset ids:/home/surui-wsl/code/codex/eval/routing/test_bc_ids.txt \
    --methods baseline --skip-unscorable --no-compare --name test_routing_bc
python3 -I eval/routing/routing_v1.py score test --final --llm /home/surui-wsl/code/codex/eval/pipeline/runs/test_routing_bc
```
