"""Drawings for the terminology slides (terms_mutation.py, terms_mechanism.py, terms_pdb.py), in the same visual
language as pipeline_parts.py.

Mutation: name_decoder(), sequence_rows(). Mechanism: effect_vs_mechanism(), before_after(), label_gallery(),
paper_to_label(). PDB: entry_figure(), pdb_uses(). Numbering map: numbering_rulers(), search_with_map().
The running example is D364A on chain B of PDB 1A22; art.py holds what make_art.py read from its structure and paper. The label definitions are the table of the baseline skill
(skills/baseline/SKILL.md); the counts are the curators' primary label on the first 500 records with a mechanism
(eval/LOG.md, 2026-11-09). Everything is returned as a single line of HTML, and this file is not traced.
"""
import html

import art
from pipeline_parts import THUMBS, _box, _esc, _figure, _link, _trace

# (label, what it covers, colour, icon, records among the first 500 with it as the curators' primary label)
LABELS = [
    ('Electrostatic', 'Salt bridges, charge–charge interactions, electrostatic steering', 'blue', 'charge', 76),
    ('Hydrogen bonding', 'Hydrogen bonds', 'teal', 'hbond', 230),
    ('Hydrophobic', 'Van der Waals contacts, nonpolar packing or burial', 'gold', 'packing', 118),
    ('Aromatic', 'π–π stacking, cation–π, CH–π interactions', 'magenta', 'rings', 2),
    ('Steric', 'Clashes, loss of shape complementarity', 'coral', 'clash', 17),
    ('Conformational', 'Backbone flexibility, loop or domain changes, allosteric effects', 'green', 'shift', 52),
    ('Covalent or metal', 'Disulfide bonds, metal coordination', 'indigo', 'bond', 5),
    ('Other', 'Anything else, named in words', 'slate', 'dots', 0),
]
HEX = 'l-5 8.7h-10l-5-8.7 5-8.7h10z'
ICONS = {
    'charge': THUMBS['charge'],
    'hbond': '<circle class="x-blue t" cx="13" cy="20" r="9"/><text class="x-blue" x="13" y="23.5" text-anchor="middle">N</text><path d="M22 20h7"/>'
             '<circle class="w" cx="34" cy="20" r="5"/><path class="d k" d="M41 20h9"/><circle class="x-red t" cx="59" cy="20" r="9"/>'
             '<text class="x-red" x="59" y="23.5" text-anchor="middle">O</text>',
    'packing': '<circle class="t" cx="24" cy="13" r="8.5"/><circle class="t" cx="19" cy="27" r="8.5"/><circle class="t" cx="33" cy="23" r="8.5"/>'
               '<circle class="w" cx="47" cy="13" r="8.5"/><circle class="w" cx="52" cy="27" r="8.5"/>',
    'rings': f'<path class="t" d="M37 15{HEX}"/><circle cx="27" cy="15" r="4.5"/><path class="w" d="M56 25{HEX}"/><circle cx="46" cy="25" r="4.5"/>',
    'clash': '<circle class="t" cx="27" cy="23" r="12"/><circle class="w" cx="45" cy="23" r="12"/><path class="a n" d="M36 15.1A12 12 0 0 1 36 30.9A12 12 0 0 1 36 15.1z"/>'
             '<path class="k" d="M36 3v6M29 4l2.5 5M43 4l-2.5 5"/>',
    'shift': '<path class="k" d="M8 27C20 27 22 9 36 9S54 25 64 21"/><path class="d" d="M8 27C22 30 28 31 38 27S56 35 64 33"/><path d="M36 13v9M33 19l3 3 3-3"/>',
    'bond': '<circle class="t" cx="17" cy="20" r="9.5"/><text x="17" y="23.5" text-anchor="middle">S</text><path class="k" d="M27 20h18"/>'
            '<circle class="t" cx="55" cy="20" r="9.5"/><text x="55" y="23.5" text-anchor="middle">S</text>',
    'dots': '<circle class="a n" cx="24" cy="20" r="3.5"/><circle class="a n" cx="36" cy="20" r="3.5"/><circle class="a n" cx="48" cy="20" r="3.5"/>',
}


def effect_vs_mechanism():
    """One mutation, two questions: what changes (the effect) and why (the mechanism)."""
    body = _box(0, 76, 190, 76, 'Mutation', ['Asp164 → Ala, in the', 'receptor (D364A)'], 'rose')
    body += _link(190, 114, 290, 48, 'coral', 'what?') + _link(190, 114, 290, 180, 'indigo', 'why?')
    body += _box(290, 10, 330, 76, 'Effect', ['binding weakens by about 1.5 kcal/mol', 'measured in the laboratory'], 'coral', 'step')
    body += _box(290, 142, 330, 76, 'Mechanism', ['the charged contact with Arg64 of the', 'hormone is lost'], 'indigo', 'step')
    body += _link(620, 180, 700, 180, 'indigo') + _box(700, 146, 210, 68, 'Mechanism label', ['electrostatic'], 'indigo')
    body += '<text class="fl-s" x="700" y="52">The effect is a number. The mechanism is the</text><text class="fl-s" x="700" y="70">interaction behind it, and it is what we label.</text>'
    return _figure(1050, 228, body, 'A mutation has an effect, how much binding changes, and a mechanism, the interaction that explains it')


def _site(x, y, k, svg, signs):
    out = f'<g class="fl-site" transform="translate({x:.1f} {y:.1f}) scale({k})">{svg}'
    for name, mark in signs:
        sx, sy = art.SITE_SIGN[name]
        out += f'<circle class="sg sg-{name}" cx="{sx}" cy="{sy}" r="9"/><text class="sgt sg-{name}" x="{sx}" y="{sy + 4.5}">{mark}</text>'
    return out + '</g>'


def before_after():
    """The site before and after the substitution, from the coordinates of 1A22. The mutant side is the wild type
    with the atoms alanine lacks removed."""
    k, pw, ph = 1.3, 480, 262
    w = art.SITE_SIZE[0] * k
    body = ''
    panels = [(0, 'Wild type: Asp164', art.SITE, [('plus', '+'), ('minus', '−')], 'Asp164 of the receptor', 'A charged pair, 2.9 Å apart', 'blue'),
              (570, 'Mutant: Ala164', art.SITE_MUT, [('plus', '+')], 'Ala164 of the receptor', 'No charged group left to pair with Arg64', 'rose')]
    for px, head, svg, signs, right, note, color in panels:
        body += f'<g class="fl-c-{color}"><rect class="fl-n fl-zoombox" x="{px}" y="0" width="{pw}" height="{ph}" rx="10"/><text class="fl-v" x="{px + 16}" y="28">{_esc(head)}</text></g>'
        body += _site(px + (pw - w) / 2, 50, k, svg, signs)
        body += f'<text class="fl-t" x="{px + 16}" y="{ph - 34}">Arg64 of the hormone</text><text class="fl-t" x="{px + pw - 16}" y="{ph - 34}" text-anchor="end">{_esc(right)}</text>'
        body += f'<text class="fl-s" x="{px + 16}" y="{ph - 13}">{_esc(note)}</text>'
    body += _link(486, ph // 2, 564, ph // 2, 'rose') + f'<g class="fl-c-rose"><text class="fl-lab" x="525" y="{ph // 2 - 12}" style="text-anchor:middle">D → A</text></g>'
    return _figure(1050, ph, body, 'Before the substitution Asp164 and Arg64 form a charged pair 2.9 angstrom apart; alanine has no charged group to pair with Arg64')


def label_gallery():
    """The eight mechanism labels we use: a small picture and the name, nothing more."""
    cards = [f'<div class="tm-card fl-c-{color}"><div class="tm-pic"><svg class="fl-th" viewBox="0 0 72 40" aria-hidden="true">{ICONS[icon]}</svg></div>'
             f'<strong>{_esc(name)}</strong></div>' for name, _, color, icon, _ in LABELS]
    return '<div class="tm-grid tm-row">' + ''.join(cards) + '</div>'


def paper_to_label():
    """How a mechanism label comes about by hand: a sentence in a paper, a curator's tag, one of eight labels."""
    y, h = 8, 92
    body = _box(0, y, 400, h, 'A sentence in a paper', ['“hGH Arg64 interacts with Asp164 and', 'Glu44 of the receptor.”'], 'gold')
    body += _link(400, y + h // 2, 462, y + h // 2, 'gold')
    body += _box(462, y, 262, h, "A curator's tag", ['a few words per mutation;', '74 different tags in the table'], 'slate')
    body += _link(724, y + h // 2, 786, y + h // 2, 'slate')
    body += _box(786, y, 264, h, 'A mechanism label', ['one of 8, the same for every', 'record: electrostatic'], 'indigo')
    return _figure(1050, 108, body, 'By hand, a curator reads the sentence in the paper and writes a short tag, which maps to one of eight mechanism labels')


# ---- mutation and wild type ------------------------------------------------------------------------------------
def name_decoder():
    """How to read a mutation's name, part by part."""
    parts = [('D', 'blue', 'The original amino acid', ['aspartate (Asp, D):', 'the wild-type residue']),
             ('364', 'slate', 'Its position', ['residue 364 of the chain,', 'as numbered in the PDB file']),
             ('A', 'rose', 'The replacement', ['alanine (Ala, A):', 'the mutant residue']),
             ('chain B', 'coral', 'Which protein', ['chain B of entry 1A22,', 'the hormone receptor'])]
    body, x = '', 0
    for token, color, title, lines in parts:
        w = 262 if token != 'chain B' else 264
        tw = 150 if token == 'chain B' else 96 if token == '364' else 64
        tx = x + (w - 12 - tw) / 2
        body += f'<g class="fl-c-{color}"><rect class="fl-tile" x="{tx:.0f}" y="6" width="{tw}" height="62" rx="12"/>'
        body += f'<text class="fl-big" x="{tx + tw / 2:.0f}" y="50">{_esc(token)}</text>'
        body += f'<path class="fl-link" d="M{tx + tw / 2:.0f} 70V92"/></g>' + _box(x, 94, w - 12, 86, title, lines, color)
        x += w
    return _figure(1050, 186, body, 'D364A on chain B reads: aspartate, the original amino acid, at position 364 of chain B, replaced by alanine')


def _strip(x, y, cell, hot_letter, color, numbers):
    """One row of residue boxes from art.WINDOW_WIDE, with the mutated position filled in `color`."""
    out, mid = f'<g class="fl-c-{color}">', len(art.WINDOW_WIDE) // 2
    for k, (num, letter) in enumerate(art.WINDOW_WIDE):
        cx = x + k * (cell + 6)
        hot = k == mid
        out += f'<rect class="fl-res{" fl-res-hot" if hot else ""}" x="{cx}" y="{y}" width="{cell}" height="{cell}" rx="7"/>'
        out += f'<text class="fl-resl{" fl-resl-hot" if hot else ""}" x="{cx + cell / 2}" y="{y + cell / 2 + 7}">{hot_letter if hot else letter}</text>'
        if numbers and (hot or k in (0, len(art.WINDOW_WIDE) - 1)):
            out += f'<text class="fl-s fl-mid2" x="{cx + cell / 2}" y="{y - 8}">{num}</text>'
    return out + '</g>'


def sequence_rows():
    """The same stretch of the receptor chain, wild type above and mutant below: one residue differs."""
    cell, x0 = 46, 190
    width = len(art.WINDOW_WIDE) * (cell + 6) - 6
    mid_x = x0 + (len(art.WINDOW_WIDE) // 2) * (cell + 6) + cell / 2
    body = '<g class="fl-c-blue"><text class="fl-v" x="0" y="56">Wild type</text><text class="fl-s" x="0" y="76">as found in nature</text></g>'
    body += _strip(x0, 28, cell, 'D', 'blue', True)
    body += '<g class="fl-c-rose"><text class="fl-v" x="0" y="156">Mutant D364A</text><text class="fl-s" x="0" y="176">made in the laboratory</text></g>'
    body += _strip(x0, 128, cell, 'A', 'rose', False)
    body += f'<g class="fl-c-rose"><path class="fl-link" d="M{mid_x} 78V118"/><path class="fl-tip" d="M{mid_x} 126l-4.5 -8h9z"/></g>'
    rx = x0 + width + 36
    body += _box(rx, 28, 1050 - rx, 146, 'One residue differs', ['Everything else in the chain', 'is the same, so a change in', 'binding is due to this residue.'], 'slate')
    return _figure(1050, 190, body, 'Residues 359 to 369 of the receptor chain in the wild type and in the mutant D364A: only residue 364 differs')


# ---- PDB -------------------------------------------------------------------------------------------------------
def entry_figure():
    """What a PDB entry holds, on 1A22: chains, numbered residues, atom coordinates."""
    ts = 2.25
    body = f'<g class="fl-th fl-c-blue">{_trace(8, 8, ts, site=True, ring=13)}</g>'
    na, fa, la = art.CHAINS['A']
    nb, fb, lb = art.CHAINS['B']
    x, w = 300, 750
    body += '<g class="fl-c-slate"><text class="fl-big fl-start" x="300" y="40">1A22</text><text class="fl-s" x="412" y="28">a four-character entry ID:</text><text class="fl-s" x="412" y="46">human growth hormone bound to its receptor</text></g>'
    rows = [('Chains', f'A, the hormone ({na} residues in the file)  ·  B, the receptor ({nb} residues in the file)', 'blue'),
            ('Residues', f'numbered along each chain: {fa} to {la} on A, {fb} to {lb} on B', 'teal'),
            ('Atoms', f'x, y, z for every atom, so distances can be measured: Arg64 to Asp164 is {art.SITE_PAIRS[0]} Å', 'indigo')]
    for k, (title, line, color) in enumerate(rows):
        y = 64 + k * 50
        body += f'<g class="fl-c-{color}"><rect class="fl-n fl-n-data" x="{x}" y="{y}" width="{w}" height="42" rx="9"/>'
        body += f'<text class="fl-t" x="{x + 14}" y="{y + 26}">{_esc(title)}</text><text class="fl-s" x="{x + 112}" y="{y + 26}">{_esc(line)}</text></g>'
    body += '<g><path class="tr trA" d="M300 226h26"/><text class="fl-s" x="334" y="231">chain A</text><path class="tr trB" d="M410 226h26"/><text class="fl-s" x="444" y="231">chain B</text></g>'
    return _figure(1050, 238, body, 'PDB entry 1A22 holds two chains, the hormone and its receptor, with numbered residues and atom coordinates')


def pdb_uses():
    """The three places the pipeline uses the structure."""
    uses = [('It names the residue', ['D364 on chain B is one definite residue, whatever', 'a paper calls it'], 'rose'),
            ('It shows the contacts', ['which atoms of the partner chain lie within reach', 'of the residue'], 'blue'),
            ('It lets us look', ['the site is drawn on the structure, next to the label'], 'coral')]
    body = _box(0, 76, 170, 70, 'PDB entry', ['1A22'], 'blue')
    for y, (title, lines, color) in zip((0, 76, 152), uses):
        body += _link(170, 111, 262, y + 35, color) + _box(262, y, 460, 70, title, lines, color, 'step')
    return _figure(1050, 224, body, 'The pipeline uses the structure to identify the residue, to read its contacts and to show the site')


# ---- numbering map ---------------------------------------------------------------------------------------------
def numbering_rulers():
    """The same residues numbered by the paper and by the PDB file: the numbering map holds the offset per chain."""
    cell, x0 = 52, 250
    res = art.WINDOW
    mid = len(res) // 2
    body = '<g class="fl-c-gold"><text class="fl-v" x="0" y="46">In the paper</text><text class="fl-s" x="0" y="66">Asp164 of the receptor</text></g>'
    body += '<g class="fl-c-blue"><text class="fl-v" x="0" y="160">In the PDB file</text><text class="fl-s" x="0" y="180">D364 on chain B</text></g>'
    for row, (y, color, shift) in enumerate([(18, 'gold', -200), (132, 'blue', 0)]):
        body += f'<g class="fl-c-{color}">'
        for k, (num, letter) in enumerate(res):
            cx = x0 + k * (cell + 8)
            hot = k == mid
            body += f'<rect class="fl-res{" fl-res-hot" if hot else ""}" x="{cx}" y="{y}" width="{cell}" height="{cell}" rx="7"/>'
            body += f'<text class="fl-resn{" fl-resl-hot" if hot else ""}" x="{cx + cell / 2}" y="{y + 21}">{letter}</text>'
            body += f'<text class="fl-resk{" fl-resl-hot" if hot else ""}" x="{cx + cell / 2}" y="{y + 41}">{num + shift}</text>'
        body += '</g>'
    mx = x0 + mid * (cell + 8) + cell / 2
    body += f'<g class="fl-c-teal"><path class="fl-link" d="M{mx} 74V122"/><path class="fl-tip" d="M{mx} 130l-4.5 -8h9z"/><text class="fl-lab fl-start" x="{mx + 12}" y="106">+ 200</text></g>'
    rx = x0 + len(res) * (cell + 8) + 40
    body += f'<g class="fl-c-teal"><rect class="fl-n fl-n-step" x="{rx}" y="18" width="{1050 - rx}" height="166" rx="9"/><text class="fl-t" x="{rx + 16}" y="46">Numbering map for 1A22</text>'
    body += f'<text class="fl-s" x="{rx + 16}" y="76">chain A, hormone</text><text class="fl-t" x="{1050 - 16}" y="76" text-anchor="end">PDB number = paper number + 0</text>'
    body += f'<path class="fl-rule" d="M{rx + 16} 92H{1050 - 16}"/>'
    body += f'<text class="fl-s" x="{rx + 16}" y="118">chain B, receptor</text><text class="fl-t" x="{1050 - 16}" y="118" text-anchor="end">PDB number = paper number + 200</text>'
    body += f'<text class="fl-s" x="{rx + 16}" y="152">One offset per chain, kept only when the</text><text class="fl-s" x="{rx + 16}" y="170">residues the papers name fit the structure.</text></g>'
    return _figure(1050, 196, body, 'The paper calls the residue Asp164, the PDB file numbers it 364 on chain B: the numbering map records the offset of 200')


def search_with_map():
    """Why the map is needed: the paper never uses the residue's number in the PDB file."""
    none, found = art.MENTIONS['file'], art.MENTIONS['paper']
    body = _box(0, 62, 170, 72, 'Mutation', ['D364A, chain B'], 'rose')
    body += _link(170, 98, 250, 38, 'slate', 'no map') + _box(250, 6, 300, 64, 'Search the paper for Asp364', ['364 is its number in the PDB file'], 'slate', 'step')
    body += _link(550, 38, 620, 38, 'slate') + _box(620, 6, 200, 64, f'{none} mentions', ['no evidence found'], 'slate')
    body += _link(170, 98, 250, 158, 'teal', 'with map') + _box(250, 126, 300, 64, 'Search the paper for Asp164', ['364 − 200 = 164, its number in the paper'], 'teal', 'step')
    body += _link(550, 158, 620, 158, 'teal') + _box(620, 126, 200, 64, f'{found} mentions', ['the evidence is found'], 'gold')
    return _figure(1050, 196, body, f'Without the numbering map the paper is searched for Asp364 and nothing is found; with it, Asp164 is found {found} times')
