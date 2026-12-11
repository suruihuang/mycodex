#!/usr/bin/env python3
"""Score the keyword rule on every input record against the curators' Mechanism column.

The keyword rule and the curator tag mapping are imported unchanged from
eval/gold_workbook/score_gold.py. Label precision follows tools/evaluate.py.

Accuracy views, as in eval/pipeline/mutmech.py:
  A      records with a curator mechanism: right when the first keyword label is in the curator set
  C      all scorable records: right as in A, or no keyword label where the curators mark none
Extra views, not in the runner:
  A-any  records with a curator mechanism: right when any keyword label is in the curator set
  C-nd   C without the curator-none records whose only none tag is 'not documented' or
         'no documentation' (a statement about the paper, not about the residue)

Intervals: quote-clustered bootstrap, 2,000 resamples, seed 0.
Test and reserve are reported as aggregates only (eval/testset/README.md); the
per-record table and the per-code tables cover dev only.

Usage: python3 -I eval/scripts/score_keyword_all.py [OUT_DIR]   (default eval/keyword_all)
"""
import collections, csv, datetime, hashlib, inspect, json, os, random, sys

ROOT = '/home/surui-wsl/code/codex'
sys.path.insert(0, os.path.join(ROOT, 'eval', 'gold_workbook'))
import score_gold as sg  # noqa: E402
ev = sg.ev

TESTSET = os.path.join(ROOT, 'eval', 'testset')
NOT_DOC = {'not documented', 'no documentation'}
N_BOOT, SEED = 2000, 0
# view -> (numerator, denominator) in the per-record counts of contributions()
RATES = {'A': ('a_ok', 'mech'), 'C': ('c_ok', 'scorable'), 'A_any': ('any_ok', 'mech'),
         'C_nd': ('cnd_ok', 'cnd'), 'no_keyword_on_mechanism': ('no_kw', 'mech'),
         'none_left_blank': ('blank', 'none'), 'label_precision': ('lab_ok', 'lab')}


def read_ids(name):
    return [x.strip() for x in open(os.path.join(TESTSET, name), encoding='utf-8') if x.strip()]


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def only_not_documented(g):
    return g['state'] == 'no_mechanism' and (set(g['tags']) & sg.NO_MECH) <= NOT_DOC


def contributions(g, M):
    """Per-record counts for every view; unscorable records contribute nothing."""
    c = collections.Counter()
    if g['state'] == 'unscorable':
        return c
    right = bool(M and M[0] in g['G']) if g['state'] == 'mechanism' else not M
    c['scorable'] += 1
    c['c_ok'] += right
    if not only_not_documented(g):
        c['cnd'] += 1
        c['cnd_ok'] += right
    if g['state'] == 'mechanism':
        c['mech'] += 1
        c['a_ok'] += right
        c['any_ok'] += bool(set(M) & set(g['G']))
        c['no_kw'] += not M
    else:
        c['none'] += 1
        c['blank'] += not M
    c['lab'] += len(set(M))
    c['lab_ok'] += len(set(M) & set(g['G']))
    return c


def summarize(contrib, gold, ids):
    total = collections.Counter()
    clusters = collections.defaultdict(collections.Counter)
    for i in ids:
        total.update(contrib[i])
        if gold[i]['state'] != 'unscorable':
            clusters[gold[i]['quote']].update(contrib[i])
    keys = sorted(clusters)
    rng = random.Random(SEED)
    draws = collections.defaultdict(list)
    for _ in range(N_BOOT):
        s = collections.Counter()
        for k in rng.choices(keys, k=len(keys)):
            s.update(clusters[k])
        for name, (num, den) in RATES.items():
            if s[den]:
                draws[name].append(s[num] / s[den])
    out = {'records': len(ids), 'scorable': total['scorable'], 'mechanism': total['mech'], 'none': total['none'],
           'unscorable': len(ids) - total['scorable'], 'scorable_quotes': len(keys), 'views': {}}
    for name, (num, den) in RATES.items():
        out['views'][name] = {'right': total[num], 'of': total[den],
                              'rate': total[num] / total[den] if total[den] else None,
                              'ci95': [ev.percentile(draws[name], .025), ev.percentile(draws[name], .975)]
                              if draws[name] else None}
    return out


def cell(v, ci=True):
    if not v['of']:
        return '–'
    s = f"{v['right']}/{v['of']} ({100 * v['rate']:.1f}%)"
    if ci and v['ci95']:
        s += f" [{100 * v['ci95'][0]:.1f}, {100 * v['ci95'][1]:.1f}]"
    return s


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'eval', 'keyword_all')
    os.makedirs(out_dir, exist_ok=True)
    gold, inp = sg.load_gold()
    kw = {i: sg.keyword(inp[i]['Quote']) for i in inp}
    contrib = {i: contributions(gold[i], kw[i]) for i in inp}

    split = {'dev': read_ids('dev_ids.txt'), 'test': read_ids('test_ids.txt'), 'reserve': read_ids('reserve_ids.txt')}
    joined = [i for ids in split.values() for i in ids]
    if len(joined) != len(set(joined)) or set(joined) != set(inp):
        sys.exit('dev, test and reserve do not partition the input records')
    split['all'] = list(inp)
    seen_pdbs = {gold[i]['pdb'] for i in split['dev']}
    check = {'test, PDB entry also in dev': [i for i in split['test'] if gold[i]['pdb'] in seen_pdbs],
             'test, PDB entry not in dev': [i for i in split['test'] if gold[i]['pdb'] not in seen_pdbs]}
    res = {name: summarize(contrib, gold, ids) for name, ids in split.items()}
    res_check = {name: summarize(contrib, gold, ids) for name, ids in check.items()}

    dev = split['dev']
    by_code = []
    for c, n in collections.Counter(c for i in dev for c in gold[i]['G']).most_common():
        recs = [i for i in dev if c in gold[i]['G']]
        by_code.append({'code': c, 'records': n, 'keyword_primary_is_code': sum(kw[i][:1] == [c] for i in recs),
                        'keyword_has_code': sum(c in kw[i] for i in recs), 'no_keyword': sum(not kw[i] for i in recs)})
    by_primary = []
    scorable_dev = [i for i in dev if gold[i]['state'] != 'unscorable']
    for c, n in collections.Counter(kw[i][0] for i in scorable_dev if kw[i]).most_common():
        recs = [i for i in scorable_dev if kw[i][:1] == [c]]
        by_primary.append({'keyword_primary': c, 'records': n, 'in_curator_set': sum(c in gold[i]['G'] for i in recs),
                           'curator_none': sum(gold[i]['state'] == 'no_mechanism' for i in recs)})

    manifest = json.load(open(os.path.join(TESTSET, 'manifest.json'), encoding='utf-8'))
    inputs = {'input_csv': (sg.INPUT, sha(sg.INPUT), manifest['input_csv_sha256']),
              'workbook': (sg.WORKBOOK, sha(sg.WORKBOOK), manifest['workbook_sha256'])}
    meta = {'date': datetime.date.today().isoformat(),
            'script_sha256': sha(os.path.abspath(__file__)),
            'score_gold_sha256': sha(sg.__file__),
            'inputs': {k: {'path': p, 'sha256': h, 'matches_testset_manifest': h == m} for k, (p, h, m) in inputs.items()},
            'bootstrap': {'resamples': N_BOOT, 'seed': SEED, 'cluster': 'normalized quote'}}

    md = ['# Keyword rule on all 1,133 records\n',
          f"Run {meta['date']} with `eval/scripts/score_keyword_all.py`. Keyword rule and curator tag mapping from "
          f"`eval/gold_workbook/score_gold.py` (SHA-256 `{meta['score_gold_sha256'][:12]}…`, unchanged). "
          'Inputs match the hashes in `eval/testset/manifest.json`: '
          + ', '.join(f"{k} {'yes' if v['matches_testset_manifest'] else 'NO'}" for k, v in meta['inputs'].items()) + '.\n',
          'The rule, verbatim:\n', '```python\n' + inspect.getsource(sg.keyword) + '```\n',
          '**A**: records with a curator mechanism, right when the first keyword label is in the curator set. '
          '**C**: all scorable records, right as in A, or no keyword label where the curators mark none. '
          'A and C are the views of `eval/pipeline/mutmech.py`. 95% intervals are quote-clustered bootstraps '
          f'({N_BOOT:,} resamples, seed {SEED}).\n',
          '## Accuracy by split\n']
    md.append(ev.table(['Split', 'Records', 'Scorable: mechanism + none', 'A [95% interval]', 'C [95% interval]'],
                       [[n, r['records'], f"{r['scorable']}: {r['mechanism']} + {r['none']}", cell(r['views']['A']),
                         cell(r['views']['C'])] for n, r in res.items()]) + '\n')
    md.append('## Where the misses are\n')
    md.append('**A-any**: records with a curator mechanism, right when any keyword label is in the curator set. '
              'Label precision counts every distinct keyword label on a scorable record; a label on a curator-none record counts as wrong.\n')
    md.append(ev.table(['Split', 'A-any', 'Curator mechanism, no keyword found', 'Curator none, no keyword found', 'Label precision'],
                       [[n, cell(r['views']['A_any'], ci=False), cell(r['views']['no_keyword_on_mechanism'], ci=False),
                         cell(r['views']['none_left_blank'], ci=False), cell(r['views']['label_precision'], ci=False)]
                        for n, r in res.items()]) + '\n')
    md.append('## Sensitivity: curator "not documented" left out of C\n')
    md.append('The gold mapping counts `[not documented]` as no mechanism, so a record with no keyword is scored right there. '
              '**C-nd** drops curator-none records whose only none tag is `not documented` or `no documentation`.\n')
    md.append(ev.table(['Split', 'Records dropped', 'C', 'C-nd [95% interval]'],
                       [[n, r['views']['C']['of'] - r['views']['C_nd']['of'], cell(r['views']['C'], ci=False), cell(r['views']['C_nd'])]
                        for n, r in res.items()]) + '\n')
    md.append('## Test records that share a PDB entry with dev\n')
    md.append('Reported separately as `eval/testset/README.md` asks.\n')
    md.append(ev.table(['Subset', 'Records', 'Scorable: mechanism + none', 'A', 'C'],
                       [[n, r['records'], f"{r['scorable']}: {r['mechanism']} + {r['none']}", cell(r['views']['A'], ci=False),
                         cell(r['views']['C'], ci=False)] for n, r in res_check.items()]) + '\n')
    md.append('## Dev only: by curator code\n')
    md.append('A record with several curator codes counts once under each.\n')
    md.append(ev.table(['Curator code', 'Records', 'Keyword primary is this code', 'Keyword has this code', 'No keyword'],
                       [[r['code'], r['records'], r['keyword_primary_is_code'], r['keyword_has_code'], r['no_keyword']] for r in by_code]) + '\n')
    md.append('## Dev only: by keyword primary label\n')
    md.append(ev.table(['Keyword primary', 'Scorable records', 'In curator set', 'Curator none'],
                       [[r['keyword_primary'], r['records'], r['in_curator_set'], r['curator_none']] for r in by_primary]) + '\n')
    md.append('## Notes\n')
    md.append('- The keyword rule has not changed since 2026-10-21, before the test split was frozen on 2026-10-27, '
              'so this is its one test score under `eval/testset/README.md`.\n'
              '- Reserve is scored here for this fixed rule only. It stays unused for any method that is still changing.\n'
              '- Test and reserve are aggregates only. `dev_per_record.csv` covers dev; no record-level file is written for test or reserve.\n')
    text = '\n'.join(md)
    open(os.path.join(out_dir, 'results.md'), 'w', encoding='utf-8').write(text)
    json.dump({'meta': meta, 'splits': res, 'test_pdb_check': res_check, 'dev_by_curator_code': by_code,
               'dev_by_keyword_primary': by_primary}, open(os.path.join(out_dir, 'results.json'), 'w', encoding='utf-8'), indent=1)
    with open(os.path.join(out_dir, 'dev_per_record.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['ID', 'gold_state', 'gold_codes', 'curator_tags', 'keyword_labels', 'A_right', 'C_right',
                    'any_label_in_gold', 'only_not_documented'])
        for i in sorted(dev, key=int):
            g, M = gold[i], kw[i]
            mech = g['state'] == 'mechanism'
            w.writerow([i, g['state'], ';'.join(g['G']), ';'.join(g['tags']), ';'.join(M),
                        int(bool(M and M[0] in g['G'])) if mech else '',
                        int(bool(M and M[0] in g['G']) if mech else not M) if g['state'] != 'unscorable' else '',
                        int(bool(set(M) & set(g['G']))) if mech else '', int(only_not_documented(g))])
    print(text)


if __name__ == '__main__':
    main()
