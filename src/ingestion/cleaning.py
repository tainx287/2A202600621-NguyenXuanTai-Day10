from __future__ import annotations

import dataclasses
from datetime import datetime

import pandas as pd

from core.utils import normalize_whitespace
from ingestion.crossref import PaperRecord


def build_clean_dataframe(records: list[PaperRecord], run_date: datetime) -> pd.DataFrame:
    """Clean raw records into a structured pandas DataFrame ready for indexing."""
    if not records:
        return pd.DataFrame(
            columns=[
                "paper_id",
                "title",
                "summary",
                "authors",
                "categories",
                "primary_category",
                "published",
                "updated",
                "abs_url",
                "pdf_url",
                "comment",
                "authors_joined",
                "categories_joined",
                "summary_chars",
                "text_for_embedding",
                "age_days",
            ]
        )

    # Convert dataclasses to dict list, then to DataFrame
    data = [dataclasses.asdict(r) for r in records]
    df = pd.DataFrame(data)

    # Clean text columns
    df["title"] = df["title"].astype(str).apply(normalize_whitespace)
    df["summary"] = df["summary"].astype(str).apply(normalize_whitespace)

    # Filter out empty/invalid titles or summaries
    df = df[df["title"].str.strip().str.len() > 5]
    df = df[df["summary"].str.strip().str.len() > 20]
    df = df[df["title"] != "Unknown Title"]

    # Deduplicate by paper_id (DOI)
    df = df.drop_duplicates(subset=["paper_id"], keep="first")

    # Join lists to strings
    df["authors_joined"] = df["authors"].apply(
        lambda x: ", ".join(x) if isinstance(x, list) else str(x)
    )
    df["categories_joined"] = df["categories"].apply(
        lambda x: ", ".join(x) if isinstance(x, list) else str(x)
    )

    # Calculate summary character count
    df["summary_chars"] = df["summary"].str.len()

    # Calculate age in days
    run_date_naive = run_date.replace(tzinfo=None)
    pub_dt = pd.to_datetime(df["published"], errors="coerce").dt.tz_localize(None)
    # If parsing date fails, fallback to 365 days old
    df["age_days"] = (run_date_naive - pub_dt).dt.days.fillna(365).astype(int)

    # Build embedding text column
    df["text_for_embedding"] = (
        "Title: "
        + df["title"]
        + "\nAuthors: "
        + df["authors_joined"]
        + "\nCategories: "
        + df["categories_joined"]
        + "\nSummary: "
        + df["summary"]
    )

    # Sort by published date descending
    df = df.sort_values(by="published", ascending=False)

    return df.reset_index(drop=True)
