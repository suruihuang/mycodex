#!/usr/bin/env python3
"""Statement-rules run on the first 500 mechanism records: quote and record structure, and agreement with the curators.

Works on a run stopped part way: every number is on the records the stmt method has finished. Compared on the same
records with the single-agent baseline (eval/pipeline/runs/first500_baseline), the v4 extractor
(eval/pipeline/runs/first500_v4_extract, v4-norev) and the keyword rule. The stmt label used for agreement is
mechanism_labels, else context_labels, else inferred_labels, as in mutmech.labels(). Right when the primary label is
in mapped_codes; quote-clustered bootstrap, 2,000 resamples, seed 0, paired differences on the same resamples.

Usage: python3 -I eval/first500/score_stmt.py [RUN_DIR]   (default eval/pipeline/runs/first500_stmt)
Writes eval/first500/<run name>_scores.md and .json.
"""
import collections, glob, json, os, random, sys

ROOT = '/home/surui-wsl/code/codex'
HERE = os.path.join(ROOT, 'eval', 'first500')
RUNS = os.path.join(ROOT, 'eval', 'pipeline', 'runs')
sys.path.insert(0, os.path.join(ROOT, 'eval', 'gold_workbook'))
import score_gold as sg  # noqa: E402
ev = sg.ev


def read(run, method):
    out = {}
    for f in glob.glob(os.path.join(run, method, 'batch_*', 'final.jsonl')):
        for line in open(f, encoding='utf-8'):
            if line.strip():
                r = json.loads(line)
                out[str(r['ID'])] = r
    return out


def lab(r):
    if 'record_class' in r:
        return r.get('mechanism_labels') or r.get('context_labels') or r.get('inferred_labels') or []
    return [x for x in r.get('mechanism_labels') or [] if x != 'not_stated']


def source(r):
    return 'mechanism_labels' if r['mechanism_labels'] else 'context_labels' if r['context_labels'] else 'inferred_labels'


def size(n):
    return '1 statement' if n == 1 else '2-3 statements' if n <= 3 else '4-6 statements' if n <= 6 else '7+ statements'


def main():
    run = (sys.argv[1] if len(sys.argv) > 1 else os.path.join(RUNS, 'first500_stmt')).rstrip('/')
    answers = json.load(open(os.path.join(HERE, 'first500_answers.json'), encoding='utf-8'))
    inp = {r['ID']: r for r in json.load(open(os.path.join(HERE, 'first500_mechanism_inputs.json'), encoding='utf-8'))}
    gold = {a['ID']: a['mapped_codes'] for a in answers}
    st = read(run, 'stmt')
    ids = [a['ID'] for a in answers if a['ID'] in st]
    base = read(os.path.join(RUNS, 'first500_baseline'), 'baseline')
    v4 = read(os.path.join(RUNS, 'first500_v4_extract'), 'v4-norev')
    systems = {'stmt': {i: lab(st[i]) for i in ids}, 'baseline': {i: lab(base[i]) for i in ids},
               'v4 extractor': {i: lab(v4[i]) for i in ids}, 'keyword rule': {i: sg.keyword(inp[i]['Quote']) for i in ids}}
    ok = {n: {i: bool(P[i]) and P[i][0] in gold[i] for i in ids} for n, P in systems.items()}
    anyok = {n: {i: bool(set(P[i]) & set(gold[i])) for i in ids} for n, P in systems.items()}
    pairs = [('stmt', 'baseline'), ('stmt', 'v4 extractor'), ('stmt', 'keyword rule')]
    quote = {i: ' '.join(inp[i]['Quote'].split()) for i in ids}
    mut = {i: (inp[i]['PDB'], inp[i]['Mutation DECODED'].split()[0]) for i in answers and ids}
    by_mut = collections.defaultdict(set)
    for a in answers:
        by_mut[(inp[a['ID']]['PDB'], inp[a['ID']]['Mutation DECODED'].split()[0])].add(a['mapped_codes'][0])
    conflict = {i: len(by_mut[mut[i]]) > 1 for i in ids}

    clusters = collections.defaultdict(list)
    for i in ids:
        clusters[quote[i]].append(i)
    keys = sorted(clusters); rng = random.Random(0); draws = collections.defaultdict(list)
    for _ in range(2000):
        s = [i for k in rng.choices(keys, k=len(keys)) for i in clusters[k]]
        for n in systems:
            draws[n].append(100 * sum(ok[n][i] for i in s) / len(s))
        for a, b in pairs:
            draws[(a, b)].append(100 * sum(ok[a][i] - ok[b][i] for i in s) / len(s))
    ci = {k: (ev.percentile(d, .025), ev.percentile(d, .975)) for k, d in draws.items()}
    pct = lambda k, n: f'{k}/{n} ({100 * k / n:.1f}%)' if n else '–'
    right = lambda n, x: pct(sum(ok[n][i] for i in x), len(x))

    # quote layer: one entry per distinct quote, from its first record
    qst = {q: st[v[0]]['statements'] for q, v in clusters.items()}
    sizes = {q: size(len(s)) for q, s in qst.items()}
    order = ['1 statement', '2-3 statements', '4-6 statements', '7+ statements']
    md = ['# Statement rules on the first 500 mechanism records\n',
          f'Run `{os.path.relpath(run, ROOT)}`: {len(ids)} of 500 records finished, {len(clusters)} distinct quotes. Every '
          f'number is on these {len(ids)} records. Agreement: right when the primary label is in the mapped curator codes. '
          'Quote-clustered 95% intervals.\n',
          '## Quote layer\n',
          ev.table(['Statements in the quote', 'Quotes', 'Records'],
                   [[z, sum(1 for q in qst if sizes[q] == z), sum(1 for i in ids if sizes[quote[i]] == z)] for z in order]) + '\n']
    S = [s for q in qst.values() for s in q]
    for title, f in (('Statement kind', 'kind'), ('Interaction source', 'interaction_source'), ('Effect', 'effect'), ('Certainty', 'certainty')):
        c = collections.Counter(s[f] for s in S)
        md.append(ev.table([title, 'Statements'], [[k, n] for k, n in c.most_common()]) + '\n')
    md.append(f'{len(S)} statements in all; {sum(1 for s in S if s["interactions"])} name or imply an interaction.\n')

    md.append('## Record layer\n')
    L = [(i, l) for i in ids for l in st[i]['links']]
    for title, f in (('Relation to the substitution', 'relation'), ('After the substitution', 'after_substitution'), ('Statement class', 'class')):
        c = collections.Counter(l[f] for _, l in L)
        md.append(ev.table([title, 'Record-statement pairs'], [[k, n] for k, n in c.most_common()]) + '\n')
    rc_order = ['causal', 'proposed_causal', 'relationship_only', 'no_mechanism_statement']
    rows = []
    for z in order:
        x = [i for i in ids if sizes[quote[i]] == z]
        rows.append([z, len(x)] + [sum(1 for i in x if st[i]['record_class'] == c) for c in rc_order])
    md.append('### Record class by quote size\n')
    md.append(ev.table(['Quote', 'Records'] + rc_order, rows + [['all', len(ids)] + [sum(1 for i in ids if st[i]['record_class'] == c) for c in rc_order]]) + '\n')

    md.append('## Agreement with the curators\n')
    md.append(ev.table(['System', 'Primary label right', '95% interval', 'Any label in the curator set'],
                       [[n, right(n, ids), f'[{ci[n][0]:.1f}, {ci[n][1]:.1f}]', pct(sum(anyok[n].values()), len(ids))] for n in systems]) + '\n')
    md.append(ev.table(['Paired difference', 'Points', '95% interval'],
                       [[f'{a} minus {b}', f'{100 * (sum(ok[a].values()) - sum(ok[b].values())) / len(ids):+.1f}',
                         f'[{ci[(a, b)][0]:+.1f}, {ci[(a, b)][1]:+.1f}]'] for a, b in pairs]) + '\n')
    groups = [('Record class', lambda i: st[i]['record_class'], rc_order),
              ('Label used', lambda i: source(st[i]), ['mechanism_labels', 'context_labels', 'inferred_labels']),
              ('Quote size', lambda i: sizes[quote[i]], order),
              ('Same mutation, other curator primary elsewhere', lambda i: 'yes' if conflict[i] else 'no', ['yes', 'no'])]
    for title, key, vals in groups:
        rows = []
        for v in vals:
            x = [i for i in ids if key(i) == v]
            if x:
                rows.append([v, len(x)] + [right(n, x) for n in systems])
        md.append(f'### By {title.lower()}\n'); md.append(ev.table([title, 'Records'] + list(systems), rows) + '\n')
    rows = []
    for c in (sg.HB, sg.HY, sg.EL, sg.CO, sg.ST, sg.CM, sg.AR):
        x = [i for i in ids if gold[i][0] == c]
        if x:
            rows.append([c, len(x)] + [right(n, x) for n in systems] + [sum(1 for i in ids if systems['stmt'][i][:1] == [c])])
    md.append('### By curator primary code\n'); md.append(ev.table(['Curator primary', 'Records'] + list(systems) + ['stmt gives it as primary'], rows) + '\n')
    conf = collections.Counter((systems['stmt'][i][0] if systems['stmt'][i] else '(empty)', '+'.join(gold[i]), st[i]['record_class']) for i in ids if not ok['stmt'][i])
    md.append('## stmt errors\n')
    md.append(ev.table(['stmt primary', 'Curator codes', 'Record class', 'Records'], [[a, b, c, k] for (a, b, c), k in conf.most_common(15)]) + '\n')

    text = '\n'.join(md)
    stem = os.path.join(HERE, f'{os.path.basename(run)}_scores')
    open(stem + '.md', 'w', encoding='utf-8').write(text)
    json.dump({'run': run, 'records': len(ids), 'right': {n: [sum(ok[n].values()), len(ids)] for n in systems},
               'ci95': {(k if isinstance(k, str) else f'{k[0]} minus {k[1]}'): v for k, v in ci.items()},
               'per_record': {i: {'gold': gold[i], 'record_class': st[i]['record_class'], 'statements': len(st[i]['statements']),
                                  'label_used': source(st[i]), **{n: systems[n][i] for n in systems}} for i in ids}},
              open(stem + '.json', 'w', encoding='utf-8'), indent=1)
    print(text)


if __name__ == '__main__':
    main()
