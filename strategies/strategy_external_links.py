"""Strategy 5 — External Link Crawl."""

from __future__ import annotations

from utils.models import AgentInput, SourceType, StrategyName, StrategyResult
from utils.patterns import quick_extract
from utils.logger import get_logger
from agent.llm_client import LLMClient
from extractors.web_scraper import WebScraper

log = get_logger("strategy.external_links")

_PRIORITY_KEYWORDS = ["contact", "about", "team", "reach", "organisers", "organizers", "faq"]


def _rank_links(links: list[str]) -> list[str]:
    def score(url: str) -> int:
        url_lower = url.lower()
        return sum(1 for kw in _PRIORITY_KEYWORDS if kw in url_lower)

    return sorted(links, key=score, reverse=True)

class ExternalLinkCrawlStrategy:
    name = StrategyName.EXTERNAL_LINK_CRAWL

    def __init__(self, llm):
        self.llm = llm
        self.scraper = WebScraper()

    @staticmethod
    def _page_text(html: str) -> str:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        return soup.get_text(separator="\n", strip=True)

    def run(self, inp: AgentInput) -> StrategyResult:
        log.info("[Strategy 5] External Link Crawl — %d links available", len(inp.external_links))

        if not inp.external_links:
            return StrategyResult(strategy=self.name, success=False, notes="no external_links supplied")

        ranked = _rank_links(inp.external_links)
        chosen_url = self.llm.analyse_links_for_contact(ranked[:30], (inp.page_text or "")[:400] or (inp.description_text or "")[:400])
        if not chosen_url:
            chosen_url = ranked[0] if ranked else None

        if not chosen_url:
            return StrategyResult(strategy=self.name, success=False, notes="no useful link identified")

        log.info("  Crawling: %s", chosen_url)
        contact_text = self.scraper.get_contact_section(chosen_url)
        if not contact_text:
            return StrategyResult(strategy=self.name, success=False, notes=f"crawl returned empty for {chosen_url}")

        email, phone = quick_extract(contact_text)
        llm_data = self.llm.extract_hackathon_info(contact_text[:5000], context_label="contact page")

        name = llm_data.get("name", "").strip()
        organizer = llm_data.get("organizer", "").strip()
        llm_email = llm_data.get("email", "").strip()
        llm_phone = llm_data.get("phone", "").strip()

        return StrategyResult(
            strategy=self.name,
            success=bool(email or phone),
            name=name,
            organizer=organizer,
            email=email or llm_email,
            phone=phone or llm_phone,
            source=SourceType.EXTERNAL_LINK,
            notes=f"crawled={chosen_url}",
        )
