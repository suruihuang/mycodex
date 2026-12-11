"""Overview of one paper for the GUI: every mutation its text names, checked, with its evidence passages and, where
routing needs no LLM call, its mechanism label. No LLM call, no network.

Each mutation findmut finds gets:
  check      our own check that it is a mutation of this complex, with the reason in check_reason:
               verified   the wild type sits at that position of the chosen PDB entry
               likely     no structure could confirm it, but the text writes it out as a substitution (Arg64Ala,
                          "Arg64 to alanine", an alanine substitution), or puts the one-letter form in a sentence
                          with a word such as mutant, mutation, substitution or variant
               doubtful   the structure has another residue at that number, or the one-letter form stands alone,
                          as labels such as T2D or H2A do
  passages   the passages `analyze` would give a rule as the quote: same search, same paper number. Empty, with
             no route and no label, when the paper names the mutation only in a table or a list (pdftext.is_list)
  route, keyword_classes, structure_contacts, llm_needed
             routing v0's decision on that quote, from analyze.decide
  mechanism_labels, evidence, flags
             only where no LLM call is needed; then they are the labels `analyze --rule routing` returns, because
             both go through analyze.decide and routing.assemble
The labels rest on passages found automatically, not on a quote a curator chose, so they are unreviewed.
"""
import re

from . import analyze, findmut, pdbguess, routing, structview

CUE = re.compile(r'mutat|mutant|substitut|replac|variant', re.I)


def check(c):
    if c['structure'] == 'wild type matches structure':
        return 'verified', f"{c['wild_type']} is at {c['chain']}:{c['pdb_mutation'][1:-1]} in the structure"
    if c['structure'] == 'mismatch':
        return 'doubtful', 'the structure has another residue at this number'
    if set(c['kinds']) - {'one-letter'}:
        return 'likely', 'written out as a substitution; no structure to confirm it'
    if any(CUE.search(x['text']) for x in c['contexts']):
        return 'likely', 'one-letter form in a sentence with a mutation word; no structure to confirm it'
    return 'doubtful', 'one-letter form only, with no mutation word in its sentence; it may be a label'


def overview(pdf, pdb=''):
    """pdbguess.paper's result with every mutation annotated as above, the page count and the entry's chains."""
    p = pdbguess.paper(pdf, pdb)
    texts = findmut.read(pdf)
    for c in p['mutations']:
        c['check'], c['check_reason'] = check(c)
        wt, num, mut, chain = routing.Structure.mutation(c['mutation'])
        try:
            quote, c['passages'], _ = analyze.build_quote(pdf, wt, num, mut, chain, p['pdb'], [c['paper_number']], texts)
        except SystemExit:  # named only in a table or a list
            c.update(passages=[], route=None, llm_needed=False)
            continue
        row = {'ID': '1', 'PDB': p['pdb'], 'Mutation DECODED': c['mutation'], 'Quote': quote, 'Citation': ''}
        decision, contacts = analyze.decide(row)
        c.update(decision)
        if not decision['llm_needed']:
            a = routing.assemble(row, None, contacts, 'llm')
            c.update(mechanism_labels=a['labels'], evidence=a['evidence'], flags=a['flags'])
    p.update(pages=len(texts), chains=structview.chains(p['pdb']))
    return p
