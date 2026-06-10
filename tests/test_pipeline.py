from __future__ import annotations

from datetime import datetime
import pandas as pd
import pytest

from ingestion.crossref import PaperRecord, parse_crossref_payload
from ingestion.cleaning import build_clean_dataframe
from ingestion.corruption import corrupt_clean_dataframe
from observability.quality import run_data_quality_checks, build_freshness_report
from core.config import load_settings


@pytest.fixture
def sample_crossref_payload():
    return {
        "status": "ok",
        "message-type": "work-list",
        "message": {
            "items": [
                {
                    "DOI": "10.1145/3308558.3313411",
                    "title": ["Test Paper Title with <jats:italic>JATS</jats:italic> tag"],
                    "abstract": "<jats:p>This is a test abstract with some <jats:p>nested tags</jats:p> and whitespace. </jats:p>",
                    "author": [
                        {"given": "John", "family": "Doe", "sequence": "first"},
                        {"given": "Jane", "family": "Smith", "sequence": "additional"}
                    ],
                    "subject": ["Computer Science", "Artificial Intelligence"],
                    "published-online": {
                        "date-parts": [[2026, 5, 20]]
                    },
                    "URL": "https://doi.org/10.1145/3308558.3313411",
                    "link": [
                        {"URL": "https://example.com/pdf", "content-type": "application/pdf"}
                    ],
                    "container-title": ["Journal of Testing"]
                }
            ]
        }
    }


def test_parse_crossref_payload(sample_crossref_payload):
    records = parse_crossref_payload(sample_crossref_payload)
    assert len(records) == 1
    record = records[0]
    assert record.paper_id == "10.1145/3308558.3313411"
    assert record.title == "Test Paper Title with JATS tag"
    assert "nested tags and whitespace." in record.summary
    assert "<jats:p>" not in record.summary  # Check XML strip
    assert "John Doe" in record.authors
    assert "Jane Smith" in record.authors
    assert record.primary_category == "Computer Science"
    assert record.published == "2026-05-20"
    assert record.pdf_url == "https://example.com/pdf"


def test_build_clean_dataframe():
    records = [
        PaperRecord(
            paper_id="doi_1",
            title="Clean Title 1",
            summary="This is a summary that is long enough to pass the validation check.",
            authors=["Alice A.", "Bob B."],
            categories=["AI"],
            primary_category="AI",
            published="2026-05-01",
            updated="2026-05-01",
            abs_url="http://abs1",
            pdf_url="http://pdf1",
            comment="Journal 1"
        ),
        PaperRecord(
            paper_id="doi_2",
            title="Clean Title 2",
            summary="Another abstract that has sufficient character count for tests.",
            authors=["Charlie C."],
            categories=["CS"],
            primary_category="CS",
            published="2026-06-01",
            updated="2026-06-01",
            abs_url="http://abs2",
            pdf_url="",
            comment="Journal 2"
        )
    ]
    run_date = datetime(2026, 6, 10)
    df = build_clean_dataframe(records, run_date)
    assert len(df) == 2
    assert "authors_joined" in df.columns
    assert "age_days" in df.columns
    assert "text_for_embedding" in df.columns
    # Check age_days: doi_2 published 2026-06-01 should be ~9 days old
    assert df.loc[df["paper_id"] == "doi_2", "age_days"].values[0] == 9
    # Check sorting: newest first (doi_2 published 2026-06-01 should be index 0)
    assert df.iloc[0]["paper_id"] == "doi_2"


def test_corrupt_clean_dataframe():
    # Construct a valid clean dataframe with enough rows (e.g. 5)
    df = pd.DataFrame({
        "paper_id": ["id_1", "id_2", "id_3", "id_4", "id_5"],
        "title": ["Title One", "Title Two", "Title Three", "Title Four", "Title Five"],
        "summary": ["Summary One is sufficiently long for check", "Summary Two is sufficiently long for check", "Summary Three is sufficiently long for check", "Summary Four is sufficiently long for check", "Summary Five is sufficiently long for check"],
        "authors_joined": ["A1", "A2", "A3", "A4", "A5"],
        "categories_joined": ["C1", "C2", "C3", "C4", "C5"],
        "published": ["2026-05-01", "2026-05-02", "2026-05-03", "2026-05-04", "2026-05-05"],
        "age_days": [10, 9, 8, 7, 6]
    })
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmpdir:
        log_path = Path(tmpdir) / "log.json"
        df_corrupted = corrupt_clean_dataframe(df, log_path)
        # Should have dropped 1 record (20% of 5) -> 4 left, and then duplicated 1 -> 5 rows
        assert len(df_corrupted) == 5
        # Verify log file exists
        assert log_path.exists()


def test_data_quality_and_freshness():
    df = pd.DataFrame({
        "paper_id": ["id_1", "id_2", "id_3"],
        "title": ["Title One", "Title Two", "Title Three"],
        "summary": ["Summary One is long enough.", "Summary Two is long enough.", "Summary Three is long enough."],
        "published": ["2026-05-01", "2026-05-02", "2026-05-03"],
        "age_days": [10, 9, 8]
    })
    settings = load_settings()
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmpdir:
        # Override paths for test using dataclasses.replace
        import dataclasses
        paths_mod = dataclasses.replace(settings.paths, quality_dir=Path(tmpdir))
        settings = dataclasses.replace(settings, paths=paths_mod)
        report = run_data_quality_checks(df, settings, "test_quality")
        assert report["overall_status"] == "PASS"
        assert (Path(tmpdir) / "test_quality.json").exists()

        freshness_file = Path(tmpdir) / "freshness.json"
        freshness = build_freshness_report(df, settings, freshness_file)
        assert freshness["is_fresh"] is True
        assert freshness_file.exists()
