from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from pathlib import Path
import re
import time
import requests

from core.config import Settings
from core.utils import normalize_whitespace, read_json, write_json


@dataclass(frozen=True)
class PaperRecord:
    paper_id: str
    title: str
    summary: str
    authors: list[str]
    categories: list[str]
    primary_category: str
    published: str
    updated: str
    abs_url: str
    pdf_url: str
    comment: str


def _extract_date(date_dict: dict | None) -> str | None:
    if not isinstance(date_dict, dict):
        return None
    parts = date_dict.get("date-parts", [])
    if not parts or not parts[0]:
        return None
    part = parts[0]
    try:
        year = int(part[0])
        month = int(part[1]) if len(part) > 1 else 1
        day = int(part[2]) if len(part) > 2 else 1
        return f"{year:04d}-{month:02d}-{day:02d}"
    except (ValueError, IndexError):
        return None


def parse_crossref_payload(payload: dict) -> list[PaperRecord]:
    """Parse Crossref payload into list of PaperRecord."""
    records: list[PaperRecord] = []
    items = payload.get("message", {}).get("items", [])

    for item in items:
        # Extract DOI as paper_id
        doi = item.get("DOI", "")
        if not doi:
            continue

        # Extract Title
        title_list = item.get("title", [])
        title = title_list[0] if title_list else "Unknown Title"
        title = re.sub(r"<[^>]+>", " ", title)
        title = normalize_whitespace(title)

        # Extract and clean abstract (summary)
        abstract = item.get("abstract", "")
        if not abstract:
            continue
        # Remove XML/HTML tags
        abstract_clean = re.sub(r"<[^>]+>", " ", abstract)
        abstract_clean = normalize_whitespace(abstract_clean)

        # Extract Authors
        authors = []
        for author in item.get("author", []):
            given = author.get("given", "")
            family = author.get("family", "")
            full_name = f"{given} {family}".strip()
            if full_name:
                authors.append(full_name)

        # Extract Categories
        categories = item.get("subject", [])
        primary_category = categories[0] if categories else "Scholarly"

        # Extract Dates
        pub_date = (
            _extract_date(item.get("published-online"))
            or _extract_date(item.get("published-print"))
            or _extract_date(item.get("issued"))
            or _extract_date(item.get("created"))
            or "2020-01-01"
        )
        updated_date = _extract_date(item.get("indexed")) or pub_date

        # URLs
        abs_url = item.get("URL", f"https://doi.org/{doi}")
        pdf_url = ""
        for link in item.get("link", []):
            if link.get("content-type") == "application/pdf":
                pdf_url = link.get("URL", "")
                break

        # Comment / journal container name
        container_title = item.get("container-title", [])
        comment = container_title[0] if container_title else ""

        records.append(
            PaperRecord(
                paper_id=doi,
                title=title,
                summary=abstract_clean,
                authors=authors,
                categories=categories,
                primary_category=primary_category,
                published=pub_date,
                updated=updated_date,
                abs_url=abs_url,
                pdf_url=pdf_url,
                comment=comment,
            )
        )

    return records


def fetch_source_records(settings: Settings) -> list[PaperRecord]:
    """Fetch raw records from Crossref API and save snapshots."""
    url = "https://api.crossref.org/works"
    params = {
        "query": settings.source_query,
        "filter": settings.source_filter,
        "rows": settings.max_results,
    }
    headers = {
        "User-Agent": "VinUniDataPipelineLab/1.0 (mailto:student@vinuni.edu.vn)"
    }

    # API call with Exponential Backoff retry mechanism
    max_retries = 3
    payload = {}
    for attempt in range(max_retries):
        try:
            response = requests.get(url, params=params, headers=headers, timeout=15)
            if response.status_code == 200:
                payload = response.json()
                break
            elif response.status_code in (429, 503):
                # Rate limit or server error, wait and retry
                time.sleep(2 ** attempt)
            else:
                response.raise_for_status()
        except Exception as e:
            if attempt == max_retries - 1:
                # If it's the last attempt, raise the error or read from cache if exists
                if settings.paths.raw_api_response.exists():
                    payload = read_json(settings.paths.raw_api_response)
                    break
                raise e
            time.sleep(2 ** attempt)

    if not payload:
        # Fallback to local cache if API failed
        if settings.paths.raw_api_response.exists():
            payload = read_json(settings.paths.raw_api_response)
        else:
            raise RuntimeError("Failed to fetch from API and no raw snapshot exists.")

    # Save raw API response JSON
    write_json(settings.paths.raw_api_response, payload)

    # Parse and save raw records
    records = parse_crossref_payload(payload)
    records_dict = [dataclasses.asdict(r) for r in records]
    write_json(settings.paths.raw_records_json, records_dict)

    return records


def load_raw_records(path: Path) -> list[PaperRecord]:
    """Load raw records from JSON snapshot."""
    raw_list = read_json(path)
    return [PaperRecord(**item) for item in raw_list]
