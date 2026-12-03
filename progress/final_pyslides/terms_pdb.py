from edtrace import text
from terms_parts import entry_figure, pdb_uses  # @hide


def main():
    text('## What is PDB?')
    text('The **Protein Data Bank** (PDB) is the public archive of protein structures solved by experiment. Each entry is one structure, with a four-character ID.')
    text(entry_figure())
    text('- Drawn from the coordinates of entry 1A22; the circle marks residue 364 of chain B.')
    text('- A paper may number a residue differently from the file: this one is 364 in the file and Asp164 in the paper.')
    text('## Why we need it')
    text(pdb_uses())
    text('- The 1,133 records of the table come from 140 PDB entries.')
