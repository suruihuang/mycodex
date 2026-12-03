"""Drawings for mutmech_final.py: the pipeline at increasing levels of detail.

Level 0, a whole pipeline (preprocessing or labelling): flow_input(), flow_processing() and flow_output() each return one SVG column. The three
share one drawing 1100 units wide and H high, so pipeline.css can lay them side by side at widths in the ratio of
WIDTHS and their heights agree. A connector that crosses into a column belongs to that column and is drawn past its
left edge, so it appears together with the stage it leads into.
Level 1, one step at a time: strip() shows where a step sits in the process, locate_detail(), decide_detail() and
record_detail() each return one full-width figure of that step, and site_figure() and picture() add the concrete
pictures of the running example (PDB 1A22, D364A on chain B).

Colour says what kind of thing a node is, the same on every page:
  rose mutation, blue structure, gold text evidence, indigo the mechanism decision, slate the run record,
  teal / indigo / coral the three steps, magenta the LLM agent.
Everything is returned as a single line of HTML, because the viewer keeps line breaks. This file is not traced, so
it never shows on the page. art.py holds the drawings made from the structure by make_art.py.
"""
import html

import art

H = 310
YC = 168                      # the centre line of the overview flow
X0 = {'input': 0, 'processing': 250, 'output': 850}
WIDTHS = {'input': 250, 'processing': 600, 'output': 250}
PANEL = {'input': (0, 222), 'processing': (262, 584), 'output': (886, 214)}   # x and width of each stage's background
STEPS = [('Locate the evidence', 'teal'), ('Decide the mechanism', 'indigo'), ('Explain and record', 'coral')]


def _esc(s):
    return html.escape(s, quote=False)


# ---- thumbnails, drawn on a 72 x 40 grid ----------------------------------------------------------------------
# Classes: w white fill, t tinted fill, a solid fill, d dashed stroke, n no stroke; x-rose, x-blue, x-red, x-gold
# switch one part to another hue.
def _trace(x, y, scale, site=False, ring=6.0):
    """The C-alpha trace of the complex from art.py, with the mutated residue marked."""
    sx, sy = art.TRACE_SITE
    mark = (f'<circle class="x-rose d" cx="{sx}" cy="{sy}" r="{ring / scale:.1f}"/>' if site else '') + f'<circle class="x-rose a n" cx="{sx}" cy="{sy}" r="{2.2 / scale:.1f}"/>'
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({scale:.3f})"><path class="tr trA" d="{art.TRACE["A"]}"/>'
            f'<path class="tr trB" d="{art.TRACE["B"]}"/>{mark}</g>')


def _window():
    """The residues around the mutated one, with the substitution written above it."""
    out, x = '', 3
    mid = len(art.WINDOW) // 2
    for k, (num, letter) in enumerate(art.WINDOW):
        hot = k == mid
        out += f'<rect class="{"a n" if hot else "w"}" x="{x}" y="18" width="12" height="15" rx="2.5"/>'
        out += f'<text class="{"tw" if hot else "tk"}" x="{x + 6}" y="29" text-anchor="middle">{letter}</text>'
        x += 13.5
    num, letter = art.WINDOW[mid]
    return out + f'<text x="36" y="12" text-anchor="middle">{letter}{num} → A</text>'


PAGE = '<rect class="w" x="{x}" y="3" width="28" height="34" rx="3"/><rect class="x-gold a n" x="{a}" y="14" width="20" height="6" rx="1.5" opacity=".55"/><path d="M{b} 10h18M{b} 17h14M{b} 24h18M{b} 31h10"/>'
_TS = 40 / art.TRACE_H * 0.98                  # the trace scaled to the thumbnail's height
THUMBS = {
    'mutation': _window(),
    'complex': _trace((72 - 100 * _TS) / 2, 0.4, _TS),
    'quote': PAGE.format(x=22, a=26, b=27),
    'find': PAGE.format(x=10, a=14, b=15) + '<circle class="w" cx="48" cy="19" r="9"/><path class="x-gold" d="M43 17h10M43 21h7"/><path class="k" d="M55 26l8 8"/>',
    'tag': '<path class="t" d="M13 9h28l15 11-15 11H13a3 3 0 0 1-3-3V12a3 3 0 0 1 3-3z"/><circle class="w" cx="44" cy="20" r="2.6"/>'
           '<path d="M17 17h17M17 23h11"/>',
    'report': '<rect class="w" x="14" y="4" width="44" height="32" rx="3"/><path class="t n" d="M14 7a3 3 0 0 1 3-3h38a3 3 0 0 1 3 3v6H14z"/>'
              '<path d="M14 13h44M20 20h24M20 26h32M20 31h16"/>',
    'charge': '<circle class="x-blue t" cx="17" cy="20" r="11"/><circle class="x-red t" cx="55" cy="20" r="11"/><path class="d" d="M29 20h14"/>'
              '<path class="x-blue k" d="M12 20h10M17 15v10"/><path class="x-red k" d="M50 20h10"/>',
    'explain': '<path class="q" d="M11 7v26"/><rect class="a n" x="18" y="14" width="38" height="7" rx="1.5" opacity=".45"/><path d="M20 10h40M20 17.5h34M20 25h40M20 32h22"/>',
    'site': _trace((72 - 100 * _TS) / 2, 0.4, _TS, site=True),
    'check': '<rect class="w" x="19" y="4" width="34" height="32" rx="3"/><path class="k" d="M25 14l3 3 5-6M25 26l3 3 5-6"/><path d="M38 14h10M38 26h10"/>',
    'web': '<circle class="t" cx="16" cy="20" r="12"/><path d="M4 20h24M16 8c-6 5-6 19 0 24M16 8c6 5 6 19 0 24"/><path class="k" d="M33 20h9M39 16l4 4-4 4"/>'
           '<path class="w" d="M49 5h13l6 6v24H49z"/><path d="M62 5v6h6M53 18h11M53 23h11M53 28h7"/>',
    'filter': '<circle class="a n" cx="26" cy="4" r="2.2"/><circle class="x-gold a n" cx="36" cy="4" r="2.2" fill="#d79a0b"/><circle class="a n" cx="46" cy="4" r="2.2"/>'
              '<path class="t" d="M17 11h38L42 24v9l-12 5V24z"/>',
    'record': '<rect class="w" x="13" y="5" width="46" height="30" rx="3"/><path d="M13 15h46M13 25h46M28 10h24M28 20h16M28 30h26"/>'
              '<circle class="a n" cx="20.5" cy="10" r="2"/><circle class="a n" cx="20.5" cy="20" r="2"/><circle class="a n" cx="20.5" cy="30" r="2"/>',
}


def _thumb(name, x, y, w, h, scale):
    """A tinted box with the thumbnail centred in it."""
    tx, ty = x + (w - 72 * scale) / 2, y + (h - 40 * scale) / 2
    return (f'<rect class="fl-tb" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>'
            f'<g class="fl-th" transform="translate({tx:.1f} {ty:.1f}) scale({scale})">{THUMBS[name]}</g>')


def _row(x, y, w, h, title, line, thumb, color):
    """A node with the thumbnail on the left: the inputs and outputs of the overview."""
    bw = h - 4
    return (f'<g class="fl-c-{color}"><rect class="fl-node" x="{x}" y="{y}" width="{w}" height="{h}" rx="9"/>' + _thumb(thumb, x + 6, y + 6, bw, h - 12, (bw - 8) / 72)
            + f'<text class="fl-t" x="{x + bw + 15}" y="{y + h / 2 - 2:.0f}">{_esc(title)}</text>'
            + f'<text class="fl-s" x="{x + bw + 15}" y="{y + h / 2 + 15:.0f}">{_esc(line)}</text></g>')


def _link(x1, y1, x2, y2, color, label=None):
    """A connector from the right side of one node to the left side of the next, ending in an arrowhead."""
    out = f'<g class="fl-c-{color}"><path class="fl-tip" d="M{x2} {y2}l-8 -4.5v9z"/>'
    if label:
        out += f'<text class="fl-lab" x="{x2 - 14}" y="{y2 + 18 if y2 > y1 else y2 - 8}">{_esc(label)}</text>'
    if y1 == y2:
        return out + f'<path class="fl-link" d="M{x1} {y1}H{x2 - 6}"/></g>'
    mid = (x1 + x2) / 2
    return out + f'<path class="fl-link" d="M{x1} {y1}C{mid:.0f} {y1} {mid:.0f} {y2} {x2 - 6} {y2}"/></g>'


def _spread(n, h, gap, yc=YC):
    """Top y of n nodes of height h, centred on yc."""
    top = yc - (n * h + (n - 1) * gap) / 2
    return [round(top + k * (h + gap)) for k in range(n)]


# ---- level 0: the whole process ------------------------------------------------------------------------------
IN_X, IN_W, IN_H = 10, 202, 64
STEP_X, STEP_W, STEP_H = (282, 480, 678), 148, 132
OUT_X, OUT_W, OUT_H = 898, 192, 52


def _column(stage, body, title):
    px, pw = PANEL[stage]
    tag_w = len(stage) * 8.6 + 20
    head = (f'<rect class="fl-panel" x="{px}" y="0" width="{pw}" height="{H}" rx="12"/>'
            f'<rect class="fl-tag" x="{px + 10}" y="10" width="{tag_w:.0f}" height="22" rx="6"/>'
            f'<text class="fl-tagt" x="{px + 10 + tag_w / 2:.0f}" y="25">{stage.upper()}</text>')
    return (f'<div class="fl fl-col fl-{stage}"><svg viewBox="{X0[stage]} 0 {WIDTHS[stage]} {H}" role="img" aria-label="{html.escape(title)}">'
            f'{head}{body}</svg></div>')


def flow_input(nodes):
    """nodes: [(title, one short line, thumbnail name, colour)], what the user supplies."""
    body = ''.join(_row(IN_X, y, IN_W, IN_H, *n) for y, n in zip(_spread(len(nodes), IN_H, 16), nodes))
    return _column('input', body, 'Input: ' + ', '.join(n[0] for n in nodes))


def flow_processing(steps, inputs=('rose', 'blue', 'gold'), colors=None):
    """steps: three (verb, object, thumbnail name), in order. inputs: the colours of the input nodes that lead in.
    colors: the colours of the three steps; the labelling pipeline's own by default."""
    colors = colors or [c for _, c in STEPS]
    y = YC - STEP_H // 2
    body = ''.join(_link(IN_X + IN_W, iy + IN_H // 2, STEP_X[0], YC, c) for iy, c in zip(_spread(len(inputs), IN_H, 16), inputs))
    for k, (x, (verb, obj, thumb)) in enumerate(zip(STEP_X, steps)):
        color = colors[k]
        if k:
            body += _link(STEP_X[k - 1] + STEP_W, YC, x, YC, colors[k - 1])
        body += f'<g class="fl-c-{color}"><rect class="fl-node" x="{x}" y="{y}" width="{STEP_W}" height="{STEP_H}" rx="9"/>' + _thumb(thumb, x + 8, y + 8, STEP_W - 16, 56, 1.1)
        body += f'<circle class="fl-num" cx="{x + 2}" cy="{y + 2}" r="12"/><text class="fl-numt" x="{x + 2}" y="{y + 6}">{k + 1}</text>'
        body += f'<text class="fl-v" x="{x + 12}" y="{y + 90}">{_esc(verb)}</text><text class="fl-o" x="{x + 12}" y="{y + 111}">{_esc(obj)}</text></g>'
    return _column('processing', body, 'Processing: ' + ', '.join(f'{v} {o}' for v, o, _ in steps))


def flow_output(nodes):
    """nodes: [(title, one short line, thumbnail name, colour)], what comes back."""
    ys = _spread(len(nodes), OUT_H, 10)
    body = ''.join(_link(STEP_X[-1] + STEP_W, YC, OUT_X, y + OUT_H // 2, n[3]) for y, n in zip(ys, nodes))
    body += ''.join(_row(OUT_X, y, OUT_W, OUT_H, *n) for y, n in zip(ys, nodes))
    return _column('output', body, 'Output: ' + ', '.join(n[0] for n in nodes))


# ---- level 1: one step in detail -----------------------------------------------------------------------------
def strip(current):
    """The three steps of the process in a row, with step `current` (1 to 3) marked."""
    parts = []
    for k, (name, color) in enumerate(STEPS, 1):
        parts.append(f'<span class="fl-c-{color}{" on" if k == current else ""}"><b>{k}</b>{_esc(name)}</span>')
    return '<div class="fl-strip">' + '<i></i>'.join(parts) + '</div>'


def _box(x, y, w, h, title, lines, color, kind='data'):
    """A node of a detail figure: a bold title and muted lines under it. kind: data (tinted), step (white) or ask."""
    top = y + (h - 17 * len(lines)) / 2 + 5
    out = f'<g class="fl-c-{color}"><rect class="fl-n fl-n-{kind}" x="{x}" y="{y}" width="{w}" height="{h}" rx="9"/><text class="fl-t" x="{x + 13}" y="{top:.0f}">{_esc(title)}</text>'
    return out + ''.join(f'<text class="fl-s" x="{x + 13}" y="{top + 19 + 17 * k:.0f}">{_esc(l)}</text>' for k, l in enumerate(lines)) + '</g>'


def _figure(w, h, body, label):
    return f'<div class="fl fl-fig"><svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(label)}">{body}</svg></div>'


def locate_detail():
    """Step 1: from the mutation and the paper to the passages that name the residue."""
    y, h = 12, 86
    boxes = [(0, 210, 'Mutation', ['D364A on chain B,', 'Asp164 in the paper'], 'rose', 'data'),
             (280, 220, 'Search the paper', ['sentences that name', 'Asp164'], 'teal', 'step'),
             (570, 220, 'Drop tables and lists', ['sentences naming', 'more than 15 residues'], 'teal', 'step'),
             (860, 190, 'Evidence', ['passages, each', 'with its page'], 'gold', 'data')]
    body = ''
    for k, (x, w, title, lines, color, kind) in enumerate(boxes):
        if k:
            body += _link(boxes[k - 1][0] + boxes[k - 1][1], y + h // 2, x, y + h // 2, boxes[k - 1][4])
        body += _box(x, y, w, h, title, lines, color, kind)
    px, pw = 315, 150   # the paper feeds the search from below
    body += _box(px, 146, pw, 56, 'Paper PDF', ['its text layer'], 'gold')
    body += f'<g class="fl-c-gold"><path class="fl-link" d="M{px + pw // 2} 146V{y + h + 7}"/><path class="fl-tip" d="M{px + pw // 2} {y + h + 1}l-4.5 8h9z"/></g>'
    return _figure(1050, 208, body, 'Step 1 in detail: mutation, search of the paper, tables and lists dropped, evidence passages')


def decide_detail():
    """Step 2: what the evidence names decides who labels it."""
    yc = 124
    ways = [('one', 'Take its class', ['no model call'], 'gold'),
            ('several', 'Let the PDB contacts choose', ['the agent picks only if they do not settle it'], 'blue'),
            ('none', 'Ask the LLM agent', ['one model call, on the evidence'], 'magenta')]
    body = _box(0, yc - 34, 150, 68, 'Evidence', ['passages or quote'], 'gold') + _link(150, yc, 190, yc, 'gold')
    body += _box(190, yc - 38, 200, 76, 'Which interactions', ['does the evidence name?'], 'indigo', 'ask')
    for y, (label, title, lines, color) in zip(_spread(len(ways), 64, 18, yc), ways):
        body += _link(390, yc, 486, y + 32, color, label) + _box(486, y, 320, 64, title, lines, color, 'step') + _link(806, y + 32, 872, yc, color)
    body += _box(872, yc - 34, 178, 68, 'Mechanism labels', ['primary first'], 'indigo')
    return _figure(1050, 248, body, 'Step 2 in detail: the evidence names one interaction, several, or none, and that decides how it is labelled')


def record_detail():
    """Step 3: what is written out with the label."""
    yc = 114
    items = [('Mechanism label', 'every label, primary first', 'indigo'),
             ('Explanation', 'the passages used, with the residue highlighted', 'gold'),
             ('Structure view', 'the site and its neighbours within 4.5 Å; a wild-type mismatch is flagged', 'blue'),
             ('Run record', 'model, sandbox, tokens, and SHA-256 of the prompt and skill files', 'slate')]
    body = _box(0, yc - 38, 176, 76, 'Decision', ['labels and how they', 'were reached'], 'indigo')
    for y, (title, line, color) in zip(_spread(len(items), 46, 10, yc), items):
        body += _link(176, yc, 262, y + 23, color)
        body += f'<g class="fl-c-{color}"><rect class="fl-n fl-n-data" x="262" y="{y}" width="788" height="46" rx="9"/>'
        body += f'<text class="fl-t" x="277" y="{y + 28}">{_esc(title)}</text><text class="fl-s" x="430" y="{y + 28}">{_esc(line)}</text></g>'
    return _figure(1050, 228, body, 'Step 3 in detail: the label is written out with its explanation, a structure view and a run record')


# ---- concrete pictures of the running example -----------------------------------------------------------------
def site_figure():
    """The complex and, enlarged, the mutated residue with its partner, both drawn from the coordinates of 1A22."""
    ts = 2.15                                   # trace scale: 100 units wide becomes 215
    tx, ty = 16, 14
    sx, sy = tx + art.TRACE_SITE[0] * ts, ty + art.TRACE_SITE[1] * ts
    px, py, pw, ph = 500, 8, 542, 212            # the enlarged site
    k = 1.25
    ox, oy = px + (pw - art.SITE_SIZE[0] * k) / 2, py + 22
    body = f'<g class="fl-c-rose"><path class="fl-zoom" d="M{sx + 9:.0f} {sy - 10:.0f}L{px} {py + 8}M{sx + 9:.0f} {sy + 10:.0f}L{px} {py + ph - 8}"/>'
    body += f'<rect class="fl-n fl-zoombox" x="{px}" y="{py}" width="{pw}" height="{ph}" rx="10"/></g>'
    body += f'<g class="fl-th fl-c-blue">{_trace(tx, ty, ts, site=True, ring=13)}</g>'
    body += (f'<g><path class="tr trA" d="M300 {sy - 14:.0f}h26"/><text class="fl-s" x="334" y="{sy - 9:.0f}">hormone, chain A</text>'
             f'<path class="tr trB" d="M300 {sy + 10:.0f}h26"/><text class="fl-s" x="334" y="{sy + 15:.0f}">receptor, chain B</text></g>')
    body += f'<g class="fl-site" transform="translate({ox:.1f} {oy:.1f}) scale({k})">{art.SITE}</g>'
    body += f'<text class="fl-t" x="{px + 16}" y="{py + ph - 14}">Arg64 of the hormone</text>'
    body += f'<text class="fl-t" x="{px + pw - 16}" y="{py + ph - 14}" text-anchor="end">Asp164 of the receptor</text>'
    body += (f'<g class="fl-site"><circle class="sa sC" cx="{px + 18}" cy="{py + 20}" r="5"/><text class="fl-s" x="{px + 28}" y="{py + 25}">carbon</text>'
             f'<circle class="sa sN" cx="{px + 92}" cy="{py + 20}" r="6"/><text class="fl-s" x="{px + 103}" y="{py + 25}">nitrogen</text>'
             f'<circle class="sa sO" cx="{px + 178}" cy="{py + 20}" r="6"/><text class="fl-s" x="{px + 189}" y="{py + 25}">oxygen</text></g>')
    return _figure(1050, 228, body, 'PDB 1A22: the hormone and its receptor, and enlarged the mutated Asp164 next to Arg64 of the hormone, '
                   f'{art.SITE_PAIRS[0]} angstrom apart')


def picture(path, alt, caption, size='m'):
    """A picture file, shown small and enlarged on a click (lecture.js); size s, m or l sets its width."""
    return (f'<figure class="lesson-figure fl-pic fl-pic-{size}"><div class="figure-strip"><button type="button" class="figure-thumb" data-figure="{html.escape(path)}">'
            f'<img src="{html.escape(path)}" alt="{html.escape(alt)}"><span>Enlarge figure ↗</span></button></div>'
            f'<figcaption class="lesson-cite">{_esc(caption)}</figcaption></figure>')
