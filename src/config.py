"""Merkezi yapılandırma, adım bazlı hiperparametreler ve API anahtarı yönetimi."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

# Proje dizin yolları
PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROMPTS_DIR = PROJECT_ROOT / "prompts"
DATA_DIR = PROJECT_ROOT / "data"
EVAL_DIR = PROJECT_ROOT / "evaluation"
RESULTS_DIR = EVAL_DIR / "results"

# .env dosyasını yükle (lokal geliştirme için)
load_dotenv(PROJECT_ROOT / ".env")

# Varsayılan LLM modeli (Google AI Studio güncel aktif Flash modeli)
MODEL_NAME = "gemini-3.5-flash-lite"
AVAILABLE_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]

# Ders notu karakter sınırı (ücretsiz katman kota ve hız dengesi için)
MAX_NOTE_CHARS = 18000


@dataclass(frozen=True)
class StepHyperparams:
    """Her pipeline adımı için açıkça tanımlanmış LLM hiperparametreleri."""

    temperature: float
    top_p: float
    max_output_tokens: int
    thinking_budget: Optional[int] = None


# Adım bazlı hiperparametre politikası:
# - Analitik / deterministik adımlar (kavram çıkarımı ve puanlama): temperature=0.1
# - Kontrollü çeşitlilik gerektiren adım (soru üretimi): temperature=0.3
# - thinking_budget=None: gemini-3.5-flash-lite ile uyumlu, düşük gecikmeli ve tutarlı ölçüm
STEP_HYPERPARAMS: dict[str, StepHyperparams] = {
    "concept_extraction": StepHyperparams(
        temperature=0.1,
        top_p=0.9,
        max_output_tokens=2048,
    ),
    "question_generation": StepHyperparams(
        temperature=0.3,
        top_p=0.9,
        max_output_tokens=3072,
    ),
    "answer_grading": StepHyperparams(
        temperature=0.1,
        top_p=0.9,
        max_output_tokens=2048,
    ),
    "v1_baseline_quiz": StepHyperparams(
        temperature=0.3,
        top_p=0.9,
        max_output_tokens=3072,
    ),
    "v1_baseline_grade": StepHyperparams(
        temperature=0.1,
        top_p=0.9,
        max_output_tokens=2048,
    ),
}


def get_api_key(ui_api_key: Optional[str] = None) -> Optional[str]:
    """API anahtarını öncelik sırasına göre çözer: UI Girişi > st.secrets > .env."""
    if ui_api_key and ui_api_key.strip():
        return ui_api_key.strip()

    # Streamlit Community Cloud veya lokal .streamlit/secrets.toml desteği
    try:
        import streamlit as st

        secret_val = st.secrets.get("GEMINI_API_KEY", None)
        if secret_val and str(secret_val).strip():
            return str(secret_val).strip()
    except Exception:
        pass

    env_val = os.getenv("GEMINI_API_KEY")
    if env_val and env_val.strip() and env_val.strip() != "your_gemini_api_key_here":
        return env_val.strip()

    return None
