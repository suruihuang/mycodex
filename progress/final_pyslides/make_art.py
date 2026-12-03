#!/usr/bin/env python3
"""Make the concrete pictures the slides use, from the real data of the running example (PDB 1A22, D364A on chain B).

Writes art.py (SVG fragments drawn from the structure's coordinates) and images/evidence_page.png (the sentence the
passage search finds, marked on the paper's page). Run it once, with an interpreter that has Biopython, NumPy and
PyMuPDF; the slides themselves then need none of them:

    /home/surui-wsl/code/mutmech/.venv/bin/python make_art.py STRUCTURE.cif PAPER.pdf

Nothing is fetched from the network. The PDF and the picture cut from it are private: do not publish them.
"""
import os
import sys

import numpy as np
import pymupdf
from Bio.PDB import MMCIFParser

HERE = os.path.dirname(os.path.abspath(__file__))
ONE = {'ALA': 'A', 'ARG': 'R', 'ASN': 'N', 'ASP': 'D', 'CYS': 'C', 'GLN': 'Q', 'GLU': 'E', 'GLY': 'G', 'HIS': 'H', 'ILE': 'I',
       'LEU': 'L', 'LYS': 'K', 'MET': 'M', 'PHE': 'F', 'PRO': 'P', 'SER': 'S', 'THR': 'T', 'TRP': 'W', 'TYR': 'Y', 'VAL': 'V'}
SITE_CHAIN, SITE_NUM, PARTNER_CHAIN, PARTNER_NUM = 'B', 364, 'A', 64
SENTENCE = ('hGH', 'Arg64', 'interacts', 'with', 'Asp164', 'and', 'Glu44', 'of', 'the', 'receptor.')


def axes(points):
    """The two directions in which the points spread most: the plane to draw them in."""
    c = points.mean(axis=0)
    _, _, vt = np.linalg.svd(points - c)
    return c, vt[0], vt[1]


def trace(model):
    """C-alpha traces of both chains in a 100-unit-wide box, as SVG paths, and the mutated residue's place in it."""
    ca = {ch.id: [(r.id[1], r['CA'].coord) for r in ch if r.id[0] == ' ' and 'CA' in r] for ch in model}
    allp = np.array([p for v in ca.values() for _, p in v])
    c, ax, ay = axes(allp)
    xy = lambda p: np.array([(p - c) @ ax, (p - c) @ ay])
    flat = np.array([xy(p) for p in allp])
    lo, span = flat.min(axis=0), flat.max(axis=0) - flat.min(axis=0)
    scale = 100 / span[0]
    put = lambda p: (xy(p) - lo) * scale
    paths = {}
    for cid, residues in ca.items():
        pts = np.array([put(p) for _, p in residues])
        nums = [n for n, _ in residues]
        smooth = pts.copy()
        smooth[1:-1] = (pts[:-2] + 2 * pts[1:-1] + pts[2:]) / 4
        d, pen = [], True
        for k, (x, y) in enumerate(smooth):
            if k and (nums[k] - nums[k - 1] > 1):
                pen = True   # a gap in the chain
            d.append(f'{"M" if pen else "L"}{x:.1f} {y:.1f}')
            pen = False
        paths[cid] = ''.join(d)
    sx, sy = put(model[SITE_CHAIN][SITE_NUM]['CA'].coord)
    return paths, (round(float(sx), 1), round(float(sy), 1)), round(float(span[1] * scale), 1)


def window(chain, num, half=2):
    """The residues around the mutated one, as (number, one-letter code)."""
    return [(n, ONE[chain[n].get_resname()]) for n in range(num - half, num + half + 1)]


def site(model):
    """The side chains of the mutated residue and its partner, drawn from their coordinates, with the close N-O pairs.
    Returns the wild-type drawing, the same drawing with the mutated residue cut back to alanine (the atoms alanine
    lacks removed; the mutant itself was not solved), and the places for a plus and a minus sign."""
    a, b = model[PARTNER_CHAIN][PARTNER_NUM], model[SITE_CHAIN][SITE_NUM]
    atoms = [(res, at) for res in (a, b) for at in res if at.get_id() not in ('N', 'C', 'O')]
    pts = np.array([at.coord for _, at in atoms])
    c, ax, ay = axes(pts)
    flat = np.array([[(p - c) @ ax, (p - c) @ ay] for p in pts])
    of = lambda res: [i for i, (r, _) in enumerate(atoms) if r is res]
    if flat[of(a)].mean(axis=0)[0] > flat[of(b)].mean(axis=0)[0]:
        flat[:, 0] *= -1   # partner on the left, mutated residue on the right
    xy = (flat - flat.min(axis=0)) * 26.0   # drawing units per angstrom
    alanine = {i for i in of(b) if atoms[i][1].get_id() in ('CA', 'CB')}

    def draw(keep, pairs):
        out, close = [], []
        for i in keep:
            for j in keep:
                if j <= i:
                    continue
                (ri, ai), (rj, aj) = atoms[i], atoms[j]
                d = float(ai - aj)
                if ri is rj and d < 1.9:
                    out.append(f'<path class="sb" d="M{xy[i][0]:.1f} {xy[i][1]:.1f}L{xy[j][0]:.1f} {xy[j][1]:.1f}"/>')
                if pairs and ri is not rj and {ai.element, aj.element} == {'N', 'O'} and d <= 3.5:
                    close.append((d, i, j))
        for d, i, j in close:
            v = xy[j] - xy[i]
            normal = np.array([-v[1], v[0]]) / np.linalg.norm(v)
            if normal[1] > 0 or (abs(normal[1]) < 0.3 and normal[0] < 0):
                normal = -normal             # write the distance above the line, or to its right when the line is steep
            mx, my = xy[i] + v * 0.36 + normal * 15   # nearer the partner's end, clear of the other pair
            out.append(f'<path class="sd" d="M{xy[i][0]:.1f} {xy[i][1]:.1f}L{xy[j][0]:.1f} {xy[j][1]:.1f}"/>'
                       f'<text class="sdt" x="{mx:.1f}" y="{my + 4:.1f}">{d:.1f} Å</text>')
        for i in keep:
            el = atoms[i][1].element
            out.append(f'<circle class="sa s{el}" cx="{xy[i][0]:.1f}" cy="{xy[i][1]:.1f}" r="{6.5 if el == "C" else 8}"/>')
        return ''.join(out), sorted(round(d, 2) for d, _, _ in close)

    everything = list(range(len(atoms)))
    wild, pairs = draw(everything, True)
    mutant, _ = draw([i for i in everything if i not in of(b) or i in alanine], False)
    charged = lambda res, element: xy[[i for i in of(res) if atoms[i][1].element == element and atoms[i][1].get_id() not in ('N', 'O')]].mean(axis=0)

    def beside(centre, other):
        """A place 27 units from the charged group, on the side away from the other group and clear of every atom."""
        spots = [centre + 27 * np.array([np.cos(t), np.sin(t)]) for t in np.linspace(0, 2 * np.pi, 48, endpoint=False)]
        spots = [p for p in spots if (p - centre) @ (centre - other) > 0]
        return max(spots, key=lambda p: np.linalg.norm(xy - p, axis=1).min()).round(1).tolist()

    plus, minus = charged(a, 'N'), charged(b, 'O')
    sign = {'plus': beside(plus, minus), 'minus': beside(minus, plus)}
    size = xy.max(axis=0).round(1)
    ca = {('a' if r is a else 'b'): xy[i].round(1).tolist() for i, (r, at) in enumerate(atoms) if at.get_id() == 'CA'}
    return wild, mutant, (float(size[0]), float(size[1])), ca, pairs, sign


def mentions(pdf):
    """How often the paper names the mutated residue under its own number and under the PDB file's number."""
    import re
    with pymupdf.open(pdf) as doc:
        text = ' '.join(page.get_text('text') for page in doc)
    count = lambda num: len(re.findall(rf'(?<![A-Za-z0-9])(?:Asp[- ]?{num}|D{num})(?![0-9])', text))
    return {'paper': count(SITE_NUM - 200), 'file': count(SITE_NUM)}


def evidence(pdf, out):
    """Cut the sentence of the running example out of the paper's page, with the sentence and the residue marked."""
    with pymupdf.open(pdf) as doc:
        for page in doc:
            words = page.get_text('words')
            texts = [w[4] for w in words]
            start = next((k for k in range(len(texts)) if tuple(texts[k:k + len(SENTENCE)]) == SENTENCE), None)
            if start is None:
                continue
            hit = words[start:start + len(SENTENCE)]
            for w in hit:
                residue = w[4] == 'Asp164'
                page.draw_rect(pymupdf.Rect(w[0] - 1.5, w[1] - 0.5, w[2] + 1.5, w[3] + 0.5), color=None,
                               fill=(0.76, 0.25, 0.42) if residue else (0.98, 0.80, 0.20), fill_opacity=0.45 if residue else 0.5, overlay=True)
            column = [w for w in words if abs(w[0] - min(h[0] for h in hit)) < 240 and w[2] < max(h[2] for h in hit) + 6]
            x0, x1 = min(w[0] for w in column) - 8, max(h[2] for h in hit) + 8
            line = 11   # line pitch of this column, in points: three whole lines above, two below
            clip = pymupdf.Rect(x0, min(h[1] for h in hit) - 3 * line + 0.4, x1, max(h[3] for h in hit) + 2 * line + 0.8)
            page.get_pixmap(matrix=pymupdf.Matrix(3.2, 3.2), clip=clip).save(out)
            return page.number + 1
    raise SystemExit(f'{pdf}: the sentence was not found')


def demo_data(model, pdf):
    """Data for demo.html: the whole page as a picture with the place of the sentence on it, and 3-D coordinates of
    the two chains and of the two side chains at the site, centred on the complex."""
    import json
    with pymupdf.open(pdf) as doc:
        for page in doc:
            words = page.get_text('words')
            texts = [w[4] for w in words]
            start = next((k for k in range(len(texts)) if tuple(texts[k:k + len(SENTENCE)]) == SENTENCE), None)
            if start is None:
                continue
            W, Hh = page.rect.width, page.rect.height
            box = lambda w: [round(w[0] / W, 4), round(w[1] / Hh, 4), round((w[2] - w[0]) / W, 4), round((w[3] - w[1]) / Hh, 4)]
            hit = [{'text': w[4], 'box': box(w)} for w in words[start:start + len(SENTENCE)]]
            others = [box(w) for k, w in enumerate(words) if 'Asp164' in w[4] and not start <= k < start + len(SENTENCE)]
            page.get_pixmap(matrix=pymupdf.Matrix(2.6, 2.6), colorspace=pymupdf.csGRAY).save(os.path.join(HERE, 'images', 'paper_page.png'))
            paper = {'page': page.number + 1, 'aspect': round(W / Hh, 4), 'words': hit, 'other_mentions': others}
            break
        else:
            raise SystemExit(f'{pdf}: the sentence was not found')
    centre = np.array([r['CA'].coord for ch in model for r in ch if r.id[0] == ' ' and 'CA' in r]).mean(axis=0)
    r3 = lambda p: [round(float(v), 2) for v in (p - centre)]
    chains = {}
    for ch in model:
        pieces, last = [], None
        for r in ch:
            if r.id[0] != ' ' or 'CA' not in r:
                continue
            if last is None or r.id[1] - last > 1:
                pieces.append([])
            pieces[-1].append(r3(r['CA'].coord))
            last = r.id[1]
        chains[ch.id] = pieces
    a, b = model[PARTNER_CHAIN][PARTNER_NUM], model[SITE_CHAIN][SITE_NUM]
    atoms, bonds = [], []
    for tag, res in (('partner', a), ('site', b)):
        keep = [at for at in res if at.get_id() not in ('N', 'C', 'O')]
        first = len(atoms)
        atoms += [{'res': tag, 'name': at.get_id(), 'el': at.element, 'p': r3(at.coord)} for at in keep]
        bonds += [[first + i, first + j] for i in range(len(keep)) for j in range(i + 1, len(keep)) if keep[i] - keep[j] < 1.9]
    pairs = [[i, j, round(float(np.linalg.norm(np.array(atoms[i]['p']) - np.array(atoms[j]['p']))), 2)]
             for i in range(len(atoms)) for j in range(len(atoms))
             if atoms[i]['res'] == 'partner' and atoms[j]['res'] == 'site' and {atoms[i]['el'], atoms[j]['el']} == {'N', 'O'}
             and np.linalg.norm(np.array(atoms[i]['p']) - np.array(atoms[j]['p'])) <= 3.5]
    data = {'paper': paper, 'chains': chains, 'atoms': atoms, 'bonds': bonds, 'pairs': pairs}
    with open(os.path.join(HERE, 'demo_data.js'), 'w', encoding='utf-8') as f:
        f.write('// Made by make_art.py from PDB 1A22 and the example paper; do not edit by hand.\nwindow.DEMO = ' + json.dumps(data, separators=(',', ':')) + ';\n')
    return paper['page'], len(atoms), pairs


def main():
    cif, pdf = sys.argv[1], sys.argv[2]
    model = MMCIFParser(QUIET=True).get_structure('s', cif)[0]
    paths, site_xy, trace_h = trace(model)
    site_svg, site_mut, site_size, site_ca, pairs, sign = site(model)
    os.makedirs(os.path.join(HERE, 'images'), exist_ok=True)
    page = evidence(pdf, os.path.join(HERE, 'images', 'evidence_page.png'))
    with open(os.path.join(HERE, 'art.py'), 'w', encoding='utf-8') as f:
        f.write('"""Drawn from the coordinates of PDB 1A22 by make_art.py; do not edit by hand."""\n')
        f.write(f'TRACE = {paths!r}\nTRACE_H = {trace_h}\nTRACE_SITE = {site_xy}\n')
        f.write(f'WINDOW = {window(model[SITE_CHAIN], SITE_NUM)!r}\nWINDOW_WIDE = {window(model[SITE_CHAIN], SITE_NUM, 5)!r}\n')
        chains = {ch.id: [r.id[1] for r in ch if r.id[0] == ' '] for ch in model}
        f.write(f'CHAINS = { {k: (len(v), v[0], v[-1]) for k, v in chains.items()}!r}\nMENTIONS = {mentions(pdf)!r}\n')
        f.write(f'SITE = {site_svg!r}\nSITE_MUT = {site_mut!r}\nSITE_SIZE = {site_size}\nSITE_CA = {site_ca!r}\n')
        f.write(f'SITE_PAIRS = {pairs}\nSITE_SIGN = {sign!r}\nEVIDENCE_PAGE = {page}\n')
    print('demo data:', demo_data(model, pdf))
    print(f'trace height {trace_h}, site at {site_xy}, site drawing {site_size}, N-O pairs {pairs}, sentence on page {page}')


if __name__ == '__main__':
    main()
