# Held-out test set (frozen 2026-10-27)

Built by `python3 -I eval/scripts/make_testset.py` (seed 20261027; rerunning reproduces the same files, see `manifest.json` hashes).

| File | What it is |
| --- | --- |
| `dev_ids.txt` | 573 records: every record used in an earlier run or error analysis (full_v1 batches 1–6, dev24/dev24b/canaries/spot1, the September first 50, phase 1 triage), plus every record sharing a quote or a paper with them. Free to inspect and tune on. |
| `test_ids.txt` | 234 records from 51 whole papers never used before (204 scorable: 166 curator mechanism, 38 curator none). |
| `batches/test_01.txt` … `test_10.txt` | The test records in run batches of at most 25; a quote group is never split. |
| `reserve_ids.txt` | 326 records from the other 63 unseen papers. Untouched; keep for a later confirmation. |
| `second_curator/second_curator_sample.xlsx` | 50 random test records, blind (no curator column), with instructions and the tag vocabulary, for a second curator. `sample_ids.txt` lists them. |

Rules
- Split unit is the paper (Citation with leading dashes removed, lower-cased), so no test paper was seen in development. 46 test records share a PDB entry with dev records; report results for them separately as a check.
- Do not inspect test errors, test quotes against labels, or per-record test scores while rules or prompts can still change. Develop on `dev_ids.txt` only.
- Score each final method once on the test set, with rules frozen beforehand. If a method is changed after its test score, the old test score stands and the change is evaluated on `reserve_ids.txt`.
- The test set has a higher share of curator "none" records than dev (38 of 204, against 61 of 511), so under the current overall-accuracy rule a method that always gives a mechanism can reach at most 166/204 (81.4%).
