from __future__ import annotations

import pandas as pd

from core.config import load_settings
from core.utils import now_utc, read_json, write_csv, write_json
from evaluation.metrics import evaluate_pipeline
from ingestion.cleaning import build_clean_dataframe
from ingestion.corruption import corrupt_clean_dataframe
from ingestion.crossref import load_raw_records
from observability.quality import build_freshness_report, run_data_quality_checks
from observability.reporting import generate_corruption_report
from retrieval.index import LocalEmbeddingIndex


import argparse
import dataclasses

def main() -> None:
    """Xây dựng luồng corruption -> evaluate -> repair -> compare."""
    print("=== STARTING PHASE 2: CORRUPTION & REPAIR FLOW ===")

    # Parse optional CLI arguments for bonus points
    parser = argparse.ArgumentParser(description="Run Phase 2: Corruption and Repair Pipeline")
    parser.add_argument("--freshness-threshold", type=int, help="Override freshness threshold in days")
    args, unknown = parser.parse_known_args()

    # 1. Load settings, baseline metrics và clean dataset
    settings = load_settings()
    if args.freshness_threshold is not None:
        settings = dataclasses.replace(settings, freshness_threshold_days=args.freshness_threshold)
    
    if not settings.paths.baseline_metrics.exists():
        raise FileNotFoundError(
            f"Baseline metrics not found at {settings.paths.baseline_metrics}. "
            "Please run the baseline pipeline (Phase 1) first."
        )
    if not settings.paths.clean_csv.exists():
        raise FileNotFoundError(
            f"Baseline clean data CSV not found at {settings.paths.clean_csv}. "
            "Please run the baseline pipeline (Phase 1) first."
        )

    print("Loading baseline clean dataset and metrics...")
    df_clean = pd.read_csv(settings.paths.clean_csv)
    baseline_metrics = read_json(settings.paths.baseline_metrics)

    # 2. Tạo corrupted dataframe
    print("Simulating data corruption on clean baseline dataset...")
    df_corrupted = corrupt_clean_dataframe(df_clean, settings.paths.corruption_log)

    # 3. Save corrupted artifacts
    write_csv(df_corrupted, settings.paths.corrupted_clean_csv)
    df_corrupted_dict = df_corrupted.to_dict(orient="records")
    write_json(settings.paths.corrupted_clean_json, df_corrupted_dict)

    # 4. Rebuild index và evaluate
    print("Building local Chroma index for corrupted data...")
    corrupted_index = LocalEmbeddingIndex.build(
        df=df_corrupted,
        settings=settings,
        embeddings_output_path=settings.paths.corrupted_embeddings_json,
    )

    print("Evaluating RAG agent on corrupted index...")
    corrupted_eval_bundle = evaluate_pipeline(
        settings=settings,
        index=corrupted_index,
        test_set_path=settings.paths.eval_testset,
        metrics_output_path=settings.paths.corrupted_metrics,
        answers_output_path=settings.paths.corrupted_answers,
    )
    print(f"Corrupted Metrics: {corrupted_eval_bundle.summary}")

    # 5. Run quality checks / freshness trên corrupted data
    print("Running quality and freshness checks on corrupted data...")
    corrupted_quality = run_data_quality_checks(
        df_corrupted, settings, "corrupted_quality"
    )
    corrupted_freshness = build_freshness_report(
        df_corrupted,
        settings,
        settings.paths.quality_dir / "corrupted_freshness_report.json",
    )

    # 6. Repair lại từ raw records
    print("Repairing data by re-cleaning from the original raw JSON snapshots...")
    records = load_raw_records(settings.paths.raw_records_json)
    run_date = now_utc()
    df_repaired = build_clean_dataframe(records, run_date)

    # Save repaired artifacts
    write_csv(df_repaired, settings.paths.repaired_clean_csv)
    df_repaired_dict = df_repaired.to_dict(orient="records")
    write_json(settings.paths.repaired_clean_json, df_repaired_dict)

    # 7. Evaluate repaired dataset
    print("Rebuilding Chroma index for repaired dataset...")
    repaired_index = LocalEmbeddingIndex.build(
        df=df_repaired,
        settings=settings,
        embeddings_output_path=settings.paths.repaired_embeddings_json,
    )

    print("Evaluating RAG agent on repaired index...")
    repaired_eval_bundle = evaluate_pipeline(
        settings=settings,
        index=repaired_index,
        test_set_path=settings.paths.eval_testset,
        metrics_output_path=settings.paths.repaired_metrics,
        answers_output_path=settings.paths.repaired_answers,
    )
    print(f"Repaired Metrics: {repaired_eval_bundle.summary}")

    print("Running quality and freshness checks on repaired data...")
    repaired_quality = run_data_quality_checks(
        df_repaired, settings, "repaired_quality"
    )
    repaired_freshness = build_freshness_report(
        df_repaired,
        settings,
        settings.paths.quality_dir / "repaired_freshness_report.json",
    )

    # 8. Tạo comparison report
    print("Generating data corruption comparison report...")
    generate_corruption_report(
        report_path=settings.paths.comparison_report,
        baseline_metrics=baseline_metrics,
        corrupted_metrics=corrupted_eval_bundle.summary,
        repaired_metrics=repaired_eval_bundle.summary,
        corrupted_quality=corrupted_quality,
        repaired_quality=repaired_quality,
        corrupted_freshness=corrupted_freshness,
        repaired_freshness=repaired_freshness,
    )

    print("=== PHASE 2 COMPLETED SUCCESSFULLY ===")


if __name__ == "__main__":
    main()
