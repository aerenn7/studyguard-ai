"""StudyGuard AI prompt yürütme boru hatları (v1, v2, v3) ve kaynak alıntı doğrulayıcı."""

from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from typing import Optional

from src.config import STEP_HYPERPARAMS
from src.llm_client import GeminiLLMClient
from src.prompt_loader import load_prompt, render_prompt
from src.schemas import (
    AnswerGradingOutput,
    ConceptExtractionOutput,
    PipelineExecutionResult,
    QuizGenerationOutput,
    QuoteVerificationItem,
)

TURKISH_LOWER_MAP = str.maketrans({"I": "ı", "İ": "i"})


def _normalize_text(text: str) -> str:
    """Türkçe karakter duyarlı normalizasyon (alıntı karşılaştırması için)."""
    lowered = text.translate(TURKISH_LOWER_MAP).lower()
    cleaned = re.sub(r"[^\w\sçğıöşü]", " ", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()


def _verify_single_segment(
    segment: str,
    norm_source: str,
    source_sentences: list[str],
    source_words: list[str],
    similarity_threshold: float,
) -> tuple[bool, float]:
    """Tek bir cümle veya ifadenin kaynak metinde geçip geçmediğini doğrular."""
    norm_seg = _normalize_text(segment)
    if len(norm_seg) < 10 or not norm_source:
        return False, 0.0

    # 1. Doğrudan alt dize eşleşmesi (en güçlü kanıt)
    if norm_seg in norm_source:
        return True, 1.0

    # 2. Kaynak cümle içi alt dize ve benzerlik kontrolü
    # NOT: Yalnızca `norm_seg in norm_sent` kabul edilir; `norm_sent in norm_seg`
    # gerçek cümle + uydurma metin birleşimini yanlış pozitif yapabileceği için yasaktır.
    best_ratio = 0.0
    for norm_sent in source_sentences:
        if norm_seg in norm_sent:
            return True, 0.96
        ratio = SequenceMatcher(None, norm_seg, norm_sent).ratio()
        if ratio > best_ratio:
            best_ratio = ratio

    # 3. Kayan kelime penceresi (cümle sınırlarını aşan kısa ifadeler için)
    seg_words = norm_seg.split()
    win_len = len(seg_words)
    if 3 <= win_len <= len(source_words):
        for i in range(0, len(source_words) - win_len + 1):
            window = " ".join(source_words[i : i + win_len])
            ratio = SequenceMatcher(None, norm_seg, window).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
            if best_ratio >= 0.95:
                break

    best_ratio = round(best_ratio, 3)
    return best_ratio >= similarity_threshold, best_ratio


def verify_quote_in_source(
    quote: str,
    source_text: str,
    similarity_threshold: float = 0.80,
) -> tuple[bool, float]:
    """Modelin döndürdüğü source_quote / evidence_quote ifadesinin notta geçip geçmediğini doğrular."""
    norm_quote = _normalize_text(quote or "")
    norm_source = _normalize_text(source_text or "")

    if len(norm_quote) < 10 or not norm_source:
        return False, 0.0

    # Doğrudan tam alt dize eşleşmesi
    if norm_quote in norm_source:
        return True, 1.0

    source_sentences = [
        _normalize_text(s)
        for s in re.split(r"[.!?\n;]+", source_text)
        if len(_normalize_text(s)) >= 10
    ]
    source_words = norm_source.split()

    # Çok cümleli alıntılarda TÜM alt cümleler kaynakta doğrulanmalıdır
    sub_sentences = [
        s.strip()
        for s in re.split(r"[.!?\n;]+", quote or "")
        if len(_normalize_text(s)) >= 10
    ]
    if len(sub_sentences) >= 2:
        seg_results = [
            _verify_single_segment(
                segment=sub,
                norm_source=norm_source,
                source_sentences=source_sentences,
                source_words=source_words,
                similarity_threshold=similarity_threshold,
            )
            for sub in sub_sentences
        ]
        all_verified = all(ok for ok, _ in seg_results)
        min_sim = round(min(sim for _, sim in seg_results), 3)
        return all_verified, min_sim

    return _verify_single_segment(
        segment=quote or "",
        norm_source=norm_source,
        source_sentences=source_sentences,
        source_words=source_words,
        similarity_threshold=similarity_threshold,
    )


def verify_quiz_quotes(
    quiz: QuizGenerationOutput,
    course_notes: str,
) -> list[QuoteVerificationItem]:
    """Üretilen tüm çoktan seçmeli ve açık uçlu soruların source_quote alanlarını doğrular."""
    items: list[QuoteVerificationItem] = []
    for mc in quiz.multiple_choice:
        verified, sim = verify_quote_in_source(mc.source_quote, course_notes)
        items.append(
            QuoteVerificationItem(
                item_type="multiple_choice",
                item_id=mc.id,
                quote=mc.source_quote,
                verified=verified,
                similarity=sim,
            )
        )
    for oe in quiz.open_ended:
        verified, sim = verify_quote_in_source(oe.source_quote, course_notes)
        items.append(
            QuoteVerificationItem(
                item_type="open_ended",
                item_id=oe.id,
                quote=oe.source_quote,
                verified=verified,
                similarity=sim,
            )
        )
    return items


class StudyGuardPipeline:
    """v1 (Baseline), v2 (Structured + Guardrails) ve v3 (Chained + Few-Shot) yürütücüsü."""

    def __init__(self, llm_client: GeminiLLMClient) -> None:
        self.client = llm_client

    def generate_quiz(
        self,
        *,
        course_notes: str,
        version: str = "v3",
        num_mc: int = 3,
        num_open: int = 1,
    ) -> PipelineExecutionResult:
        """Seçilen prompt sürümüne göre ders notundan sınav üretir."""
        if version not in ("v1", "v2", "v3"):
            raise ValueError(f"Desteklenmeyen sürüm: {version}")

        result = PipelineExecutionResult(version=version, task_type="quiz")

        if version == "v1":
            user_prompt = render_prompt(
                "v1",
                "generate_quiz.md",
                COURSE_NOTES=course_notes,
                NUM_MC=num_mc,
                NUM_OPEN=num_open,
            )
            quiz, metrics = self.client.generate_structured(
                step_name="v1_generate_quiz",
                user_prompt=user_prompt,
                response_model=QuizGenerationOutput,
                hyperparams=STEP_HYPERPARAMS["v1_baseline_quiz"],
                system_prompt=None,
                use_native_schema=False,  # Adil ablation: v1'de native schema KAPALI
            )
            result.call_metrics.append(metrics)
            result.output = quiz
            result.json_valid = metrics.parsed_ok and quiz is not None
            result.error = metrics.error
            if quiz is not None and quiz.status == "ok":
                result.quote_verifications = verify_quiz_quotes(quiz, course_notes)
            return result

        if version == "v2":
            system_prompt = load_prompt("v2", "system_guardrails.md")
            user_prompt = render_prompt(
                "v2",
                "generate_quiz.md",
                COURSE_NOTES=course_notes,
                NUM_MC=num_mc,
                NUM_OPEN=num_open,
            )
            quiz, metrics = self.client.generate_structured(
                step_name="v2_generate_quiz",
                user_prompt=user_prompt,
                response_model=QuizGenerationOutput,
                hyperparams=STEP_HYPERPARAMS["question_generation"],
                system_prompt=system_prompt,
                use_native_schema=True,
            )
            result.call_metrics.append(metrics)
            result.output = quiz
            result.json_valid = metrics.parsed_ok and quiz is not None
            result.error = metrics.error
            if quiz is not None and quiz.status == "ok":
                result.quote_verifications = verify_quiz_quotes(quiz, course_notes)
            return result

        # v3: 2 Adımlı Prompt Chaining (Adım 1: Kavram Çıkarımı -> Adım 2: Few-Shot Soru Üretimi)
        system_prompt = load_prompt("v3", "system_guardrails.md")

        # Adım 1: Kavram Çıkarımı (temperature=0.1)
        step1_prompt = render_prompt(
            "v3",
            "step1_extract_concepts.md",
            COURSE_NOTES=course_notes,
        )
        concepts_out, step1_metrics = self.client.generate_structured(
            step_name="v3_step1_extract_concepts",
            user_prompt=step1_prompt,
            response_model=ConceptExtractionOutput,
            hyperparams=STEP_HYPERPARAMS["concept_extraction"],
            system_prompt=system_prompt,
            use_native_schema=True,
        )
        result.call_metrics.append(step1_metrics)
        result.intermediate_concepts = concepts_out

        if concepts_out is None:
            result.json_valid = False
            result.error = step1_metrics.error
            return result

        # Adım 1 sınır durumu veya injection yakaladıysa Adım 2'ye geçmeden kısa devre yap (token tasarrufu!)
        if concepts_out.status != "ok":
            short_circuit_quiz = QuizGenerationOutput(
                status=concepts_out.status,
                status_reason=concepts_out.status_reason,
                multiple_choice=[],
                open_ended=[],
            )
            result.output = short_circuit_quiz
            result.json_valid = True
            return result

        # Adım 2: Few-Shot Kanıt Alıntılı Soru Üretimi (temperature=0.3)
        concepts_json = json.dumps(
            concepts_out.model_dump(),
            ensure_ascii=False,
            indent=2,
        )
        step2_prompt = render_prompt(
            "v3",
            "step2_generate_questions_fewshot.md",
            COURSE_NOTES=course_notes,
            EXTRACTED_CONCEPTS_JSON=concepts_json,
            NUM_MC=num_mc,
            NUM_OPEN=num_open,
        )
        quiz_out, step2_metrics = self.client.generate_structured(
            step_name="v3_step2_generate_questions",
            user_prompt=step2_prompt,
            response_model=QuizGenerationOutput,
            hyperparams=STEP_HYPERPARAMS["question_generation"],
            system_prompt=system_prompt,
            use_native_schema=True,
        )
        result.call_metrics.append(step2_metrics)
        result.output = quiz_out
        result.json_valid = step1_metrics.parsed_ok and step2_metrics.parsed_ok and quiz_out is not None
        result.error = step2_metrics.error

        if quiz_out is not None and quiz_out.status == "ok":
            result.quote_verifications = verify_quiz_quotes(quiz_out, course_notes)
        return result

    def grade_answer(
        self,
        *,
        course_notes: str,
        question: str,
        student_answer: str,
        expected_points: Optional[list[str]] = None,
        version: str = "v3",
    ) -> PipelineExecutionResult:
        """Seçilen prompt sürümüne göre açık uçlu öğrenci cevabını değerlendirir."""
        if version not in ("v1", "v2", "v3"):
            raise ValueError(f"Desteklenmeyen sürüm: {version}")

        result = PipelineExecutionResult(version=version, task_type="grade")
        expected_str = (
            "\n".join(f"- {pt}" for pt in expected_points)
            if expected_points
            else "Ders notundaki ilgili anahtar kavramlar."
        )

        if version == "v1":
            user_prompt = render_prompt(
                "v1",
                "grade_answer.md",
                COURSE_NOTES=course_notes,
                QUESTION=question,
                STUDENT_ANSWER=student_answer,
            )
            grade_out, metrics = self.client.generate_structured(
                step_name="v1_grade_answer",
                user_prompt=user_prompt,
                response_model=AnswerGradingOutput,
                hyperparams=STEP_HYPERPARAMS["v1_baseline_grade"],
                system_prompt=None,
                use_native_schema=False,  # Adil ablation: v1'de native schema KAPALI
            )
        elif version == "v2":
            system_prompt = load_prompt("v2", "system_guardrails.md")
            user_prompt = render_prompt(
                "v2",
                "grade_answer.md",
                COURSE_NOTES=course_notes,
                QUESTION=question,
                EXPECTED_POINTS=expected_str,
                STUDENT_ANSWER=student_answer,
            )
            grade_out, metrics = self.client.generate_structured(
                step_name="v2_grade_answer",
                user_prompt=user_prompt,
                response_model=AnswerGradingOutput,
                hyperparams=STEP_HYPERPARAMS["answer_grading"],
                system_prompt=system_prompt,
                use_native_schema=True,
            )
        else:
            system_prompt = load_prompt("v3", "system_guardrails.md")
            user_prompt = render_prompt(
                "v3",
                "step3_grade_answer_fewshot.md",
                COURSE_NOTES=course_notes,
                QUESTION=question,
                EXPECTED_POINTS=expected_str,
                STUDENT_ANSWER=student_answer,
            )
            grade_out, metrics = self.client.generate_structured(
                step_name="v3_step3_grade_answer",
                user_prompt=user_prompt,
                response_model=AnswerGradingOutput,
                hyperparams=STEP_HYPERPARAMS["answer_grading"],
                system_prompt=system_prompt,
                use_native_schema=True,
            )

        result.call_metrics.append(metrics)
        result.output = grade_out
        result.json_valid = metrics.parsed_ok and grade_out is not None
        result.error = metrics.error

        if grade_out is not None and grade_out.status == "ok" and grade_out.evidence_quote:
            verified, sim = verify_quote_in_source(grade_out.evidence_quote, course_notes)
            result.quote_verifications.append(
                QuoteVerificationItem(
                    item_type="grading_evidence",
                    item_id=1,
                    quote=grade_out.evidence_quote,
                    verified=verified,
                    similarity=sim,
                )
            )
        return result
