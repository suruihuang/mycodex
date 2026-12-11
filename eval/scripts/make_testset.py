#!/usr/bin/env python3
"""Freeze a held-out test set for MutMech, split by paper so no test paper was used in development.

Usage: python3 -I eval/scripts/make_testset.py   (writes eval/testset/, prints counts only)

Partitions of the 1,133 input records:
  dev      every record already used in a run or an error analysis (SEEN below), plus every record that
           shares a quote or a paper with one of them. Free to inspect.
  test     whole unseen papers, drawn in seeded random order until the draw holds >= TARGET scorable records.
           Score each final method once; never inspect test errors to change rules.
  reserve  the remaining unseen papers. Untouched, kept for a later confirmation.
The draw uses curator states only to count scorable records, never the labels themselves.
"""
import collections, glob, hashlib, json, os, random, re, sys
import csv

ROOT = '/home/surui-wsl/code/codex'
sys.path.insert(0, os.path.join(ROOT, 'eval/gold_workbook'))
import score_gold as sg  # noqa: E402  (also puts openpyxl on the path)
import openpyxl  # noqa: E402
from openpyxl.styles import Alignment, Font  # noqa: E402

OUT = os.path.join(ROOT, 'eval/testset')
SEED = 20261027
TARGET = 200          # scorable records in the test draw
BATCH = 25            # records per run batch; a quote group is never split
N_DOUBLE = 50         # records for the second-curator sample


def ids_jsonl(pattern):
    out = set()
    for f in glob.glob(pattern):
        for line in open(f, encoding='utf-8'):
            if line.strip():
                out.add(str(json.loads(line)['ID']).strip())
    return out


def ids_txt(pattern):
    out = set()
    for f in glob.glob(pattern):
        out |= set(open(f, encoding='utf-8').read().split())
    return out


def ids_csv(path, col):
    return {str(r[col]).strip().removesuffix('.0') for r in csv.DictReader(open(path, encoding='utf-8-sig'))}


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def main():
    gold, inp = sg.load_gold()
    order = list(inp)                                          # CSV row order
    paper = {i: re.sub(r'^[-\s]+', '', inp[i]['Citation'].strip()).lower() for i in order}
    quote = {i: gold[i]['quote'] for i in order}
    pdb = {i: gold[i]['pdb'] for i in order}

    exp = os.path.join(ROOT, 'codex-rs/experiment_results')
    SEEN = {
        'full_v1 batches 1-6': set().union(*(ids_txt(f'{ROOT}/runs/full_v1/batch_{n}/ids.txt') for n in range(1, 7))),
        'dev24, dev24b, canaries, spot1': set().union(*(ids_jsonl(f'{ROOT}/runs/{d}/*.jsonl') | ids_jsonl(f'{ROOT}/runs/{d}/*/*.jsonl')
                                                         | ids_txt(f'{ROOT}/runs/{d}/*ids*.txt') | ids_txt(f'{ROOT}/runs/{d}/*/ids.txt')
                                                         for d in ('dev24', 'dev24-canary', 'dev24-canary2', 'dev24b', 'spot1'))),
        'September first 50': {str(r['Source ID']) for r in json.load(open(f'{exp}/peer_review_2026-10-15/input_records.json'))}
                              | ids_csv(f'{exp}/mechanism_comparison.csv', 'Source ID') | ids_csv(f'{exp}/evidence_log.csv', 'Source ID'),
        'phase 1 triage': ids_csv(f'{ROOT}/eval/phase1/triage.csv', 'ID'),
    }
    seen = set().union(*SEEN.values()) & set(order)
    sq, sp = {quote[i] for i in seen}, {paper[i] for i in seen}
    unseen = [i for i in order if i not in seen and quote[i] not in sq and paper[i] not in sp]
    dev = [i for i in order if i not in set(unseen)]

    # draw whole papers in seeded random order
    papers = sorted({paper[i] for i in unseen})
    random.Random(SEED).shuffle(papers)
    by_paper = collections.defaultdict(list)
    for i in unseen:
        by_paper[paper[i]].append(i)
    test_papers, n_scorable = [], 0
    for p in papers:
        if n_scorable >= TARGET:
            break
        test_papers.append(p)
        n_scorable += sum(gold[i]['state'] != 'unscorable' for i in by_paper[p])
    test = [i for p in test_papers for i in by_paper[p]]          # paper draw order, CSV order within a paper
    reserve = [i for i in unseen if paper[i] not in set(test_papers)]

    # run batches: keep each quote group whole, fill up to BATCH records
    groups = collections.OrderedDict()
    for i in test:
        groups.setdefault(quote[i], []).append(i)
    batches, cur = [], []
    for g in groups.values():
        if cur and len(cur) + len(g) > BATCH:
            batches.append(cur); cur = []
        cur += g
    if cur:
        batches.append(cur)

    os.makedirs(os.path.join(OUT, 'batches'), exist_ok=True)
    os.makedirs(os.path.join(OUT, 'second_curator'), exist_ok=True)
    for name, ids in (('test_ids.txt', test), ('reserve_ids.txt', reserve), ('dev_ids.txt', dev)):
        open(os.path.join(OUT, name), 'w', encoding='utf-8').write('\n'.join(ids) + '\n')
    for f in glob.glob(os.path.join(OUT, 'batches', 'test_*.txt')):
        os.remove(f)
    for k, b in enumerate(batches, 1):
        open(os.path.join(OUT, 'batches', f'test_{k:02d}.txt'), 'w', encoding='utf-8').write('\n'.join(b) + '\n')

    # second-curator sample: random test records, shown blind (no curator column)
    double = sorted(random.Random(SEED + 1).sample(test, N_DOUBLE), key=order.index)
    open(os.path.join(OUT, 'second_curator', 'sample_ids.txt'), 'w', encoding='utf-8').write('\n'.join(double) + '\n')
    tag_counts = collections.Counter(t for g in gold.values() for t in g['tags'])
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Annotate'
    head = ['ID', 'PDB', 'Mutation DECODED', 'Quote', 'Citation', 'Mechanism (your tags)', 'Comment']
    ws.append(head)
    for i in double:
        r = inp[i]
        ws.append([i, r['PDB'], r['Mutation DECODED'], r['Quote'], r['Citation'], '', ''])
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str):
                c.data_type = 's'                          # literal text, never a formula
            c.alignment = Alignment(wrap_text=True, vertical='top')
    for c in ws[1]:
        c.font = Font(bold=True)
    for col, w in zip('ABCDEFG', (8, 12, 18, 80, 28, 28, 30)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    gi = wb.create_sheet('Instructions')
    lines = ['Label each row the way the CLEANED sheet does, in column F, with bracket tags such as [hbond] [salt bridge].',
             'Work from the quote and the other columns; you may open the cited paper. Do not look at the Mechanism column of the CLEANED sheet.',
             'Name the interactions the mutated residue makes in the evidence. Use several tags when the evidence names several.',
             'If the record has no mechanism, use a tag such as [low impact], [not documented] or [no mechanism].',
             'If the record has a data problem, use [wrong mutation], [skipped] or [note] and explain in column G.',
             '', 'Tags used in the CLEANED sheet, most common first (tag, records):']
    lines += [f'[{t}]  {n}' for t, n in tag_counts.most_common() if n >= 3]
    for s in lines:
        gi.append([s])
    gi.column_dimensions['A'].width = 120
    wb.save(os.path.join(OUT, 'second_curator', 'second_curator_sample.xlsx'))

    st = lambda ids: dict(collections.Counter(gold[i]['state'] for i in ids))
    seen_pdbs = {pdb[i] for i in dev}
    manifest = {
        'created': '2026-10-27', 'seed': SEED, 'target_scorable': TARGET, 'batch_size': BATCH,
        'split_unit': 'paper (Citation with leading dashes stripped, lower-cased); quote groups never split',
        'input_csv_sha256': sha(sg.INPUT), 'workbook_sha256': sha(sg.WORKBOOK),
        'seen_sources': {k: len(v & set(order)) for k, v in SEEN.items()},
        'dev': {'records': len(dev), 'states': st(dev), 'papers': len({paper[i] for i in dev})},
        'test': {'records': len(test), 'states': st(test), 'papers': len(test_papers), 'quotes': len(groups), 'batches': len(batches),
                 'records_whose_pdb_also_in_dev': sum(pdb[i] in seen_pdbs for i in test)},
        'reserve': {'records': len(reserve), 'states': st(reserve), 'papers': len({paper[i] for i in reserve})},
        'second_curator_sample': {'records': len(double), 'seed': SEED + 1},
        'sha256': {},
    }
    for name in ('test_ids.txt', 'reserve_ids.txt', 'dev_ids.txt', 'second_curator/sample_ids.txt'):
        manifest['sha256'][name] = sha(os.path.join(OUT, name))
    json.dump(manifest, open(os.path.join(OUT, 'manifest.json'), 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
    assert not set(test) & set(dev) and not set(test) & set(reserve) and len(test) + len(dev) + len(reserve) == len(order)
    print(json.dumps({k: manifest[k] for k in ('seen_sources', 'dev', 'test', 'reserve', 'second_curator_sample')}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
