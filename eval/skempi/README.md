# SKEMPI 2.0 join

`skempi_v2.csv` is SKEMPI 2.0 (Jankauskaitė et al., Bioinformatics 35:462, 2019), downloaded 2026-11-05 from
https://life.bsc.es/pid/skempi2/database/download/skempi_v2.csv, 7,085 rows, SHA-256
76f8e60d09eaa4f05fb265063886859a86895c0b2fb225e31fe82928a883972d.

`join_skempi.py` matches each MutMech record to SKEMPI single mutations by PDB entry, chain, PDB residue number,
wild type and mutant, and writes `mutmech_skempi.csv`: binding-energy change (median over repeat measurements,
kcal/mol), rate changes as log10 ratios, SKEMPI's location class, methods and PubMed references. It reads no
curator labels, so it covers every split.

| Check | Result |
| --- | --- |
| Records matched, all with a ddG | 1,119 of 1,133 |
| PDB entries also in SKEMPI | 139 of 140 |
| Records with kon and koff | 359 |

Dev only: curator-mechanism records have a median ddG of 1.39 kcal/mol, curator-none records 0.36. SKEMPI's
location class does not separate them: every scorable dev record with a match is an interface residue (core, rim
or support) except one.
