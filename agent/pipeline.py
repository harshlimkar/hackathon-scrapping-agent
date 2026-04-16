"""URL-to-extraction pipeline."""

from __future__ import annotations

from typing import Optional

from agent.orchestrator import HackathonAgent
from extractors.web_scraper import WebScraper
from utils.logger import get_logger
from utils.models import AgentInput, ExtractionResult

log = get_logger("pipeline")


class HackathonPipeline:
    def __init__(self, model: str = "", base_url: str = ""):
        self.agent = HackathonAgent(model=model, base_url=base_url)
        self.scraper = WebScraper()

    def run_from_url(
        self,
        url: str,
        image_path: Optional[str] = None,
        ocr_text: Optional[str] = None,
    ) -> ExtractionResult:
        log.info("Pipeline: scraping %s", url)
        page_text, links = self.scraper.scrape_url(url)

        inp = AgentInput(
            page_text=page_text,
            description_text=self._extract_description(page_text),
            ocr_text=ocr_text or "",
            external_links=links,
            image_path=image_path,
            source_url=url,
        )
        return self.agent.run(inp)

    def run_from_data(
        self,
        page_text: str = "",
        description_text: str = "",
        ocr_text: str = "",
        external_links: list | None = None,
        image_path: str | None = None,
        source_url: str | None = None,
    ) -> ExtractionResult:
        inp = AgentInput(
            page_text=page_text,
            description_text=description_text,
            ocr_text=ocr_text,
            external_links=external_links or [],
            image_path=image_path,
            source_url=source_url,
        )
        return self.agent.run(inp)

    @staticmethod
    def _extract_description(page_text: str) -> str:
        lines = page_text.split("\n")
        desc_keywords = {"about", "overview", "description", "about the event", "what is"}
        window: list[str] = []
        found = False

        for index, line in enumerate(lines):
            if any(keyword in line.lower() for keyword in desc_keywords):
                found = True
                start = max(0, index)
                end = min(len(lines), index + 25)
                window.extend(lines[start:end])

        if not found:
            window = lines[:50]

        return "\n".join(window).strip()
