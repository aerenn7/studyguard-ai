"""Ders notu dosyalarını (.txt ve .pdf) okuma ve temizleme yardımcıları."""

from __future__ import annotations

import io
import re
from typing import BinaryIO

from pypdf import PdfReader

from src.config import MAX_NOTE_CHARS


def clean_note_text(text: str, max_chars: int = MAX_NOTE_CHARS) -> str:
    """Gereksiz boşlukları temizler ve güvenli karakter sınırına göre kırpar."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()
    if len(normalized) > max_chars:
        return normalized[:max_chars].rstrip() + "\n[...Metin uzunluk sınırı nedeniyle kırpıldı...]"
    return normalized


def extract_text_from_upload(filename: str, file_bytes: bytes) -> str:
    """Yüklenen .txt veya .pdf dosyasından ders notu metnini çıkarır."""
    lower_name = filename.lower()
    if lower_name.endswith(".txt") or lower_name.endswith(".md"):
        try:
            raw_text = file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raw_text = file_bytes.decode("latin-1", errors="ignore")
        return clean_note_text(raw_text)

    if lower_name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(file_bytes))
        pages: list[str] = []
        for page in reader.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(page_text)
        return clean_note_text("\n\n".join(pages))

    raise ValueError("Desteklenmeyen dosya türü. Lütfen .txt, .md veya .pdf dosyası yükleyin.")


def extract_text_from_fileobj(file_obj: BinaryIO, filename: str) -> str:
    """Streamlit UploadedFile benzeri nesnelerden metin çıkarır."""
    return extract_text_from_upload(filename=filename, file_bytes=file_obj.read())
