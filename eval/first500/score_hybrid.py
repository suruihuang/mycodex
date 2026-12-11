#!/usr/bin/env python3
"""Keyword + baseline hybrid on the first 500 mechanism records, from existing outputs (no model calls).

Hybrid: when the quote names exactly one keyword class (routing's one-keyword route; aromatic is dropped when
another class is present), the label is that class; otherwise the baseline's labels. Variant "hybrid, keyword
pool": as hybrid, and when the quote names several classes, the baseline's first label inside that pool,
else the first keyword class. Scored as in score_first500.py: right when the primary label is in mapped_codes;
quote-clustered bootstrap, 2,000 resamples, seed 0; paired differences on the same resamples.

Usage: python3 -I eval/first500/score_hybrid.py RUN_DIR
Writes eval/first500/<run name>_hybrid_scores.md and .json.
"""
import collections, glob, json, os, random, sys

ROOT = '/home/surui-wsl/code/codex'
HERE = os.path.join(ROOT, 'eval', 'first500')
sys.path.insert(0, os.path.join(ROOT, 'eval', 'gold_workbook')); sys.path.insert(0, os.path.join(ROOT, 'eval', 'routing'))
import score_gold as sg  # noqa: E402
import routing as R  # noqa: E402
ev = sg.ev


def main():
    run = sys.argv[1].rstrip('/')
    answers = json.load(open(os.path.join(HERE, 'first500_answers.json'), encoding='utf-8'))
    inputs = {r['ID']: r for r in json.load(open(os.path.join(HERE, 'first500_mechanism_inputs.json'), encoding='utf-8'))}
    gold = {a['ID']: a['mapped_codes'] for a in answers}
    ids = [a['ID'] for a in answers]
    base = {}
    for f in glob.glob(os.path.join(run, 'baseline', 'batch_*', 'final.jsonl')):
        for line in open(f, encoding='utf-8'):
            if line.strip():
                r = json.loads(line)
                base[str(r['ID'])] = [x for x in r.get('mechanism_labels') or [] if x != 'not_stated']
    if any(i not in base for i in ids):
        sys.exit('baseline output missing for some records')
    kw = {i: sg.keyword(inputs[i]['Quote']) for i in ids}
    kc = {i: R.keyword_classes(inputs[i]['Quote']) for i in ids}
    route = {i: R.route_of(inputs[i]['Quote']) for i in ids}
    split = {i: s for s in ('dev', 'test', 'reserve') for i in R.read_split(s)}
    hybrid = {i: kc[i] if route[i] == 'A' else base[i] for i in ids}

    def pool_pick(i):
        if route[i] == 'A':
            return kc[i]
        if route[i] == 'B':
            inside = [x for x in base[i] if x in kc[i]]
            return inside + [x for x in kc[i] if x not in inside] if inside else kc[i]
        return base[i]
    pool = {i: pool_pick(i) for i in ids}

    systems = {'keyword rule': kw, 'baseline': base, 'hybrid': hybrid, 'hybrid, keyword pool': pool}
    ok = {n: {i: bool(P[i]) and P[i][0] in gold[i] for i in ids} for n, P in systems.items()}
    pairs = [('hybrid', 'baseline'), ('hybrid', 'keyword rule'), ('hybrid, keyword pool', 'hybrid')]

    clusters = collections.defaultdict(list)
    for i in ids:
        clusters[' '.join(inputs[i]['Quote'].split())].append(i)
    keys = sorted(clusters); rng = random.Random(0); draws = collections.defaultdict(list)
    for _ in range(2000):
        s = [i for k in rng.choices(keys, k=len(keys)) for i in clusters[k]]
        for n in systems:
            draws[n].append(100 * sum(ok[n][i] for i in s) / len(s))
        for a, b in pairs:
            draws[(a, b)].append(100 * sum(ok[a][i] - ok[b][i] for i in s) / len(s))
    ci = {k: (ev.percentile(d, .025), ev.percentile(d, .975)) for k, d in draws.items()}
    pct = lambda k, n: f'{k}/{n} ({100 * k / n:.1f}%)' if n else '–'

    md = ['# Keyword + baseline hybrid on the first 500 mechanism records\n',
          f'Baseline outputs from `{os.path.relpath(run, ROOT)}`; no new model calls. Right when the primary label is in the '
          'mapped curator codes. Quote-clustered 95% intervals.\n',
          ev.table(['System', 'Primary label right', '95% interval'],
                   [[n, pct(sum(ok[n].values()), len(ids)), f'[{ci[n][0]:.1f}, {ci[n][1]:.1f}]'] for n in systems]) + '\n',
          ev.table(['Paired difference', 'Points', '95% interval'],
                   [[f'{a} minus {b}', f'{100 * (sum(ok[a].values()) - sum(ok[b].values())) / len(ids):+.1f}',
                     f'[{ci[(a, b)][0]:+.1f}, {ci[(a, b)][1]:+.1f}]'] for a, b in pairs]) + '\n']
    for title, key, order in (('By split', split, ('dev', 'test', 'reserve')), ('By route', route, 'ABCD')):
        rows = []
        for v in order:
            x = [i for i in ids if key[i] == v]
            rows.append([v, len(x)] + [pct(sum(ok[n][i] for i in x), len(x)) for n in systems])
        md.append(f'## {title}\n'); md.append(ev.table(['Group', 'Records'] + list(systems), rows) + '\n')
    rows = []
    for c in (sg.HB, sg.HY, sg.EL, sg.CO, sg.ST, sg.CM, sg.AR):
        x = [i for i in ids if gold[i][0] == c]
        if x:
            rows.append([c, len(x)] + [pct(sum(ok[n][i] for i in x), len(x)) for n in systems])
    md.append('## By curator primary code\n'); md.append(ev.table(['Curator primary', 'Records'] + list(systems), rows) + '\n')
    a_ids = [i for i in ids if route[i] == 'A']
    flips = collections.Counter((ok['keyword rule'][i], ok['baseline'][i]) for i in a_ids)
    md.append('## One-keyword quotes: keyword rule against baseline\n')
    md.append(ev.table(['Keyword rule', 'Baseline', 'Records'],
                       [['right' if k else 'wrong', 'right' if b else 'wrong', n] for (k, b), n in sorted(flips.items(), reverse=True)]) + '\n')
    text = '\n'.join(md)
    stem = os.path.join(HERE, f'{os.path.basename(run)}_hybrid_scores')
    open(stem + '.md', 'w', encoding='utf-8').write(text)
    json.dump({'run': run, 'records': len(ids),
               'right': {n: [sum(ok[n].values()), len(ids)] for n in systems},
               'ci95': {(k if isinstance(k, str) else f'{k[0]} minus {k[1]}'): v for k, v in ci.items()},
               'per_record': {i: {n: systems[n][i] for n in systems} | {'gold': gold[i], 'route': route[i], 'split': split[i]} for i in ids}},
              open(stem + '.json', 'w', encoding='utf-8'), indent=1)
    print(text)


if __name__ == '__main__':
    main()
