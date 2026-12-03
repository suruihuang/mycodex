from edtrace import text
from terms_parts import name_decoder, sequence_rows  # @hide


def main():
    text('## What is a mutation?')
    text('A protein is a chain of amino acids. A **mutation**, here, is a substitution: one amino acid of the chain is replaced by another.')
    text(name_decoder())
    text('- Alanine is the usual replacement. It cuts the side chain back to its first carbon, so the experiment asks what that side chain contributed.')
    text('## What is the wild type?')
    text('The **wild type** is the protein as it occurs in nature, before any substitution. A mutant is always compared against it.')
    text(sequence_rows())
    text('- In a name like D364A, the first letter is the wild-type residue.')
    text('- The tool checks that letter against the structure. A mismatch means the wrong chain, the wrong numbering or the wrong entry.')
    text('## Why we need it')
    text('- Each of the 1,133 records in the table is one mutation: it is the unit we label.')
    text('- Substituting one residue at a time is how the contribution of each residue to binding is measured.')
    text('- To label a record we must first know exactly which residue of which chain is meant.')
