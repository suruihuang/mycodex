import json
import time
from pathlib import Path
from openai import OpenAI

INPUT_JSON = Path("output/biomedical_amino_quotes.json")
OUTPUT_JSON = Path("output/verified_amino_quotes.json")

MODEL = "gpt-6-luna"

client = OpenAI()

data = json.loads(
    INPUT_JSON.read_text(encoding="utf-8")
)

candidates = data["results"]

print(f"Loaded {len(candidates)} candidates.")

verified = []

# ============================================================
# Token usage statistics
# ============================================================

total_input_tokens = 0
total_output_tokens = 0
total_tokens = 0
successful_calls = 0


def build_prompt(item):
    return f"""
You are validating biomedical amino-acid extraction results.

Decide whether the candidate is genuine amino-acid information.

KEEP if it is:
- a real amino-acid mutation
- a real amino-acid residue site
- a protein modification site
- a biologically meaningful amino-acid position

REJECT if it is:
- a gene/protein name that only looks like mutation notation
- a figure/table label
- a catalog/reagent code
- a disease abbreviation
- a reference artifact
- unrelated alphanumeric text

Target:
{item["target"]}

Rule-based type:
{item["type"]}

Previous sentence:
{item["previous_sentence"]}

Target sentence:
{item["target_sentence"]}

Next sentence:
{item["next_sentence"]}

Return ONLY JSON in this format:

{{
  "keep": true,
  "validated_type": "mutation",
  "mechanism_related": true,
  "reason": "short explanation"
}}

validated_type must be one of:
- mutation
- residue_site
- unclear
""".strip()


for i, item in enumerate(candidates, start=1):

    print(
        f"\n[{i}/{len(candidates)}] "
        f"Checking: {item['target']}"
    )

    try:
        response = client.responses.create(
            model=MODEL,
            input=build_prompt(item)
        )

        # ========================================================
        # Record token usage
        # ========================================================

        if response.usage:
            total_input_tokens += response.usage.input_tokens
            total_output_tokens += response.usage.output_tokens
            total_tokens += response.usage.total_tokens
            successful_calls += 1

            print(
                "Tokens:",
                f"input={response.usage.input_tokens}, "
                f"output={response.usage.output_tokens}, "
                f"total={response.usage.total_tokens}"
            )

        text = response.output_text.strip()

        # Remove markdown fences if present
        text = text.replace("```json", "")
        text = text.replace("```", "")
        text = text.strip()

        result = json.loads(text)

        # ========================================================
        # Successful semantic decision
        # ========================================================

        if result.get("keep"):
            status = "KEEP"
        else:
            status = "REJECT"

        result["status"] = status

    except Exception as e:

        print("ERROR:", e)

        # ========================================================
        # API/parsing failure is PENDING, NOT REJECT
        # ========================================================

        result = {
            "status": "PENDING",
            "keep": None,
            "validated_type": "unclear",
            "mechanism_related": False,
            "reason": f"API or parsing error: {e}"
        }

    combined = {
        **item,
        "llm_verification": result
    }

    verified.append(combined)

    print(
        "Result:",
        result.get("status", "PENDING")
    )

    print(
        "Reason:",
        result.get("reason", "")
    )

    # Save after every candidate
    OUTPUT_JSON.write_text(
        json.dumps(
            {
                "verified_count": len(verified),
                "total_candidates": len(candidates),

                "token_usage": {
                    "successful_api_calls": successful_calls,
                    "input_tokens": total_input_tokens,
                    "output_tokens": total_output_tokens,
                    "total_tokens": total_tokens
                },

                "results": verified
            },
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    time.sleep(0.2)


# ============================================================
# Final statistics
# ============================================================

kept = [
    x for x in verified
    if x["llm_verification"].get("status") == "KEEP"
]

rejected = [
    x for x in verified
    if x["llm_verification"].get("status") == "REJECT"
]

pending = [
    x for x in verified
    if x["llm_verification"].get("status") == "PENDING"
]


print("\n==============================")
print("Verification Summary")
print("==============================")

print(f"Total candidates: {len(candidates)}")
print(f"KEEP: {len(kept)}")
print(f"REJECT: {len(rejected)}")
print(f"PENDING: {len(pending)}")

print("\n==============================")
print("Token Usage")
print("==============================")

print(f"Successful API calls: {successful_calls}")
print(f"Input tokens: {total_input_tokens}")
print(f"Output tokens: {total_output_tokens}")
print(f"Total tokens: {total_tokens}")

if successful_calls > 0:
    average_tokens = total_tokens / successful_calls

    print(
        f"Average tokens per candidate: "
        f"{average_tokens:.1f}"
    )

print("\n==============================")
print(f"Saved to: {OUTPUT_JSON}")
print("==============================")