import pymupdf4llm
from pathlib import Path

INPUT_PDF = Path("input/test.pdf")
OUTPUT_MD = Path("output/result_pymupdf4llm.md")

# Convert PDF to Markdown
md_text = pymupdf4llm.to_markdown(
    INPUT_PDF,
    header=False,
    footer=False
)

# Make sure output directory exists
OUTPUT_MD.parent.mkdir(parents=True, exist_ok=True)

# Save Markdown
OUTPUT_MD.write_text(
    md_text,
    encoding="utf-8"
)

print(f"Markdown saved to: {OUTPUT_MD}")