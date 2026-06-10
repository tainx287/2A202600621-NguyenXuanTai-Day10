from __future__ import annotations

from core.config import load_settings
from core.utils import now_utc, read_json, write_csv, write_json
from evaluation.metrics import evaluate_pipeline
from evaluation.testset import build_test_set
from ingestion.cleaning import build_clean_dataframe
from ingestion.crossref import fetch_source_records, load_raw_records
from observability.quality import build_freshness_report, run_data_quality_checks
from observability.reporting import generate_phase1_report
from retrieval.index import LocalEmbeddingIndex


import argparse
import dataclasses

def main() -> None:
    """Xây dựng baseline pipeline end-to-end."""
    print("=== STARTING PHASE 1: BASELINE PIPELINE ===")

    # Parse optional CLI arguments for bonus points
    parser = argparse.ArgumentParser(description="Run Phase 1: Baseline Pipeline")
    parser.add_argument("--max-results", type=int, help="Override settings.max_results")
    parser.add_argument("--refresh-source", action="store_true", help="Force refresh from API")
    args, unknown = parser.parse_known_args()

    # 1. Load settings
    settings = load_settings()
    if args.max_results is not None:
        settings = dataclasses.replace(settings, max_results=args.max_results)
    if args.refresh_source:
        settings = dataclasses.replace(settings, refresh_source=True)

    run_date = now_utc()

    # 2. Fetch or load raw records
    if settings.refresh_source or not settings.paths.raw_records_json.exists():
        print("Fetching raw records from Crossref API...")
        records = fetch_source_records(settings)
    else:
        print("Loading raw records from cache...")
        records = load_raw_records(settings.paths.raw_records_json)

    print(f"Total raw records loaded: {len(records)}")

    # 3. Clean data
    df = build_clean_dataframe(records, run_date)
    print(f"Total clean records after processing: {len(df)}")

    # 4. Save clean CSV/JSON
    write_csv(df, settings.paths.clean_csv)
    df_dict = df.to_dict(orient="records")
    write_json(settings.paths.clean_json, df_dict)

    # 5. Build Chroma index
    print("Building local Chroma embedding index...")
    index = LocalEmbeddingIndex.build(
        df=df,
        settings=settings,
        embeddings_output_path=settings.paths.embeddings_json,
    )

    # 6. Create or load evaluation set
    if settings.refresh_test_set or not settings.paths.eval_testset.exists():
        print("Generating new evaluation test set...")
        test_set = build_test_set(df, settings.paths.eval_testset)
    else:
        print("Loading existing evaluation test set...")
        test_set = read_json(settings.paths.eval_testset)

    print(f"Test set loaded with {len(test_set)} cases.")

    # 7. Evaluate
    print("Evaluating RAG agent on baseline index...")
    eval_bundle = evaluate_pipeline(
        settings=settings,
        index=index,
        test_set_path=settings.paths.eval_testset,
        metrics_output_path=settings.paths.baseline_metrics,
        answers_output_path=settings.paths.baseline_answers,
    )
    print(f"Baseline Metrics: {eval_bundle.summary}")

    # 8. Run quality checks & freshness report
    print("Running data quality checks and freshness analysis...")
    quality_report = run_data_quality_checks(df, settings, "baseline_quality")
    freshness_report = build_freshness_report(
        df, settings, settings.paths.freshness_report
    )

    # 9. Generate markdown report
    print("Generating baseline pipeline Markdown report...")
    source_summary = {
        "source": settings.source_api,
        "total_raw": len(records),
        "total_clean": len(df),
    }
    generate_phase1_report(
        report_path=settings.paths.baseline_report,
        source_summary=source_summary,
        metrics=eval_bundle.summary,
        quality=quality_report,
        freshness=freshness_report,
    )

    # 10. Demo agent on a sample question (Optional)
    try:
        from retrieval.agent import build_agent, run_agent_question

        agent = build_agent(settings, index)
        if test_set:
            demo_q = test_set[0]["question"]
            print(f"Running agent demo query: '{demo_q}'")
            ans = run_agent_question(agent, demo_q)
            print(f"Agent Response: {ans}")
            write_json(
                settings.paths.demo_answers, {"question": demo_q, "answer": ans}
            )
    except Exception as e:
        print(f"Agent demo skipped or failed: {e}")

    print("=== PHASE 1 COMPLETED SUCCESSFULLY ===")


if __name__ == "__main__":
    main()
