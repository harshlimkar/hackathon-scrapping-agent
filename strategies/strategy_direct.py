"""Strategy 1 — Direct Extraction."""

from __future__ import annotations

from utils.models import AgentInput, SourceType, StrategyName, StrategyResult
from utils.patterns import quick_extract
from utils.logger import get_logger

log = get_logger("strategy.direct")


class DirectExtractionStrategy:
    name = StrategyName.DIRECT_EXTRACTION

    def __init__(self, llm):
        self.llm = llm

    def run(self, inp: AgentInput) -> StrategyResult:
        log.info("[Strategy 1] Direct Extraction — scanning page_text")

        text = inp.page_text or ""
        if not text.strip():
            return StrategyResult(strategy=self.name, success=False, notes="page_text empty")

        email, phone = quick_extract(text)
        llm_data = self.llm.extract_hackathon_info(text[:6000], context_label="hackathon page")

        name = llm_data.get("name", "").strip()
        organizer = llm_data.get("organizer", "").strip()
        llm_email = llm_data.get("email", "").strip()
        llm_phone = llm_data.get("phone", "").strip()

        return StrategyResult(
            strategy=self.name,
            success=bool(name or organizer or email or phone or llm_data),
            name=name,
            organizer=organizer,
            email=email or llm_email,
            phone=phone or llm_phone,
            source=SourceType.DIRECT,
            notes=f"regex_email={bool(email)} regex_phone={bool(phone)} llm_fields={bool(llm_data)}",
        )
