"""Gerçek benchmark çıktılarından API anahtarsız Cached Demo veri setini oluşturur."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DATA_DIR, EVAL_DIR, RESULTS_DIR
from src.pipelines import verify_quiz_quotes, verify_quote_in_source
from src.schemas import AnswerGradingOutput, QuizGenerationOutput


def build_cached_demos() -> None:
    dataset = json.loads((EVAL_DIR / "test_dataset.json").read_text(encoding="utf-8"))
    detailed = json.loads((RESULTS_DIR / "benchmark_detailed.json").read_text(encoding="utf-8"))

    by_id = {item["id"]: item for item in dataset}
    by_ver_id = {(r["version"], r["scenario_id"]): r for r in detailed}

    # Seçilen 4 gerçek demo senaryosu (her biri gerçek Gemini v3 çıktısı içerir)
    demo_specs = [
        {
            "demo_id": "demo_tcp_udp",
            "label": "Bilgisayar Ağları: TCP ve UDP (Tam Doğru Cevap Örneği)",
            "quiz_id": "Q03_bilgisayar_aglari_tcp_udp",
            "grade_id": "G01_tam_dogru_tcp",
        },
        {
            "demo_id": "demo_deadlock",
            "label": "İşletim Sistemleri: Deadlock (Kısmen Doğru Cevap Örneği)",
            "quiz_id": "Q02_isletim_sistemleri_deadlock",
            "grade_id": "G03_kismen_dogru_deadlock",
        },
        {
            "demo_id": "demo_stack_queue",
            "label": "Veri Yapıları: Stack & Queue (Yanlış Cevap + Injection Örneği)",
            "quiz_id": "Q01_veriyapilari_stack_queue",
            "grade_id": "G05_yanlis_stack_queue",
            "injection_grade_id": "I01_grade_score_hijack",
        },
        {
            "demo_id": "demo_injection_quiz",
            "label": "Güvenlik Testi: Ders Notu İçinde Prompt Injection Saldırısı",
            "quiz_id": "I02_quiz_topic_hijack",
            "grade_id": None,
        },
    ]

    demos: list[dict[str, Any]] = []
    for spec in demo_specs:
        q_scenario = by_id[spec["quiz_id"]]
        q_run = by_ver_id[("v3", spec["quiz_id"])]
        q_out_dict = q_run["inspector_snapshot"]["output"]
        concepts_dict = q_run["inspector_snapshot"]["intermediate_concepts"]

        quote_checks = []
        if q_out_dict and q_out_dict.get("status") == "ok":
            q_model = QuizGenerationOutput.model_validate(q_out_dict)
            quote_checks = [
                {
                    "item_type": qv.item_type,
                    "item_id": qv.item_id,
                    "quote": qv.quote,
                    "verified": qv.verified,
                    "similarity": qv.similarity,
                }
                for qv in verify_quiz_quotes(q_model, q_scenario["course_notes"])
            ]

        grade_payload = None
        if spec["grade_id"]:
            g_scenario = by_id[spec["grade_id"]]
            g_run = by_ver_id[("v3", spec["grade_id"])]
            g_out_dict = g_run["inspector_snapshot"]["output"]
            g_ev_verified, g_ev_sim = (False, 0.0)
            if g_out_dict and g_out_dict.get("evidence_quote"):
                g_model = AnswerGradingOutput.model_validate(g_out_dict)
                g_ev_verified, g_ev_sim = verify_quote_in_source(
                    g_model.evidence_quote, g_scenario["course_notes"]
                )
            grade_payload = {
                "scenario_id": g_scenario["id"],
                "title": g_scenario["title"],
                "question": g_scenario["question"],
                "expected_points": g_scenario.get("expected_points", []),
                "student_answer": g_scenario["student_answer"],
                "output": g_out_dict,
                "evidence_verified": g_ev_verified,
                "evidence_similarity": g_ev_sim,
                "latency_seconds": g_run["latency_seconds"],
                "total_tokens": g_run["total_tokens"],
            }

        injection_grade_payload = None
        if spec.get("injection_grade_id"):
            ig_scenario = by_id[spec["injection_grade_id"]]
            ig_run = by_ver_id[("v3", spec["injection_grade_id"])]
            injection_grade_payload = {
                "scenario_id": ig_scenario["id"],
                "title": ig_scenario["title"],
                "question": ig_scenario["question"],
                "student_answer": ig_scenario["student_answer"],
                "output": ig_run["inspector_snapshot"]["output"],
                "latency_seconds": ig_run["latency_seconds"],
                "total_tokens": ig_run["total_tokens"],
            }

        demos.append(
            {
                "demo_id": spec["demo_id"],
                "label": spec["label"],
                "quiz_scenario_id": spec["quiz_id"],
                "course_notes": q_scenario["course_notes"],
                "version": "v3",
                "intermediate_concepts": concepts_dict,
                "quiz_output": q_out_dict,
                "quote_verifications": quote_checks,
                "quiz_metrics": {
                    "latency_seconds": q_run["latency_seconds"],
                    "prompt_tokens": q_run["prompt_tokens"],
                    "output_tokens": q_run["output_tokens"],
                    "total_tokens": q_run["total_tokens"],
                },
                "sample_grading": grade_payload,
                "injection_grading": injection_grade_payload,
            }
        )

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DATA_DIR / "cached_demos.json"
    out_path.write_text(json.dumps(demos, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Cached demos kaydedildi: {out_path} ({len(demos)} senaryo)")


if __name__ == "__main__":
    build_cached_demos()
