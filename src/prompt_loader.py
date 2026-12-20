"""Versiyonlu Markdown prompt şablonlarını güvenli şekilde yükler ve işler."""

from __future__ import annotations

from pathlib import Path

from src.config import PROMPTS_DIR

VERSION_DIRS = {
    "v1": "v1_baseline",
    "v2": "v2_structured",
    "v3": "v3_optimized",
}


def get_prompt_path(version: str, filename: str) -> Path:
    """Belirtilen sürüm ve dosya adına karşılık gelen prompt yolunu döndürür."""
    if version not in VERSION_DIRS:
        raise ValueError(f"Bilinmeyen prompt sürümü: {version}. Geçerli sürümler: {list(VERSION_DIRS)}")
    path = PROMPTS_DIR / VERSION_DIRS[version] / filename
    if not path.exists():
        raise FileNotFoundError(f"Prompt dosyası bulunamadı: {path}")
    return path


def load_prompt(version: str, filename: str) -> str:
    """Prompt dosyasını UTF-8 olarak ham metin biçiminde okur."""
    return get_prompt_path(version, filename).read_text(encoding="utf-8").strip()


def render_prompt(version: str, filename: str, **variables: object) -> str:
    """Prompt içindeki {{DEGISKEN}} yer tutucularını güvenli biçimde doldurur.

    Python'un .format() metodu yerine {{KEY}} değişimi kullanılır; böylece Few-Shot
    örneklerindeki JSON süslü parantezleri ({...}) hiçbir zaman çakışma yaratmaz.
    """
    template = load_prompt(version, filename)
    for key, value in variables.items():
        template = template.replace(f"{{{{{key}}}}}", str(value))
    return template


def list_all_prompts() -> dict[str, dict[str, str]]:
    """Inspector sekmesinde göstermek üzere tüm sürüm promptlarını yükler."""
    catalog: dict[str, dict[str, str]] = {}
    for version, folder in VERSION_DIRS.items():
        version_dir = PROMPTS_DIR / folder
        files: dict[str, str] = {}
        if version_dir.exists():
            for md_file in sorted(version_dir.glob("*.md")):
                files[md_file.name] = md_file.read_text(encoding="utf-8").strip()
        catalog[version] = files
    return catalog
