#!/usr/bin/env python3
"""Routing v0 and v1 on the first 500 mechanism records, from existing outputs (no model calls).

LLM labels: the single-agent baseline run given on the command line. Structure contacts: routing.Structure on
the routes that use them. SKEMPI: eval/skempi/mutmech_skempi.csv. Routing code is imported unchanged from
eval/routing. Scored as in score_first500.py: right when the primary label is in mapped_codes, so an empty
label is wrong on every record here; quote-clustered bootstrap, 2,000 resamples, seed 0, paired differences on
the same resamples.

Usage: python3 -I eval/first500/score_routing_first500.py RUN_DIR
Writes eval/first500/<run name>_routing_scores.md and .json.
"""
import collections, json, os, random, sys

ROOT = '/home/surui-wsl/code/codex'
HERE = os.path.join(ROOT, 'eval', 'first500')
sys.path.insert(0, os.path.join(ROOT, 'eval', 'gold_workbook')); sys.path.insert(0, os.path.join(ROOT, 'eval', 'routing'))
import score_gold as sg  # noqa: E402
import routing as v0  # noqa: E402
import routing_v1 as v1  # noqa: E402
ev = sg.ev
GROUP = {'A': 'one keyword', 'B': 'several keywords', 'C': 'cue word only', 'D-table': 'no cue, atom table',
         'D-empty': 'no cue, plain text'}


def main():
    run = sys.argv[1].rstrip('/')
    answers = json.load(open(os.path.join(HERE, 'first500_answers.json'), encoding='utf-8'))
    inp = {r['ID']: r for r in json.load(open(os.path.join(HERE, 'first500_mechanism_inputs.json'), encoding='utf-8'))}
    gold = {a['ID']: a['mapped_codes'] for a in answers}
    ids = [a['ID'] for a in answers]
    v0.check_patterns(inp)
    llm = v0.read_llm(run)
    if any(i not in llm for i in ids):
        sys.exit('baseline output missing for some records')
    sk = v1.load_skempi()
    st = v0.Structure()
    S = {i: (st.contacts(inp[i]) if v0.route_of(inp[i]['Quote']) in 'BCD' else None) for i in ids}
    sub = {i: v1.subroute(inp[i]['Quote']) for i in ids}
    split = {i: s for s in ('dev', 'test', 'reserve') for i in v0.read_split(s)}

    r0 = {i: v0.assemble(inp[i], llm[i], S[i], 'structure') for i in ids}
    r1 = {i: v1.assemble(inp[i], llm[i], S[i], sk.get(i), 1.0) for i in ids}
    kc = {i: v0.keyword_classes(inp[i]['Quote']) for i in ids}
    systems = {
        'keyword rule': {i: sg.keyword(inp[i]['Quote']) for i in ids},
        'baseline': llm,
        'hybrid': {i: kc[i] if sub[i] == 'A' else llm[i] for i in ids},
        'routing v0': {i: r0[i]['labels'] for i in ids},
        'routing v1': {i: r1[i]['labels'] for i in ids},
        'routing v0, no-cue by LLM': {i: v0.assemble(inp[i], llm[i], S[i], 'llm')['labels'] for i in ids},
    }
    ok = {n: {i: bool(P[i]) and P[i][0] in gold[i] for i in ids} for n, P in systems.items()}
    pairs = [('routing v0', 'baseline'), ('routing v0', 'hybrid'), ('routing v1', 'routing v0'),
             ('routing v0, no-cue by LLM', 'routing v0')]

    clusters = collections.defaultdict(list)
    for i in ids:
        clusters[' '.join(inp[i]['Quote'].split())].append(i)
    keys = sorted(clusters); rng = random.Random(0); draws = collections.defaultdict(list)
    for _ in range(2000):
        s = [i for k in rng.choices(keys, k=len(keys)) for i in clusters[k]]
        for n in systems:
            draws[n].append(100 * sum(ok[n][i] for i in s) / len(s))
        for a, b in pairs:
            draws[(a, b)].append(100 * sum(ok[a][i] - ok[b][i] for i in s) / len(s))
    ci = {k: (ev.percentile(d, .025), ev.percentile(d, .975)) for k, d in draws.items()}
    pct = lambda k, n: f'{k}/{n} ({100 * k / n:.1f}%)' if n else '–'

    md = ['# Routing on the first 500 mechanism records\n',
          f'LLM labels from `{os.path.relpath(run, ROOT)}` (single-agent baseline); no new model calls. Structure contacts '
          f'verified for {sum(1 for i in ids if S[i] is not None)} of {sum(1 for i in ids if sub[i] != "A")} records outside the '
          f'one-keyword group; SKEMPI ddG for {sum(1 for i in ids if sk.get(i) is not None)} of 500. Right when the primary label '
          'is in the mapped curator codes; an empty label is wrong. Quote-clustered 95% intervals.\n',
          ev.table(['System', 'Primary label right', '95% interval', 'Empty labels'],
                   [[n, pct(sum(ok[n].values()), len(ids)), f'[{ci[n][0]:.1f}, {ci[n][1]:.1f}]',
                     sum(1 for i in ids if not systems[n][i])] for n in systems]) + '\n',
          ev.table(['Paired difference', 'Points', '95% interval'],
                   [[f'{a} minus {b}', f'{100 * (sum(ok[a].values()) - sum(ok[b].values())) / len(ids):+.1f}',
                     f'[{ci[(a, b)][0]:+.1f}, {ci[(a, b)][1]:+.1f}]'] for a, b in pairs]) + '\n']
    show = ['keyword rule', 'baseline', 'hybrid', 'routing v0', 'routing v1']
    for title, key, order in (('By quote group', sub, list(GROUP)), ('By split', split, ['dev', 'test', 'reserve'])):
        rows = []
        for v in order:
            x = [i for i in ids if key[i] == v]
            rows.append([GROUP.get(v, v), len(x)] + [pct(sum(ok[n][i] for i in x), len(x)) for n in show])
        md.append(f'## {title}\n'); md.append(ev.table(['Group', 'Records'] + show, rows) + '\n')
    rows = []
    for c in (sg.HB, sg.HY, sg.EL, sg.CO, sg.ST, sg.CM, sg.AR):
        x = [i for i in ids if gold[i][0] == c]
        if x:
            rows.append([c, len(x)] + [pct(sum(ok[n][i] for i in x), len(x)) for n in show])
    md.append('## By curator primary code\n'); md.append(ev.table(['Curator primary', 'Records'] + show, rows) + '\n')
    md.append('## How routing v1 decided\n')
    how = collections.Counter((GROUP[sub[i]], r1[i]['evidence'], next((f for f in r1[i]['flags'] if f.startswith(('primary_by', 'skempi', 'no_skempi'))), '')) for i in ids)
    md.append(ev.table(['Group', 'Evidence', 'Decided by', 'Records', 'Right'],
                       [[g, e, f, n, sum(1 for i in ids if (GROUP[sub[i]], r1[i]['evidence'], next((x for x in r1[i]['flags'] if x.startswith(('primary_by', 'skempi', 'no_skempi'))), '')) == (g, e, f) and ok['routing v1'][i])]
                        for (g, e, f), n in sorted(how.items())]) + '\n')
    flags = collections.Counter(f for i in ids for f in r1[i]['flags'])
    md.append('Flags on routing v1 records: ' + ', '.join(f'{f} {n}' for f, n in flags.most_common()) + '.\n')
    text = '\n'.join(md)
    stem = os.path.join(HERE, f'{os.path.basename(run)}_routing_scores')
    open(stem + '.md', 'w', encoding='utf-8').write(text)
    json.dump({'run': run, 'records': len(ids), 'right': {n: [sum(ok[n].values()), len(ids)] for n in systems},
               'ci95': {(k if isinstance(k, str) else f'{k[0]} minus {k[1]}'): v for k, v in ci.items()},
               'per_record': {i: {'gold': gold[i], 'group': sub[i], 'split': split[i], 'structure': sorted(S[i]) if S[i] is not None else None,
                                  'ddg': sk.get(i), 'routing_v0': r0[i], 'routing_v1': r1[i], 'baseline': llm[i]} for i in ids}},
              open(stem + '.json', 'w', encoding='utf-8'), indent=1)
    print(text)


if __name__ == '__main__':
    main()
