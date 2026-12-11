#!/usr/bin/env python3
"""Score the single-agent baseline, rules v3 (runs/full_v1) and rules v4 (eval/rerun_v4/run_a) on one batch.

Usage: python3 -I eval/scripts/compare_batch.py BATCH [BATCH ...]   (prints Markdown)
Gold mapping from eval/gold_workbook/score_gold.py, metrics from tools/evaluate.py, both unchanged.
"""
import collections, glob, json, os, random, sys

ROOT = '/home/surui-wsl/code/codex'
sys.path.insert(0, os.path.join(ROOT, 'eval/gold_workbook'))
sys.path.insert(0, os.path.join(ROOT, 'eval/rerun_v4'))
import score_gold as sg  # noqa: E402
from score_rerun import labels, overall  # noqa: E402
ev = sg.ev
LABELS = {'electrostatic', 'hydrogen_bonding', 'hydrophobic', 'aromatic', 'steric', 'conformational', 'covalent_or_metal', 'other'}


def jl(path):
    return [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]


def tokens(pattern):
    tot = collections.Counter()
    for f in glob.glob(pattern):
        for e in jl(f) if os.path.getsize(f) else []:
            if e.get('type') == 'turn.completed' and isinstance(e.get('usage'), dict):
                tot.update({k: v for k, v in e['usage'].items() if isinstance(v, int)})
            tot['failed_turns'] += e.get('type') == 'turn.failed'
    return tot


def right(g, M):
    return bool(M and M[0] in g['G']) if g['state'] == 'mechanism' else not M


def paired(gold, a, b, ids, n=2000, seed=0):
    clusters = collections.defaultdict(list)
    for i in ids:
        clusters[gold[i]['quote']].append(i)
    keys = sorted(clusters)
    rng = random.Random(seed)
    diffs = []
    for _ in range(n):
        s = [i for k in rng.choices(keys, k=len(keys)) for i in clusters[k]]
        diffs.append(100 * sum(right(gold[i], b.get(i, [])) - right(gold[i], a.get(i, [])) for i in s) / len(s))
    diffs.sort()
    return diffs[int(0.025 * n)], diffs[int(0.975 * n) - 1]


def main():
    NS = sys.argv[1:]
    ids = [i for N in NS for i in open(os.path.join(ROOT, f'eval/rerun_v4/ids/batch_{N}.txt'), encoding='utf-8').read().split()]
    gold, inp = sg.load_gold()
    S, _ = sg.systems(inp)
    base_recs = [r for N in NS for r in jl(os.path.join(ROOT, f'eval/baseline_run/run_a/batch_{N}/mechanisms.jsonl'))]
    v3_recs = [r for N in NS for r in jl(os.path.join(ROOT, f'runs/full_v1/batch_{N}/final.jsonl'))]
    v4_recs = [r for N in NS for r in jl(os.path.join(ROOT, f'eval/rerun_v4/run_a/batch_{N}/final.jsonl'))]
    out = [f'# Batch {", ".join(NS)}: single-agent baseline, rules v3 and rules v4 against the curator mechanism column\n']

    # the baseline has no validator, so check its output here and report, never repair
    seen = collections.Counter(str(r.get('ID')) for r in base_recs)
    problems = [f'ID {i} missing' for i in ids if i not in seen] + [f'ID {i} written {c} times' for i, c in seen.items() if c > 1]
    problems += [f'ID {i} not in batch' for i in seen if i not in ids]
    for r in base_recs:
        bad = [x for x in r.get('mechanism_labels') or [] if x not in LABELS]
        if not r.get('mechanism_labels'):
            problems.append(f'ID {r.get("ID")} has no label')
        if bad:
            problems.append(f'ID {r.get("ID")} has labels outside the list: {bad}')
    out.append(f'Baseline output check: {len(base_recs)} records for {len(ids)} IDs; ' + ('no problems.\n' if not problems else 'problems: ' + '; '.join(problems) + '.\n'))

    systems = {'baseline': {str(r['ID']): labels(r) for r in base_recs},
               'rules_v3': {str(r['ID']): labels(r) for r in v3_recs},
               'rules_v4': {str(r['ID']): labels(r) for r in v4_recs},
               'keyword': S['keyword']}
    for name in ('rules_v3', 'rules_v4'):
        missing = [i for i in ids if i not in systems[name]]
        if missing:
            out.append(f'{name} has no record for {missing}.\n')
    st = collections.Counter(gold[i]['state'] for i in ids)
    out.append(f'{len(ids)} IDs. Curator states: {st["mechanism"]} mechanism, {st["no_mechanism"]} no mechanism, {st["unscorable"]} unscorable.\n')
    out.append('## Overall accuracy\n')
    out.append('A record is right when its primary label is in the curator set, or when both it and the curators give no mechanism.\n')
    rows = []
    for name, p in systems.items():
        ok, n = overall(gold, p, ids)
        rows.append([name, f'{ok}/{n}', f'{100 * ok / n:.1f}%'])
    out.append(ev.table(['System', 'Right', 'Accuracy'], rows) + '\n')
    scored = [i for i in ids if gold[i]['state'] != 'unscorable']
    rows = []
    for a, b in [('baseline', 'rules_v3'), ('rules_v3', 'rules_v4'), ('baseline', 'rules_v4')]:
        ra = {i: right(gold[i], systems[a].get(i, [])) for i in scored}
        rb = {i: right(gold[i], systems[b].get(i, [])) for i in scored}
        gained = [i for i in scored if rb[i] and not ra[i]]
        lost = [i for i in scored if ra[i] and not rb[i]]
        lo, hi = paired(gold, systems[a], systems[b], scored)
        d = 100 * (sum(rb.values()) - sum(ra.values())) / len(scored)
        rows.append([f'{a} → {b}', f'{d:+.1f}', f'[{lo:+.1f}, {hi:+.1f}]', f'{len(gained)}: {", ".join(gained) or "–"}', f'{len(lost)}: {", ".join(lost) or "–"}'])
    out.append(ev.table(['Step', 'Accuracy change, points', '95% interval', 'Gained', 'Lost'], rows) + '\n')
    out.append('Intervals are paired, quote-clustered bootstraps (2,000 resamples).\n')
    out.append(sg.score_block(gold, systems, ids, 'Metrics with 95% quote-clustered intervals'))

    out.append('## Tokens\n')
    rows = []
    for name, pat in [('baseline', 'eval/baseline_run/run_a/logs/b{}.*.events.jsonl'), ('rules_v4', 'eval/rerun_v4/run_a/logs/b{}_*.events.jsonl')]:
        t = sum((tokens(os.path.join(ROOT, pat.format(N))) for N in NS), collections.Counter())
        rows.append([name, f'{t["input_tokens"]:,}', f'{t["cached_input_tokens"]:,}', f'{t["output_tokens"]:,}', f'{t["input_tokens"] // len(ids):,}', t['failed_turns']])
    out.append(ev.table(['System', 'Input', 'Cached input', 'Output', 'Input per record', 'Failed calls (tokens not reported)'], rows) + '\n')
    out.append('Rules v3 ran inside the orchestrated full run, so its tokens are not counted here.\n')

    out.append('## Record by record\n')
    rows = []
    for i in ids:
        g = gold[i]
        cell = lambda name: ', '.join(systems[name].get(i, [])) or '–'
        mark = lambda name: '' if g['state'] == 'unscorable' else (' ✓' if right(g, systems[name].get(i, [])) else ' ✗')
        rows.append([i, (g['raw'] or '').replace('|', '/').replace('\n', ' ')[:60], ', '.join(g['G']) or ('none' if g['state'] == 'no_mechanism' else 'unscorable'),
                     cell('baseline') + mark('baseline'), cell('rules_v3') + mark('rules_v3'), cell('rules_v4') + mark('rules_v4')])
    out.append(ev.table(['ID', 'Curator cell', 'Curator codes', 'Baseline', 'Rules v3', 'Rules v4'], rows) + '\n')
    print('\n'.join(out))


if __name__ == '__main__':
    main()
