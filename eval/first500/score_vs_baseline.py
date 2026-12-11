#!/usr/bin/env python3
"""Compare one pipeline method with the single-agent baseline on the first 500 mechanism records.

Scored only on the records the method has finished, so a run stopped part way can be compared. Systems:
the method; the baseline (eval/pipeline/runs/first500_baseline); the keyword rule; the hybrid and the routing
variant "no-cue by LLM" built from the baseline, as in score_hybrid.py and score_routing_first500.py; and the
same two built from the method's labels instead of the baseline's. Right when the primary label is in
mapped_codes; quote-clustered bootstrap, 2,000 resamples, seed 0, paired differences on the same resamples.

Usage: python3 -I eval/first500/score_vs_baseline.py RUN_DIR METHOD
Writes eval/first500/<run name>_<method>_vs_baseline.md and .json.
"""
import collections, glob, json, os, random, sys

ROOT = '/home/surui-wsl/code/codex'
HERE = os.path.join(ROOT, 'eval', 'first500')
BASE_RUN = os.path.join(ROOT, 'eval', 'pipeline', 'runs', 'first500_baseline')
sys.path.insert(0, os.path.join(ROOT, 'eval', 'gold_workbook')); sys.path.insert(0, os.path.join(ROOT, 'eval', 'routing'))
import score_gold as sg  # noqa: E402
import routing as v0  # noqa: E402
ev = sg.ev
GROUP = {'A': 'one keyword', 'B': 'several keywords', 'C': 'cue word only', 'D': 'no hint'}


def read(run, method):
    out = {}
    for f in glob.glob(os.path.join(run, method, 'batch_*', 'final.jsonl')):
        for line in open(f, encoding='utf-8'):
            if line.strip():
                r = json.loads(line)
                if 'record_class' in r:  # statement rules: mechanism, else context, else inferred labels
                    out[str(r['ID'])] = r.get('mechanism_labels') or r.get('context_labels') or r.get('inferred_labels') or []
                else:
                    out[str(r['ID'])] = [x for x in r.get('mechanism_labels') or [] if x != 'not_stated']
    return out


def main():
    run, method = sys.argv[1].rstrip('/'), sys.argv[2]
    answers = json.load(open(os.path.join(HERE, 'first500_answers.json'), encoding='utf-8'))
    inp = {r['ID']: r for r in json.load(open(os.path.join(HERE, 'first500_mechanism_inputs.json'), encoding='utf-8'))}
    gold = {a['ID']: a['mapped_codes'] for a in answers}
    pred, base = read(run, method), read(BASE_RUN, 'baseline')
    ids = [a['ID'] for a in answers if a['ID'] in pred]
    if any(i not in base for i in ids):
        sys.exit('baseline output missing for some records')
    route = {i: v0.route_of(inp[i]['Quote']) for i in ids}
    kc = {i: v0.keyword_classes(inp[i]['Quote']) for i in ids}
    st = v0.Structure()
    S = {i: (st.contacts(inp[i]) if route[i] in 'BCD' else None) for i in ids}
    systems = {
        method: pred,
        'baseline': base,
        'keyword rule': {i: sg.keyword(inp[i]['Quote']) for i in ids},
        'hybrid (baseline)': {i: kc[i] if route[i] == 'A' else base[i] for i in ids},
        f'hybrid ({method})': {i: kc[i] if route[i] == 'A' else pred[i] for i in ids},
        'routing no-cue by LLM (baseline)': {i: v0.assemble(inp[i], base[i], S[i], 'llm')['labels'] for i in ids},
        f'routing no-cue by LLM ({method})': {i: v0.assemble(inp[i], pred[i], S[i], 'llm')['labels'] for i in ids},
    }
    ok = {n: {i: bool(P[i]) and P[i][0] in gold[i] for i in ids} for n, P in systems.items()}
    pairs = [(method, 'baseline'), (method, 'keyword rule'), (f'hybrid ({method})', 'hybrid (baseline)'),
             (f'routing no-cue by LLM ({method})', 'routing no-cue by LLM (baseline)'),
             (f'routing no-cue by LLM ({method})', method)]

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

    md = [f'# {method} against the baseline on the first 500 mechanism records\n',
          f'Run `{os.path.relpath(run, ROOT)}`: {len(ids)} of 500 records finished; every system is scored on these '
          f'{len(ids)}. Right when the primary label is in the mapped curator codes. Quote-clustered 95% intervals.\n',
          ev.table(['System', 'Primary label right', '95% interval', 'Empty labels'],
                   [[n, pct(sum(ok[n].values()), len(ids)), f'[{ci[n][0]:.1f}, {ci[n][1]:.1f}]',
                     sum(1 for i in ids if not systems[n][i])] for n in systems]) + '\n',
          ev.table(['Paired difference', 'Points', '95% interval'],
                   [[f'{a} minus {b}', f'{100 * (sum(ok[a].values()) - sum(ok[b].values())) / len(ids):+.1f}',
                     f'[{ci[(a, b)][0]:+.1f}, {ci[(a, b)][1]:+.1f}]'] for a, b in pairs]) + '\n']
    flips = collections.Counter((ok[method][i], ok['baseline'][i]) for i in ids)
    md.append(f'## {method} against baseline, record by record\n')
    md.append(ev.table([method, 'baseline', 'Records'], [['right' if a else 'wrong', 'right' if b else 'wrong', n]
                                                         for (a, b), n in sorted(flips.items(), reverse=True)]) + '\n')
    show = [method, 'baseline', 'keyword rule', f'hybrid ({method})', f'routing no-cue by LLM ({method})']
    rows = []
    for g in 'ABCD':
        x = [i for i in ids if route[i] == g]
        rows.append([GROUP[g], len(x)] + [pct(sum(ok[n][i] for i in x), len(x)) for n in show])
    md.append('## By quote group\n'); md.append(ev.table(['Group', 'Records'] + show, rows) + '\n')
    rows = []
    for c in (sg.HB, sg.HY, sg.EL, sg.CO, sg.ST, sg.CM, sg.AR):
        x = [i for i in ids if gold[i][0] == c]
        if x:
            rows.append([c, len(x)] + [pct(sum(ok[n][i] for i in x), len(x)) for n in show[:3]]
                        + [sum(1 for i in ids if pred[i] and pred[i][0] == c), sum(1 for i in ids if base[i] and base[i][0] == c)])
    md.append('## By curator primary code\n')
    md.append(ev.table(['Curator primary', 'Records'] + show[:3] + [f'{method} gives it as primary', 'baseline gives it as primary'], rows) + '\n')
    for n in (method, 'baseline'):
        conf = collections.Counter((systems[n][i][0] if systems[n][i] else '(empty)', '+'.join(gold[i])) for i in ids if not ok[n][i])
        md.append(f'## {n} errors: its primary label against the curator codes\n')
        md.append(ev.table([f'{n} primary', 'Curator codes', 'Records'], [[a, b, k] for (a, b), k in conf.most_common(12)]) + '\n')
    text = '\n'.join(md)
    stem = os.path.join(HERE, f'{os.path.basename(run)}_{method}_vs_baseline')
    open(stem + '.md', 'w', encoding='utf-8').write(text)
    json.dump({'run': run, 'method': method, 'records': len(ids), 'right': {n: [sum(ok[n].values()), len(ids)] for n in systems},
               'ci95': {(k if isinstance(k, str) else f'{k[0]} minus {k[1]}'): v for k, v in ci.items()},
               'per_record': {i: {n: systems[n][i] for n in systems} | {'gold': gold[i], 'route': route[i]} for i in ids}},
              open(stem + '.json', 'w', encoding='utf-8'), indent=1)
    print(text)


if __name__ == '__main__':
    main()
