"""Strategy 4 — Poster OCR."""

from __future__ import annotations

from utils.models import AgentInput, SourceType, StrategyName, StrategyResult
from utils.patterns import quick_extract
from utils.logger import get_logger
from extractors.ocr_extractor import OCRExtractor

log = get_logger("strategy.ocr")


class PosterOCRStrategy:
    name = StrategyName.POSTER_OCR

    def __init__(self, llm):
        self.llm = llm
        self.ocr = OCRExtractor()

    def run(self, inp: AgentInput) -> StrategyResult:
        log.info("[Strategy 4] Poster OCR")

        ocr_text = ""
        if inp.image_path:
            log.info("  Running OCR on %s", inp.image_path)
            ocr_text = self.ocr.extract_text(inp.image_path)

        if not ocr_text and inp.ocr_text:
            log.info("  Using pre-supplied ocr_text (%d chars)", len(inp.ocr_text))
            ocr_text = inp.ocr_text

        if not ocr_text.strip():
            return StrategyResult(strategy=self.name, success=False, notes="No OCR text available (no image_path and ocr_text empty)")

        email, phone = quick_extract(ocr_text)
        llm_data = self.llm.extract_hackathon_info(ocr_text[:4000], context_label="poster OCR text")

        name = llm_data.get("name", "").strip()
        organizer = llm_data.get("organizer", "").strip()
        llm_email = llm_data.get("email", "").strip()
        llm_phone = llm_data.get("phone", "").strip()

        return StrategyResult(
            strategy=self.name,
            success=bool(email or phone or name),
            name=name,
            organizer=organizer,
            email=email or llm_email,
            phone=phone or llm_phone,
            source=SourceType.POSTER_OCR,
            notes=f"ocr_chars={len(ocr_text)}",
        )
