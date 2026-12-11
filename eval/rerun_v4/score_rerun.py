#!/usr/bin/env python3
"""Score a rules-v4 rerun against the curator mechanism column, next to full_v1 and the keyword rule.

Usage: python3 eval/rerun_v4/score_rerun.py RUN_DIR   (reads RUN_DIR/mechanisms.jsonl, prints Markdown)
Uses eval/gold_workbook/score_gold.py for the gold mapping and tools/evaluate.py for metrics, unchanged.
"""
import collections, json, os, sys

ROOT = '/home/surui-wsl/code/codex'
sys.path.insert(0, os.path.join(ROOT, 'eval/gold_workbook'))
import score_gold as sg  # noqa: E402
ev = sg.ev


def labels(r):
    return [x for x in r.get('mechanism_labels') or [] if x != 'not_stated']


def overall(gold, pred, ids):
    ok = n = 0
    for i in ids:
        g = gold[i]
        if g['state'] == 'unscorable':
            continue
        n += 1
        M = pred.get(i, [])
        ok += bool(M and M[0] in g['G']) if g['state'] == 'mechanism' else (not M)
    return ok, n


def main():
    run = sys.argv[1]
    recs = {str(r['ID']): r for r in (json.loads(l) for l in open(os.path.join(run, 'mechanisms.jsonl'), encoding='utf-8') if l.strip())}
    gold, inp = sg.load_gold()
    S, _ = sg.systems(inp)
    v4 = {i: labels(r) for i, r in recs.items()}
    basis = {i: r.get('evidence_basis') for i, r in recs.items()}
    ids = sorted(recs, key=int)
    systems = {'rules_v4': v4, 'full_v1': S['full_v1'], 'keyword': S['keyword']}
    out = [f'# Rules v4 rerun `{os.path.basename(run.rstrip("/"))}` against the curator mechanism column\n',
           f'{len(ids)} records. Curator states: {dict(collections.Counter(gold[i]["state"] for i in ids))}.\n',
           '## Overall accuracy\n',
           'A record is right when its primary label is in the curator set, or when both it and the curators give no mechanism.\n']
    rows = []
    for name, p in systems.items():
        ok, n = overall(gold, p, ids)
        rows.append([name, f'{ok}/{n}', f'{100 * ok / n:.1f}%'])
    out.append(ev.table(['System', 'Right', 'Accuracy'], rows) + '\n')
    out.append(sg.score_block(gold, systems, ids, 'Metrics with 95% quote-clustered intervals'))
    merge = lambda d: {k: list(dict.fromkeys('polar' if c in (sg.HB, sg.EL) else c for c in v)) for k, v in d.items()}
    gold_m = {i: dict(g, G=list(dict.fromkeys('polar' if c in (sg.HB, sg.EL) else c for c in g['G']))) for i, g in gold.items()}
    out.append('## Diagnostic: electrostatic and hydrogen bonding merged\n')
    out.append(sg.score_block(gold_m, {k: merge(v) for k, v in systems.items()}, ids, 'Polar merged'))
    rows = []
    for b in sorted(set(basis.values()), key=lambda x: (ev.BASES + ['weak_inference']).index(x) if x in ev.BASES + ['weak_inference'] else 99):
        bi = [i for i in ids if basis[i] == b and gold[i]['state'] != 'unscorable']
        mech = [i for i in bi if gold[i]['state'] == 'mechanism']
        hit = sum(1 for i in mech if v4[i] and v4[i][0] in gold[i]['G'])
        none = [i for i in bi if gold[i]['state'] == 'no_mechanism']
        rows.append([b, sum(1 for i in ids if basis[i] == b), len(bi), f'{hit}/{len(mech)}', len(none)])
    out.append('## Rules v4 by evidence basis\n')
    out.append(ev.table(['Basis', 'Records', 'Scorable', 'Primary in curator set', 'Curators give no mechanism'], rows) + '\n')
    fixed = broken = 0
    for i in ids:
        g = gold[i]
        if g['state'] == 'unscorable':
            continue
        right = lambda M: bool(M and M[0] in g['G']) if g['state'] == 'mechanism' else not M
        a, b = right(S['full_v1'].get(i, [])), right(v4[i])
        fixed += (not a) and b
        broken += a and not b
    out.append(f'Compared with full_v1 on the same records: {fixed} records became right, {broken} became wrong.\n')
    verdicts = collections.Counter(r.get('final_verdict') for r in recs.values())
    out.append(f'Final verdicts: {dict(verdicts)}.\n')
    print('\n'.join(out))


if __name__ == '__main__':
    main()
