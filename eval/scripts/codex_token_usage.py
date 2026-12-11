#!/usr/bin/env python3
"""Token usage of a Codex run, read from its session rollout files. Read-only.

Codex writes one rollout file per thread under ~/.codex/sessions/YYYY/MM/DD/.
Each file's last `token_count` event holds that thread's cumulative usage.
Subagents have their own files, linked to the parent by `parent_thread_id`.

Usage:
  python3 codex_token_usage.py                  # list top-level sessions
  python3 codex_token_usage.py ROOT_THREAD_ID   # that session and all its subagents
  options: --sessions DIR (default ~/.codex/sessions), --turns (per user turn of the root)

input_tokens includes cached_input_tokens; output_tokens includes reasoning_output_tokens.
"""
import argparse
import collections
import glob
import json
import os


def scan(path):
    info = {'file': path, 'meta': {}, 'total': None, 'turns': collections.OrderedDict(), 'user': {}}
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            t, p = o.get('type'), o.get('payload') or {}
            if t == 'session_meta':
                info['meta'] = p
            elif t == 'event_msg' and p.get('type') == 'token_count' and p.get('info'):
                info['total'] = p['info']['total_token_usage']
            elif t == 'token_usage_record':
                u = p.get('usage') or {}
                k = p.get('root_turn_id') or p.get('turn_id')
                d = info['turns'].setdefault(k, collections.Counter(first=0))
                if not d['first']:
                    d['first'] = 1
                    info['user'].setdefault(k, ('', o.get('timestamp', '')))
                for key in ('input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_output_tokens'):
                    d[key] += u.get(key, 0)
            elif t == 'response_item' and p.get('type') == 'message' and p.get('role') == 'user':
                txt = ' '.join(x.get('text', '') for x in (p.get('content') or []) if isinstance(x, dict))
                if txt.strip() and not txt.lstrip().startswith('<'):
                    info['last_user'] = (' '.join(txt.split())[:70], o.get('timestamp', ''))
            if t == 'token_usage_record' and info.get('last_user'):
                k = p.get('root_turn_id') or p.get('turn_id')
                if not info['user'].get(k, ('',))[0]:
                    info['user'][k] = info['last_user']
    m = info['meta']
    info['id'] = m.get('id') or m.get('session_id')
    info['parent'] = m.get('parent_thread_id')
    info['path'] = m.get('agent_path') or '(root)'
    info['start'] = m.get('timestamp', '')
    return info


def row(u):
    u = u or {}
    i, c, o, r = (u.get(k, 0) for k in ('input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_output_tokens'))
    return [f'{i:,}', f'{c:,}', f'{i - c:,}', f'{o:,}', f'{r:,}']


def table(headers, rows):
    out = ['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join('---' for _ in headers) + ' |']
    out += ['| ' + ' | '.join(str(x) for x in r) + ' |' for r in rows]
    return '\n'.join(out)


H = ['Input', 'Cached input', 'Uncached input', 'Output', 'of which reasoning']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('root', nargs='?')
    ap.add_argument('--sessions', default=os.path.expanduser('~/.codex/sessions'))
    ap.add_argument('--turns', action='store_true')
    a = ap.parse_args()
    threads = [scan(p) for p in sorted(glob.glob(os.path.join(a.sessions, '**', 'rollout-*.jsonl'), recursive=True))]
    if not a.root:
        tops = [t for t in threads if not t['parent']]
        print(table(['File', 'Thread id', 'Subagent files'] + H,
                    [[os.path.basename(t['file'])[8:27], t['id'], sum(1 for x in threads if x['parent'] == t['id'])] + row(t['total']) for t in tops]))
        print('\nSubagent counts are direct children only. Pass a thread id to total a whole tree.')
        print('Older sessions store subagents as extra files that repeat the parent id and carry no parent link,')
        print('so those ids appear on several rows and are not linked into a tree.')
        return
    by_parent = collections.defaultdict(list)
    for t in threads:
        by_parent[t['parent']].append(t)
    root = next((t for t in threads if t['id'] == a.root), None)
    if not root:
        raise SystemExit(f'no session with id {a.root}')
    tree, stack = [], [(root, 0)]
    while stack:
        t, d = stack.pop()
        tree.append((t, d))
        stack += [(c, d + 1) for c in sorted(by_parent[t['id']], key=lambda x: x['start'], reverse=True)]
    rows, tot = [], collections.Counter()
    for t, d in tree:
        rows.append([t['start'][:19], '  ' * d + t['path']] + row(t['total']))
        for k, v in (t['total'] or {}).items():
            tot[k] += v
    rows.append(['', f'**TOTAL, {len(tree)} threads**'] + row(tot))
    print(table(['Started (UTC)', 'Thread'] + H, rows))
    if a.turns:
        print('\nRoot thread, per user turn (summed from per-response records):\n')
        trows = []
        for k, d in root['turns'].items():
            msg, ts = root['user'].get(k, ('', ''))
            trows.append([ts[:19], msg] + row(d))
        print(table(['Turn started (UTC)', 'User message (first 70 chars)'] + H, trows))
        summed = collections.Counter()
        for d in root['turns'].values():
            summed.update({k: v for k, v in d.items() if k != 'first'})
        ok = all(summed[k] == (root['total'] or {}).get(k, 0) for k in ('input_tokens', 'output_tokens'))
        print(f"\nCheck: per-turn sums {'match' if ok else 'DO NOT match'} the root thread's final total.")


if __name__ == '__main__':
    main()
