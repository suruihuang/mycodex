#!/usr/bin/env python3
"""Score an LLM pipeline run on the first 500 mechanism records (eval/first500) against first500_answers.json.

View A only: every record has a curator mechanism, and a record is right when the method's primary label is in
mapped_codes. The keyword rule is scored on the same records as a reference. Intervals: quote-clustered
bootstrap, 2,000 resamples, seed 0.

Usage: python3 -I eval/first500/score_first500.py RUN_DIR [METHOD]   (METHOD defaults to baseline)
Writes eval/first500/<run name>_<method>_scores.md and .json.
"""
import collections, glob, hashlib, json, os, random, sys

ROOT = '/home/surui-wsl/code/codex'
HERE = os.path.join(ROOT, 'eval', 'first500')
sys.path.insert(0, os.path.join(ROOT, 'eval', 'gold_workbook')); sys.path.insert(0, os.path.join(ROOT, 'eval', 'routing'))
import score_gold as sg  # noqa: E402
import routing as R  # noqa: E402
ev = sg.ev
ZH = {sg.EL: 'electrostatic', sg.HB: 'hydrogen_bonding', sg.HY: 'hydrophobic', sg.AR: 'aromatic', sg.ST: 'steric',
      sg.CO: 'conformational', sg.CM: 'covalent_or_metal', sg.OT: 'other'}


def main():
    run = sys.argv[1].rstrip('/')
    method = sys.argv[2] if len(sys.argv) > 2 else 'baseline'
    answers = json.load(open(os.path.join(HERE, 'first500_answers.json'), encoding='utf-8'))
    inputs = {r['ID']: r for r in json.load(open(os.path.join(HERE, 'first500_mechanism_inputs.json'), encoding='utf-8'))}
    gold = {a['ID']: a['mapped_codes'] for a in answers}
    ids = [a['ID'] for a in answers]
    pred = {}
    for f in glob.glob(os.path.join(run, method, 'batch_*', 'final.jsonl')):
        for line in open(f, encoding='utf-8'):
            if line.strip():
                r = json.loads(line)
                pred[str(r['ID'])] = [x for x in r.get('mechanism_labels') or [] if x != 'not_stated']
    missing = [i for i in ids if i not in pred]
    kw = {i: sg.keyword(inputs[i]['Quote']) for i in ids}
    split = {i: s for s in ('dev', 'test', 'reserve') for i in R.read_split(s)}
    route = {i: R.route_of(inputs[i]['Quote']) for i in ids}
    quote = {i: ' '.join(inputs[i]['Quote'].split()) for i in ids}
    hit = lambda P, i: bool(P.get(i)) and P[i][0] in gold[i]
    anyhit = lambda P, i: bool(set(P.get(i) or []) & set(gold[i]))
    ok = {'method': {i: hit(pred, i) for i in ids}, 'keyword': {i: hit(kw, i) for i in ids}}

    clusters = collections.defaultdict(list)
    for i in ids:
        clusters[quote[i]].append(i)
    keys = sorted(clusters); rng = random.Random(0); draws = collections.defaultdict(list)
    for _ in range(2000):
        s = [i for k in rng.choices(keys, k=len(keys)) for i in clusters[k]]
        for n in ok:
            draws[n].append(sum(ok[n][i] for i in s) / len(s))
        draws['diff'].append(100 * sum(ok['method'][i] - ok['keyword'][i] for i in s) / len(s))
    ci = {n: (ev.percentile(d, .025), ev.percentile(d, .975)) for n, d in draws.items()}
    pct = lambda k, n: f'{k}/{n} ({100 * k / n:.1f}%)' if n else '–'
    md = [f'# {method} on the first 500 mechanism records\n',
          f'Run `{os.path.relpath(run, ROOT)}`, {len(pred)} records labelled, {len(missing)} missing. Answers: '
          f'`eval/first500/first500_answers.json` (SHA-256 {hashlib.sha256(open(os.path.join(HERE, "first500_answers.json"), "rb").read()).hexdigest()[:12]}…). '
          'View A: right when the primary label is in the mapped curator codes. Quote-clustered 95% intervals.\n',
          ev.table(['System', 'Primary label right', '95% interval', 'Any label in the curator set'],
                   [[method, pct(sum(ok['method'].values()), len(ids)), f"[{100 * ci['method'][0]:.1f}, {100 * ci['method'][1]:.1f}]", pct(sum(anyhit(pred, i) for i in ids), len(ids))],
                    ['keyword rule', pct(sum(ok['keyword'].values()), len(ids)), f"[{100 * ci['keyword'][0]:.1f}, {100 * ci['keyword'][1]:.1f}]", pct(sum(anyhit(kw, i) for i in ids), len(ids))]]) + '\n',
          f"Paired difference, {method} minus keyword rule: {100 * (sum(ok['method'].values()) - sum(ok['keyword'].values())) / len(ids):+.1f} points "
          f"[{ci['diff'][0]:+.1f}, {ci['diff'][1]:+.1f}].\n"]
    for title, key, order in (('By route', route, 'ABCD'), ('By split', split, ('dev', 'test', 'reserve'))):
        rows = []
        for v in order:
            x = [i for i in ids if key[i] == v]
            rows.append([v, len(x), pct(sum(ok['method'][i] for i in x), len(x)), pct(sum(ok['keyword'][i] for i in x), len(x))])
        md.append(f'## {title}\n'); md.append(ev.table(['Group', 'Records', method, 'keyword rule'], rows) + '\n')
    rows = []
    for c in (sg.HB, sg.HY, sg.EL, sg.CO, sg.ST, sg.CM, sg.AR):
        x = [i for i in ids if gold[i][0] == c]
        if x:
            rows.append([c, len(x), pct(sum(ok['method'][i] for i in x), len(x)), pct(sum(ok['keyword'][i] for i in x), len(x)),
                         sum(1 for i in ids if pred.get(i) and pred[i][0] == c)])
    md.append('## By curator primary code\n'); md.append(ev.table(['Curator primary', 'Records', method, 'keyword rule', f'{method} gives it as primary'], rows) + '\n')
    conf = collections.Counter((pred[i][0], '+'.join(gold[i])) for i in ids if pred.get(i) and not ok['method'][i])
    md.append(f'## {method} errors: its primary label against the curator codes\n')
    md.append(ev.table([f'{method} primary', 'Curator codes', 'Records'], [[a, b, n] for (a, b), n in conf.most_common(15)]) + '\n')
    text = '\n'.join(md)
    stem = os.path.join(HERE, f'{os.path.basename(run)}_{method}_scores')
    open(stem + '.md', 'w', encoding='utf-8').write(text)
    json.dump({'run': run, 'method': method, 'records': len(ids), 'labelled': len(pred), 'missing': missing,
               'view_A': {'method': [sum(ok['method'].values()), len(ids)], 'keyword': [sum(ok['keyword'].values()), len(ids)]},
               'ci95': ci, 'per_record': {i: {'pred': pred.get(i), 'gold': gold[i], 'right': ok['method'][i], 'route': route[i], 'split': split[i]} for i in ids}},
              open(stem + '.json', 'w', encoding='utf-8'), indent=1)
    print(text)


if __name__ == '__main__':
    main()
