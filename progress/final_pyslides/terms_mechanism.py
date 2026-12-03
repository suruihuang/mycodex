from edtrace import text
from terms_parts import effect_vs_mechanism, before_after, label_gallery, paper_to_label  # @hide


def main():
    text('## What is a mechanism?')
    text('A mutation has an **effect**: how much binding changes. Its **mechanism** is the reason: which interaction of the residue the substitution changes.')
    text(effect_vs_mechanism())
    text(before_after())
    text('- Drawn from the coordinates of PDB 1A22. The mutant side is the wild type with the atoms alanine lacks removed; its own structure was not solved.')
    text('## The eight mechanism labels')
    text('We use these eight labels. Every record gets one or more of them, the primary one first.')
    text(label_gallery())
    text('## Why we need it')
    text(paper_to_label())
    text('- Papers give the reason in prose. A label makes the 1,133 records of the table comparable and searchable.')
    text('- Curators assign it by reading each paper, which is slow and does not reach new papers.')
    text("- It is what the pipeline predicts and is scored on: its first label has to match the curators' primary mechanism.")
