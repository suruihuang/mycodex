#!/usr/bin/env python3
"""Dump Phase 1 triage candidates from a records file, grouped by shared quote.

Candidates: not_assessable records whose quote has interaction text (analyze_run.na_kind),
plus every keyword-audit hit (quote names an interaction but the label is absent, or an
explicit label whose word is absent). Reuses analyze_run's own regexes so the set matches
the report exactly.

Usage: python3 eval/scripts/triage_dump.py RECORDS.jsonl OUT.md
"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'tools'))
import analyze_run as ar  # noqa: E402

recs = [json.loads(l) for l in open(sys.argv[1], encoding='utf-8') if l.strip()]
reasons = collections.defaultdict(list)
for r in recs:
    q = str(r.get('Quote') or '')
    if r.get('evidence_basis') == 'not_assessable' and ar.na_kind(q) == 'has interaction text':
        reasons[r['ID']].append('NA+interaction_text')
    for lab, rx in ar.KEYWORDS:
        if rx.search(q) and lab not in ar.labels(r):
            reasons[r['ID']].append(f'kw_absent:{lab}')
        if lab in ar.labels(r) and r.get('evidence_basis') == 'explicit_reported' and not rx.search(q):
            reasons[r['ID']].append(f'kw_explicit_no_word:{lab}')

by_quote = collections.defaultdict(list)
for r in recs:
    if r['ID'] in reasons:
        by_quote[ar.norm(r.get('Quote'))].append(r)

out = []
for n, (qk, rs) in enumerate(sorted(by_quote.items(), key=lambda kv: int(kv[1][0]['ID'])), 1):
    out.append(f'\n==================== QUOTE GROUP {n} ({len(rs)} candidate records) ====================')
    out.append('QUOTE: ' + ' '.join(str(rs[0].get('Quote')).split()))
    out.append('PDB: ' + str(rs[0].get('PDB')) + ' | CITATION: ' + ' '.join(str(rs[0].get('Citation')).split())[:80])
    for r in sorted(rs, key=lambda x: int(x['ID'])):
        out.append(f"\n--- ID {r['ID']} | {r.get('Mutation DECODED')} | {r.get('mechanism_labels')} {r.get('evidence_basis')}")
        out.append('  why: ' + ', '.join(reasons[r['ID']]))
        out.append('  flags: ' + ', '.join(r.get('input_flags') or []))
        for k in ('mechanism', 'evidence_spans', 'supporting_evidence', 'functional_effect', 'uncertainty'):
            v = r.get(k)
            v = ' || '.join(v) if isinstance(v, list) else ' '.join(str(v).split())
            out.append(f'  {k}: {v}')
open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(out) + '\n')
c = collections.Counter(x.split(':')[0] for v in reasons.values() for x in v)
print(f'{len(reasons)} candidate records in {len(by_quote)} quote groups; reasons: {dict(c)}')
