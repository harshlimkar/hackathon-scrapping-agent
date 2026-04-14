"""Strategy 3 — Pattern Inference."""

from __future__ import annotations

from utils.models import AgentInput, SourceType, StrategyName, StrategyResult
from utils.patterns import find_emails, find_phones
from utils.logger import get_logger

log = get_logger("strategy.pattern")

_IMPLICIT_TRIGGERS = [
    "contact", "reach", "mail", "email", "phone", "call", "whatsapp",
    "register", "registration", "queries", "questions", "support",
    "helpdesk", "coordinator", "organizer", "team", "write to",
]


def _extract_context_windows(text: str, window: int = 8) -> str:
    lines = text.split("\n")
    relevant: list[str] = []
    added: set[int] = set()

    for i, line in enumerate(lines):
        if any(kw in line.lower() for kw in _IMPLICIT_TRIGGERS):
            for j in range(max(0, i - 2), min(len(lines), i + window)):
                if j not in added:
                    relevant.append(lines[j])
                    added.add(j)

    return "\n".join(relevant).strip() or text[:4000]


class PatternInferenceStrategy:
    name = StrategyName.PATTERN_INFERENCE

    def __init__(self, llm):
        self.llm = llm

    def run(self, inp: AgentInput) -> StrategyResult:
        log.info("[Strategy 3] Pattern Inference — implicit contact clues")

        combined = "\n\n".join(filter(None, [inp.page_text, inp.description_text, inp.ocr_text]))
        if not combined.strip():
            return StrategyResult(strategy=self.name, success=False, notes="no text available")

        focused = _extract_context_windows(combined)
        emails = find_emails(combined)
        phones = find_phones(combined)
        llm_data = self.llm.extract_hackathon_info(focused, context_label="contact context")

        name = llm_data.get("name", "").strip()
        organizer = llm_data.get("organizer", "").strip()
        llm_email = llm_data.get("email", "").strip()
        llm_phone = llm_data.get("phone", "").strip()

        return StrategyResult(
            strategy=self.name,
            success=bool(emails or phones),
            name=name,
            organizer=organizer,
            email=(emails[0] if emails else "") or llm_email,
            phone=(phones[0] if phones else "") or llm_phone,
            source=SourceType.DESCRIPTION,
            notes=f"emails_found={len(emails)} phones_found={len(phones)} focused_chars={len(focused)}",
        )
