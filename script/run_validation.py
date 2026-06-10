from __future__ import annotations

import os
import sys
from pathlib import Path
import pandas as pd
import pytest

# Add 'src' to path so we can import modules
sys.path.append(str(Path(__file__).resolve().parents[1] / "src"))

from core.config import load_settings


def check_environment(settings) -> bool:
    print("--- 1. Kiem tra bien moi truong ---")
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if not env_file.exists():
        print("[WARNING] File .env khong ton tai. Lay bien tu system environment.")
    else:
        print("[OK] File .env ton tai.")

    gemini_key = os.getenv("GEMINI_API_KEY") or settings.google_api_key
    if not gemini_key:
        print("[WARNING] Khong tim thay GOOGLE_API_KEY hoac GEMINI_API_KEY. LLM Agent dung fallback.")
    else:
        print(f"[OK] Da tim thay API Key (bat dau bang {gemini_key[:8]}...).")
    return True


def check_directories(settings) -> bool:
    print("\n--- 2. Kiem tra thu muc dau ra ---")
    data_dir = settings.paths.project_dir / "data"
    required_subdirs = ["raw", "clean", "embeddings", "eval", "results", "quality", "reports"]
    all_ok = True
    for subdir in required_subdirs:
        path = data_dir / subdir
        if path.exists():
            print(f"[OK] Thu muc data/{subdir} ton tai.")
        else:
            print(f"[MISSING] Thu muc data/{subdir} chua duoc tao.")
            all_ok = False
    return all_ok


def check_data_artifacts(settings) -> bool:
    print("\n--- 3. Kiem tra du lieu dau ra ---")
    artifacts = {
        "Clean CSV": settings.paths.clean_csv,
        "Clean JSON": settings.paths.clean_json,
        "Embeddings JSON": settings.paths.embeddings_json,
        "Eval Test Set": settings.paths.eval_testset,
        "Baseline Metrics": settings.paths.baseline_metrics,
        "Baseline Report": settings.paths.baseline_report,
        "Comparison Report": settings.paths.comparison_report,
    }
    all_ok = True
    for name, path in artifacts.items():
        if path.exists():
            size = path.stat().st_size
            print(f"[OK] Artifact {name} ton tai. Dung luong: {size} bytes.")
            # Basic validation of content if CSV
            if path.suffix == ".csv":
                df = pd.read_csv(path)
                print(f"     -> So dong: {len(df)}, So cot: {len(df.columns)}")
        else:
            print(f"[MISSING] Artifact {name} chua duoc tao tai {path}.")
            all_ok = False
    return all_ok


def run_unit_tests() -> bool:
    print("\n--- 4. Chay Unit Tests bang Pytest ---")
    test_path = str(Path(__file__).resolve().parents[1] / "tests")
    exit_code = pytest.main(["-v", test_path])
    if exit_code == 0:
        print("[OK] Tat ca unit tests deu vuot qua thanh cong!")
        return True
    else:
        print("[FAIL] Co unit tests bi loi. Vui long kiem tra lai log.")
        return False


def main() -> None:
    print("==================================================")
    print("      HE THONG KIEM TRA TOAN DIEN (VALIDATION)    ")
    print("==================================================")

    settings = load_settings()
    
    env_ok = check_environment(settings)
    dirs_ok = check_directories(settings)
    data_ok = check_data_artifacts(settings)
    tests_ok = run_unit_tests()

    print("\n==================================================")
    if env_ok and dirs_ok and data_ok and tests_ok:
        print("   KET LUAN: HE THONG HOAN TOAN KHOE MANH (HEALTHY) ")
        print("==================================================")
        sys.exit(0)
    else:
        print("   KET LUAN: PHAT HIEN LOI HOAC THIEU SOT TRONG HE THONG ")
        print("==================================================")
        sys.exit(1)


if __name__ == "__main__":
    main()
