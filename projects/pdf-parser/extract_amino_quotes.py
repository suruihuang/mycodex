import re
import json
from pathlib import Path
from xml.sax.saxutils import escape

import pymupdf4llm

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
)


# ============================================================
# Paths
# ============================================================

PAPERS_DIR = Path("papers")

OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PDF = OUTPUT_DIR / "biomedical_amino_quotes.pdf"
OUTPUT_JSON = OUTPUT_DIR / "biomedical_amino_quotes.json"


# ============================================================
# Amino acid definitions
# ============================================================

# Standard 20 amino-acid one-letter codes
AA1 = "ARNDCQEGHILKMFPSTWYV"

AMINO_ACIDS_3 = [
    "Ala", "Arg", "Asn", "Asp", "Cys",
    "Gln", "Glu", "Gly", "His", "Ile",
    "Leu", "Lys", "Met", "Phe", "Pro",
    "Ser", "Thr", "Trp", "Tyr", "Val",
]

AMINO_ACIDS_FULL = [
    "alanine",
    "arginine",
    "asparagine",
    "aspartic acid",
    "cysteine",
    "glutamine",
    "glutamic acid",
    "glycine",
    "histidine",
    "isoleucine",
    "leucine",
    "lysine",
    "methionine",
    "phenylalanine",
    "proline",
    "serine",
    "threonine",
    "tryptophan",
    "tyrosine",
    "valine",
]

AA3 = "|".join(AMINO_ACIDS_3)
AAFULL = "|".join(AMINO_ACIDS_FULL)


# ============================================================
# HGVS / mutation / residue patterns
# ============================================================

# ------------------------------------------------------------
# HGVS missense
#
# Examples:
# p.Met125Leu
# p.(Met125Leu)
# p.Ser92Arg
# ------------------------------------------------------------

hgvs_missense_pattern = re.compile(
    rf"\bp\.\(?(?:{AA3})\d{{1,5}}(?:{AA3})\)?",
    re.IGNORECASE
)


# ------------------------------------------------------------
# HGVS nonsense
#
# Examples:
# p.Trp79*
# p.Gln36Ter
# p.Glu132Ter
# ------------------------------------------------------------

hgvs_nonsense_pattern = re.compile(
    rf"\bp\.\(?(?:{AA3})\d{{1,5}}(?:Ter|\*)\)?",
    re.IGNORECASE
)


# ------------------------------------------------------------
# HGVS frameshift
#
# Examples:
# p.Leu231Trpfs*13
# p.Glu32GlyfsTer25
# p.Ser112Lysfs12Ter
# ------------------------------------------------------------

hgvs_frameshift_pattern = re.compile(
    rf"\bp\.\(?"
    rf"(?:{AA3})"
    rf"\d{{1,5}}"
    rf"(?:{AA3})?"
    rf"fs"
    rf"(?:\*?\d+|Ter\d*|\d*Ter)?"
    rf"\)?",
    re.IGNORECASE
)


# ------------------------------------------------------------
# 3-letter amino-acid mutation
#
# Examples:
# Met125Leu
# Gly12Asp
# ------------------------------------------------------------

mutation_3letter_pattern = re.compile(
    rf"\b(?:{AA3})\d{{1,5}}(?:{AA3})\b",
    re.IGNORECASE
)


# ------------------------------------------------------------
# 1-letter amino-acid mutation
#
# Examples:
# Q100L
# V112I
# C128R
# G12D
# ------------------------------------------------------------

mutation_1letter_pattern = re.compile(
    rf"\b[{AA1}]\d{{1,5}}[{AA1}]\b",
    re.IGNORECASE
)


# ------------------------------------------------------------
# Three-letter residue
#
# Examples:
# Thr207
# Ser253
# Cys488
# ------------------------------------------------------------

residue_3letter_pattern = re.compile(
    rf"\b(?:{AA3})\d{{1,5}}\b",
    re.IGNORECASE
)


# ------------------------------------------------------------
# Full amino-acid name + position
#
# Examples:
# lysine 67
# cysteine at position 128
# ------------------------------------------------------------

residue_full_pattern = re.compile(
    rf"\b(?:{AAFULL})"
    rf"(?:\s+(?:at\s+)?(?:position|residue))?"
    rf"\s+\d{{1,5}}\b",
    re.IGNORECASE
)


# ============================================================
# Context vocabulary
# ============================================================

MUTATION_WORDS = [
    "mutation",
    "mutations",
    "mutant",
    "mutants",
    "mutagenesis",
    "variant",
    "variants",
    "missense",
    "nonsense",
    "frameshift",
    "substitution",
    "substitutions",
    "substituted",
    "replacing",
    "replaced",
    "reversion",
    "wild-type",
    "wild type",
    "pathogenic",
    "pathologic",
    "loss of function",
    "gain of function",
]


RESIDUE_WORDS = [
    "residue",
    "residues",
    "amino acid",
    "amino acids",
    "phosphorylation",
    "acetylation",
    "lactylation",
    "ubiquitylation",
    "ubiquitination",
    "methylation",
    "hydroxylation",
    "binding",
    "site",
    "sites",
]


MECHANISM_WORDS = [
    "binding",
    "interaction",
    "interacts",
    "activity",
    "catalytic",
    "stability",
    "function",
    "functional",
    "structure",
    "hydrogen bond",
    "affinity",
    "effect",
    "effects",
    "cause",
    "causes",
    "associated",
    "reduced",
    "decreased",
    "increased",
    "disrupt",
    "enhance",
    "degradation",
    "activation",
    "inhibition",
    "loss of function",
    "gain of function",
]


# ============================================================
# Hard blacklist
#
# These look like mutation/residue notation but are actually
# common gene/protein/histone names.
# ============================================================

KNOWN_NON_RESIDUE_NAMES = {
    "arg1",
    "h2a",
    "h2b",
    "h3",
    "h3t",
    "h4",
    "c3a",
    "c5a",
    "s100p",
}


# ============================================================
# Other false-positive patterns
# ============================================================

# c.887G>A etc.
NUCLEOTIDE_PATTERN = re.compile(
    r"\b[cgmnpr]\."
    r"\d+"
    r"(?:[ACGT]>[ACGT]"
    r"|_[0-9]+(?:del|dup|ins)"
    r"|del"
    r"|dup"
    r"|ins)?",
    re.IGNORECASE
)


CATALOG_PATTERN = re.compile(
    r"\b(?:catalog|catalogue|cat\.)"
    r"\s*(?:no\.?|nos\.?)?",
    re.IGNORECASE
)


# ============================================================
# Text helpers
# ============================================================

def clean_markdown(text):

    # Remove headings
    text = re.sub(
        r"#{1,6}\s*",
        "",
        text
    )

    # Remove HTML superscript tags but retain text
    text = re.sub(
        r"</?sup>",
        "",
        text,
        flags=re.IGNORECASE
    )

    # Remove line break HTML
    text = re.sub(
        r"<br\s*/?>",
        " ",
        text,
        flags=re.IGNORECASE
    )

    # Collapse whitespace
    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


def split_sentences(text):

    sentences = re.split(
        r"(?<=[.!?])\s+(?=[A-Z0-9(\[])",
        text
    )

    return [
        sentence.strip()
        for sentence in sentences
        if len(sentence.strip()) > 2
    ]


def normalize_target(target):

    target = target.strip().lower()

    target = re.sub(
        r"^p\.",
        "",
        target
    )

    target = target.replace(
        "(",
        ""
    )

    target = target.replace(
        ")",
        ""
    )

    target = target.replace(
        " ",
        ""
    )

    return target


# ============================================================
# Reference / glossary detection
# ============================================================

def looks_like_reference(sentence):

    text = sentence.lower()

    score = 0

    if "doi:" in text:
        score += 2

    if "et al." in text:
        score += 1

    if re.search(
        r"\(\d{4}\)",
        sentence
    ):
        score += 1

    # Example:
    # 17(5):1203-1216
    if re.search(
        r"\b\d+\s*\(\d+\)\s*:\s*\d+",
        sentence
    ):
        score += 1

    # Journal-style DOI URL
    if "https://doi.org/" in text:
        score += 2

    return score >= 2


def looks_like_glossary(sentence):

    text = sentence.lower()

    if "glossary" in text:
        return True

    if "abbreviations" in text:
        return True

    # Markdown table
    if sentence.count("|") >= 6:
        return True

    return False


# ============================================================
# Check whether two spans overlap
# ============================================================

def spans_overlap(span_a, span_b):

    a_start, a_end = span_a
    b_start, b_end = span_b

    return (
        a_start < b_end
        and b_start < a_end
    )


# ============================================================
# Find candidates
# ============================================================

def find_candidates(sentence):

    candidates = []

    # --------------------------------------------------------
    # Store spans occupied by complete HGVS mutations.
    #
    # This prevents:
    #
    # p.Trp79*
    #
    # from also generating:
    #
    # Trp79
    # --------------------------------------------------------

    hgvs_spans = []


    # ========================================================
    # 1. HGVS frameshift
    # ========================================================

    for match in hgvs_frameshift_pattern.finditer(
        sentence
    ):

        candidates.append({
            "target":
                match.group(),

            "type":
                "mutation",

            "span":
                match.span()
        })

        hgvs_spans.append(
            match.span()
        )


    # ========================================================
    # 2. HGVS nonsense
    # ========================================================

    for match in hgvs_nonsense_pattern.finditer(
        sentence
    ):

        # Avoid overlap with an already-detected frameshift
        if any(
            spans_overlap(
                match.span(),
                span
            )
            for span in hgvs_spans
        ):
            continue

        candidates.append({
            "target":
                match.group(),

            "type":
                "mutation",

            "span":
                match.span()
        })

        hgvs_spans.append(
            match.span()
        )


    # ========================================================
    # 3. HGVS missense
    # ========================================================

    for match in hgvs_missense_pattern.finditer(
        sentence
    ):

        if any(
            spans_overlap(
                match.span(),
                span
            )
            for span in hgvs_spans
        ):
            continue

        candidates.append({
            "target":
                match.group(),

            "type":
                "mutation",

            "span":
                match.span()
        })

        hgvs_spans.append(
            match.span()
        )


    # ========================================================
    # 4. Three-letter mutations
    # ========================================================

    for match in mutation_3letter_pattern.finditer(
        sentence
    ):

        # Do not duplicate a mutation already contained in p.xxx
        if any(
            spans_overlap(
                match.span(),
                span
            )
            for span in hgvs_spans
        ):
            continue

        candidates.append({
            "target":
                match.group(),

            "type":
                "mutation",

            "span":
                match.span()
        })


    # ========================================================
    # 5. One-letter mutation candidates
    # ========================================================

    for match in mutation_1letter_pattern.finditer(
        sentence
    ):

        candidates.append({
            "target":
                match.group(),

            "type":
                "mutation_candidate",

            "span":
                match.span()
        })


    # ========================================================
    # 6. Three-letter residue sites
    # ========================================================

    for match in residue_3letter_pattern.finditer(
        sentence
    ):

        # IMPORTANT:
        # Do not return Trp79 separately from p.Trp79*
        if any(
            spans_overlap(
                match.span(),
                span
            )
            for span in hgvs_spans
        ):
            continue

        candidates.append({
            "target":
                match.group(),

            "type":
                "residue_site",

            "span":
                match.span()
        })


    # ========================================================
    # 7. Full amino-acid residue
    # ========================================================

    for match in residue_full_pattern.finditer(
        sentence
    ):

        candidates.append({
            "target":
                match.group(),

            "type":
                "residue_site",

            "span":
                match.span()
        })


    # ========================================================
    # Deduplication
    # ========================================================

    unique = {}

    type_priority = {
        "mutation": 3,
        "mutation_candidate": 2,
        "residue_site": 1,
    }

    for candidate in candidates:

        key = normalize_target(
            candidate["target"]
        )

        if key not in unique:

            unique[key] = candidate

        else:

            old = unique[key]

            if (
                type_priority[
                    candidate["type"]
                ]
                >
                type_priority[
                    old["type"]
                ]
            ):

                unique[key] = candidate


    # Span is internal only; remove before output
    output = []

    for candidate in unique.values():

        output.append({
            "target":
                candidate["target"],

            "type":
                candidate["type"]
        })

    return output


# ============================================================
# False-positive filtering
# ============================================================

def is_false_positive(
    candidate,
    sentence,
    context
):

    target = candidate["target"]

    normalized = normalize_target(
        target
    )

    sentence_lower = sentence.lower()
    context_lower = context.lower()


    # ========================================================
    # 1. Hard blacklist
    #
    # H2A / H2B / H3T / ARG1 etc.
    #
    # ALWAYS remove.
    # ========================================================

    if normalized in KNOWN_NON_RESIDUE_NAMES:
        return True


    # ========================================================
    # 2. Supplementary Figure labels
    #
    # S3A / S5B / S1F
    # ========================================================

    if re.fullmatch(
        r"S\d+[A-Z]",
        target,
        re.IGNORECASE
    ):

        if (
            "figure" in context_lower
            or "fig." in context_lower
            or "supplementary" in context_lower
        ):
            return True


    # ========================================================
    # 3. Generic Figure label
    # ========================================================

    figure_pattern = re.compile(
        rf"(?:figure|fig\.?|supplementary\s+fig\.?)"
        rf"\s*"
        rf"{re.escape(target)}",
        re.IGNORECASE
    )

    if figure_pattern.search(
        context
    ):
        return True


    # ========================================================
    # 4. Catalog / reagent code
    # ========================================================

    if CATALOG_PATTERN.search(
        context
    ):

        if candidate["type"] == "mutation_candidate":
            return True


    if (
        "purchased from" in context_lower
        and candidate["type"]
        == "mutation_candidate"
    ):
        return True


    # ========================================================
    # 5. Antibody clone
    # ========================================================

    if "anti-" in sentence_lower:

        if candidate["type"] == "mutation_candidate":
            return True


    # ========================================================
    # 6. Nucleotide notation
    #
    # Example:
    # C1R c.887G>A
    # ========================================================

    if NUCLEOTIDE_PATTERN.search(
        sentence
    ):

        if (
            candidate["type"]
            == "mutation_candidate"
            and len(target) <= 6
        ):
            return True


    # ========================================================
    # 7. Disease abbreviations
    #
    # Example:
    # T2D = type 2 diabetes
    # ========================================================

    disease_terms = [
        "diabetes",
        "disease",
        "syndrome",
        "disorder",
    ]

    if (
        candidate["type"]
        == "mutation_candidate"
    ):

        if any(
            word in sentence_lower
            for word in disease_terms
        ):

            if len(target) <= 4:
                return True


    # ========================================================
    # 8. Weak one-letter candidate
    #
    # A123B notation is only trusted when mutation-related
    # language is found in the context.
    # ========================================================

    if (
        candidate["type"]
        == "mutation_candidate"
    ):

        has_mutation_language = any(
            word in context_lower
            for word in MUTATION_WORDS
        )

        if not has_mutation_language:
            return True


    return False


# ============================================================
# Candidate classification
# ============================================================

def classify_candidate(
    candidate,
    context
):

    context_lower = context.lower()


    if candidate["type"] == "mutation":
        return "mutation"


    if candidate["type"] == "residue_site":
        return "residue_site"


    if (
        candidate["type"]
        == "mutation_candidate"
    ):

        if any(
            word in context_lower
            for word in MUTATION_WORDS
        ):

            return "mutation"


    return "uncertain"


# ============================================================
# Relevance scoring
# ============================================================

def relevance_score(
    candidate_type,
    target,
    target_sentence,
    context
):

    score = 0

    context_lower = context.lower()


    # ========================================================
    # Basic type score
    # ========================================================

    if candidate_type == "mutation":
        score += 6

    elif candidate_type == "residue_site":
        score += 4


    # ========================================================
    # HGVS notation is strong evidence
    # ========================================================

    if target.lower().startswith(
        "p."
    ):
        score += 4


    # ========================================================
    # Mutation language
    # ========================================================

    for word in MUTATION_WORDS:

        if word in context_lower:
            score += 2


    # ========================================================
    # Residue / PTM language
    # ========================================================

    for word in RESIDUE_WORDS:

        if word in context_lower:
            score += 1


    # ========================================================
    # Mechanistic language
    # ========================================================

    for word in MECHANISM_WORDS:

        if word in context_lower:
            score += 1


    # ========================================================
    # Reference penalty
    # ========================================================

    if looks_like_reference(
        target_sentence
    ):
        score -= 6


    # ========================================================
    # Glossary penalty
    # ========================================================

    if looks_like_glossary(
        target_sentence
    ):
        score -= 10


    # ========================================================
    # Extremely short sentence
    # ========================================================

    if len(
        target_sentence.split()
    ) < 4:
        score -= 2


    return score


# ============================================================
# Confidence
# ============================================================

def confidence_label(
    candidate_type,
    score,
    target
):

    # HGVS mutation
    if target.lower().startswith(
        "p."
    ):

        if score >= 10:
            return "High"

        elif score >= 7:
            return "Medium"

        return "Low"


    # Other mutations
    if candidate_type == "mutation":

        if score >= 12:
            return "High"

        elif score >= 7:
            return "Medium"

        return "Low"


    # Residue sites
    if candidate_type == "residue_site":

        if score >= 9:
            return "High"

        elif score >= 5:
            return "Medium"

        return "Low"


    return "Low"


# ============================================================
# Process one PDF
# ============================================================

def process_pdf(pdf_path):

    print(
        f"\nParsing: {pdf_path.name}"
    )

    try:

        markdown = pymupdf4llm.to_markdown(
            pdf_path,
            header=False,
            footer=False
        )

    except Exception as e:

        print(
            f"Parser failed: {e}"
        )

        return []


    text = clean_markdown(
        markdown
    )

    sentences = split_sentences(
        text
    )

    candidates = []


    # ========================================================
    # Sentence loop
    # ========================================================

    for i, sentence in enumerate(
        sentences
    ):

        # ----------------------------------------------------
        # Skip giant glossary / abbreviation blocks
        # ----------------------------------------------------

        if looks_like_glossary(
            sentence
        ):
            continue


        found = find_candidates(
            sentence
        )

        if not found:
            continue


        previous_sentence = (
            sentences[i - 1]
            if i > 0
            else ""
        )


        next_sentence = (
            sentences[i + 1]
            if i + 1 < len(sentences)
            else ""
        )


        context = " ".join([
            previous_sentence,
            sentence,
            next_sentence
        ])


        # ====================================================
        # Candidate loop
        # ====================================================

        for candidate in found:

            # -----------------------------------------------
            # False positives
            # -----------------------------------------------

            if is_false_positive(
                candidate,
                sentence,
                context
            ):
                continue


            # -----------------------------------------------
            # Classification
            # -----------------------------------------------

            candidate_type = classify_candidate(
                candidate,
                context
            )

            if candidate_type == "uncertain":
                continue


            # -----------------------------------------------
            # Score
            # -----------------------------------------------

            score = relevance_score(
                candidate_type,
                candidate["target"],
                sentence,
                context
            )


            # -----------------------------------------------
            # Minimum score
            # -----------------------------------------------

            if score < 4:
                continue


            # -----------------------------------------------
            # Confidence
            # -----------------------------------------------

            confidence = confidence_label(
                candidate_type,
                score,
                candidate["target"]
            )


            # =================================================
            # IMPORTANT:
            # Remove Low-confidence results completely.
            # =================================================

            if confidence == "Low":
                continue


            # =================================================
            # Also reject weak reference-list candidates.
            # =================================================

            if (
                looks_like_reference(
                    sentence
                )
                and confidence
                != "High"
            ):
                continue


            candidates.append({

                "paper":
                    pdf_path.name,

                "target":
                    candidate["target"],

                "normalized_target":
                    normalize_target(
                        candidate["target"]
                    ),

                "type":
                    candidate_type,

                "confidence":
                    confidence,

                "score":
                    score,

                "previous_sentence":
                    previous_sentence,

                "target_sentence":
                    sentence,

                "next_sentence":
                    next_sentence,
            })


    # ========================================================
    # Deduplicate same target in same paper
    #
    # Keep:
    # 1. higher score
    # 2. if equal → longer target sentence
    # ========================================================

    best = {}


    for candidate in candidates:

        key = (
            candidate[
                "normalized_target"
            ],
            candidate[
                "type"
            ]
        )


        if key not in best:

            best[key] = candidate

        else:

            old = best[key]


            if (
                candidate["score"]
                >
                old["score"]
            ):

                best[key] = candidate


            elif (
                candidate["score"]
                ==
                old["score"]
                and
                len(
                    candidate[
                        "target_sentence"
                    ]
                )
                >
                len(
                    old[
                        "target_sentence"
                    ]
                )
            ):

                best[key] = candidate


    results = list(
        best.values()
    )


    # ========================================================
    # Sort:
    #
    # High confidence first
    # then highest score
    # ========================================================

    confidence_rank = {
        "High": 0,
        "Medium": 1,
        "Low": 2,
    }


    results.sort(
        key=lambda item: (
            confidence_rank[
                item["confidence"]
            ],
            -item["score"]
        )
    )


    print(
        f"Found {len(results)} "
        f"filtered candidates."
    )


    return results


# ============================================================
# Process all PDFs
# ============================================================

pdf_files = sorted(
    PAPERS_DIR.glob(
        "*.pdf"
    )
)


print(
    f"Found {len(pdf_files)} PDF files."
)


all_results = []


for pdf_path in pdf_files:

    results = process_pdf(
        pdf_path
    )

    all_results.extend(
        results
    )


# ============================================================
# Statistics
# ============================================================

mutation_count = sum(
    1
    for result in all_results
    if result["type"] == "mutation"
)


residue_count = sum(
    1
    for result in all_results
    if result["type"] == "residue_site"
)


high_count = sum(
    1
    for result in all_results
    if result["confidence"] == "High"
)


medium_count = sum(
    1
    for result in all_results
    if result["confidence"] == "Medium"
)


# ============================================================
# Save JSON
# ============================================================

json_data = {

    "papers_processed":
        len(pdf_files),

    "candidate_quotes_found":
        len(all_results),

    "statistics": {

        "mutations":
            mutation_count,

        "residue_sites":
            residue_count,

        "high_confidence":
            high_count,

        "medium_confidence":
            medium_count,
    },

    "results":
        all_results,
}


OUTPUT_JSON.write_text(
    json.dumps(
        json_data,
        indent=2,
        ensure_ascii=False
    ),
    encoding="utf-8"
)


# ============================================================
# Generate PDF
# ============================================================

doc = SimpleDocTemplate(
    str(OUTPUT_PDF),
    pagesize=LETTER,
    rightMargin=45,
    leftMargin=45,
    topMargin=45,
    bottomMargin=45
)


styles = getSampleStyleSheet()


normal_style = ParagraphStyle(
    "Body",
    parent=styles["BodyText"],
    fontSize=9.5,
    leading=14,
    alignment=TA_LEFT,
    spaceAfter=8
)


story = []


# ============================================================
# PDF summary
# ============================================================

story.append(
    Paragraph(
        "Biomedical Amino Acid / Mutation Quote Extraction",
        styles["Title"]
    )
)


story.append(
    Spacer(
        1,
        15
    )
)


story.append(
    Paragraph(
        f"PDF papers processed: {len(pdf_files)}",
        normal_style
    )
)


story.append(
    Paragraph(
        f"Filtered candidates: {len(all_results)}",
        normal_style
    )
)


story.append(
    Paragraph(
        f"Mutations: {mutation_count}",
        normal_style
    )
)


story.append(
    Paragraph(
        f"Residue sites: {residue_count}",
        normal_style
    )
)


story.append(
    Paragraph(
        (
            f"Confidence — "
            f"High: {high_count}, "
            f"Medium: {medium_count}"
        ),
        normal_style
    )
)


story.append(
    Spacer(
        1,
        20
    )
)


# ============================================================
# PDF result entries
# ============================================================

current_paper = None
result_number = 0


for result in all_results:

    # --------------------------------------------------------
    # New paper heading
    # --------------------------------------------------------

    if (
        result["paper"]
        != current_paper
    ):

        if current_paper is not None:

            story.append(
                PageBreak()
            )


        current_paper = (
            result["paper"]
        )


        story.append(
            Paragraph(
                (
                    "Paper: "
                    + escape(
                        current_paper
                    )
                ),
                styles["Heading1"]
            )
        )


        story.append(
            Spacer(
                1,
                8
            )
        )


    result_number += 1


    # --------------------------------------------------------
    # Target
    # --------------------------------------------------------

    story.append(
        Paragraph(
            (
                f"{result_number}. Target: "
                f"{escape(result['target'])}"
            ),
            styles["Heading2"]
        )
    )


    # --------------------------------------------------------
    # Type
    # --------------------------------------------------------

    story.append(
        Paragraph(
            (
                "<b>Type:</b> "
                f"{escape(result['type'])}"
            ),
            normal_style
        )
    )


    # --------------------------------------------------------
    # Confidence
    # --------------------------------------------------------

    story.append(
        Paragraph(
            (
                "<b>Confidence:</b> "
                f"{escape(result['confidence'])}"
            ),
            normal_style
        )
    )


    # --------------------------------------------------------
    # Score
    # --------------------------------------------------------

    story.append(
        Paragraph(
            (
                "<b>Relevance score:</b> "
                f"{result['score']}"
            ),
            normal_style
        )
    )


    # --------------------------------------------------------
    # Previous sentence
    # --------------------------------------------------------

    if result["previous_sentence"]:

        story.append(
            Paragraph(
                (
                    "<b>Previous sentence:</b><br/>"
                    + escape(
                        result[
                            "previous_sentence"
                        ]
                    )
                ),
                normal_style
            )
        )


    # --------------------------------------------------------
    # Target sentence
    # --------------------------------------------------------

    story.append(
        Paragraph(
            (
                "<b>Target sentence:</b><br/>"
                + escape(
                    result[
                        "target_sentence"
                    ]
                )
            ),
            normal_style
        )
    )


    # --------------------------------------------------------
    # Next sentence
    # --------------------------------------------------------

    if result["next_sentence"]:

        story.append(
            Paragraph(
                (
                    "<b>Next sentence:</b><br/>"
                    + escape(
                        result[
                            "next_sentence"
                        ]
                    )
                ),
                normal_style
            )
        )


    story.append(
        Spacer(
            1,
            15
        )
    )


# ============================================================
# Empty output
# ============================================================

if not all_results:

    story.append(
        Paragraph(
            "No valid amino-acid candidates found.",
            normal_style
        )
    )


# ============================================================
# Build PDF
# ============================================================

doc.build(
    story
)


# ============================================================
# Terminal summary
# ============================================================

print(
    "\n==================================="
)

print(
    f"Processed {len(pdf_files)} PDFs."
)

print(
    f"Candidates: {len(all_results)}"
)

print(
    f"Mutations: {mutation_count}"
)

print(
    f"Residue sites: {residue_count}"
)

print(
    f"High confidence: {high_count}"
)

print(
    f"Medium confidence: {medium_count}"
)

print(
    f"PDF saved to: {OUTPUT_PDF}"
)

print(
    f"JSON saved to: {OUTPUT_JSON}"
)

print(
    "==================================="
)