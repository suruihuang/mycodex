#!/usr/bin/env python3
"""Helpers for eval/rerun_v4/run.sh. No model calls.

  fill TEMPLATE KEY=VALUE ...      print a prompt with {{KEY}} filled in
  done KIND RUN N ROUND [IDS]      exit 0 if the step's output exists, validates, and covers the expected IDs
                                   KIND: extract | review
  revise-ids RUN N K               print comma-separated IDs whose verdict is "revise" in review_r{K}
  finalize RUN N                   newest record per ID -> final.jsonl; unresolved -> needs_human; exit 2 if >20%
  merge RUN                        all batches -> mechanisms.jsonl, validated, every ID once
  usage RUN                        sum token usage from logs/*.events.jsonl
"""
import glob, json, os, re, subprocess, sys

ROOT = '/home/surui-wsl/code/codex'
V4_VALIDATE = os.path.join(ROOT, 'eval/skills_v4/mutation-shared/validate.py')
CSV = os.path.join(ROOT, 'parsed data/CLEANED_id_quote_mutation_pdb.csv')


def jl(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            if line.strip():
                out.append(json.loads(line))
    return out


def ids_of(run, n):
    return [x.strip() for x in open(os.path.join(run, f'batch_{n}', 'ids.txt')) if x.strip()]


def validate(kind, path):
    r = subprocess.run([sys.executable, '-I', V4_VALIDATE, 'records' if kind == 'extract' else 'review', path, '--input', CSV],
                       capture_output=True, text=True)
    return r.returncode == 0


def revise_ids(run, n, k):
    return [str(v['ID']) for v in jl(os.path.join(run, f'batch_{n}', f'review_r{k}.jsonl')) if v.get('verdict') == 'revise']


def cmd_fill(args):
    text = open(args[0], encoding='utf-8').read()
    for kv in args[1:]:
        k, v = kv.split('=', 1)
        text = text.replace('{{' + k + '}}', v)
    left = sorted(set(re.findall(r'\{\{(\w+)\}\}', text)))
    if left:
        sys.exit(f'unfilled placeholders: {left}')
    sys.stdout.write(text)


def cmd_done(args):
    kind, run, n, rnd = args[0], args[1], args[2], int(args[3])
    expected = args[4].split(',') if len(args) > 4 and args[4] else ids_of(run, n)
    name = f'extract_r{rnd}.jsonl' if kind == 'extract' else f'review_r{rnd}.jsonl'
    path = os.path.join(run, f'batch_{n}', name)
    if not os.path.exists(path):
        sys.exit(1)
    got = [str(r.get('ID')) for r in jl(path)]
    if sorted(got) != sorted(expected) or not validate(kind, path):
        sys.exit(1)


def cmd_revise_ids(args):
    print(','.join(revise_ids(args[0], args[1], int(args[2]))))


def cmd_finalize(args):
    run, n = args[0], args[1]
    b = os.path.join(run, f'batch_{n}')
    ids = ids_of(run, n)
    recs, verdict, rounds = {}, {}, {}
    for k in range(0, 3):
        for r in jl(os.path.join(b, f'extract_r{k}.jsonl')):
            recs[str(r['ID'])] = r
            rounds[str(r['ID'])] = k
    for k in range(1, 4):
        for v in jl(os.path.join(b, f'review_r{k}.jsonl')):
            verdict[str(v['ID'])] = v.get('verdict')
    missing = [i for i in ids if i not in recs]
    if missing:
        sys.exit(f'batch {n}: no record for {missing}')
    final, nh = [], []
    for i in ids:
        v = verdict.get(i, 'no review')
        if v in ('revise', 'needs_human'):
            v = 'needs_human'
            nh.append(i)
        r = dict(recs[i])
        r['final_verdict'] = v
        r['final_round'] = rounds[i]
        final.append(r)
    with open(os.path.join(b, 'final.jsonl'), 'w', encoding='utf-8') as f:
        for r in final:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    basis = {}
    for r in final:
        basis[r['evidence_basis']] = basis.get(r['evidence_basis'], 0) + 1
    summary = {'batch': int(n), 'records': len(final), 'needs_human': nh, 'basis': basis,
               'revised_round1': revise_ids(run, n, 1), 'revised_round2': revise_ids(run, n, 2)}
    json.dump(summary, open(os.path.join(b, 'summary.json'), 'w'), indent=1)
    print(json.dumps(summary))
    if len(nh) > 0.2 * len(final):
        print(f'STOP: batch {n} has {len(nh)} needs_human of {len(final)}')
        sys.exit(2)


def cmd_merge(args):
    run = args[0]
    out, seen = [], set()
    for b in sorted(glob.glob(os.path.join(run, 'batch_*')), key=lambda p: int(p.rsplit('_', 1)[1])):
        for r in jl(os.path.join(b, 'final.jsonl')):
            i = str(r['ID'])
            if i in seen:
                sys.exit(f'duplicate ID {i}')
            seen.add(i)
            out.append(r)
    path = os.path.join(run, 'mechanisms.jsonl')
    with open(path, 'w', encoding='utf-8') as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    ok = validate('extract', path)
    print(f'merged {len(out)} records into {path}; v4 validator: {"0 problems" if ok else "PROBLEMS, run it by hand"}')


def cmd_usage(args):
    run = args[0]
    tot = {}
    for f in glob.glob(os.path.join(run, 'logs', '*.events.jsonl')):
        for e in jl(f) if os.path.getsize(f) else []:
            if e.get('type') == 'turn.completed' and isinstance(e.get('usage'), dict):
                for k, v in e['usage'].items():
                    if isinstance(v, int):
                        tot[k] = tot.get(k, 0) + v
    print('token usage, all steps:', json.dumps(tot))


if __name__ == '__main__':
    cmd, rest = sys.argv[1], sys.argv[2:]
    {'fill': cmd_fill, 'done': cmd_done, 'revise-ids': cmd_revise_ids, 'finalize': cmd_finalize,
     'merge': cmd_merge, 'usage': cmd_usage}[cmd](rest)
