#!/usr/bin/env python3
"""
Scraper for Fairfax County Site Records Viewer.

Downloads site plans and other building-related PDFs from:
https://www.fairfaxcounty.gov/gispub1/rest/services/LDS/SiteRecords/MapServer

These are public records including site plans, grading plans, and other
land development documents.
"""
import json
import os
import time
from pathlib import Path
from urllib.parse import quote
import requests

# ArcGIS REST API endpoint
BASE_URL = "https://www.fairfaxcounty.gov/gispub1/rest/services/LDS/SiteRecords/MapServer/0"
QUERY_URL = f"{BASE_URL}/query"

# Document download URL pattern
DOC_URL = "https://www.fairfaxcounty.gov/gisapps/SitePlanRecords/public/{record_id}"

# Output directory
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "samples" / "fairfax"

# Record types that are most likely to contain building plans
USEFUL_RECORD_TYPES = [
    "SITE PLAN",
    "SITE PLAN REVISION",
    "MINOR SITE PLAN",
    "MINOR SITE PLAN REVISION",
    "BUILDING PLAN",
    "FLOOR PLAN",
    "SITE PLAN GRADING PLAN",
    "AS-BUILT",
]


def query_records(
    record_types: list[str] | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    """
    Query the ArcGIS REST API for site records.

    Args:
        record_types: List of record types to filter by
        limit: Maximum records to return
        offset: Starting offset for pagination

    Returns:
        List of record dictionaries
    """
    # Build where clause
    if record_types:
        type_conditions = " OR ".join(
            f"RECORD_TYPE = '{rt}'" for rt in record_types
        )
        where = f"({type_conditions})"
    else:
        where = "1=1"

    params = {
        "where": where,
        "outFields": "OBJECTID,DOCUMENT_NAME,RECORD_TYPE,URL,ADDRESS,PROJECT_NAME,CREATED_DATE",
        "returnGeometry": "false",
        "resultRecordCount": limit,
        "resultOffset": offset,
        "orderByFields": "CREATED_DATE DESC",
        "f": "json",
    }

    response = requests.get(QUERY_URL, params=params)
    response.raise_for_status()

    data = response.json()

    if "error" in data:
        raise RuntimeError(f"API error: {data['error']}")

    return data.get("features", [])


def extract_record_id(url: str) -> str | None:
    """Extract the record ID from a document URL."""
    if not url:
        return None
    # URL format: https://www.fairfaxcounty.gov/gisapps/SitePlanRecords/public/3865937
    parts = url.rstrip("/").split("/")
    return parts[-1] if parts else None


def download_document(record_id: str, output_path: Path) -> bool:
    """
    Download a document by its record ID.

    Args:
        record_id: The numeric record ID
        output_path: Path to save the file

    Returns:
        True if successful, False otherwise
    """
    url = DOC_URL.format(record_id=record_id)

    try:
        response = requests.get(url, timeout=60)
        response.raise_for_status()

        # Check if it's actually a PDF
        content_type = response.headers.get("content-type", "")
        if "pdf" not in content_type.lower() and not response.content[:4] == b"%PDF":
            print(f"  Warning: {record_id} is not a PDF (type: {content_type})")
            return False

        output_path.write_bytes(response.content)
        return True

    except requests.RequestException as e:
        print(f"  Error downloading {record_id}: {e}")
        return False


def scrape_records(
    max_records: int = 50,
    record_types: list[str] | None = None,
    delay: float = 1.0,
) -> dict:
    """
    Scrape and download site records.

    Args:
        max_records: Maximum number of records to download
        record_types: List of record types to filter by
        delay: Delay between downloads (be nice to the server)

    Returns:
        Dict with download statistics and metadata
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if record_types is None:
        record_types = USEFUL_RECORD_TYPES

    print(f"Querying records (types: {record_types})...")
    records = query_records(record_types=record_types, limit=max_records)
    print(f"Found {len(records)} records")

    # Save metadata
    metadata_path = OUTPUT_DIR / "metadata.json"
    metadata = {
        "source": "Fairfax County Site Records Viewer",
        "query_types": record_types,
        "records": [],
    }

    downloaded = 0
    failed = 0
    skipped = 0

    for i, feature in enumerate(records):
        attrs = feature.get("attributes", {})

        doc_name = attrs.get("DOCUMENT_NAME", "")
        record_type = attrs.get("RECORD_TYPE", "")
        url = attrs.get("URL", "")
        address = attrs.get("ADDRESS", "")
        project = attrs.get("PROJECT_NAME", "")

        record_id = extract_record_id(url)
        if not record_id:
            print(f"[{i+1}/{len(records)}] Skipping - no URL: {doc_name}")
            skipped += 1
            continue

        # Create safe filename
        safe_name = doc_name.replace("/", "-").replace("\\", "-")
        if not safe_name.endswith(".pdf"):
            safe_name += ".pdf"

        output_path = OUTPUT_DIR / safe_name

        if output_path.exists():
            print(f"[{i+1}/{len(records)}] Already exists: {safe_name}")
            skipped += 1
            # Still add to metadata
            metadata["records"].append({
                "filename": safe_name,
                "record_id": record_id,
                "record_type": record_type,
                "address": address,
                "project": project,
                "url": url,
            })
            continue

        print(f"[{i+1}/{len(records)}] Downloading: {safe_name}")

        if download_document(record_id, output_path):
            downloaded += 1
            metadata["records"].append({
                "filename": safe_name,
                "record_id": record_id,
                "record_type": record_type,
                "address": address,
                "project": project,
                "url": url,
                "size_bytes": output_path.stat().st_size,
            })
        else:
            failed += 1

        # Rate limiting
        if delay > 0:
            time.sleep(delay)

    # Save metadata
    with open(metadata_path, "w") as f:
        json.dump(metadata, f, indent=2)

    stats = {
        "total_found": len(records),
        "downloaded": downloaded,
        "failed": failed,
        "skipped": skipped,
        "output_dir": str(OUTPUT_DIR),
    }

    print(f"\nDone! Downloaded: {downloaded}, Failed: {failed}, Skipped: {skipped}")
    print(f"Files saved to: {OUTPUT_DIR}")

    return stats


def list_record_types() -> dict[str, int]:
    """List all available record types and their counts."""
    params = {
        "where": "1=1",
        "outFields": "RECORD_TYPE",
        "returnGeometry": "false",
        "returnDistinctValues": "true",
        "f": "json",
    }

    response = requests.get(QUERY_URL, params=params)
    response.raise_for_status()

    data = response.json()
    features = data.get("features", [])

    types = {}
    for f in features:
        rt = f.get("attributes", {}).get("RECORD_TYPE", "Unknown")
        types[rt] = types.get(rt, 0) + 1

    return types


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Scrape Fairfax County site records")
    parser.add_argument(
        "--max", "-m", type=int, default=20,
        help="Maximum records to download (default: 20)"
    )
    parser.add_argument(
        "--delay", "-d", type=float, default=1.0,
        help="Delay between downloads in seconds (default: 1.0)"
    )
    parser.add_argument(
        "--list-types", action="store_true",
        help="List available record types and exit"
    )
    parser.add_argument(
        "--types", "-t", nargs="+",
        help="Record types to download (default: site plans)"
    )

    args = parser.parse_args()

    if args.list_types:
        print("Fetching record types...")
        types = list_record_types()
        print("\nAvailable record types:")
        for rt, count in sorted(types.items()):
            print(f"  {rt}")
        exit(0)

    scrape_records(
        max_records=args.max,
        record_types=args.types,
        delay=args.delay,
    )
