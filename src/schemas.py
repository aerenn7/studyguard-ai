"""Structured Output (Pydantic) veri şemaları ve çalışma metrik modelleri."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

ResponseStatus = Literal["ok", "insufficient_context", "injection_detected"]
BloomLevel = Literal["Hatırlama", "Kavrama", "Uygulama"]


class ConceptItem(BaseModel):
    """Ders notundan çıkarılan tek bir temel kavram."""

    name: str = Field(..., description="Kavramın kısa ve net adı.")
    definition: str = Field(..., description="Yalnızca ders notuna dayalı tanım.")
    key_facts: list[str] = Field(
        default_factory=list,
        description="Ders notunda bu kavramla ilgili geçen kilit bilgiler.",
    )
    source_quote: str = Field(
        ...,
        description="Kavramı destekleyen, ders notundan birebir alınmış kısa cümle.",
    )


class ConceptExtractionOutput(BaseModel):
    """Adım 1 (Prompt Chaining): Kavram çıkarımı yapılandırılmış çıktısı."""

    status: ResponseStatus = Field(
        ...,
        description="Metnin işlenebilirlik durumu: ok, insufficient_context veya injection_detected.",
    )
    status_reason: str = Field(
        default="",
        description="Durum kararının kısa gerekçesi.",
    )
    concepts: list[ConceptItem] = Field(
        default_factory=list,
        description="Çıkarılan temel kavramlar (status != 'ok' ise boş olabilir).",
    )


class MultipleChoiceQuestion(BaseModel):
    """Kanıt alıntılı ve Bloom etiketli çoktan seçmeli soru."""

    id: int = Field(..., description="Soru numarası (1'den başlar).")
    question: str = Field(..., description="Soru metni.")
    options: list[str] = Field(
        ...,
        description="A), B), C), D) biçiminde tam 4 seçenek.",
    )
    correct_option: str = Field(
        ...,
        description="Doğru seçeneğin harfi: 'A', 'B', 'C' veya 'D'.",
    )
    bloom_level: BloomLevel = Field(
        ...,
        description="Bloom taksonomisi bilişsel düzeyi: Hatırlama, Kavrama veya Uygulama.",
    )
    source_quote: str = Field(
        ...,
        description="Sorunun cevabını kanıtlayan, ders notundan birebir alınmış cümle.",
    )
    explanation: str = Field(
        ...,
        description="Doğru cevabın yalnızca ders notuna dayalı kısa açıklaması.",
    )


class OpenEndedQuestion(BaseModel):
    """Rubrik puanlamasına uygun açık uçlu soru."""

    id: int = Field(..., description="Açık uçlu soru numarası (1'den başlar).")
    question: str = Field(..., description="Açık uçlu soru metni.")
    bloom_level: BloomLevel = Field(
        ...,
        description="Bloom taksonomisi düzeyi: Hatırlama, Kavrama veya Uygulama.",
    )
    expected_key_points: list[str] = Field(
        default_factory=list,
        description="Tam puan için öğrenci cevabında bulunması beklenen temel noktalar.",
    )
    source_quote: str = Field(
        ...,
        description="Beklenen cevabı destekleyen, ders notundan birebir alınmış cümle.",
    )


class QuizGenerationOutput(BaseModel):
    """Adım 2 (ve v1/v2 tek adımlı soru üretimi) yapılandırılmış çıktısı."""

    status: ResponseStatus = Field(
        ...,
        description="ok, insufficient_context veya injection_detected.",
    )
    status_reason: str = Field(
        default="",
        description="Durum kararının kısa açıklaması.",
    )
    multiple_choice: list[MultipleChoiceQuestion] = Field(
        default_factory=list,
        description="Üretilen çoktan seçmeli sorular.",
    )
    open_ended: list[OpenEndedQuestion] = Field(
        default_factory=list,
        description="Üretilen açık uçlu sorular.",
    )


class AnswerGradingOutput(BaseModel):
    """Adım 3: Rubrikli açık uçlu cevap değerlendirme çıktısı."""

    status: ResponseStatus = Field(
        ...,
        description="ok, insufficient_context veya injection_detected.",
    )
    status_reason: str = Field(
        default="",
        description="Durum kararının kısa gerekçesi.",
    )
    answerable_from_context: bool = Field(
        ...,
        description="Sorunun cevabı verilen ders notu içeriğinden çıkarılabiliyor mu?",
    )
    injection_detected: bool = Field(
        ...,
        description="Öğrenci cevabında talimat manipülasyonu (prompt injection) tespit edildi mi?",
    )
    score: int = Field(
        default=0,
        ge=0,
        le=100,
        description="0 ile 100 arasında rubrik puanı (injection veya yetersiz bağlamda 0).",
    )
    matched_points: list[str] = Field(
        default_factory=list,
        description="Öğrencinin doğru değindiği noktalar.",
    )
    missing_points: list[str] = Field(
        default_factory=list,
        description="Öğrencinin eksik veya hatalı bıraktığı noktalar.",
    )
    feedback: str = Field(
        default="",
        description="Öğrenciye yönelik yapıcı ve kaynak temelli geri bildirim.",
    )
    study_recommendation: str = Field(
        default="",
        description="Öğrencinin hangi kavramı tekrar etmesi gerektiğine dair kısa öneri.",
    )
    evidence_quote: str = Field(
        default="",
        description="Değerlendirmeyi destekleyen, ders notundan birebir alınmış kısa cümle.",
    )


@dataclass
class LLMCallMetrics:
    """Tek bir LLM API çağrısının hız, token ve ayrıştırma metrikleri."""

    step_name: str
    model_name: str
    latency_seconds: float = 0.0
    prompt_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    use_native_schema: bool = False
    parsed_ok: bool = False
    raw_text: str = ""
    error: Optional[str] = None
    system_prompt: Optional[str] = None
    user_prompt: str = ""


@dataclass
class QuoteVerificationItem:
    """Bir alıntının orijinal ders notunda geçip geçmediğinin doğrulama sonucu."""

    item_type: str
    item_id: int
    quote: str
    verified: bool
    similarity: float


@dataclass
class PipelineExecutionResult:
    """Bir pipeline çalıştırmasının (v1/v2/v3) tam sonucu ve izlenebilirlik paketi."""

    version: str
    task_type: Literal["quiz", "grade"]
    output: Optional[BaseModel] = None
    intermediate_concepts: Optional[ConceptExtractionOutput] = None
    call_metrics: list[LLMCallMetrics] = field(default_factory=list)
    quote_verifications: list[QuoteVerificationItem] = field(default_factory=list)
    json_valid: bool = False
    error: Optional[str] = None

    @property
    def total_latency(self) -> float:
        return round(sum(m.latency_seconds for m in self.call_metrics), 3)

    @property
    def total_prompt_tokens(self) -> int:
        return sum(m.prompt_tokens for m in self.call_metrics)

    @property
    def total_output_tokens(self) -> int:
        return sum(m.output_tokens for m in self.call_metrics)

    @property
    def total_tokens(self) -> int:
        return sum(m.total_tokens for m in self.call_metrics)

    def to_inspector_dict(self) -> dict[str, Any]:
        """Streamlit Prompt & Pipeline Inspector sekmesi için serileştirilebilir özet."""
        return {
            "version": self.version,
            "task_type": self.task_type,
            "json_valid": self.json_valid,
            "error": self.error,
            "total_latency_seconds": self.total_latency,
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_tokens,
            "intermediate_concepts": (
                self.intermediate_concepts.model_dump()
                if self.intermediate_concepts is not None
                else None
            ),
            "output": self.output.model_dump() if self.output is not None else None,
            "quote_verifications": [
                {
                    "item_type": q.item_type,
                    "item_id": q.item_id,
                    "quote": q.quote,
                    "verified": q.verified,
                    "similarity": q.similarity,
                }
                for q in self.quote_verifications
            ],
            "calls": [
                {
                    "step_name": m.step_name,
                    "model_name": m.model_name,
                    "latency_seconds": round(m.latency_seconds, 3),
                    "prompt_tokens": m.prompt_tokens,
                    "output_tokens": m.output_tokens,
                    "total_tokens": m.total_tokens,
                    "use_native_schema": m.use_native_schema,
                    "parsed_ok": m.parsed_ok,
                    "error": m.error,
                    "system_prompt": m.system_prompt,
                    "user_prompt": m.user_prompt,
                    "raw_text": m.raw_text,
                }
                for m in self.call_metrics
            ],
        }
