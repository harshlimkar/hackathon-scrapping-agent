"""
agent/orchestrator.py
----------------------
The Hackathon Intelligence Agent — orchestration engine.

Decision loop:
  1. Run strategies in priority order.
  2. After each strategy, merge results into a running ExtractionResult.
  3. Stop when BOTH email AND phone are found, OR all strategies are exhausted,
     OR MAX_STRATEGY_CYCLES is reached.
  4. Compute final confidence score and return.
"""

from __future__ import annotations
from typing import List

from config.settings import MAX_STRATEGY_CYCLES
from utils.models import (
    AgentInput, ExtractionResult, StrategyResult,
    SourceType, PerFieldSource
)
from utils.confidence import compute_confidence
from utils.logger import get_logger
from agent.llm_client import LLMClient

from strategies.strategy_direct import DirectExtractionStrategy
from strategies.strategy_description import DescriptionAnalysisStrategy
from strategies.strategy_pattern import PatternInferenceStrategy
from strategies.strategy_ocr import PosterOCRStrategy
from strategies.strategy_external_links import ExternalLinkCrawlStrategy

log = get_logger("orchestrator")


class HackathonAgent:
    """
    Main agent class.

    Usage:
        agent = HackathonAgent()
        result = agent.run(AgentInput(...))
        print(result.to_dict())
    """

    def __init__(self, model: str = "", base_url: str = ""):
        if model or base_url:
            self.llm = LLMClient(model=model or None, base_url=base_url or None)
        else:
            self.llm = LLMClient()

        # Ordered strategy pipeline — executed in this sequence
        self._strategies = [
            DirectExtractionStrategy(self.llm),
            DescriptionAnalysisStrategy(self.llm),
            PatternInferenceStrategy(self.llm),
            PosterOCRStrategy(self.llm),
            ExternalLinkCrawlStrategy(self.llm),
        ]

    # ─── Public API ───────────────────────────────────────────────────────────

    def run(self, inp: AgentInput) -> ExtractionResult:
        """
        Execute the agent decision loop on the supplied input.
        Returns a fully populated ExtractionResult.
        """
        log.info("=" * 60)
        log.info("Agent starting for: %s", inp.source_url or "unknown URL")
        log.info("=" * 60)

        result = ExtractionResult()
        cycles = 0

        for strategy in self._strategies:
            if cycles >= MAX_STRATEGY_CYCLES:
                log.warning("MAX_STRATEGY_CYCLES (%d) reached — terminating.", MAX_STRATEGY_CYCLES)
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

            # ── Merge strategy output into running result ──────────────────
            self._merge(result, sr)

            log.info(
                "  After cycle %d → name=%r  org=%r  email=%r  phone=%r",
                cycles, result.name, result.organizer, result.email, result.phone,
            )

            # ── Termination check ─────────────────────────────────────────
            if result.email and result.phone:
                log.info("  ✓ Both email and phone found — terminating early.")
                break

        # ── Final confidence ───────────────────────────────────────────────
        result.confidence = compute_confidence(result)

        # ── Dominant source (for the top-level source field) ──────────────
        result.source = self._dominant_source(result)

        log.info("─" * 60)
        log.info("Agent finished. confidence=%.2f  source=%s", result.confidence, result.source.value)
        log.info("Result: %s", result.to_dict())
        log.info("=" * 60)

        return result

    # ─── Private helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _merge(result: ExtractionResult, sr: StrategyResult) -> None:
        """
        Non-destructive merge: only fill fields that are still empty.
        Per-field source tracking updated accordingly.
        """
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
        """
        Pick the most 'authoritative' source from per_field_source values.
        Priority: DIRECT > DESCRIPTION > POSTER_OCR > EXTERNAL_LINK > NOT_FOUND
        """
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
        for p in priority:
            if p in sources:
                return p
        return SourceType.NOT_FOUND
