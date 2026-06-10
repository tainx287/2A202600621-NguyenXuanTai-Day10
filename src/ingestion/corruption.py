from __future__ import annotations

import pandas as pd
from core.utils import write_json


def corrupt_clean_dataframe(df: pd.DataFrame, output_log_path) -> pd.DataFrame:
    """Simulate data corruption in the cleaned papers DataFrame and log the changes."""
    if df.empty:
        log = {"error": "Input dataframe is empty, no corruption performed."}
        write_json(output_log_path, log)
        return df

    corrupted_df = df.copy()
    original_len = len(df)

    # Cast columns to string to avoid PyArrow/Pandas float NaN issues
    corrupted_df["title"] = corrupted_df["title"].fillna("").astype(str)
    corrupted_df["authors_joined"] = corrupted_df["authors_joined"].fillna("").astype(str)
    corrupted_df["categories_joined"] = corrupted_df["categories_joined"].fillna("").astype(str)
    corrupted_df["summary"] = corrupted_df["summary"].fillna("").astype(str)

    # 1. Drop latest records (20% of newest)
    n_drop = max(1, int(original_len * 0.20))
    corrupted_df = corrupted_df.iloc[n_drop:].reset_index(drop=True)
    n_rows = len(corrupted_df)

    if n_rows == 0:
        # If everything was dropped, revert and just drop 1 row
        corrupted_df = df.copy()
        n_drop = 1
        corrupted_df = corrupted_df.iloc[n_drop:].reset_index(drop=True)
        n_rows = len(corrupted_df)

    # Deterministic indices for different corruption types
    blank_indices = [i for i in range(n_rows) if i % 5 == 0]
    noise_indices = [i for i in range(n_rows) if i % 5 == 1]
    truncate_indices = [i for i in range(n_rows) if i % 5 == 2]
    stale_indices = [i for i in range(n_rows) if i % 5 == 3]
    dup_indices = [i for i in range(n_rows) if i % 5 == 4]

    # 2. Blank summary
    if blank_indices:
        corrupted_df.loc[blank_indices, "summary"] = ""

    # 3. Inject noise into summary
    noise_str = " [CORRUPTED SYSTEM ERROR - NOISE DATA 12345]"
    if noise_indices:
        corrupted_df.loc[noise_indices, "summary"] = corrupted_df.loc[
            noise_indices, "summary"
        ].apply(lambda s: (s + noise_str) if s else noise_str)

    # 4. Truncate title
    if truncate_indices:
        corrupted_df.loc[truncate_indices, "title"] = corrupted_df.loc[
            truncate_indices, "title"
        ].apply(lambda t: t[:10] + "..." if len(t) > 10 else t)

    # 5. Make published date stale (subtract 365 days)
    if stale_indices:
        corrupted_df.loc[stale_indices, "published"] = corrupted_df.loc[
            stale_indices, "published"
        ].apply(lambda d: str(pd.to_datetime(d) - pd.Timedelta(days=365)).split()[0])
        # Re-calculate age_days for stale ones
        corrupted_df.loc[stale_indices, "age_days"] = (
            corrupted_df.loc[stale_indices, "age_days"] + 365
        )

    # 6. Add duplicate rows
    dup_rows = pd.DataFrame()
    if dup_indices:
        dup_rows = corrupted_df.iloc[dup_indices].copy()
        corrupted_df = pd.concat([corrupted_df, dup_rows], ignore_index=True)
    else:
        # Fallback to copy first row if dup_indices empty
        dup_rows = corrupted_df.iloc[[0]].copy()
        corrupted_df = pd.concat([corrupted_df, dup_rows], ignore_index=True)

    # 7. Rebuild text_for_embedding
    corrupted_df["text_for_embedding"] = (
        "Title: "
        + corrupted_df["title"]
        + "\nAuthors: "
        + corrupted_df["authors_joined"]
        + "\nCategories: "
        + corrupted_df["categories_joined"]
        + "\nSummary: "
        + corrupted_df["summary"]
    )

    # 8. Ghi corruption log
    log = {
        "original_rows": original_len,
        "dropped_rows": n_drop,
        "blank_summary_rows": len(blank_indices),
        "noise_injected_rows": len(noise_indices),
        "truncated_title_rows": len(truncate_indices),
        "stale_date_rows": len(stale_indices),
        "added_duplicate_rows": len(dup_rows),
        "final_corrupted_rows": len(corrupted_df),
    }

    write_json(output_log_path, log)
    return corrupted_df
