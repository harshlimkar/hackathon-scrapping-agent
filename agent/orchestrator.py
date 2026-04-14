"""Decision loop for running extraction strategies."""

from __future__ import annotations

from config.settings import MAX_STRATEGY_CYCLES
from strategies.strategy_description import DescriptionAnalysisStrategy
from strategies.strategy_direct import DirectExtractionStrategy
from strategies.strategy_external_links import ExternalLinkCrawlStrategy
from strategies.strategy_ocr import PosterOCRStrategy
from strategies.strategy_pattern import PatternInferenceStrategy
from utils.confidence import compute_confidence
from utils.logger import get_logger
from utils.models import AgentInput, ExtractionResult, SourceType, StrategyResult
from agent.llm_client import LLMClient

log = get_logger("orchestrator")


class HackathonAgent:
    def __init__(self, model: str = "", base_url: str = "", api_key: str = ""):
        self.llm = LLMClient(model=model, base_url=base_url, api_key=api_key)
        self._strategies = [
            DirectExtractionStrategy(self.llm),
            DescriptionAnalysisStrategy(self.llm),
            PatternInferenceStrategy(self.llm),
            PosterOCRStrategy(self.llm),
            ExternalLinkCrawlStrategy(self.llm),
        ]

    def run(self, inp: AgentInput) -> ExtractionResult:
        log.info("=" * 60)
        log.info("Agent starting for: %s", inp.source_url or "unknown URL")
        log.info("=" * 60)

        result = ExtractionResult()
        cycles = 0

        for strategy in self._strategies:
            if cycles >= MAX_STRATEGY_CYCLES:
                log.warning("MAX_STRATEGY_CYCLES (%d) reached.", MAX_STRATEGY_CYCLES)
                break

            cycles += 1
            log.info("── Cycle %d / strategy: %s", cycles, strategy.name.value)

            try:
                sr: StrategyResult = strategy.run(inp)
            except Exception as exc:
                log.error("Strategy %s raised an exception: %s", strategy.name.value, exc, exc_info=True)
                result.strategies_tried.append(f"{strategy.name.value}:ERROR")
                continue

            result.strategies_tried.append(strategy.name.value)
            result.cycle_count = cycles
            self._merge(result, sr)

            if result.email and result.phone:
                log.info("  ✓ Both email and phone found — terminating early.")
                break

        result.confidence = compute_confidence(result)
        result.source = self._dominant_source(result)
        log.info("Agent finished. confidence=%.2f  source=%s", result.confidence, result.source.value)
        return result

    @staticmethod
    def _merge(result: ExtractionResult, sr: StrategyResult) -> None:
        if not result.name and sr.name:
            result.name = sr.name
            result.per_field_source.name = sr.source
        if not result.organizer and sr.organizer:
            result.organizer = sr.organizer
            result.per_field_source.organizer = sr.source
        if not result.email and sr.email:
            result.email = sr.email
            result.per_field_source.email = sr.source
        if not result.phone and sr.phone:
            result.phone = sr.phone
            result.per_field_source.phone = sr.source

    @staticmethod
    def _dominant_source(result: ExtractionResult) -> SourceType:
        priority = [
            SourceType.DIRECT,
            SourceType.DESCRIPTION,
            SourceType.POSTER_OCR,
            SourceType.EXTERNAL_LINK,
            SourceType.NOT_FOUND,
        ]
        sources = [
            result.per_field_source.email,
            result.per_field_source.phone,
            result.per_field_source.name,
            result.per_field_source.organizer,
        ]
        for source in priority:
            if source in sources:
                return source
        return SourceType.NOT_FOUND
