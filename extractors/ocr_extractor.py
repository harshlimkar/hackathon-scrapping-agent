"""Tesseract OCR helper used by the poster OCR strategy."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
import pytesseract

from utils.logger import get_logger

log = get_logger("ocr_extractor")


class OCRExtractor:
    def extract_text(self, image_path: str) -> str:
        path = Path(image_path)
        if not path.exists():
            log.warning("OCR image not found: %s", image_path)
            return ""

        try:
            image = Image.open(path)
            return pytesseract.image_to_string(image).strip()
        except Exception as exc:
            log.error("OCR failed for %s: %s", image_path, exc)
            return ""
