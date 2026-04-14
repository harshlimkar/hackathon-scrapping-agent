"""Strategy 2 — Description / About-section Analysis."""

from __future__ import annotations

from utils.models import AgentInput, SourceType, StrategyName, StrategyResult
from utils.patterns import quick_extract
from utils.logger import get_logger

log = get_logger("strategy.description")


class DescriptionAnalysisStrategy:
    name = StrategyName.DESCRIPTION_ANALYSIS

    def __init__(self, llm):
        self.llm = llm

    def run(self, inp: AgentInput) -> StrategyResult:
        log.info("[Strategy 2] Description Analysis")

        text = inp.description_text or ""
        if not text.strip():
            return StrategyResult(strategy=self.name, success=False, notes="description_text empty")

        email, phone = quick_extract(text)
        llm_data = self.llm.extract_hackathon_info(text[:5000], context_label="event description")

        name = llm_data.get("name", "").strip()
        organizer = llm_data.get("organizer", "").strip()
        llm_email = llm_data.get("email", "").strip()
        llm_phone = llm_data.get("phone", "").strip()

        return StrategyResult(
            strategy=self.name,
            success=bool(email or phone or name or organizer),
            name=name,
            organizer=organizer,
            email=email or llm_email,
            phone=phone or llm_phone,
            source=SourceType.DESCRIPTION,
            notes="Analysed description_text block",
        )
