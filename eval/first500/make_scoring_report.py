#!/usr/bin/env python3
"""Build eval/first500/first500_scoring_report.html: the first-500 scoring experiment with its inputs, rules,
test procedure and raw results as facts, followed by a separate analysis. Every number is computed here from the
input, answer and run files; the script stops if a total differs from the numbers logged in eval/LOG.md.

Usage: python3 -I eval/first500/make_scoring_report.py
"""
import collections, datetime, glob, hashlib, html, inspect, json, os, random, re, sys

ROOT = '/home/surui-wsl/code/codex'
HERE = os.path.join(ROOT, 'eval', 'first500')
RUNS = os.path.join(ROOT, 'eval', 'pipeline', 'runs')
sys.path.insert(0, os.path.join(ROOT, 'eval', 'gold_workbook'))
sys.path.insert(0, os.path.join(ROOT, 'eval', 'routing'))
import score_gold as sg  # noqa: E402
import routing as R  # noqa: E402
import routing_v1 as R1  # noqa: E402

E = html.escape
ev = sg.ev
OUT = os.path.join(HERE, 'first500_scoring_report.html')
INPUTS = os.path.join(HERE, 'first500_mechanism_inputs.json')
ANSWERS = os.path.join(HERE, 'first500_answers.json')
VS_STMT = os.path.join(HERE, 'first500_stmt_stmt_vs_baseline.json')
VS_V4 = os.path.join(HERE, 'first500_v4_extract_v4-norev_vs_baseline.json')
ROUTING = os.path.join(HERE, 'first500_baseline_routing_scores.json')
NUMBERING = os.path.join(ROOT, 'eval', 'rerun_v4', 'numbering_map.csv')
BASELINE_SKILL = os.path.join(ROOT, '.codex', 'skills', 'mutation-skills', 'baseline', 'SKILL.md')
PROMPTS = os.path.join(ROOT, 'eval', 'pipeline', 'prompts')
V4 = os.path.join(ROOT, 'eval', 'skills_v4')
STMT = os.path.join(ROOT, 'eval', 'skills_stmt')
CODES = [sg.HB, sg.HY, sg.EL, sg.CO, sg.ST, sg.CM, sg.AR]
ZH = {sg.EL: '静电', sg.HB: '氢键', sg.HY: '疏水', sg.AR: '芳香', sg.ST: '空间位阻', sg.CO: '构象', sg.CM: '共价或金属', sg.OT: '其他'}
ROUTE_ZH = {'A': '一个关键词', 'B': '多个关键词', 'C': '只有线索词', 'D': '没有任何提示'}
SPLIT_ZH = {'dev': '开发集', 'test': '测试集', 'reserve': '备用集'}
RC_ZH = {'causal': '文中写明因果', 'proposed_causal': '推测的因果', 'relationship_only': '只表示关系', 'no_mechanism_statement': '没有机制陈述'}
SC_ZH = {'causal': '因果', 'proposed_causal': '推测的因果', 'relationship': '关系', 'effect_only': '只有效应', 'context': '背景'}
KIND_ZH = {'structure_observation': '结构观察', 'author_interpretation': '作者解释', 'measurement': '测量', 'prior_work': '前人工作', 'context': '背景'}

# (key, Chinese name, short name for wide tables)
SYSTEMS = [
    ('keyword', '关键词规则', '关键词'),
    ('baseline', 'single agent', 'single agent'),
    ('v4', 'v4 只跑提取', 'v4'),
    ('stmt', '陈述规则', '陈述规则'),
    ('hyb_b', '关键词加 single agent', '关键词+SA'),
    ('hyb_v4', '关键词加 v4', '关键词+v4'),
    ('hyb_s', '关键词加陈述规则', '关键词+陈述'),
    ('r0', '路由 v0，无提示组用结构', '路由 v0'),
    ('r1', '路由 v1，无提示组用 SKEMPI 和结构', '路由 v1'),
    ('rl_b', '路由 v0，模型用 single agent，无提示组也交给模型', '路由+SA'),
    ('rl_v4', '路由 v0，模型用 v4，无提示组也交给模型', '路由+v4'),
    ('rl_s', '路由 v0，模型用陈述规则，无提示组也交给模型', '路由+陈述'),
]
NAME = {k: n for k, n, _ in SYSTEMS}
SHORT = {k: s for k, _, s in SYSTEMS}
LOGGED = {'keyword': 318, 'baseline': 359, 'v4': 383, 'stmt': 395, 'hyb_b': 412, 'hyb_v4': 411, 'hyb_s': 412,
          'r0': 410, 'r1': 404, 'rl_b': 419, 'rl_v4': 415, 'rl_s': 421}
SINGLE = ['keyword', 'baseline', 'v4', 'stmt']
SHOW = ['keyword', 'baseline', 'v4', 'stmt', 'hyb_b', 'r0', 'rl_b']
PAIRS = [('v4', 'baseline'), ('stmt', 'baseline'), ('stmt', 'v4'), ('baseline', 'keyword'), ('hyb_b', 'keyword'),
         ('hyb_b', 'baseline'), ('rl_b', 'hyb_b'), ('r1', 'r0'), ('hyb_v4', 'hyb_b'), ('hyb_s', 'hyb_b'),
         ('rl_v4', 'rl_b'), ('rl_s', 'rl_b')]
RUNSPEC = [('baseline', 'single agent', 'first500_baseline', 'baseline'),
           ('v4', 'v4 只跑提取', 'first500_v4_extract', 'v4-norev'),
           ('stmt', '陈述规则', 'first500_stmt', 'stmt')]
AUDIT_BAD = re.compile(r'gold_workbook|answers|first500/|score|curator|workbook|\.xlsx|routing|skempi|testset|/data/|LOG\.md|'
                       r'mapped_codes|mechanism_raw|skills_v3|runs/(?!<ALLOWED>)|CLEANED|baseline', re.I)


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def norm(q):
    return ' '.join(str(q).split())


def table(head, rows, cls=''):
    h = ''.join(f'<th>{x}</th>' for x in head)
    b = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    return f'<div class="tbl"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def pre(title, path):
    rel = os.path.relpath(path, ROOT)
    return (f'<details><summary>{E(title)}：<span class="mono">{E(rel)}</span></summary>'
            f'<p class="small">SHA-256 <span class="mono">{sha(path)[:16]}…</span></p>'
            f'<pre>{E(open(path, encoding="utf-8").read())}</pre></details>')


def pre_text(title, text):
    return f'<details><summary>{E(title)}</summary><pre>{E(text)}</pre></details>'


def pct(k, n):
    return f'{100 * k / n:.1f}%' if n else '–'


def read_final(run, method):
    out = {}
    for f in glob.glob(os.path.join(RUNS, run, method, 'batch_*', 'final.jsonl')):
        for line in open(f, encoding='utf-8'):
            if line.strip():
                r = json.loads(line)
                out[str(r['ID'])] = r
    return out


def lab(r):
    if 'record_class' in r:
        return r.get('mechanism_labels') or r.get('context_labels') or r.get('inferred_labels') or []
    return [x for x in r.get('mechanism_labels') or [] if x != 'not_stated']


def run_facts(run, method):
    """Calls, tokens, validator outcome, model settings from Codex's own session files, audit of shell commands."""
    d = os.path.join(RUNS, run, method)
    calls = tokens = incomplete = commands = flagged = 0
    models, settings, curator_text = collections.Counter(), collections.Counter(), 0
    allowed = sorted([os.path.join(RUNS, run), run, sg.INPUT, os.path.basename(sg.INPUT), BASELINE_SKILL, V4, STMT], key=len, reverse=True)
    for f in sorted(glob.glob(os.path.join(d, 'logs', '*.events.jsonl'))):
        calls += 1
        done, thread = False, None
        for line in open(f, encoding='utf-8'):
            e = json.loads(line)
            if e.get('type') == 'thread.started':
                thread = e['thread_id']
            if e.get('type') == 'turn.completed':
                tokens += e['usage']['input_tokens']
                done = True
            it = e.get('item') or {}
            if e.get('type') == 'item.completed' and it.get('type') == 'command_execution':
                commands += 1
                c = it['command']
                for a in allowed:
                    c = c.replace(a, '<ALLOWED>')
                if method == 'baseline':
                    c = re.sub(r'(?i)baseline', '', c)
                m = AUDIT_BAD.search(c)
                if m and m.group(0).lower() == 'curator' and re.search(r'curator note', c, re.I):
                    curator_text += 1
                elif m:
                    flagged += 1
        incomplete += not done
        for rf in glob.glob(os.path.expanduser(f'~/.codex/sessions/*/*/*/rollout-*{thread}.jsonl')) if thread else []:
            for line in open(rf, encoding='utf-8'):
                e = json.loads(line)
                if e.get('type') == 'turn_context':
                    p = e['payload']
                    models[p.get('model')] += 1
                    sp = p.get('sandbox_policy') or {}
                    settings[(sp.get('type'), 'network on' if sp.get('network_access') else 'network off', p.get('approval_policy'))] += 1
                    break
    log = [l for l in open(os.path.join(d, 'run.log'), encoding='utf-8') if l.startswith('[')]
    stops = sum('usage limit' in l.lower() and 'STOPPED' in l for l in log)
    validator = [l for l in log if 'done c' in l and 'exit 0' in l]
    probs = collections.Counter('0' if re.search(r'(^|\D)0 validator problems|problem count: 0|0 problems', l) else 'other' for l in validator)
    first, last = log[0][1:20], log[-1][1:20]
    batches = sorted(glob.glob(os.path.join(d, 'batch_*')))
    final = sum(os.path.exists(os.path.join(b, 'final.jsonl')) for b in batches)
    return dict(calls=calls, tokens=tokens, incomplete=incomplete, commands=commands, flagged=flagged, curator_text=curator_text,
                models=dict(models), settings=dict(settings), stops=stops, validator=dict(probs), first=first, last=last,
                batches=len(batches), final=final, config=json.load(open(os.path.join(RUNS, run, 'config.json')))['batches'])


def main():
    inputs = json.load(open(INPUTS, encoding='utf-8'))
    answers = json.load(open(ANSWERS, encoding='utf-8'))
    ids = [r['ID'] for r in inputs]
    if ids != [a['ID'] for a in answers]:
        sys.exit('inputs and answers differ')
    inp = {r['ID']: r for r in inputs}
    ans = {a['ID']: a for a in answers}
    gold = {i: ans[i]['mapped_codes'] for i in ids}
    n = len(ids)
    split = {i: s for s in ('dev', 'test', 'reserve') for i in R.read_split(s)}
    route = {i: R.route_of(inp[i]['Quote']) for i in ids}
    quote = {i: norm(inp[i]['Quote']) for i in ids}
    qid, qorder = {}, []
    for i in ids:
        if quote[i] not in qid:
            qid[quote[i]] = f'Q{len(qid) + 1:03d}'
            qorder.append(quote[i])
    Q = {i: qid[quote[i]] for i in ids}
    clusters = collections.defaultdict(list)
    for i in ids:
        clusters[quote[i]].append(i)
    mut = {i: (inp[i]['PDB'], inp[i]['Mutation DECODED'].split()[0]) for i in ids}
    by_mut = collections.defaultdict(list)
    for i in ids:
        by_mut[mut[i]].append(i)
    multi_rows = {m: v for m, v in by_mut.items() if len(v) > 1}
    conflict_m = {m for m, v in multi_rows.items() if len({gold[i][0] for i in v}) > 1}
    conflict = {i: mut[i] in conflict_m for i in ids}

    # outputs
    raw = {k: read_final(run, m) for k, _, run, m in RUNSPEC}
    vs_s = json.load(open(VS_STMT, encoding='utf-8'))['per_record']
    vs_4 = json.load(open(VS_V4, encoding='utf-8'))['per_record']
    rt = json.load(open(ROUTING, encoding='utf-8'))['per_record']
    P = {'keyword': {i: sg.keyword(inp[i]['Quote']) for i in ids}}
    for k in ('baseline', 'v4', 'stmt'):
        P[k] = {i: lab(raw[k][i]) for i in ids}
    for i in ids:
        if vs_s[i]['baseline'] != P['baseline'][i] or vs_s[i]['stmt'] != P['stmt'][i] or vs_4[i]['v4-norev'] != P['v4'][i] or rt[i]['baseline'] != P['baseline'][i]:
            sys.exit(f'score files disagree with run outputs on {i}')
    P['hyb_b'] = {i: vs_s[i]['hybrid (baseline)'] for i in ids}
    P['hyb_v4'] = {i: vs_4[i]['hybrid (v4-norev)'] for i in ids}
    P['hyb_s'] = {i: vs_s[i]['hybrid (stmt)'] for i in ids}
    P['r0'] = {i: rt[i]['routing_v0']['labels'] for i in ids}
    P['r1'] = {i: rt[i]['routing_v1']['labels'] for i in ids}
    P['rl_b'] = {i: vs_s[i]['routing no-cue by LLM (baseline)'] for i in ids}
    P['rl_v4'] = {i: vs_4[i]['routing no-cue by LLM (v4-norev)'] for i in ids}
    P['rl_s'] = {i: vs_s[i]['routing no-cue by LLM (stmt)'] for i in ids}
    ok = {k: {i: bool(P[k][i]) and P[k][i][0] in gold[i] for i in ids} for k in P}
    anyok = {k: {i: bool(set(P[k][i]) & set(gold[i])) for i in ids} for k in P}
    tot = {k: sum(ok[k].values()) for k in P}
    if tot != LOGGED:
        sys.exit(f'totals differ from the logged numbers: {tot}')

    keys = sorted(clusters)
    rng = random.Random(0)
    draws = collections.defaultdict(list)
    for _ in range(2000):
        s = [i for k in rng.choices(keys, k=len(keys)) for i in clusters[k]]
        for k in P:
            draws[k].append(100 * sum(ok[k][i] for i in s) / len(s))
        for a, b in PAIRS:
            draws[(a, b)].append(100 * sum(ok[a][i] - ok[b][i] for i in s) / len(s))
    ci = {k: (ev.percentile(d, .025), ev.percentile(d, .975)) for k, d in draws.items()}
    right = lambda k, x: f'{sum(ok[k][i] for i in x)}/{len(x)}'
    facts = {k: run_facts(run, m) for k, _, run, m in RUNSPEC}
    if len({json.dumps(f['config']) for f in facts.values()}) != 1:
        sys.exit('runs use different batches')
    batches = facts['baseline']['config']
    st = raw['stmt']

    # ---------------- facts: input ----------------
    cites = len({inp[i]['Citation'].strip().lower() for i in ids})
    pdbs = len({inp[i]['PDB'] for i in ids})
    prim = collections.Counter(gold[i][0] for i in ids)
    anyc = collections.Counter(c for i in ids for c in gold[i])
    qsize = collections.Counter(len(v) for v in clusters.values())
    qbucket = [('1 条', lambda k: k == 1), ('2 到 4 条', lambda k: 2 <= k <= 4), ('5 到 9 条', lambda k: 5 <= k <= 9), ('10 条以上', lambda k: k >= 10)]
    in1 = [
        '<p class="lead">输入是 MutMech 数据表里按顺序排在最前的 500 条记录，条件是策展人的 Mechanism 列能映射成至少一个机制代码。'
        '策展人标为无机制或不能评分的记录不在其中。每条记录只有五列：ID、PDB、Mutation DECODED、Quote、Citation，内容和原表一致。</p>',
        table(['项目', '数量'], [
            ['记录', str(n)], ['ID 范围', f'{E(ids[0])} 到 {E(ids[-1])}'], ['不同的引文', str(len(clusters))], ['不同的引用来源', str(cites)],
            ['不同的 PDB 条目', str(pdbs)], ['不同的 PDB 加突变', str(len(by_mut))],
            ['出现在多行的 PDB 加突变', f'{len(multi_rows)}，涉及 {sum(len(v) for v in multi_rows.values())} 条记录'],
            ['其中各行主标签不同的', f'{len(conflict_m)}，涉及 {sum(conflict.values())} 条记录'],
            ['带两个以上机制代码的记录', str(sum(len(gold[i]) > 1 for i in ids))]], 'num narrow'),
        '<div class="grid3">',
        '<section class="card"><h3>来自哪个数据集</h3>' + table(['数据集', '记录'], [[SPLIT_ZH[s], str(sum(split[i] == s for i in ids))] for s in ('dev', 'test', 'reserve')], 'num') + '</section>',
        '<section class="card"><h3>引文提示类型</h3>' + table(['类型', '记录', '引文'], [[ROUTE_ZH[r], str(sum(route[i] == r for i in ids)), str(len({quote[i] for i in ids if route[i] == r}))] for r in 'ABCD'], 'num') + '</section>',
        '<section class="card"><h3>每段引文对应的记录数</h3>' + table(['记录数', '引文', '记录'], [[lb, str(sum(v for k, v in qsize.items() if f(k))), str(sum(k * v for k, v in qsize.items() if f(k)))] for lb, f in qbucket], 'num') + '</section>',
        '</div>',
        '<p class="note">引文提示类型只看引文文字：出现一种机制关键词、多种关键词、只有 contact 或 pocket 这类线索词，或者都没有。'
        '有些引文本身是策展人写的备注，不是论文原文，它们也照原样作为输入。</p>',
        '<h3>答案</h3>',
        '<p class="lead">答案是策展人 Mechanism 列经映射规则得到的机制代码，按策展人书写的顺序排列，第一个算主要机制。</p>',
        table(['机制代码', '作为主要机制', '出现在代码中任何位置'], [[f'<span class="code">{c}</span> {ZH[c]}', str(prim[c]), str(anyc[c])] for c in CODES], 'num'),
        '<h3>方法能看到什么</h3>',
        table(['方法', '看到的输入'], [
            ['关键词规则', '只有 Quote'],
            ['single agent、v4、陈述规则', '五列输入，加上论文编号和 PDB 编号的对照表。不允许打开答案、策展人表格、其他运行结果和打分代码'],
            ['关键词加模型', '关键词规则的输出和模型的输出'],
            ['路由 v0', '引文、模型输出，以及 PDB 结构里突变残基的接触类型'],
            ['路由 v1', '在 v0 基础上加 SKEMPI 2.0 的结合自由能变化']], 'wide'),
        '<details><summary>完整输入：全部 500 条记录</summary>' + table(
            ['ID', '引文', 'PDB', 'Mutation DECODED', 'Citation', '数据集', '提示类型'],
            [[E(i), Q[i], E(inp[i]['PDB']), E(inp[i]['Mutation DECODED']), E(inp[i]['Citation']), SPLIT_ZH[split[i]], ROUTE_ZH[route[i]]] for i in ids], 'wide mono-cells') + '</details>',
        f'<details><summary>完整输入：全部 {len(clusters)} 段引文</summary>' + table(
            ['引文', '记录数', 'ID', '原文'],
            [[qid[q], str(len(clusters[q])), E(', '.join(clusters[q])), E(q)] for q in qorder], 'wide') + '</details>',
    ]
    files = [('输入表', sg.INPUT), ('500 条输入', INPUTS), ('500 条答案', ANSWERS), ('编号对照表', NUMBERING)]
    in1.append('<p class="small">' + '<br>'.join(f'{E(k)}：<span class="mono">{E(os.path.relpath(p, ROOT))}</span>，SHA-256 <span class="mono">{sha(p)[:16]}…</span>' for k, p in files) + '</p>')

    # ---------------- facts: rules ----------------
    kw_src = inspect.getsource(sg.keyword)
    hybrid_doc = open(os.path.join(HERE, 'score_hybrid.py'), encoding='utf-8').read().split('"""')[1]
    in2 = [
        '<p class="lead">十二个系统由四种基本方法和它们的组合构成。基本方法里，关键词规则不调用模型，另外三种都是每批一次 Codex 调用，'
        '读同一份输入表，按同样的 21 批处理。组合方法不再调用模型，只是把已有输出按固定规则拼起来。</p>',
        table(['系统', '怎么得到标签'], [
            ['关键词规则', '在引文里找六类机制的关键词，按第一次出现的先后排序，第一个是主要机制。一个都没有就不输出'],
            ['single agent', '一个 agent 按 baseline 技能文件直接给出机制标签和解释，没有审核和校验'],
            ['v4 只跑提取', '按 v4 规则的提取步骤给出带证据类型的记录，再用 v4 校验脚本检查格式，最多改三次。不跑审核员'],
            ['陈述规则', '先把每段引文拆成陈述，再对每个突变判断每条陈述和替换的关系，推出陈述类别、记录类别和三组标签。'
             '用于打分的标签依次取因果标签、关系标签、推断标签中第一组非空的。用陈述规则的校验脚本检查，最多改三次'],
            ['关键词加模型', '引文只有一种关键词时用关键词，其余记录用模型的标签。aromatic 和其他关键词同时出现时不计入'],
            ['路由 v0', '一种关键词用关键词。多种关键词时，PDB 接触只确认其中一种就用它，否则由模型在候选里挑。只有线索词时用模型标签。'
             '没有任何提示时用 PDB 结构的主要接触类型'],
            ['路由 v1', '在 v0 基础上改没有任何提示的那一组：引文里有原子接触记号时由结构定类型，其余的结合自由能变化小于 1.0 kcal/mol 判为无机制，否则由结构定类型'],
            ['路由 v0，无提示组也交给模型', '和 v0 相同，只是没有任何提示的那一组也用模型标签。这一版本是看过结果之后选出来的']], 'wide'),
        '<h3>规则全文</h3>',
        pre('single agent 的调用提示模板', os.path.join(PROMPTS, 'baseline', 'extract.md')),
        pre('single agent 的技能文件', BASELINE_SKILL),
        pre('v4 只跑提取的调用提示模板', os.path.join(PROMPTS, 'v4', 'extract.md')),
        pre('v4 提取技能', os.path.join(V4, 'quote-mutation-extraction', 'SKILL.md')),
        pre('v4 共享规则', os.path.join(V4, 'mutation-shared', 'rules.md')),
        pre('陈述规则的调用提示模板', os.path.join(PROMPTS, 'stmt', 'extract.md')),
        pre('陈述规则', os.path.join(STMT, 'rules.md')),
        pre_text('关键词规则：eval/gold_workbook/score_gold.py 里的 keyword 函数', kw_src),
        pre_text('关键词加模型：eval/first500/score_hybrid.py 的说明', hybrid_doc.strip()),
        pre_text('路由 v0：eval/routing/routing.py 的说明', R.__doc__.strip()),
        pre_text('路由 v1：eval/routing/routing_v1.py 的说明', (R1.__doc__ or '').strip()),
        '<h3>答案的映射规则</h3>',
        '<p class="lead">策展人在 Mechanism 列里手写标签。映射规则把能对应机制的标签转成机制代码，规则写在 eval/gold_workbook/score_gold.py，目前还没有经过策展人确认。'
        '映射表的全部条目见 eval/first500/first500_report.html。</p>',
    ]
    gtags = collections.Counter()
    gold_all, _ = sg.load_gold()
    for i in ids:
        for t in set(gold_all[i]['tags']):
            gtags[t] += 1
    rows = []
    for t, k in gtags.most_common():
        code = sg.TAG_MAP.get(t)
        if code is None:
            m = sg.VDW_COUNT.match(t)
            code = sg.HY if m and int(m.group(2)) > 0 else ''
        rows.append([f'<span class="tag">{E(t)}</span>', f'<span class="code">{code}</span>' if code else '<span class="muted">不映射</span>', str(k)])
    in2.append(f'<details><summary>这 500 条里出现的 {len(gtags)} 种策展人标签</summary>' + table(['标签', '映射到', '记录数'], rows, 'wide') + '</details>')

    # ---------------- facts: procedure ----------------
    def fmt_set(d):
        return '、'.join(f'{E(str(k))} {v} 次' for k, v in d.items())
    rows = []
    for k, name, run, m in RUNSPEC:
        f = facts[k]
        rows.append([name, f'<span class="mono">{E(run)}</span>', f'{f["final"]}/{f["batches"]}', str(f['calls']), f'{f["tokens"]:,}',
                     str(f['stops']), (f'{sum(f["validator"].values())} 批都是 0 个问题' if set(f['validator']) == {'0'} else fmt_set(f['validator'])) if k != 'baseline' else '没有校验步骤', f'{f["first"]} 到 {f["last"]}'])
    aud = []
    for k, name, run, m in RUNSPEC:
        f = facts[k]
        aud.append([name, str(f['commands']), str(f['flagged']), str(f['curator_text']), fmt_set(f['models']),
                    '、'.join(f'{E(" ".join(map(str, s)))} {v} 次' for s, v in f['settings'].items())])
    in3 = [
        '<ol class="steps">'
        '<li>500 条记录按输入顺序分成 21 批，每批最多 25 条，同一段引文的记录始终在同一批。三次运行的分批完全相同。</li>'
        '<li>每批启动一个全新的 Codex 会话，只给它调用提示里列出的文件。会话结束后，输出写在这一批自己的文件夹里。</li>'
        '<li>v4 和陈述规则的会话会自己运行校验脚本，有问题就改，最多三次，仍有问题就停下。</li>'
        '<li>碰到 Codex 用量上限时，运行停下并记录可以重试的时间，之后用同一条命令续跑，已经完成的批次保留。</li>'
        '<li>跑完后检查每个会话执行过的全部 shell 命令，去掉调用提示允许的路径后，查找是否碰过答案、策展人表格、打分代码或其他运行。</li>'
        '<li>打分不调用模型。主要标签对：系统给的第一个标签在策展人的机制代码里。任一标签对：系统给的任何一个标签在策展人的机制代码里。</li>'
        '<li>95% 区间用按引文分组的自助法：每次有放回地抽 290 段引文，连同它们的全部记录，重复 2,000 次，随机种子 0。两个系统的差值在同一组抽样上计算。</li></ol>',
        table(['方法', '运行文件夹', '完成批次', '调用次数', '输入 token', '因用量上限停下', '校验结果', '运行时间，UTC'], rows, 'wide'),
        '<p class="note">调用次数包括因用量上限中断、没有输出的调用。输入 token 是全部调用之和，其中大部分是缓存命中。</p>',
        table(['方法', 'shell 命令', '碰到禁止内容', '含 curator note 字样', '实际模型', '沙箱、网络和审批'], aud, 'wide'),
        '<p class="note">"含 curator note 字样"的命令都是模型在处理本身就是策展人备注的引文，文字来自输入表。模型和设置读自 Codex 自己的会话记录。</p>',
        f'<details><summary>21 批的记录分配</summary>' + table(['批次', '记录数', 'ID'], [[b, str(len(v)), E(', '.join(v))] for b, v in batches], 'wide') + '</details>',
    ]

    # ---------------- facts: raw results ----------------
    def labels_per(k):
        x = [len(P[k][i]) for i in ids if P[k][i]]
        return f'{sum(x) / len(x):.2f}' if x else '–'
    main_rows = [[NAME[k], str(tot[k]), pct(tot[k], n), f'{ci[k][0]:.1f} 到 {ci[k][1]:.1f}', str(sum(anyok[k].values())),
                  str(sum(1 for i in ids if not P[k][i])), labels_per(k)] for k, _, _ in SYSTEMS]
    pair_rows = [[f'{NAME[a]} 减 {NAME[b]}', f'{100 * (tot[a] - tot[b]) / n:+.1f}', f'{ci[(a, b)][0]:+.1f} 到 {ci[(a, b)][1]:+.1f}',
                  str(sum(ok[a][i] and not ok[b][i] for i in ids)), str(sum(ok[b][i] and not ok[a][i] for i in ids))] for a, b in PAIRS]

    def group_table(title, key, vals, label):
        rows = []
        for v in vals:
            x = [i for i in ids if key(i) == v]
            if x:
                rows.append([label(v), str(len(x))] + [right(k, x) for k in SHOW])
        return f'<h3>{title}</h3>' + table([title.split('按')[-1] if '按' in title else '分组', '记录'] + [SHORT[k] for k in SHOW], rows, 'num')

    code_rows = []
    for c in CODES:
        x = [i for i in ids if gold[i][0] == c]
        code_rows.append([f'{ZH[c]}', str(len(x))] + [right(k, x) for k in SHOW])
    give_rows = [[f'{ZH[c]}', str(prim[c])] + [str(sum(1 for i in ids if P[k][i][:1] == [c])) for k in SHOW] for c in CODES]

    big = [q for q in qorder if len(clusters[q]) >= 8]
    big_ids = [i for q in big for i in clusters[q]]
    rest = [i for i in ids if i not in set(big_ids)]
    big_rows = []
    for q in big:
        x = clusters[q]
        cur = collections.Counter(gold[i][0] for i in x)
        big_rows.append([qid[q], E(inp[x[0]]['PDB']), str(len(x)), '、'.join(f'{ZH[c]} {v}' for c, v in cur.most_common())] + [right(k, x) for k in SHOW])
    big_rows.append(['合计', '', str(len(big_ids)), ''] + [right(k, big_ids) for k in SHOW])
    big_rows.append(['其余记录', '', str(len(rest)), ''] + [right(k, rest) for k in SHOW])

    # statement structure
    qst = {q: st[clusters[q][0]]['statements'] for q in qorder}
    size = lambda k: '1 条' if k == 1 else '2 到 3 条' if k <= 3 else '4 到 6 条' if k <= 6 else '7 条以上'
    sz_order = ['1 条', '2 到 3 条', '4 到 6 条', '7 条以上']
    S = [s for v in qst.values() for s in v]
    L = [l for i in ids for l in st[i]['links']]
    rc_order = ['causal', 'proposed_causal', 'relationship_only', 'no_mechanism_statement']
    stmt_rows = [[z, str(sum(size(len(v)) == z for v in qst.values())), str(sum(size(len(qst[quote[i]])) == z for i in ids))] +
                 [str(sum(1 for i in ids if size(len(qst[quote[i]])) == z and st[i]['record_class'] == c)) for c in rc_order] for z in sz_order]
    rc_rows = [[RC_ZH[c], str(sum(st[i]['record_class'] == c for i in ids))] + [right(k, [i for i in ids if st[i]['record_class'] == c]) for k in SHOW]
               for c in rc_order]

    def cell(k, i):
        v = P[k][i]
        txt = '+'.join(v) if v else '空'
        return f'<span class="{"ok" if ok[k][i] else "no"}">{E(txt)}</span>'
    per_rows = [[E(i), Q[i], E(inp[i]['PDB']), E(inp[i]['Mutation DECODED'].split(' (')[0]), E(ans[i]['mechanism_raw']), E('+'.join(gold[i]))] +
                [cell(k, i) for k in SHOW] + [RC_ZH[st[i]['record_class']]] for i in ids]

    in4 = [
        '<h3>总体</h3>',
        table(['系统', '主要标签对', '比例', '95% 区间', '任一标签对', '空输出', '平均标签数'], main_rows, 'num'),
        '<h3>两两差值</h3>',
        table(['差值', '百分点', '95% 区间', '只有前者对', '只有后者对'], pair_rows, 'num'),
        '<h3>按策展人主要机制</h3>',
        table(['策展人主要机制', '记录'] + [SHORT[k] for k in SHOW], code_rows, 'num'),
        '<h3>各系统把每类机制给成主要机制的次数</h3>',
        table(['机制', '策展人'] + [SHORT[k] for k in SHOW], give_rows, 'num'),
        group_table('按引文提示类型', lambda i: route[i], 'ABCD', lambda v: ROUTE_ZH[v]),
        group_table('按数据集', lambda i: split[i], ('dev', 'test', 'reserve'), lambda v: SPLIT_ZH[v]),
        group_table('按同一突变在别的行是否有不同的主要机制', lambda i: conflict[i], (True, False), lambda v: '有' if v else '没有'),
        '<h3>8 条以上记录的引文组</h3>',
        table(['引文', 'PDB', '记录', '策展人主要机制'] + [SHORT[k] for k in SHOW], big_rows, 'num'),
        '<h3>陈述规则的中间结果</h3>',
        f'<p class="note">{len(qorder)} 段引文共拆出 {len(S)} 条陈述，{sum(1 for s in S if s["interactions"])} 条提到或隐含某种相互作用。'
        f'500 条记录和各自引文的陈述共组成 {len(L)} 个记录与陈述的组合。</p>',
        table(['引文里的陈述数', '引文', '记录'] + [RC_ZH[c] for c in rc_order], stmt_rows + [['合计', str(len(qorder)), str(n)] + [str(sum(st[i]['record_class'] == c for i in ids)) for c in rc_order]], 'num'),
        '<div class="grid3">',
        '<section class="card"><h3>陈述类型</h3>' + table(['类型', '陈述'], [[KIND_ZH.get(k, k), str(v)] for k, v in collections.Counter(s['kind'] for s in S).most_common()], 'num') + '</section>',
        '<section class="card"><h3>记录与陈述的类别</h3>' + table(['类别', '组合'], [[SC_ZH.get(k, k), str(v)] for k, v in collections.Counter(l['class'] for l in L).most_common()], 'num') + '</section>',
        '<section class="card"><h3>替换之后</h3>' + table(['判断', '组合'], [[k, str(v)] for k, v in collections.Counter(l['after_substitution'] for l in L).most_common()], 'num') + '</section>',
        '</div>',
        table(['陈述规则的记录类别', '记录'] + [SHORT[k] for k in SHOW], rc_rows, 'num'),
        '<details><summary>逐条结果：全部 500 条</summary>'
        '<p class="small">绿色表示主要标签对，红色表示不对。策展人原文是 Mechanism 列的原样文字。</p>' +
        table(['ID', '引文', 'PDB', '突变', '策展人原文', '答案代码'] + [SHORT[k] for k in SHOW] + ['陈述规则记录类别'], per_rows, 'wide per') + '</details>',
    ]

    # ---------------- analysis ----------------
    thr = [q for q in big if inp[clusters[q][0]]['PDB'] == '1PPF' and any(inp[i]['Mutation DECODED'].startswith('T17') for i in clusters[q])]
    thr_rows = [[qid[q], str(len(clusters[q])), '、'.join(f'{ZH[c]} {v}' for c, v in collections.Counter(gold[i][0] for i in clusters[q]).most_common())] +
                [right(k, clusters[q]) for k in ('baseline', 'v4', 'stmt')] + [f'{sum(anyok["stmt"][i] for i in clusters[q])}/{len(clusters[q])}'] for q in thr]
    A = [i for i in ids if route[i] == 'A']
    nonA = [i for i in ids if route[i] != 'A']
    give = lambda c, k: sum(1 for i in ids if P[k][i][:1] == [c])
    both = set.intersection(*[{mut[i] for i in clusters[q]} for q in thr]) if len(thr) == 2 else set()
    hb = [i for i in ids if gold[i][0] == sg.HB]
    co = [i for i in ids if gold[i][0] == sg.CO]
    shared = sum(1 for m in multi_rows if len({Q[i] for i in multi_rows[m]}) > 1)
    an = [
        '<h3>1. 组合方法最好，优势来自只有一种关键词的那组</h3>',
        f'<p>关键词加 single agent 比单用关键词规则高 {100 * (tot["hyb_b"] - tot["keyword"]) / n:.1f} 个百分点，区间 {ci[("hyb_b", "keyword")][0]:+.1f} 到 {ci[("hyb_b", "keyword")][1]:+.1f}，比单用 single agent 高 {100 * (tot["hyb_b"] - tot["baseline"]) / n:.1f} 个百分点，区间跨过 0。'
        f'引文只有一种关键词的 {len(A)} 条记录里，组合方法用去掉 aromatic 之后的关键词，对 {right("hyb_b", A)}，single agent 对 {right("baseline", A)}，v4 对 {right("v4", A)}，陈述规则对 {right("stmt", A)}。'
        f'其余 {len(nonA)} 条组合方法直接用模型的标签，三个模型在这些记录上分别对 {right("baseline", nonA)}、{right("v4", nonA)}、{right("stmt", nonA)}，几乎一样。'
        '所以单个模型之间的差别几乎全部出在只有一种关键词的那组，而组合方法在那组不用模型，换哪个模型分数都差不多：'
        f'关键词加模型在 {min(tot["hyb_b"], tot["hyb_v4"], tot["hyb_s"])} 到 {max(tot["hyb_b"], tot["hyb_v4"], tot["hyb_s"])} 之间，路由在 {min(tot["rl_b"], tot["rl_v4"], tot["rl_s"])} 到 {max(tot["rl_b"], tot["rl_v4"], tot["rl_s"])} 之间。</p>',
        f'<p>同一组里，只用关键词不去掉 aromatic 时对 {right("keyword", A)}。aromatic 多半只是在形容残基，不是在说机制，关键词规则把它排在前面会出错。</p>',
        '<h3>2. 单个模型之间的差别不显著，主要来自少数大引文组</h3>',
        f'<p>v4 比 single agent 高 {100 * (tot["v4"] - tot["baseline"]) / n:.1f} 个百分点，陈述规则高 {100 * (tot["stmt"] - tot["baseline"]) / n:.1f} 个百分点，区间都跨过 0。'
        f'{len(big)} 个 8 条以上的引文组只占 {len(big_ids)} 条记录，single agent、v4、陈述规则在里面分别对 {right("baseline", big_ids)}、{right("v4", big_ids)}、{right("stmt", big_ids)}。'
        f'其余 {len(rest)} 条上分别对 {right("baseline", rest)}、{right("v4", rest)}、{right("stmt", rest)}，陈述规则和 single agent 几乎一样，v4 略高。'
        f'这 {len(big)} 个大组里有 {sum(route[clusters[q][0]] == "A" for q in big)} 个属于只有一种关键词的那组，和上一节的结论一致。'
        '一个大引文组里所有记录读的是同一段话，模型对这段话的一次理解会同时决定几十条记录的对错，所以按记录数算的差值看起来大，按引文抽样的区间却很宽。</p>',
        '<h3>3. 策展人对同一突变的拆行给主要标签评分设了上限</h3>',
        f'<p>{len(multi_rows)} 个 PDB 加突变出现在多行，其中 {len(conflict_m)} 个在不同行给了不同的主要机制，涉及 {sum(conflict.values())} 条记录，'
        f'{shared} 个突变的多行来自不同的引文。最典型的是 1PPF 抑制剂 Thr17 的取代：</p>',
        table(['引文', '记录', '策展人主要机制', 'single agent', 'v4', '陈述规则', '陈述规则任一标签'], thr_rows, 'num'),
        f'<p>第二组引文包含第一组的全部文字，除了一处 OCR 差异，后面多了一句关于 His57 的话和一张氢键距离表。{len(both)} 个突变在两组都出现。陈述规则在两组给了同样的判断：'
        'Thr17 的主链羰基在替换后保留，'
        '这段话描述的是野生型里氢键把反应键固定住的作用，没有一条陈述解释这个突变为什么有效应，所以只给关系标签，先氢键后构象。'
        f'只看主要标签时，对同一突变给同样答案的方法，在这 {len(both)} 个突变的两组记录里最多对一半。用任一标签算，陈述规则两组全对。'
        '这部分记录的分数反映的是方法和策展人拆行习惯的吻合程度，不是机制判断的对错。</p>',
        '<h3>4. 氢键和构象之间的取舍</h3>',
        f'<p>策展人主要机制为氢键的 {len(hb)} 条里，single agent 对 {right("baseline", hb)}，v4 对 {right("v4", hb)}，陈述规则对 {right("stmt", hb)}。'
        f'构象的 {len(co)} 条里分别对 {right("baseline", co)}、{right("v4", co)}、{right("stmt", co)}。'
        f'从给出构象的次数也能看出这一点：single agent 给了 {give(sg.CO, "baseline")} 次，v4 {give(sg.CO, "v4")} 次，陈述规则 {give(sg.CO, "stmt")} 次，策展人 {prim[sg.CO]} 次。'
        'v4 和陈述规则要求标签对应被替换改变的相互作用，作者对野生型功能的描述一般不算，这可能是它们少给构象的原因。'
        '两种做法哪一种更符合策展人的本意，需要问策展人，单靠分数判断不了。</p>',
        '<h3>5. 任一标签指标偏向给标签多的方法</h3>',
        f'<p>single agent 平均每条给 {labels_per("baseline")} 个标签，v4 给 {labels_per("v4")} 个，陈述规则给 {labels_per("stmt")} 个。'
        f'任一标签对的次数分别是 {sum(anyok["baseline"].values())}、{sum(anyok["v4"].values())}、{sum(anyok["stmt"].values())}。'
        f'v4 的主要标签比 single agent 多对 {tot["v4"] - tot["baseline"]} 条，任一标签却少对 {sum(anyok["baseline"].values()) - sum(anyok["v4"].values())} 条，因为它给的标签少。比较方法时应以主要标签为准，任一标签只用来看漏掉了多少。</p>',
        '<h3>6. 多数标签依据的是关系，不是因果</h3>',
        f'<p>{len(qorder)} 段引文里只有 {sum(len(v) == 1 for v in qst.values())} 段是单一陈述。500 条记录里，引文明确写出这个突变因果的只有 {sum(st[i]["record_class"] == "causal" for i in ids)} 条，'
        f'推测的因果 {sum(st[i]["record_class"] == "proposed_causal" for i in ids)} 条，只描述了关系的 {sum(st[i]["record_class"] == "relationship_only" for i in ids)} 条，'
        f'完全没有机制陈述、只能靠推断的 {sum(st[i]["record_class"] == "no_mechanism_statement" for i in ids)} 条。'
        '这些类别是模型按陈述规则判断的，还没有人工核对。如果它们大体可靠，那么多数记录的引文只描述了相互作用，没有写出这个突变的因果，策展人的标签在这些记录上包含了策展人自己的推断，'
        '各方法之间的差别也很大程度上是推断习惯的差别。</p>',
        '<h3>7. 成本</h3>',
        f'<p>三种模型方法的输入 token 分别是 single agent {facts["baseline"]["tokens"]:,}、v4 只跑提取 {facts["v4"]["tokens"]:,}、陈述规则 {facts["stmt"]["tokens"]:,}。'
        '陈述规则最贵，因为它要读一份更长的规则，并为每段引文写出全部陈述。组合方法不增加调用。'
        '既然组合方法换哪个模型分数都差不多，只为分数的话用最便宜的模型就够了，本次是 v4 只跑提取。陈述规则的价值在于说明每条记录证据的性质。</p>',
        '<h3>8. 局限</h3>',
        '<ul class="steps">'
        '<li>映射规则是我们自己定的，还没有经过策展人确认，所有分数都依赖这个映射。</li>'
        f'<li>这 500 条包括开发集 {sum(split[i] == "dev" for i in ids)} 条，部分规则和路由是在看过开发集错误之后设计的，所以不能当作在没见过的论文上的估计。</li>'
        '<li>路由的"无提示组也交给模型"这一版本是看过本批结果之后选的。</li>'
        '<li>每种方法只跑了一次，没有测同一方法重复运行的波动。</li>'
        '<li>带审核员的完整 v4 还在补跑，本报告的 v4 只是提取步骤。</li>'
        '<li>陈述规则还不能标出否定某个相互作用作用的陈述，同一段引文在不同批次里的拆分也不完全一致。</li></ul>',
    ]

    srcs = [('输入', INPUTS), ('答案', ANSWERS), ('陈述规则对比', VS_STMT), ('v4 对比', VS_V4), ('路由打分', ROUTING)]
    src = ''.join(f'<li>{E(k)}：<span class="mono">{E(os.path.relpath(p, ROOT))}</span>，SHA-256 <span class="mono">{sha(p)[:12]}…</span></li>' for k, p in srcs)
    src += ''.join(f'<li>{E(name)} 运行输出：<span class="mono">eval/pipeline/runs/{E(run)}/{E(m)}/batch_*/final.jsonl</span></li>' for _, name, run, m in RUNSPEC)
    page = TEMPLATE.format(date=datetime.date.today().isoformat(), n=n, s1='\n'.join(in1), s2='\n'.join(in2), s3='\n'.join(in3),
                           s4='\n'.join(in4), s5='\n'.join(an), src=src,
                           best=NAME[max(tot, key=tot.get)], best_n=max(tot.values()), kw=tot['keyword'], b=tot['baseline'], v4=tot['v4'], stmt=tot['stmt'])
    open(OUT, 'w', encoding='utf-8').write(page)
    print('wrote', OUT, f'{os.path.getsize(OUT):,} bytes')


TEMPLATE = """<title>MutMech 前 500 条评测</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Noto+Sans+SC:wght@400;500;600;700&family=Noto+Serif+SC:wght@700&display=swap">
<style>
/* Layout: one reading column; part one holds facts only, part two the analysis, set apart by a coloured band. */
:root {{
  --bg: #f3f5f7; --panel: #ffffff; --ink: #17202b; --muted: #586473; --line: #d6dce3; --accent: #1c67a3; --tag: #eef2f6;
  --good: #1f7a4d; --bad: #b3362f; --band: #e8eef5;
  --sans: "Noto Sans SC", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", system-ui, sans-serif;
  --serif: "Noto Serif SC", "Songti SC", "STSong", serif;
  --mono: "IBM Plex Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg: #0e1319; --panel: #151c25; --ink: #e4e9ef; --muted: #9aa5b3; --line: #2d3845; --accent: #6eaee4; --tag: #1d2631; --good: #5cc48f; --bad: #f08a83; --band: #18212c; color-scheme: dark; }} }}
:root[data-theme="dark"] {{ --bg: #0e1319; --panel: #151c25; --ink: #e4e9ef; --muted: #9aa5b3; --line: #2d3845; --accent: #6eaee4; --tag: #1d2631; --good: #5cc48f; --bad: #f08a83; --band: #18212c; color-scheme: dark; }}
body {{ margin: 0; background: var(--bg); color: var(--ink); font-family: var(--sans); }}
.wrap {{ max-width: 1100px; margin: 0 auto; display: grid; gap: 40px; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 36px 56px; }}
header {{ display: grid; gap: 10px; }}
.eyebrow {{ margin: 0; font: 500 12px/1.4 var(--mono); letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }}
h1 {{ margin: 0; font-family: var(--serif); font-size: clamp(24px, 3vw, 34px); line-height: 1.25; text-wrap: balance; }}
h2 {{ margin: 0; font-family: var(--serif); font-size: 21px; text-wrap: balance; }}
h3 {{ margin: 8px 0 0; font-size: 15px; font-weight: 600; }}
.part {{ display: grid; gap: 28px; }}
.part-head {{ display: grid; gap: 6px; padding: 14px 16px; background: var(--band); border-left: 4px solid var(--accent); border-radius: 8px; }}
.part-head p {{ margin: 0; font-size: 13.5px; color: var(--muted); line-height: 1.7; }}
.part-label {{ font: 600 12px/1.4 var(--mono); letter-spacing: .08em; color: var(--accent); }}
section.block {{ display: grid; gap: 14px; min-width: 0; }}
.lead, .analysis p {{ margin: 0; max-width: 70ch; font-size: 15px; line-height: 1.85; }}
.note, .small {{ margin: 0; max-width: 76ch; font-size: 13px; line-height: 1.7; color: var(--muted); }}
.grid3 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 16px; }}
.card {{ background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 14px; min-width: 0; display: grid; gap: 10px; align-content: start; }}
.card .tbl {{ border: 0; }}
.tbl {{ overflow-x: auto; background: var(--panel); border: 1px solid var(--line); border-radius: 12px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 13.5px; }}
th, td {{ text-align: left; vertical-align: top; padding: 8px 11px; border-bottom: 1px solid var(--line); }}
th {{ font-weight: 600; font-size: 12.5px; color: var(--muted); white-space: nowrap; }}
tbody tr:last-child td {{ border-bottom: 0; }}
table.num td:not(:first-child), table.num th:not(:first-child) {{ text-align: right; font-family: var(--mono); font-variant-numeric: tabular-nums; white-space: nowrap; }}
table.narrow {{ width: auto; min-width: 300px; }}
table.wide td {{ line-height: 1.65; }}
table.per td {{ font-size: 12.5px; white-space: nowrap; }}
table.per td:nth-child(5) {{ white-space: normal; min-width: 14em; }}
.ok {{ color: var(--good); font-family: var(--mono); }}
.no {{ color: var(--bad); font-family: var(--mono); }}
.code, .mono {{ font-family: var(--mono); font-size: 12.5px; }}
.tag {{ font-family: var(--mono); font-size: 12px; background: var(--tag); border-radius: 4px; padding: 1px 5px; white-space: nowrap; }}
.muted {{ color: var(--muted); }}
.steps {{ margin: 0; padding-left: 1.4em; display: grid; gap: 6px; max-width: 76ch; font-size: 14px; line-height: 1.75; }}
details {{ display: grid; gap: 10px; background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; min-width: 0; }}
summary {{ cursor: pointer; font-size: 14px; font-weight: 600; }}
summary:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 3px; }}
details .tbl {{ border: 0; }}
pre {{ margin: 0; max-height: 520px; overflow: auto; white-space: pre-wrap; overflow-wrap: anywhere; font: 12.5px/1.6 var(--mono); background: var(--tag); padding: 12px; border-radius: 8px; }}
.analysis {{ display: grid; gap: 12px; }}
footer ul {{ margin: 0; padding-left: 1.2em; display: grid; gap: 4px; font-size: 13px; color: var(--muted); }}
</style>

<main class="wrap">
  <header>
    <p class="eyebrow">MutMech · 前 {n} 条有机制的记录 · {date}</p>
    <h1>前 {n} 条记录上十二个系统的评测</h1>
    <p class="lead">这份报告记录在前 {n} 条有策展人机制的记录上，四种基本方法和八种组合的打分。第一部分只列事实：输入、规则、测试方法和原始结果。第二部分是对结果的分析，和事实分开写。
    最高的是{best}，{best_n} 条主要标签对。关键词规则 {kw} 条，single agent {b} 条，v4 只跑提取 {v4} 条，陈述规则 {stmt} 条。</p>
  </header>

  <div class="part">
    <div class="part-head"><span class="part-label">第一部分 · 事实</span><p>这一部分只陈述输入是什么、规则是什么、怎样测的、得到了什么数字，不做解释。</p></div>
    <section class="block"><h2>1. 输入</h2>
{s1}
    </section>
    <section class="block"><h2>2. 规则</h2>
{s2}
    </section>
    <section class="block"><h2>3. 测试方法</h2>
{s3}
    </section>
    <section class="block"><h2>4. 原始结果</h2>
{s4}
    </section>
  </div>

  <div class="part">
    <div class="part-head"><span class="part-label">第二部分 · 分析</span><p>这一部分是对第一部分结果的解释和判断，引用的数字都来自第一部分。</p></div>
    <section class="block analysis">
{s5}
    </section>
  </div>

  <footer><h3>数据来源</h3><ul>{src}<li>报告由 eval/first500/make_scoring_report.py 生成，数字都从上述文件现算，总数和 eval/LOG.md 记录的一致才会生成。</li></ul></footer>
</main>
"""

if __name__ == '__main__':
    main()
