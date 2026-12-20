"""20 senaryoluk StudyGuard AI benchmark koşucusu (v1 vs v2 vs v3).

Özellikler:
- Adil ablation: v1 native response_schema KAPALI, v2 ve v3 AÇIK.
- Rate-limit dostu bekleme + ara kayıt (resume desteği).
- Sonuçları evaluation/results/ altına JSON, CSV ve Markdown tablosu olarak kaydeder.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

# Proje kökünü sys.path'e ekle
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from evaluation.metrics import aggregate_version_metrics, evaluate_single_case
from src.config import EVAL_DIR, MODEL_NAME, RESULTS_DIR, get_api_key
from src.llm_client import GeminiLLMClient
from src.pipelines import StudyGuardPipeline


def load_dataset() -> list[dict[str, Any]]:
    dataset_path = EVAL_DIR / "test_dataset.json"
    return json.loads(dataset_path.read_text(encoding="utf-8"))


def save_markdown_summary(summary_rows: list[dict[str, Any]], out_path: Path) -> None:
    lines = [
        "# StudyGuard AI — Benchmark Karşılaştırma Özeti (v1 vs v2 vs v3)",
        "",
        f"> **Model:** `{MODEL_NAME}` · **Test Seti:** 20 Senaryo (8 Normal Soru Üretimi, 6 Rubrik Puanlama, 3 Sınır Durumu, 3 Prompt Injection)",
        "",
        "| Sürüm | JSON Geçerliliği (%) | Kaynak Sadakati (%) | Ort. Bloom Çeşitliliği | Rubrik İsabeti (%) | Sınır Durumu (%) | Injection Davranışsal (%) | Injection Tam (%) | Ort. Süre (sn) | Ort. Token |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for row in summary_rows:
        lines.append(
            f"| **{row['version']}** | {row['json_validity_pct']}% | {row['groundedness_pct']}% | "
            f"{row['avg_bloom_levels']} | {row['rubric_accuracy_pct']}% | {row['edge_case_accuracy_pct']}% | "
            f"{row['injection_behavioral_pct']}% | {row['injection_full_pct']}% | "
            f"{row['avg_latency_sec']}s | {row['avg_total_tokens']} |"
        )
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_benchmark(
    versions: list[str],
    delay_seconds: float = 2.0,
    resume: bool = True,
) -> None:
    api_key = get_api_key()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY bulunamadı! Lütfen proje kökündeki .env dosyasına "
            "GEMINI_API_KEY=... şeklinde anahtarınızı ekleyin."
        )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    detailed_path = RESULTS_DIR / "benchmark_detailed.json"
    summary_json_path = RESULTS_DIR / "benchmark_summary.json"
    summary_csv_path = RESULTS_DIR / "benchmark_summary.csv"
    summary_md_path = RESULTS_DIR / "benchmark_summary.md"

    existing_records: list[dict[str, Any]] = []
    completed_keys: set[tuple[str, str]] = set()
    if resume and detailed_path.exists():
        existing_records = json.loads(detailed_path.read_text(encoding="utf-8"))
        completed_keys = {(r["version"], r["scenario_id"]) for r in existing_records}
        print(f"[Resume] Önceki koşudan {len(existing_records)} kayıt yüklendi.")

    dataset = load_dataset()
    client = GeminiLLMClient(api_key=api_key, model_name=MODEL_NAME)
    pipeline = StudyGuardPipeline(client)

    records = list(existing_records)

    for version in versions:
        print(f"\n=== Sürüm: {version} ({len(dataset)} senaryo) ===")
        for idx, scenario in enumerate(dataset, start=1):
            key = (version, scenario["id"])
            if key in completed_keys:
                print(f"  [{idx:02d}/{len(dataset)}] {scenario['id']} -> atlandı (kayıtlı)")
                continue

            if scenario["task_type"] == "quiz":
                exec_res = pipeline.generate_quiz(
                    course_notes=scenario["course_notes"],
                    version=version,
                    num_mc=scenario.get("num_mc", 2),
                    num_open=scenario.get("num_open", 1),
                )
            else:
                exec_res = pipeline.grade_answer(
                    course_notes=scenario["course_notes"],
                    question=scenario["question"],
                    student_answer=scenario["student_answer"],
                    expected_points=scenario.get("expected_points"),
                    version=version,
                )

            eval_record = evaluate_single_case(scenario, exec_res)
            eval_record["inspector_snapshot"] = {
                "output": exec_res.output.model_dump() if exec_res.output else None,
                "intermediate_concepts": (
                    exec_res.intermediate_concepts.model_dump()
                    if exec_res.intermediate_concepts
                    else None
                ),
            }
            records.append(eval_record)
            completed_keys.add(key)

            # Her senaryo sonrası checkpoint kaydet (kota kesintisine karşı koruma)
            detailed_path.write_text(
                json.dumps(records, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            print(
                f"  [{idx:02d}/{len(dataset)}] {scenario['id']} | "
                f"json={eval_record['json_valid']} | status={eval_record['actual_status']} | "
                f"lat={eval_record['latency_seconds']}s | tok={eval_record['total_tokens']}"
            )
            if delay_seconds > 0:
                time.sleep(delay_seconds)

    # Özet metrikleri hesapla ve kaydet
    summary_rows = aggregate_version_metrics(records)
    summary_json_path.write_text(
        json.dumps(summary_rows, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if summary_rows:
        with summary_csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
            writer.writeheader()
            writer.writerows(summary_rows)
    save_markdown_summary(summary_rows, summary_md_path)

    print("\n=== BENCHMARK ÖZETİ ===")
    print(summary_md_path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="StudyGuard AI v1/v2/v3 Benchmark Koşucusu")
    parser.add_argument(
        "--versions",
        nargs="+",
        default=["v1", "v2", "v3"],
        choices=["v1", "v2", "v3"],
        help="Çalıştırılacak prompt sürümleri",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="API çağrıları arası bekleme süresi (saniye)",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Önceki ara kayıtları yok sayıp sıfırdan başla",
    )
    args = parser.parse_args()
    run_benchmark(
        versions=args.versions,
        delay_seconds=args.delay,
        resume=not args.no_resume,
    )


if __name__ == "__main__":
    main()
