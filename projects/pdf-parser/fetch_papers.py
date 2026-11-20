import requests
import re
import json
import xml.etree.ElementTree as ET
from pathlib import Path


# =================================================
# Settings
# =================================================

NUM_PAPERS = 50

OUTPUT_DIR = Path("papers")
OUTPUT_DIR.mkdir(exist_ok=True)

QUERY = (
    "biomedical "
    "AND open_access[filter] "
    "AND has_pdf[filter] "
    "NOT pmc embargo[filter]"
)

ESEARCH_URL = (
    "https://eutils.ncbi.nlm.nih.gov/"
    "entrez/eutils/esearch.fcgi"
)

S3_BASE = "https://pmc-oa-opendata.s3.amazonaws.com"


# =================================================
# Utility
# =================================================

def clean_filename(name):

    name = re.sub(
        r'[\\/*?:"<>|]',
        "",
        name
    )

    name = re.sub(
        r"\s+",
        "_",
        name
    )

    return name[:120]


# =================================================
# Search PMC
# =================================================

def search_pmc():

    params = {
        "db": "pmc",
        "term": QUERY,
        "retmode": "json",

        # Search more candidates than we need
        "retmax": 300,

        "sort": "pub_date"
    }

    print("Searching PMC...")

    response = requests.get(
        ESEARCH_URL,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    ids = data[
        "esearchresult"
    ][
        "idlist"
    ]

    print(
        f"Found {len(ids)} candidate papers."
    )

    return ids


# =================================================
# Find article versions in PMC AWS dataset
# =================================================

def get_versions(pmc_number):

    pmcid = f"PMC{pmc_number}"

    url = (
        f"{S3_BASE}/"
        f"?list-type=2"
        f"&prefix={pmcid}."
        f"&delimiter=/"
    )

    response = requests.get(
        url,
        timeout=30
    )

    if response.status_code != 200:
        return []

    root = ET.fromstring(
        response.text
    )

    namespace = {
        "s3":
        "http://s3.amazonaws.com/doc/2006-03-01/"
    }

    versions = []

    for prefix in root.findall(
        ".//s3:CommonPrefixes/s3:Prefix",
        namespace
    ):

        if prefix.text:

            versions.append(
                prefix.text.rstrip("/")
            )

    return versions


# =================================================
# Read metadata
# =================================================

def get_metadata(version):

    metadata_url = (
        f"{S3_BASE}/metadata/"
        f"{version}.json"
    )

    response = requests.get(
        metadata_url,
        timeout=30
    )

    if response.status_code != 200:
        return None

    return response.json()


# =================================================
# Convert S3 URL → HTTPS
# =================================================

def convert_pdf_url(pdf_url):

    if pdf_url.startswith(
        "s3://pmc-oa-opendata/"
    ):

        pdf_url = pdf_url.replace(
            "s3://pmc-oa-opendata/",
            (
                "https://"
                "pmc-oa-opendata."
                "s3.amazonaws.com/"
            ),
            1
        )

    # Remove md5 parameter
    pdf_url = pdf_url.split("?")[0]

    return pdf_url


# =================================================
# Download PDF
# =================================================

def download_pdf(
    pdf_url,
    output_path
):

    pdf_url = convert_pdf_url(
        pdf_url
    )

    response = requests.get(
        pdf_url,
        timeout=120
    )

    if (
        response.status_code == 200
        and response.content[:4]
        == b"%PDF"
    ):

        output_path.write_bytes(
            response.content
        )

        return True

    print(
        "Download failed: "
        f"HTTP {response.status_code}"
    )

    return False


# =================================================
# Main
# =================================================

candidate_ids = search_pmc()

downloaded = 0

saved_metadata = []

seen_pmcids = set()


for pmc_number in candidate_ids:

    if downloaded >= NUM_PAPERS:
        break

    pmcid = f"PMC{pmc_number}"

    if pmcid in seen_pmcids:
        continue

    seen_pmcids.add(
        pmcid
    )

    print(
        f"\nChecking {pmcid}..."
    )

    try:

        versions = get_versions(
            pmc_number
        )

        if not versions:

            print(
                "No downloadable dataset version."
            )

            continue

        # Use newest available version
        version = sorted(
            versions
        )[-1]

        metadata = get_metadata(
            version
        )

        if not metadata:

            print(
                "Metadata unavailable."
            )

            continue

        pdf_url = metadata.get(
            "pdf_url"
        )

        if not pdf_url:

            print(
                "No PDF available."
            )

            continue

        title = metadata.get(
            "title",
            pmcid
        )

        doi = metadata.get(
            "doi",
            ""
        )

        pmid = metadata.get(
            "pmid",
            ""
        )

        license_code = metadata.get(
            "license_code",
            ""
        )

        filename = clean_filename(
            title
        )

        output_path = (
            OUTPUT_DIR
            / (
                f"{downloaded + 1:03d}_"
                f"{filename}.pdf"
            )
        )

        print(
            f"Title: {title}"
        )

        success = download_pdf(
            pdf_url,
            output_path
        )

        if success:

            downloaded += 1

            saved_metadata.append({
                "number":
                    downloaded,

                "title":
                    title,

                "pmcid":
                    pmcid,

                "pmid":
                    pmid,

                "doi":
                    doi,

                "license":
                    license_code,

                "version":
                    version,

                "pdf_url":
                    pdf_url,

                "file":
                    str(output_path)
            })

            print(
                f"Downloaded "
                f"[{downloaded}/{NUM_PAPERS}]: "
                f"{output_path}"
            )

    except requests.RequestException as e:

        print(
            f"Network error: {e}"
        )

    except Exception as e:

        print(
            f"Error: {e}"
        )


# =================================================
# Save metadata
# =================================================

metadata_path = (
    OUTPUT_DIR
    / "metadata.json"
)

metadata_path.write_text(
    json.dumps(
        saved_metadata,
        indent=2,
        ensure_ascii=False
    ),
    encoding="utf-8"
)


# =================================================
# Summary
# =================================================

print("\n====================================")

print(
    f"Downloaded "
    f"{downloaded}/{NUM_PAPERS} papers."
)

print(
    f"Metadata saved to: "
    f"{metadata_path}"
)

print("====================================")