from __future__ import annotations

from typing import Any
import pandas as pd

from core.utils import first_sentence, write_json


def build_test_set(df: pd.DataFrame, output_path) -> list[dict[str, Any]]:
    """Build evaluation test set from the cleaned dataframe and save to JSON."""
    if len(df) < 3:
        raise ValueError(
            f"Insufficient documents in dataframe to build test set (found {len(df)}, need at least 3)."
        )

    # Pick top 10 papers (or fewer if we have less) to generate questions
    subset = df.head(10)
    test_set: list[dict[str, Any]] = []
    q_counter = 1

    for _, row in subset.iterrows():
        paper_id = row["paper_id"]
        title = row["title"]

        # 1. Summary question
        test_set.append(
            {
                "id": f"q_{q_counter:03d}",
                "question_type": "summary",
                "question": f"What is the summary of the paper '{title}'?",
                "ground_truth": first_sentence(row["summary"]),
                "ground_truth_doc_ids": [paper_id],
            }
        )
        q_counter += 1

        # 2. Authors question
        test_set.append(
            {
                "id": f"q_{q_counter:03d}",
                "question_type": "authors",
                "question": f"Who authored the paper '{title}'?",
                "ground_truth": row["authors_joined"],
                "ground_truth_doc_ids": [paper_id],
            }
        )
        q_counter += 1

        # 3. Date question
        test_set.append(
            {
                "id": f"q_{q_counter:03d}",
                "question_type": "date",
                "question": f"When was the paper '{title}' published?",
                "ground_truth": row["published"],
                "ground_truth_doc_ids": [paper_id],
            }
        )
        q_counter += 1

        # 4. Categories question
        test_set.append(
            {
                "id": f"q_{q_counter:03d}",
                "question_type": "categories",
                "question": f"What categories does the paper '{title}' belong to?",
                "ground_truth": row["categories_joined"],
                "ground_truth_doc_ids": [paper_id],
            }
        )
        q_counter += 1

    write_json(output_path, test_set)
    return test_set
