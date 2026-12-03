"""Drawings and tables for final.py, the whole talk: charts of the results, the need-to-outcome tables, the lists
of experiments and the closing cards. Diagrams of the pipelines and of the terms come from pipeline_parts.py and
terms_parts.py.

Charts follow one set of rules: bars at most 22 units thick with a rounded data end, one hue for the thing a chart
is about and a quiet grey-blue for context, values written at the bar tips in the text colour, hairline grids, and a
<title> on every mark so that hovering shows its exact numbers. Every number is from eval/LOG.md.
Everything is returned as a single line of HTML, and this file is not traced.
"""
import html

from pipeline_parts import _box, _esc, _figure, _link, _row, _thumb


# ---- small HTML pieces ------------------------------------------------------------------------------------------
def chain_strip():
    """The thread of the talk: research need, harness change, use in the research, measured outcome."""
    parts = [('Research need', 'rose'), ('Harness change', 'teal'), ('Use in the research', 'indigo'), ('Measured outcome', 'coral')]
    return '<div class="fx-chain">' + '<i></i>'.join(f'<span class="fl-c-{c}">{_esc(t)}</span>' for t, c in parts) + '</div>'


def demo_link():
    """A card that opens the animated walk through one record."""
    return ('<a class="fx-demo" href="demo.html"><strong>Watch one record</strong><span>A page of a paper, the sentence found on it, the agent at work, '
            'and the mechanism next to the structure. 36 seconds.</span><em>Play ▸</em></a>')


def _table(head, rows, cls=''):
    """An HTML table; a cell may be a string or (bold first line, small second line)."""
    def cell(c):
        return f'<strong>{_esc(c[0])}</strong><small>{_esc(c[1])}</small>' if isinstance(c, tuple) else _esc(c)
    h = ''.join(f'<th>{_esc(x)}</th>' for x in head)
    b = ''.join('<tr>' + ''.join(f'<td>{cell(c)}</td>' for c in r) + '</tr>' for r in rows)
    return f'<div class="fx-table {cls}"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def part_banner(current):
    """The opening of a part: its number, title and one line. Where the talk stands is shown once, in the bar at the top."""
    k, title, line, color = PARTS[current]
    return f'<div class="fx-part fl-c-{color}" data-part="{current}"><b>{k}</b><div><strong>{_esc(title)}</strong>{f"<span>{_esc(line)}</span>" if line else ""}</div></div>'


PARTS = [('0', 'Background', '', 'brand'),
         ('1', 'Agent Harness', '', 'brand'),
         ('2', 'Experiment and Findings', '', 'brand'),
         ('3', 'More Data', '', 'brand'),
         ('4', 'Demo and Limitations', '', 'brand')]   # every part takes the one structural colour; colour inside the figures carries meaning


def section(number, title, color=None):
    """The header of a section: its number on a chip in the colour of its part, and its title. pipeline.css and
    final.css turn everything up to the next header into one white card under it. A section outside the four
    parts gives its chip text and colour itself."""
    color = color or PARTS[int(number.split('.')[0])][3]
    return f'<h2 class="fx-sec fl-c-{color}"><b>{_esc(number)}</b><span>{_esc(title)}</span></h2>'


def question(sentence):
    """The research question, set apart from the text around it."""
    return f'<div class="fx-q">{_esc(sentence)}</div>'


TERMS = {'Mutation': ('one amino acid of a protein is replaced by another.', 'D364A: Asp at position 364 becomes Ala', 'rose'),
         'PDB': ('the public archive of solved 3-D protein structures.', 'Entry 1A22: a hormone bound to its receptor', 'blue'),
         'Mechanism': ('why the mutation changes binding: the interaction it removes or alters.', 'Here: electrostatic', 'indigo')}


def term(name):
    """One term as a line of its own: the name, one sentence, and the running example under it."""
    what, example, color = TERMS[name]
    return f'<div class="fx-term fl-c-{color}"><strong>{_esc(name)}</strong>: {_esc(what)}<em>{_esc(example)}</em></div>'


def mechanism_labels():
    """The eight mechanism labels in a row, each with its small drawing, and a line saying they are not explained here."""
    from terms_parts import label_gallery
    return f'<div class="fx-labels"><p><b>The eight mechanism labels we use.</b> We do not go through them one by one in this talk.</p>{label_gallery()}</div>'


def terms_figure():
    """How the terms and a quote hang together, on the running example: a quote from a paper above; the structure,
    the mutation and the mechanism in a row below. final.css sets it to the right of the term lines that follow."""
    body = _box(0, 0, 600, 84, 'Quote: a sentence in a paper', ['“hGH Arg64 interacts with Asp164 and Glu44', 'of the receptor.”'], 'gold')
    nodes = [(0, 'PDB entry', '1A22', 'complex', 'blue'), (215, 'Mutation', 'D364A', 'mutation', 'rose'), (430, 'Mechanism', 'electrostatic', 'charge', 'indigo')]
    y, w, h = 168, 170, 128
    for x, title, line, thumb, color in nodes:
        body += (f'<g class="fl-c-{color}"><rect class="fl-node" x="{x}" y="{y}" width="{w}" height="{h}" rx="9"/>' + _thumb(thumb, x + 8, y + 8, w - 16, 60, 1.2)
                 + f'<text class="fl-t" x="{x + 12}" y="{y + 92}">{_esc(title)}</text><text class="fl-s" x="{x + 12}" y="{y + 112}">{_esc(line)}</text></g>')
    body += _link(170, y + h // 2, 215, y + h // 2, 'blue') + _link(385, y + h // 2, 430, y + h // 2, 'rose')
    body += '<text class="fl-s fl-mid2" x="192" y="216">holds</text><text class="fl-s fl-mid2" x="407" y="216">has a</text>'
    body += _down(300, 84, 300, y, 'gold', 'is about', 1) + _down(480, 84, 515, y, 'gold', 'explains', 1)
    figure = _figure(600, 300, body, 'A quote in a paper is about a mutation and explains its mechanism; the PDB entry holds the structure in which the mutated residue sits')
    return f'<div class="fx-termfig">{figure}</div>'


def title_block(title):
    """The bar that stays at the top of the talk: its title and the four parts in a row. lecture.js writes the part and
    the section on show to the page (data-part, --fx-here) and final.css marks them here."""
    road = '<i></i>'.join(f'<span class="fl-c-{c}">{_esc(t)}</span>' for _, t, _, c in PARTS)
    return f'<div class="fx-top"><strong>{_esc(title)}</strong><nav>{road}</nav><em></em></div>'


def terms_cards():
    """The four terms the talk needs, each in one sentence with the running example."""
    terms = [('Mutation', 'One amino acid of a protein is replaced by another.', 'D364A: Asp at position 364 becomes Ala', 'rose'),
             ('Wild type', 'The protein as found in nature. The mutant is compared against it.', 'Asp at position 364', 'blue'),
             ('Mechanism', 'Why the mutation changes binding: the interaction it removes or alters.', 'electrostatic: a charged pair is lost', 'indigo'),
             ('PDB entry', 'One solved 3-D structure in the public Protein Data Bank.', '1A22: growth hormone with its receptor', 'gold')]
    cards = [f'<div class="fx-card fl-c-{c}"><strong>{_esc(t)}</strong><span>{_esc(d)}</span><em>{_esc(e)}</em></div>' for t, d, e, c in terms]
    return '<div class="fx-cards fx-n4 fx-terms">' + ''.join(cards) + '</div>'


def versions_table():
    """How the two ways of labelling a record differ."""
    head = ['', 'Single agent', 'Pipeline with reviewer']
    rows = [('Agents', 'One', 'An extractor and a reviewer'),
            ('Shared rules and validator', 'None', 'Yes: a rules file and a script that checks every record'),
            ('What a label names', "The interaction the quote names; if none, the likeliest from the residue's chemistry",
             'Any interaction of the residue, as the curators do, including backbone and kept contacts'),
            ('When the evidence is thin', 'Still answers', 'Still answers, marked as a weak inference'),
            ('How it runs', 'One Codex call per batch', 'A script, one fresh Codex call per role')]
    return _table(head, rows, 'fx-diff')


def analogy():
    """Stated or not stated: a story and a paper side by side. The two paper lines are the halves of one sentence."""
    rows = [('Stated', 'green', '“Snow White ate the poisoned apple.”', 'Find the words and read the answer off.',
             '“Arg43 makes hydrogen bonds with hGH Asp171 and Thr175 …”', 'The interaction is named: hydrogen bonds.'),
            ('Not stated', 'gold', '“She took one bite and fell to the floor.”', 'The answer has to be inferred.',
             '“… hGH Arg64 interacts with Asp164 and Glu44 of the receptor.”', 'No interaction is named. It has to be inferred.')]
    out = '<div class="fx-an"><div></div><div class="fx-an-h">In a story: did she eat the apple?</div><div class="fx-an-h">In a paper: which interaction?</div>'
    for kind, color, story, s_note, paper, p_note in rows:
        out += f'<div class="fx-an-k fl-c-{color}">{kind}</div>'
        out += f'<div class="fx-an-c fl-c-{color}"><q>{_esc(story)}</q><span>{_esc(s_note)}</span></div>'
        out += f'<div class="fx-an-c fl-c-{color}"><q>{_esc(paper)}</q><span>{_esc(p_note)}</span></div>'
    return out + '</div>'


def keyword_example(found=True):
    """The keyword rule on one of the two example quotes: the one with a keyword, or the one without."""
    if found:
        row = '<q>“Arg43 makes <mark>hydrogen bonds</mark> with hGH Asp171 and Thr175 …”</q><i></i><em class="fl-c-teal">hydrogen bonding</em>'
    else:
        row = '<q>“… hGH Arg64 interacts with Asp164 and Glu44 of the receptor.”</q><i></i><em class="fl-c-slate">no keyword: no answer</em>'
    return f'<div class="fx-kw"><div>{row}</div></div>'


def keyword_rule():
    """The keyword rule itself: the words it looks for in a quote and the label each gives."""
    rules = [('salt bridge · electrostatic · ionic pair', 'electrostatic'), ('hydrogen bond · H-bond', 'hydrogen bonding'),
             ('van der Waals · hydrophobic', 'hydrophobic'), ('stacking · cation-π · aromatic', 'aromatic'),
             ('steric · clash', 'steric'), ('disulfide · metal', 'covalent or metal')]
    rows = ''.join(f'<div><span>{_esc(words)}</span><i></i><em class="fl-c-teal">{_esc(label)}</em></div>' for words, label in rules)
    return f'<div class="fx-kw fx-kwrule"><p>Keyword found in the quote <b>→</b> label. No keyword: no answer.</p>{rows}</div>'


def structure_flow():
    """What the structure check does with a quote that names several interactions."""
    body = _box(0, 30, 310, 76, 'The quote names several interactions', ['for example, hydrogen bonds and', 'a salt bridge'], 'gold')
    body += _box(366, 30, 330, 76, 'Check the PDB structure', ['Which of these interactions does', 'the mutated residue actually form?'], 'blue', 'step')
    body += _box(770, 0, 280, 62, 'Only one is found', ['use it as the label'], 'blue')
    body += _box(770, 76, 280, 62, 'None or several are found', ['the agent decides'], 'magenta')
    body += _link(310, 68, 366, 68, 'gold') + _link(696, 68, 770, 31, 'blue') + _link(696, 68, 770, 107, 'magenta')
    return _figure(1050, 142, body, 'When a quote names several interactions, the structure check looks up which of them the mutated residue actually forms in the PDB structure: if only one is found it becomes the label, otherwise the agent decides')


def retrieval_flow():
    """Jerry Xiao's preprocessing pipeline, from his slide: three steps, each with a small drawing, and what each
    hands on. The last output is shown as what it is: a quote, the input of the labelling."""
    steps = [('1 · Find papers', ['Search and download biomedical', 'papers from open-access sources'], 'web', 'teal'),
             ('2 · Screen papers', ['Use rules and AI to identify', 'mutation-related content'], 'filter', 'indigo'),
             ('3 · Extract results', ['Extract relevant sentences', 'with surrounding context'], 'explain', 'coral')]
    outs = [('Papers', [], 'teal', 46), ('Mutation candidates', [], 'indigo', 46),
            ('Extracted text: a quote', ['“hGH Arg64 interacts with Asp164 and', 'Glu44 of the receptor.”'], 'gold', 84)]
    w, h, body = 300, 146, ''
    for k, ((title, lines, thumb, color), (out, quote, out_color, out_h)) in enumerate(zip(steps, outs)):
        x = k * 375
        if k:
            body += _link(x - 75, h // 2, x, h // 2, steps[k - 1][3])
        body += (f'<g class="fl-c-{color}"><rect class="fl-node" x="{x}" y="0" width="{w}" height="{h}" rx="9"/>' + _thumb(thumb, x + 8, 8, w - 16, 62, 1.25)
                 + f'<text class="fl-t" x="{x + 13}" y="94">{_esc(title)}</text>'
                 + ''.join(f'<text class="fl-s" x="{x + 13}" y="{113 + 17 * n}">{_esc(l)}</text>' for n, l in enumerate(lines)) + '</g>')
        body += _down(x + 150, h, x + 150, h + 34, color) + _box(x, h + 34, w, out_h, out, quote, out_color)
    return _figure(1050, h + 34 + 88, body, 'The preprocessing pipeline: find papers on open-access sources, which gives papers; screen papers with rules and AI, which gives mutation candidates; '
                   'extract results, which gives the extracted text, a quote such as: hGH Arg64 interacts with Asp164 and Glu44 of the receptor')


def retrieval_results():
    """The preliminary numbers of the preprocessing pipeline, from Jerry Xiao's slide."""
    stats = [('50', 'Papers processed'), ('43', 'Candidates after filtering'), ('14,861', 'Total token usage'), ('424.6', 'Avg. tokens per completed API call')]
    cards = ''.join(f'<div class="fx-card fl-c-slate"><b>{n}</b><strong>{_esc(t)}</strong></div>' for n, t in stats)
    return f'<div class="fx-kinds"><div class="fx-cards fx-n4">{cards}</div></div>'


def placeholder(who, what):
    """A marked gap in the talk that another speaker fills."""
    return f'<div class="fx-hold"><strong>{_esc(who)}</strong><span>{_esc(what)}</span></div>'


def assume_cards():
    """What the study takes as given, what it tests and what it leaves open, one sentence each."""
    cards = [('We take as given', "The curators' labels are the reference.", 'slate'),
             ('We test', 'The quote, the PDB entry and the mutation are enough to decide the mechanism.', 'indigo'),
             ('Not tested yet', 'That what works for one quote extends to a whole paper.', 'gold')]
    return '<div class="fx-cards fx-n3 fx-terms">' + ''.join(f'<div class="fx-card fl-c-{c}"><strong>{_esc(t)}</strong><span>{_esc(d)}</span></div>' for t, d, c in cards) + '</div>'


def _flow_rows(rows, widths, colors, kinds, heads=None, row_h=64, gap=12, link=44):
    """Rows of boxes joined by arrows, one row per line of thought. rows: [[(title, [lines]), ...]]."""
    body, top = '', 0
    xs = [sum(widths[:k]) + k * link for k in range(len(widths))]
    if heads:
        body += ''.join(f'<text class="ch-h" x="{x}" y="14">{_esc(h)}</text>' for x, h in zip(xs, heads))
        top = 28
    for r, row in enumerate(rows):
        y = top + r * (row_h + gap)
        for k, (title, lines) in enumerate(row):
            if k:
                body += _link(xs[k - 1] + widths[k - 1], y + row_h // 2, xs[k], y + row_h // 2, colors[k - 1])
            body += _box(xs[k], y, widths[k], row_h, title, lines, colors[k], kinds[k])
    return body, top + len(rows) * (row_h + gap) - gap


def _down(x1, y1, x2, y2, color, label=None, side=1):
    """A connector that runs downwards and ends in an arrowhead; label, if any, sits beside its lower end."""
    mid = (y1 + y2) / 2
    out = f'<g class="fl-c-{color}"><path class="fl-link" d="M{x1} {y1}C{x1} {mid:.0f} {x2} {mid:.0f} {x2} {y2 - 7}"/><path class="fl-tip" d="M{x2} {y2}l-4.5 -8h9z"/>'
    if label:
        out += f'<text class="fl-lab{" fl-start" if side > 0 else ""}" x="{x2 + 9 * side}" y="{y2 - 12}">{_esc(label)}</text>'
    return out + '</g>'


def _panel(x, w, h, name, cls=''):
    """A panel of the harness figure with its name on a tag, as in the overview columns."""
    tag_w = len(name) * 8.6 + 20
    return (f'<rect class="fl-panel {cls}" x="{x}" y="0" width="{w}" height="{h}" rx="12"/><rect class="fl-tag" x="{x + 10}" y="10" width="{tag_w:.0f}" height="22" rx="6"/>'
            f'<text class="fl-tagt" x="{x + 10 + tag_w / 2:.0f}" y="25">{name.upper()}</text>')


def _numbered(n, x, y, w, h, title, lines, color, kind='step'):
    """A step of the pipeline with its number on the corner."""
    return _box(x, y, w, h, title, lines, color, kind) + f'<g class="fl-c-{color}"><circle class="fl-num" cx="{x}" cy="{y}" r="10"/><text class="fl-numt" x="{x}" y="{y + 4}">{n}</text></g>'


def harness_flow():
    """The harness in three panels: what goes in, the pipeline, what comes out. Inside the pipeline the three steps
    run in order and the third branches on what the quote names; only one branch calls the model."""
    h = 392
    go = lambda x: f'<path class="hf-go" d="M{x} {h / 2 - 7}h12v-9l15 16-15 16v-9h-12z"/>'
    b = _panel(0, 226, h, 'Input') + _panel(260, 530, h, 'Pipeline', 'hf-mid') + _panel(824, 226, h, 'Output') + go(229) + go(793)
    rows = (88, 174, 260)
    for y, node in zip(rows, [('Mutation', 'D364A, chain B', 'mutation', 'rose'), ('PDB entry', '1A22', 'complex', 'blue'), ('Evidence', 'a quote or a paper', 'quote', 'gold')]):
        b += _row(10, y, 206, 64, *node)
    for y, node in zip(rows, [('Mechanism label', 'electrostatic', 'charge', 'indigo'), ('Explanation', 'why this label', 'explain', 'coral'), ('Structure view', 'the site in 3-D', 'site', 'blue')]):
        b += _row(834, y, 206, 64, *node)
    b += _numbered(1, 276, 54, 236, 66, 'Check the input', ['the mutation matches the residue', 'at that position in the structure'], 'teal')
    b += _link(512, 87, 540, 87, 'teal')
    b += _numbered(2, 540, 54, 236, 66, 'Locate the evidence', ['the sentences that name', 'the residue'], 'teal')
    b += '<g class="fl-c-teal"><path class="fl-link" d="M560 120v14a10 10 0 0 1-10 10H379a10 10 0 0 0-10 10v62"/><path class="fl-tip" d="M369 226l-4.5 -8h9z"/></g>'
    b += _numbered(3, 276, 226, 186, 66, 'Decide the mechanism', ['what does the quote name?'], 'indigo', 'ask')
    b += _link(462, 259, 558, 197, 'gold', 'one') + _box(558, 172, 218, 50, 'Take its class', ['no model call'], 'gold', 'step')
    b += _link(462, 259, 558, 259, 'blue', 'several') + _box(558, 234, 218, 50, 'PDB contacts pick one', ['the one the residue forms'], 'blue', 'step')
    b += _link(462, 259, 558, 343, 'magenta', 'none') + _box(558, 312, 218, 62, 'LLM agent reads the quote', ['one model call'], 'magenta', 'step')
    b += _down(612, 284, 612, 312, 'blue', 'not settled')
    b += '<g class="fl-c-magenta"><rect class="hf-chip" x="708" y="303" width="60" height="18" rx="6"/><text class="hf-chipt" x="738" y="316">AGENT</text></g>'
    return _figure(1050, h, b, 'The harness in three panels. Input: the mutation, the PDB entry and the evidence, a quote or a paper. Pipeline: check the input, locate the evidence, '
                   'then decide the mechanism by what the quote names: one interaction gives its class with no model call, several are settled by the PDB contacts, and the LLM agent reads the quote '
                   'when none is named or the contacts do not settle it. Output: the mechanism label, its explanation and a view of the site on the structure')


def changes_flow():
    """What the research needed, what we changed in the harness, and what was measured: one row per change."""
    rows = [[('Labels we can score', ["against the curators' table"]), ('Shared rules and a validator', ['one label set, every record checked']), ('Every system scored', ['on the same 500 records'])],
            [('A quote is often not enough', ['it does not name the interaction']), ('Evidence router', ['keyword, structure or agent, by quote']), ('83.8% right', ['single agent alone: 71.8%'])],
            [('Long runs break', ['at the Codex usage limit']), ('Checkpoints and resume', ['wait, retry, continue']), ('Every run finished', ['500 of 500 records'])],
            [('Numbers we can trust', ['and rebuild later']), ('Run record and reproduce command', ['model, tokens, file hashes']), ('9 of 9 checks pass', ['346 agent commands audited'])]]
    body, h = _flow_rows(rows, [290, 350, 322], ['rose', 'teal', 'coral'], ['data', 'step', 'data'], ['Research need', 'What we changed', 'Measured outcome'])
    return _figure(1050, h + 4, body, 'Four changes to the harness, each with the research need behind it and the outcome measured')


def setup_flow():
    """The task and its scoring, on the running example: the input of one record, the label a method returns, and
    the hand-assigned label it is compared with."""
    body = _box(0, 0, 400, 116, 'Input: one record', ['Quote: “hGH Arg64 interacts with Asp164 and', 'Glu44 of the receptor.”', 'Mutation: D364A · PDB entry: 1A22'], 'gold')
    body += _box(462, 22, 250, 72, 'Method under test', ['for example, the keyword rule'], 'teal', 'step')
    body += _box(774, 22, 276, 72, 'Output: a mechanism label', ['electrostatic'], 'indigo')
    body += _box(0, 152, 400, 72, 'Reference label', ['electrostatic · assigned by hand, hidden from the method'], 'slate')
    body += _box(774, 152, 276, 72, 'Correct if the two labels match', [], 'green')
    body += _link(400, 58, 462, 58, 'gold') + _link(712, 58, 774, 58, 'teal') + _link(400, 188, 774, 188, 'slate') + _down(912, 94, 912, 152, 'indigo')
    return _figure(1050, 228, body, 'A method takes the quote, the mutation and the PDB entry of one record and returns a mechanism label, which is correct if it matches the hand-assigned reference label that the method never sees')


def quote_kinds():
    """The 500 quotes in three groups, by how many interactions the quote names."""
    kinds = [(323, 'The quote names one interaction', '“… makes hydrogen bonds with …”', 'gold'),
             (83, 'The quote names several', 'two or more interaction words in one quote', 'blue'),
             (94, 'The quote names none', '“… interacts with …”', 'magenta')]
    bar = ''.join(f'<i class="fl-c-{c}" style="flex:{n}"></i>' for n, _, _, c in kinds)
    cards = ''.join(f'<div class="fx-card fl-c-{c}"><b>{n}</b><strong>{_esc(t)}</strong><span>{_esc(e)}</span></div>' for n, t, e, c in kinds)
    return f'<div class="fx-kinds"><div class="fx-kinds-bar">{bar}</div><div class="fx-cards fx-n3">{cards}</div></div>'


def needs_cards():
    """The five research needs that drove the harness changes."""
    needs = [('Scorable', "A mechanism label per record that can be scored against the curators' column", 'rose'),
             ('Evidence-backed', 'Labels tied to the text of the quote and to a definite residue', 'gold'),
             ('Recoverable', 'Long runs stopped several times at the Codex usage limit', 'teal'),
             ('Affordable', 'A second agent more than doubles the tokens spent on each record', 'coral'),
             ('Reproducible', 'A new session has to reach the same numbers', 'indigo')]
    cards = [f'<div class="fx-card fl-c-{c}"><b>{k}</b><strong>{_esc(t)}</strong><span>{_esc(d)}</span></div>' for k, (t, d, c) in enumerate(needs, 1)]
    return '<div class="fx-cards fx-five">' + ''.join(cards) + '</div>'


CHAINS = [
    ("Follow the curators' convention", 'Shared rules and a validator: always give a mechanism, mark thin evidence as weak inference; an extractor and a reviewer, one fresh Codex call per role',
     'Same-record comparison, 72 records', '80.6% (58 of 72) against 75.0% for the single agent: +5.6 points [0, +15.3], not conclusive'),
    ('Affordable runs', 'Reviewer removed after an ablation', '98 records, then 244 of the first 500',
     'The reviewer changed no primary label and used more than half of the input tokens'),
    ('Recoverable runs', 'Checkpoints, resume, wait at the usage limit, retry on HTTP 429', 'The three first-500 agent runs',
     'All finished 500 of 500; two were stopped by the usage limit and resumed'),
    ('No leaked labels', 'Forbidden folders; model, sandbox and file hashes recorded per call; audit of shell commands',
     '346 commands in three runs', 'None touched labels, scoring code or other runs'),
    ('A quote that is not enough', 'Evidence router: keyword class, PDB contacts or an agent, by what the quote names', 'First 500',
     '83.8% (419 of 500) for the evidence router; single agent 71.8%'),
    ('Does the quote state it?', 'Statement rules: split the quote, class each statement', 'First 500',
     '100 of 500 records have a quote that states or proposes a cause'),
    ('Reproducible, deliverable', 'MutMech command line and local GUI, with a reproduce command', 'Live demo',
     '9 of 9 checks pass with no model call'),
]


def chain_table():
    """Research need, harness change, where it was used and what was measured, one row per change."""
    return _table(['Research need', 'Harness change', 'Used in', 'Measured outcome'], CHAINS, 'fx-chain-table')


EXPERIMENTS = {
    'versions': (['Experiment', 'Records', 'Result'], [
        (('Same-record comparison', 'Pipeline with reviewer, single agent, keyword rule'), '98, of which 72 scorable', 'Right: pipeline 58, single agent 54, keyword rule 54'),
        (('Reviewer ablation', 'Labels before and after review'), '98', '1 record sent back; no label changed'),
        (('Pipeline with reviewer on the first 500', 'Stopped at 10 of 21 batches'), '244', '23 sent back; no primary label changed; 203 right before and after review')]),
    'router': (['Experiment', 'Records and calls', 'Result'], [
        (('Keyword rule on every record', 'No model'), '980 scorable', '66.3% overall; dev 63.2%, test 75.5%, reserve 65.3%'),
        (('Earlier router on dev', 'Keyword, PDB contacts or single agent, by route'), '511 scorable; 11 calls, 2.2M input tokens', '79.3% (405 of 511): +16.0 points over the keyword rule [+7.4, +24.5]')]),
    'first500': (['System', 'Model calls', 'Right, of 500'], [
        (('Keyword rule', 'Reads only the interaction word'), 'None', '318 (63.6%)'),
        (('Single agent', 'One skill, one call per batch'), '21 calls, 4.17M input tokens', '359 (71.8%)'),
        (('Pipeline, no reviewer', 'One agent with the shared rules and the validator'), '21 calls, 3.73M input tokens', '383 (76.6%)'),
        (('Statement rules', 'The quote split into statements, each classed'), '21 calls, 5.21M input tokens', '395 (79.0%)'),
        (('Keyword + agent', 'Keyword class on one-interaction quotes, the agent elsewhere'), "None; reuses the agent's labels", '412 (82.4%)'),
        (('Earlier router', 'Adds the structure check; the structure also types quotes that name nothing'), "None; reuses the agent's labels", '410 (82.0%)'),
        (('Evidence router', 'The same, but quotes that name nothing go to the agent'), "None; reuses the agent's labels", '419 (83.8%)')]),
    'analyses': (['Analysis, no model call', 'Result'], [
        (('Structure check', 'Quotes naming several interactions'), 'Router 73 of 83, single agent 66 of 83; 22 of 23 right where the structure confirms one'),
        (('Large quote groups', 'Nine groups of 8 or more records'), 'They hold 132 records: statement rules 104, single agent 71. On the other 368: 291 and 288'),
        (('One mutation, several rows', 'Rows with different curator labels'), '98 mutations have several rows; 54 carry different primary labels, 123 records'),
        (('Errors by curator label', 'Hydrogen bonding, 230 records'), 'Single agent 143, pipeline without reviewer 190, keyword rule 188'),
        (('Audit of shell commands', 'Three agent runs'), '346 commands; none touched labels, scoring code or other methods’ outputs'),
        (('Reproduction check', 'The reproduce command'), '9 of 9 checks pass')]),
}


def experiments_table(which):
    head, rows = EXPERIMENTS[which]
    return _table(head, rows)


def lists(*columns):
    """Columns of short points: (heading, colour, [points])."""
    out = []
    for head, color, points in columns:
        out.append(f'<div class="fx-card fx-list fl-c-{color}"><strong>{_esc(head)}</strong><ul>' + ''.join(f'<li>{_esc(p)}</li>' for p in points) + '</ul></div>')
    return f'<div class="fx-cards fx-n{len(columns)}">' + ''.join(out) + '</div>'


def package_cards():
    items = [('Customized research agent', 'Built', 'A Codex fork with the mutation skills (extraction, review, shared rules, validator, structure visualizer) and the MutMech tool'),
             ('Short paper', 'In draft', 'Harness changes and their evaluation first; then task and data, methods, results and limits'),
             ('Presentation', 'Built', 'These slides, with the terms, both pipelines and the animated walk through one record'),
             ('Live demo', 'Built', 'MutMech GUI: upload a paper, list its mutations, label them, view each site; then the reproduce command')]
    cards = [f'<div class="fx-card fl-c-{"teal" if s == "Built" else "gold"}"><em>{s}</em><strong>{_esc(t)}</strong><span>{_esc(d)}</span></div>' for t, s, d in items]
    return '<div class="fx-cards fx-n2">' + ''.join(cards) + '</div>'


# ---- charts -----------------------------------------------------------------------------------------------------
def _bar(x, y, length, thick, cls, tip):
    """A bar from a square baseline to a rounded data end, with its hover text."""
    r = min(4, length / 2)
    d = f'M{x} {y}h{length - r:.1f}a{r} {r} 0 0 1 {r} {r}v{thick - 2 * r}a{r} {r} 0 0 1 -{r} {r}h-{length - r:.1f}z'
    return f'<path class="ch-bar {cls}" d="{d}"><title>{html.escape(tip)}</title></path>'


def _hbars(x, y, w, heading, rows, vmax, label_w, value_room=120, thick=22, pitch=40):
    """Horizontal bars. rows: (name, value, text at the tip, hot?). Returns the drawing and its height."""
    out = f'<text class="ch-h" x="{x}" y="{y + 14}">{_esc(heading)}</text>'
    x0, top = x + label_w, y + 34
    span = w - label_w - value_room
    for k, (name, value, tip, hot) in enumerate(rows):
        by = top + k * pitch
        length = max(2, span * value / vmax)
        out += f'<text class="ch-t ch-end" x="{x0 - 12}" y="{by + thick / 2 + 5}">{_esc(name)}</text>'
        out += _bar(x0, by, length, thick, 'ch-hot' if hot else '', f'{name}: {tip}')
        out += f'<text class="ch-v" x="{x0 + length + 9:.1f}" y="{by + thick / 2 + 5}">{_esc(tip)}</text>'
    bottom = top + len(rows) * pitch - (pitch - thick)
    out += f'<path class="ch-base" d="M{x0} {top - 6}V{bottom + 6}"/>'
    return out, bottom + 8 - y


def versions_chart():
    """The pipeline with its reviewer and the two baselines on the same 72 records, and what a record costs."""
    left, h1 = _hbars(0, 0, 520, 'Primary label right, of 72 records', [('Keyword rule', 54, '54', False), ('Single agent', 54, '54', False),
                      ('Pipeline with reviewer', 58, '58', True)], 72, 200, 60)
    right, h2 = _hbars(560, 0, 490, 'Input tokens per record', [('Single agent', 8, '8K', False), ('Pipeline with reviewer', 22, '22K', True)], 30, 200, 70)
    return _figure(1050, max(h1, h2) + 6, left + right, 'Of 72 records, the pipeline with reviewer got 58 right, the single agent and the keyword rule 54 each. '
                   'Input tokens per record: single agent 8 thousand, pipeline with reviewer 22 thousand')


def _interval_rows(x, y, w, rows, lo, hi, ticks, label_w, value_room, pitch=44, zero=None, unit=''):
    """Dots with interval lines on a shared axis. rows: (name, estimate, low, high, text, class)."""
    x0, span = x + label_w, w - label_w - value_room
    sx = lambda v: x0 + (v - lo) / (hi - lo) * span
    bottom = y + len(rows) * pitch
    out = ''
    for t in ticks:
        out += f'<path class="{"ch-base" if t == zero else "ch-grid"}" d="M{sx(t):.1f} {y - 6}V{bottom + 2}"/>'
        out += f'<text class="ch-a ch-mid" x="{sx(t):.1f}" y="{bottom + 20}">{(f"{t:+d}" if t else "0").replace("-", "−")}{unit}</text>' if zero is not None else \
               f'<text class="ch-a ch-mid" x="{sx(t):.1f}" y="{bottom + 20}">{t}{unit}</text>'
    for k, (name, est, low, high, text, cls) in enumerate(rows):
        cy = y + k * pitch + pitch / 2
        out += f'<text class="ch-t ch-end" x="{x0 - 14}" y="{cy + 5}">{_esc(name)}</text>'
        out += f'<g><title>{html.escape(name)}: {html.escape(text)}</title><path class="ch-line {cls}" d="M{sx(low):.1f} {cy}H{sx(high):.1f}"/>'
        out += f'<circle class="ch-dot {cls}" cx="{sx(est):.1f}" cy="{cy}" r="6.5"/><rect class="ch-hit" x="{x0}" y="{cy - pitch / 2}" width="{span}" height="{pitch}"/></g>'
        out += f'<text class="ch-v" x="{x0 + span + 16}" y="{cy + 5}">{_esc(text)}</text>'
    return out, bottom + 28 - y


SYSTEMS = [('Keyword rule', 63.6, 53.1, 73.1, 318), ('Single agent', 71.8, 63.2, 80.2, 359), ('Pipeline, no reviewer', 76.6, 66.8, 85.8, 383),
           ('Statement rules', 79.0, 70.3, 86.4, 395), ('Keyword + agent', 82.4, 74.0, 89.7, 412), ('Evidence router', 83.8, 75.3, 90.8, 419)]


def systems_chart(only=None, hot='Evidence router'):
    """Systems on the first 500: share of records with the right primary label, with its 95% interval.
    only: the names to show; all six by default."""
    chosen = [s for s in SYSTEMS if only is None or s[0] in only]
    rows = [(n, v, lo, hi, f'{v:.1f}%  ·  {k}', 'ch-hot' if n == hot else 'ch-dim') for n, v, lo, hi, k in chosen]
    body, h = _interval_rows(0, 34, 1050, rows, 40, 100, [40, 50, 60, 70, 80, 90, 100], 230, 170, unit='%')
    head = '<text class="ch-h" x="0" y="14">Primary label right, of 500 records, with the 95% interval</text>'
    said = ', '.join(f'{n} {v} percent' for n, v, _, _, _ in chosen)
    return _figure(1050, h + 34, head + body, f'On the first 500 records: {said}; every interval spans about 8 to 10 points either way')


def structure_chart():
    """The structure on the records whose quote names several interactions."""
    body, h = _hbars(0, 0, 820, 'Correct labels on the 83 records whose quote names several interactions', [('Agent with structure check', 73, '73 of 83', True),
                     ('Single agent alone', 66, '66 of 83', False)], 83, 260, 120)
    return _figure(1050, h + 6, body, 'On the 83 records whose quote names several interactions, the agent with the structure check gets 73 right and the single agent alone 66')


def differences_chart():
    """Paired differences on the same 500 records: which gaps exclude zero."""
    data = [('Keyword + agent against the keyword rule', 18.8, 11.8, 27.1), ('Keyword + agent against the single agent', 10.6, -2.6, 22.9),
            ('Statement rules against the single agent', 7.2, -6.2, 19.6), ('Pipeline, no reviewer, against the single agent', 4.8, -7.4, 16.9),
            ('Evidence router against the earlier router', 1.8, 0.0, 3.9)]
    num = lambda v: f'{v:+.1f}'.replace('-', '−').replace('+0.0', '0.0')
    rows = [(n, m, lo, hi, f'{num(m)}  [{num(lo)}, {num(hi)}]', 'ch-hot' if lo > 0 else 'ch-dim') for n, m, lo, hi in data]
    body, h = _interval_rows(0, 34, 1050, rows, -10, 30, [-10, 0, 10, 20, 30], 400, 200, zero=0)
    head = '<text class="ch-h" x="0" y="14">Difference in points, with the 95% interval</text>'
    key = (f'<g transform="translate(0 {h + 44})"><circle class="ch-dot ch-hot" cx="8" cy="0" r="6.5"/><text class="ch-a" x="22" y="5">interval above zero</text>'
           '<circle class="ch-dot ch-dim" cx="190" cy="0" r="6.5"/><text class="ch-a" x="204" y="5">interval includes zero</text>'
           '<text class="ch-a" x="390" y="5">2,000 resamples of whole quotes</text></g>')
    return _figure(1050, h + 58, head + body + key, 'Paired differences on the first 500: only keyword plus agent against the keyword rule, plus 18.8 points, has an interval above zero')


def routes_chart():
    """The evidence router against the single agent on each route."""
    routes = [('The quote names one interaction', 'take its class, no model call', 323, 288, 235),
              ('The quote names several', 'the structure chooses, else the agent', 83, 73, 66),
              ('The quote names none', 'the agent reads the quote', 94, 58, 58)]
    x0, span, out, y = 330, 500, '', 46
    out += '<text class="ch-h" x="0" y="14">Share right on each route</text>'
    out += ('<g transform="translate(600 9)"><rect class="ch-bar ch-hot" x="0" y="-8" width="16" height="12" rx="3"/><text class="ch-a" x="24" y="3">Evidence router</text>'
            '<rect class="ch-bar" x="150" y="-8" width="16" height="12" rx="3"/><text class="ch-a" x="174" y="3">Single agent on the same records</text></g>')
    for name, how, n, router, agent in routes:
        out += f'<text class="ch-t" x="0" y="{y + 16}">{_esc(name)}</text><text class="ch-a" x="0" y="{y + 35}">{_esc(how)} · {n} records</text>'
        for k, (cls, v, who) in enumerate((('ch-hot', router, 'Evidence router'), ('', agent, 'Single agent'))):
            by = y + k * 24
            out += _bar(x0, by, span * v / n, 20, cls, f'{who}, {name.lower()}: {v} of {n} ({100 * v / n:.1f}%)')
            out += f'<text class="ch-v" x="{x0 + span * v / n + 9:.1f}" y="{by + 15}">{100 * v / n:.1f}%  ·  {v} of {n}</text>'
        out += f'<path class="ch-base" d="M{x0} {y - 6}V{y + 50}"/>'
        y += 74
    return _figure(1050, y - 14, out, 'The evidence router against the single agent by route: one interaction named 288 against 235 of 323; several named 73 against 66 of 83; '
                   'none named 58 of 94 for both')


def split_chart():
    """Where the methods differ: one-interaction quotes against all the others."""
    left, h1 = _hbars(0, 0, 520, 'Quotes naming one interaction · 323 records', [('Keyword route', 89.2, '89.2%', True), ('Statement rules', 83.9, '83.9%', False),
                      ('Pipeline, no reviewer', 80.5, '80.5%', False), ('Single agent', 72.8, '72.8%', False)], 100, 200, 80)
    right, h2 = _hbars(560, 0, 490, 'All other quotes · 177 records', [('Statement rules', 70.1, '124 of 177', False), ('Pipeline, no reviewer', 69.5, '123 of 177', False),
                       ('Single agent', 70.1, '124 of 177', False)], 100, 200, 110)
    return _figure(1050, max(h1, h2) + 6, left + right, 'On the 323 records whose quote names one interaction the keyword route gets 89.2 percent right, statement rules 83.9, '
                   'pipeline without reviewer 80.5, the single agent 72.8. On the other 177 records the three agents get 124, 123 and 124 right')


def statement_chart():
    """What the quote says about the mutation, from the statement rules."""
    body, h = _hbars(0, 0, 760, 'Records by what the quote says about the mutation, of 500', [('States a cause', 22, '22', True), ('Proposes a cause', 78, '78', True),
                     ('Describes a relationship only', 327, '327', False), ('No statement about a mechanism', 73, '73', False)], 360, 270, 60)
    side = ('<text class="fx-hero" x="800" y="78">100 of 500</text><text class="ch-t" x="800" y="110">records have a quote that states</text>'
            '<text class="ch-t" x="800" y="132">or proposes a cause</text>')
    return _figure(1050, h + 6, body + side, 'Of 500 records, 22 quotes state a cause, 78 propose one, 327 only describe a relationship, 73 say nothing about a mechanism')
