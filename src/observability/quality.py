from __future__ import annotations

from typing import Any
import pandas as pd

from core.config import Settings
from core.utils import write_json


def run_data_quality_checks(df: pd.DataFrame, settings: Settings, report_name: str) -> dict[str, Any]:
    """Run data quality checks on the papers DataFrame and save the results."""
    # Ensure data/quality/ exists
    settings.paths.quality_dir.mkdir(parents=True, exist_ok=True)

    if df.empty:
        checks = {
            "row_count": {"status": "FAIL", "value": 0, "description": "DataFrame is empty"}
        }
        report = {
            "report_name": report_name,
            "timestamp": pd.Timestamp.now().isoformat(),
            "overall_status": "FAIL",
            "checks": checks,
        }
        write_json(settings.paths.quality_dir / f"{report_name}.json", report)
        return report

    checks = {
        "row_count": {
            "status": "PASS" if len(df) >= 3 else "FAIL",
            "value": len(df),
            "description": "Total row count is at least 3",
        },
        "paper_id_not_null": {
            "status": "PASS" if df["paper_id"].notnull().all() and not (df["paper_id"] == "").any() else "FAIL",
            "description": "paper_id column contains no null or empty values",
        },
        "paper_id_unique": {
            "status": "PASS" if df["paper_id"].is_unique else "FAIL",
            "description": "paper_id column values are unique",
        },
        "title_not_null": {
            "status": "PASS" if df["title"].notnull().all() and not (df["title"] == "").any() else "FAIL",
            "description": "title column contains no null or empty values",
        },
        "summary_len_check": {
            "status": "PASS" if (df["summary"].str.len() > 20).all() else "FAIL",
            "failed_count": int((df["summary"].str.len() <= 20).sum()),
            "description": "summary length is greater than 20 characters",
        },
        "freshness_check": {
            "status": "PASS" if (df["age_days"] <= settings.freshness_threshold_days).all() else "FAIL",
            "stale_count": int((df["age_days"] > settings.freshness_threshold_days).sum()),
            "description": f"All papers are published within {settings.freshness_threshold_days} days",
        },
    }

    overall_pass = all(check["status"] == "PASS" for check in checks.values())
    report = {
        "report_name": report_name,
        "timestamp": pd.Timestamp.now().isoformat(),
        "overall_status": "PASS" if overall_pass else "FAIL",
        "checks": checks,
    }

    write_json(settings.paths.quality_dir / f"{report_name}.json", report)
    return report


def build_freshness_report(df: pd.DataFrame, settings: Settings, report_path) -> dict[str, Any]:
    """Compile and save freshness report detailing age distribution and freshness state."""
    if df.empty:
        report = {
            "latest_published": "N/A",
            "oldest_published": "N/A",
            "stale_rows": 0,
            "total_rows": 0,
            "is_fresh": True,
        }
        write_json(report_path, report)
        return report

    latest_published = str(df["published"].max())
    oldest_published = str(df["published"].min())
    total_rows = len(df)
    stale_rows = int((df["age_days"] > settings.freshness_threshold_days).sum())
    is_fresh = bool(stale_rows == 0)

    report = {
        "latest_published": latest_published,
        "oldest_published": oldest_published,
        "stale_rows": stale_rows,
        "total_rows": total_rows,
        "is_fresh": is_fresh,
    }

    write_json(report_path, report)
    return report
