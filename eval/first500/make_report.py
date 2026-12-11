#!/usr/bin/env python3
"""Build eval/first500/first500_report.html: composition of the first 500 scorable inputs, the answer key,
the mechanisms with the keyword rule's words, and the tag mapping rules. Every number is computed here.

Usage: python3 -I eval/first500/make_report.py
"""
import collections, datetime, hashlib, html, json, os, sys

ROOT = '/home/surui-wsl/code/codex'
HERE = os.path.join(ROOT, 'eval', 'first500')
sys.path.insert(0, os.path.join(ROOT, 'eval', 'gold_workbook'))
sys.path.insert(0, os.path.join(ROOT, 'eval', 'routing'))
import score_gold as sg  # noqa: E402
import routing as R  # noqa: E402

E = html.escape
INPUTS = os.path.join(HERE, 'first500_mechanism_inputs.json')
ANSWERS = os.path.join(HERE, 'first500_answers.json')
OUT = os.path.join(HERE, 'first500_report.html')
CODES = [sg.HB, sg.HY, sg.EL, sg.CO, sg.ST, sg.CM, sg.AR, sg.OT]
ZH = {sg.EL: '静电', sg.HB: '氢键', sg.HY: '疏水', sg.AR: '芳香', sg.ST: '空间位阻', sg.CO: '构象', sg.CM: '共价或金属', sg.OT: '其他'}
WORDS = {sg.EL: 'salt bridge、electrostatic、ionic interaction、ionic bond、ionic pair', sg.HB: 'hydrogen bond、h-bond',
         sg.HY: 'van der waals、hydrophobic', sg.AR: 'stacking、cation-π、cation-pi、aromatic', sg.ST: 'steric、clash',
         sg.CM: 'disulfide、metal'}
ROUTE_ZH = {'A': 'A，一个关键词', 'B': 'B，多个关键词', 'C': 'C，只有线索词', 'D': 'D，没有关键词也没有线索'}
NONE_TYPE = [('未记录', {'not documented', 'no documentation'}),
             ('只写了影响大小', {'low impact', 'high impact', 'no impact', 'no effect'}),
             ('明确否定作用或机制', {'no mechanism', 'neutral mutation: no mechanism', 'no contact', 'adds no vanderwaals contacts',
                             'backbone only', 'not hbond', 'no hbonds'})]
CONTESTED = [('hbond-watermediated', '水介导的氢键，算不算直接氢键'), ('electrostatic focusing', '比较合理'),
             ('polar', '极性接触不一定是氢键'), ('polar contact', '极性接触不一定是氢键'),
             ('low impact', '说的是影响小，不是没有作用'), ('not documented', '说的是文献没写，不是没有作用'),
             ('high impact', '影响大反而算成无机制，最可疑'), ('contact', '被忽略，也许应该算疏水'),
             ('contacts', '被忽略，也许应该算疏水'), ('loss of stability', '稳定性下降不一定是构象变化')]


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def kind(t):
    if t in sg.TAG_MAP:
        return 'code', sg.TAG_MAP[t]
    m = sg.VDW_COUNT.match(t)
    if m and int(m.group(2)) > 0:
        return 'code', sg.HY
    if t in sg.NO_MECH:
        return 'none', ''
    if t in sg.DATA_FLAG:
        return 'flag', ''
    return 'ignored', ''


KIND_ZH = {'code': '机制代码', 'none': '无机制', 'flag': '数据问题，不计分', 'ignored': '忽略'}


def bars(rows, total=None):
    top = max(n for _, n in rows) or 1
    out = ['<div class="bars">']
    for label, n in rows:
        share = f'{100 * n / total:.0f}%' if total else ''
        out.append(f'<div class="bar-row"><span class="bar-label">{E(label)}</span>'
                   f'<span class="bar-track"><span class="bar" style="width:{100 * n / top:.1f}%"></span></span>'
                   f'<span class="bar-num">{n}</span><span class="bar-share">{share}</span></div>')
    out.append('</div>')
    return '\n'.join(out)


def table(head, rows, cls=''):
    h = ''.join(f'<th>{E(x)}</th>' for x in head)
    b = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    return f'<div class="tbl"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def main():
    gold, _ = sg.load_gold()
    inputs = json.load(open(INPUTS, encoding='utf-8'))
    answers = json.load(open(ANSWERS, encoding='utf-8'))
    ids = [r['ID'] for r in inputs]
    if ids != [a['ID'] for a in answers]:
        sys.exit('inputs and answers differ in IDs or order')
    ans = {a['ID']: a for a in answers}
    split = {i: s for s in ('dev', 'test', 'reserve') for i in R.read_split(s)}
    n = len(ids)
    mech = [i for i in ids if ans[i]['mapped_codes']]
    none = [i for i in ids if not ans[i]['mapped_codes']]
    papers = len({inp_c.strip().lower() for inp_c in (r['Citation'] for r in inputs)})
    quotes = len({' '.join(r['Quote'].split()) for r in inputs})
    route = collections.Counter(R.route_of(r['Quote']) for r in inputs)
    prim = collections.Counter(ans[i]['mapped_codes'][0] for i in mech)
    anyc = collections.Counter(c for i in mech for c in ans[i]['mapped_codes'])
    multi = sum(len(ans[i]['mapped_codes']) > 1 for i in mech)
    none_type = collections.Counter()
    for i in none:
        tags = set(gold[i]['tags'])
        hit = [name for name, s in NONE_TYPE if tags & s]
        none_type[' + '.join(hit) or '其他'] += 1
    cnt_all = collections.Counter(t for g in gold.values() for t in set(g['tags']))
    cnt_500 = collections.Counter(t for i in ids for t in set(gold[i]['tags']))
    kinds = collections.Counter(kind(t)[0] for t in cnt_all)
    tags_by_code = collections.defaultdict(list)
    for t in sorted(cnt_all, key=lambda t: -cnt_all[t]):
        k, c = kind(t)
        if k == 'code':
            tags_by_code[c].append(t)

    s1 = [f'<p class="lead">按输入表的顺序，取前 {n} 条策展人给了机制的记录，ID 从 {E(ids[0])} 到 {E(ids[-1])}。策展人标"无机制"和不能评分的记录都不在其中。'
          f'它们来自 {papers} 篇论文，共 {quotes} 句不同的引文。</p>',
          '<div class="grid2">',
          '<section class="card"><h3>来自哪个数据集</h3>' + bars([(s, sum(split[i] == s for i in ids)) for s in ('dev', 'test', 'reserve')], n) + '</section>',
          '<section class="card"><h3>分流路线</h3>' + bars([(ROUTE_ZH[r], route[r]) for r in 'ABCD'], n) + '</section>',
          '</div>',
          '<p class="note">分流路线只看引文：一个关键词、多个关键词、只有线索词，或者什么都没有。</p>']

    s2 = [f'<p class="lead">{len(mech)} 条记录都有机制代码，其中 {multi} 条带两个以上代码，排在第一的算主要机制。'
          '因为这批不含"无机制"的记录，评分只适合用视角 A：方法给出的主要机制在策展人的代码里就算对。</p>',
          '<section class="card"><h3>主要机制</h3>' + bars([(f'{ZH[c]} · {c}', prim[c]) for c in CODES if prim[c]], len(mech)) + '</section>',
          table(['机制代码', '作为主要机制', '出现在代码中的任何位置'],
                [[f'<span class="code">{c}</span> {ZH[c]}', str(prim[c]), str(anyc[c])] for c in CODES], 'num')]

    rows3 = []
    for c in CODES:
        words = E(WORDS.get(c, '')) if c in WORDS else '<span class="muted">没有，关键词规则给不出这一类</span>'
        tags = '、'.join(f'<span class="tag">{E(t)}</span>' for t in tags_by_code.get(c, []))
        if c == sg.HY:
            tags += '、<span class="tag">adds/loses N vanderwaals contacts</span>，N 大于 0'
        rows3.append([f'<span class="code">{c}</span><br>{ZH[c]}', words, tags or '<span class="muted">无</span>', str(prim[c])])
    s3 = ['<p class="lead">同一种机制有两套"词"：关键词规则在引文里找的词，以及策展人在 Mechanism 列里写的标签。'
          '前者决定方法输出什么，后者经过映射成为答案。</p>',
          table(['机制', '关键词规则匹配的词', '映射到它的策展标签', '本批主要机制'], rows3, 'wide'),
          '<p class="note">关键词规则不区分大小写，按词在引文中第一次出现的先后排序，第一个算主要机制；一个都没匹配到就不输出，按视角 C 等于判为无机制。'
          '"aromatic"常常只是用来形容残基，分流时只在没有其他关键词时才计入。</p>']

    steps = ['把 Mechanism 列里方括号中的标签逐个拆出来，转成小写，合并多余空格。',
             '只要有一个标签能映射到机制代码，这条记录就有机制，代码按策展人写的顺序排列并去重，第一个算主要机制。',
             '一个标签都没有，不计分。',
             '有数据问题标签，比如 skipped、tcr/pmhc，不计分。',
             '有"无机制"一类的标签，比如 low impact、not documented，算无机制，代码为空。',
             '剩下只有忽略类标签的，比如 note、info，不计分。']
    contested = [[f'<span class="tag">{E(t)}</span>', KIND_ZH[kind(t)[0]] + (f'：{ZH[kind(t)[1]]}' if kind(t)[1] else ''),
                  str(cnt_all[t]), str(cnt_500[t]), E(note)] for t, note in CONTESTED if t in cnt_all]
    full = []
    order = {'code': 0, 'none': 1, 'flag': 2, 'ignored': 3}
    for t in sorted(cnt_all, key=lambda t: (order[kind(t)[0]], kind(t)[1], -cnt_all[t], t)):
        k, c = kind(t)
        full.append([f'<span class="tag">{E(t)}</span>', KIND_ZH[k], f'<span class="code">{c}</span>' if c else '', str(cnt_all[t]), str(cnt_500[t])])
    s4 = [f'<p class="lead">映射表把策展人手写的 {len(cnt_all)} 种标签翻译成 8 类机制代码、"无机制"或"不计分"。'
          '规则写在 eval/gold_workbook/score_gold.py 开头，目前还没有经过策展人确认。</p>',
          '<ol class="steps">' + ''.join(f'<li>{E(x)}</li>' for x in steps) + '</ol>',
          table(['归到', '标签种数'], [[KIND_ZH[k], str(kinds[k])] for k in ('code', 'none', 'flag', 'ignored')], 'num narrow'),
          '<h3>需要策展人确认的条目</h3>',
          table(['标签', '现在归为', '全部数据记录数', '本批记录数', '可能的争议'], contested, 'wide'),
          f'<details><summary>全部 {len(cnt_all)} 种标签</summary>' +
          table(['标签', '归到', '代码', '全部数据记录数', '本批记录数'], full, 'wide') + '</details>']

    files = [('输入', INPUTS), ('答案', ANSWERS), ('映射规则', sg.__file__)]
    src = ''.join(f'<li>{E(k)}：<span class="mono">{E(os.path.relpath(p, ROOT))}</span>，SHA-256 <span class="mono">{sha(p)[:12]}…</span></li>' for k, p in files)
    page = TEMPLATE.format(date=datetime.date.today().isoformat(), n=n, s1='\n'.join(s1), s2='\n'.join(s2), s3='\n'.join(s3), s4='\n'.join(s4), src=src)
    open(OUT, 'w', encoding='utf-8').write(page)
    print('wrote', OUT)


TEMPLATE = """<title>MutMech 前 500 条答案</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Noto+Sans+SC:wght@400;500;600;700&family=Noto+Serif+SC:wght@700&display=swap">
<style>
/* Layout: a single reading column of four sections; distributions as quiet horizontal bars, tables for lookups. */
:root {{
  --bg: #f3f5f7; --panel: #ffffff; --ink: #17202b; --muted: #586473; --line: #d6dce3; --bar: #1c67a3; --track: #e6ebf0; --tag: #eef2f6;
  --sans: "Noto Sans SC", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", system-ui, sans-serif;
  --serif: "Noto Serif SC", "Songti SC", "STSong", serif;
  --mono: "IBM Plex Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg: #0e1319; --panel: #151c25; --ink: #e4e9ef; --muted: #9aa5b3; --line: #2d3845; --bar: #6eaee4; --track: #222c38; --tag: #1d2631; color-scheme: dark; }} }}
:root[data-theme="dark"] {{ --bg: #0e1319; --panel: #151c25; --ink: #e4e9ef; --muted: #9aa5b3; --line: #2d3845; --bar: #6eaee4; --track: #222c38; --tag: #1d2631; color-scheme: dark; }}
body {{ background: var(--bg); color: var(--ink); font-family: var(--sans); }}
.wrap {{ max-width: 1040px; margin: 0 auto; display: grid; gap: 36px; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 36px 56px; }}
header {{ display: grid; gap: 8px; }}
.eyebrow {{ margin: 0; font: 500 12px/1.4 var(--mono); letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }}
h1 {{ margin: 0; font-family: var(--serif); font-size: clamp(24px, 3vw, 34px); line-height: 1.25; text-wrap: balance; }}
h2 {{ margin: 0 0 12px; font-family: var(--serif); font-size: 21px; text-wrap: balance; }}
h3 {{ margin: 0 0 10px; font-size: 15px; font-weight: 600; }}
section.block {{ display: grid; gap: 14px; min-width: 0; }}
.lead {{ margin: 0; max-width: 64ch; font-size: 15px; line-height: 1.8; }}
.note, .small {{ margin: 0; max-width: 70ch; font-size: 13px; line-height: 1.7; color: var(--muted); }}
.grid3 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); gap: 16px; }}
.grid2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 400px), 1fr)); gap: 16px; }}
.card {{ background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 16px; min-width: 0; display: grid; gap: 10px; align-content: start; }}
.bars {{ display: grid; gap: 8px; }}
.bar-row {{ display: grid; grid-template-columns: minmax(0, 11em) 1fr 3em 3em; align-items: center; gap: 8px; font-size: 13px; }}
.bar-label {{ min-width: 0; overflow-wrap: anywhere; }}
.bar-track {{ height: 10px; background: var(--track); border-radius: 5px; overflow: hidden; }}
.bar {{ display: block; height: 100%; background: var(--bar); border-radius: 5px; }}
.bar-num {{ text-align: right; font-family: var(--mono); font-variant-numeric: tabular-nums; }}
.bar-share {{ text-align: right; font-family: var(--mono); font-size: 12px; color: var(--muted); }}
.tbl {{ overflow-x: auto; background: var(--panel); border: 1px solid var(--line); border-radius: 12px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 13.5px; }}
th, td {{ text-align: left; vertical-align: top; padding: 9px 12px; border-bottom: 1px solid var(--line); }}
th {{ font-weight: 600; font-size: 12.5px; color: var(--muted); white-space: nowrap; }}
tbody tr:last-child td {{ border-bottom: 0; }}
table.num td:not(:first-child), table.num th:not(:first-child) {{ text-align: right; font-family: var(--mono); font-variant-numeric: tabular-nums; }}
table.narrow {{ width: auto; min-width: 280px; }}
table.wide td {{ line-height: 1.7; }}
.code {{ font-family: var(--mono); font-size: 12.5px; }}
.tag {{ font-family: var(--mono); font-size: 12px; background: var(--tag); border-radius: 4px; padding: 1px 5px; white-space: nowrap; }}
.muted {{ color: var(--muted); }}
.mono {{ font-family: var(--mono); font-size: 12.5px; }}
.steps {{ margin: 0; padding-left: 1.4em; display: grid; gap: 6px; max-width: 70ch; font-size: 14px; line-height: 1.7; }}
details {{ display: grid; gap: 10px; }}
summary {{ cursor: pointer; font-size: 14px; font-weight: 600; }}
summary:focus-visible {{ outline: 2px solid var(--bar); outline-offset: 3px; }}
footer ul {{ margin: 0; padding-left: 1.2em; display: grid; gap: 4px; font-size: 13px; color: var(--muted); }}
@media (max-width: 520px) {{ .bar-row {{ grid-template-columns: minmax(0, 8em) 1fr 2.6em 2.8em; }} }}
</style>

<main class="wrap">
  <header>
    <p class="eyebrow">MutMech · 前 {n} 条有机制的记录 · {date}</p>
    <h1>前 {n} 条答案的构成与映射规则</h1>
    <p class="lead">这份报告说明 first500 这批记录由什么组成、答案里有哪些机制，以及策展人的标签是怎样映射成机制代码的。</p>
  </header>
  <section class="block"><h2>这 {n} 条输入的构成</h2>
{s1}
  </section>
  <section class="block"><h2>这批答案的构成</h2>
{s2}
  </section>
  <section class="block"><h2>机制和匹配的词</h2>
{s3}
  </section>
  <section class="block"><h2>映射规则</h2>
{s4}
  </section>
  <footer><h3>数据来源</h3><ul>{src}<li>报告由 eval/first500/make_report.py 生成，数字都从上述文件现算。</li></ul></footer>
</main>
"""

if __name__ == '__main__':
    main()
