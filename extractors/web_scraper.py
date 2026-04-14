"""Simple HTTP fetch + HTML parsing helpers."""

from __future__ import annotations

from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from config.settings import ALLOWED_SOURCE_DOMAINS, REQUEST_HEADERS, REQUEST_TIMEOUT
from utils.logger import get_logger

log = get_logger("web_scraper")


class WebScraper:
    """Fetch pages and extract plain text plus candidate links."""

    def __init__(self, timeout: int = REQUEST_TIMEOUT):
        self.timeout = timeout

    def scrape_url(self, url: str) -> tuple[str, list[str]]:
        """Return (clean_text, absolute_links) for a URL."""
        if not self._is_allowed_domain(url):
            raise ValueError(
                "URL is not from an allowed source. Allowed domains: "
                + ", ".join(ALLOWED_SOURCE_DOMAINS)
            )

        html = self._fetch(url)
        if not html:
            return "", []

        soup = BeautifulSoup(html, "html.parser")
        self._strip_noise(soup)

        text = self._extract_text(soup)
        links = self._extract_links(soup, base_url=url)
        return text, links

    def get_contact_section(self, url: str) -> str:
        """Fetch and return plain text from a likely contact/about page."""
        html = self._fetch(url)
        if not html:
            return ""

        soup = BeautifulSoup(html, "html.parser")
        self._strip_noise(soup)

        keywords = ("contact", "about", "organizer", "organiser", "team", "reach")
        blocks = []
        for tag in soup.find_all(["section", "div", "article", "main"]):
            candidate = tag.get_text("\n", strip=True)
            lowered = candidate.lower()
            if any(k in lowered for k in keywords):
                blocks.append(candidate)

        if blocks:
            return "\n\n".join(blocks)[:12000]

        return self._extract_text(soup)

    def _fetch(self, url: str) -> str:
        if not self._is_allowed_domain(url):
            log.warning("Blocked URL outside allowed domains: %s", url)
            return ""

        try:
            response = requests.get(url, headers=REQUEST_HEADERS, timeout=self.timeout)
            response.raise_for_status()
            return response.text
        except requests.RequestException as exc:
            log.warning("Failed to fetch %s: %s", url, exc)
            return ""

    @staticmethod
    def _strip_noise(soup: BeautifulSoup) -> None:
        for tag in soup(["script", "style", "noscript", "svg", "footer", "nav"]):
            tag.decompose()

    @staticmethod
    def _extract_text(soup: BeautifulSoup) -> str:
        text = soup.get_text("\n", strip=True)
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return "\n".join(lines)[:20000]

    @staticmethod
    def _extract_links(soup: BeautifulSoup, base_url: str) -> list[str]:
        unique: set[str] = set()
        output: list[str] = []
        base_host = urlparse(base_url).netloc

        for anchor in soup.find_all("a", href=True):
            href = (anchor.get("href") or "").strip()
            if not href or href.startswith("#"):
                continue

            absolute = urljoin(base_url, href)
            parsed = urlparse(absolute)
            if parsed.scheme not in {"http", "https"}:
                continue

            if not WebScraper._is_allowed_domain(absolute):
                continue

            if not parsed.netloc:
                continue

            if absolute not in unique:
                unique.add(absolute)
                output.append(absolute)

        def rank(link: str) -> tuple[int, int]:
            low = link.lower()
            score = 0
            if any(k in low for k in ("contact", "about", "team", "organizer", "organiser")):
                score += 3
            if urlparse(link).netloc == base_host:
                score += 2
            return score, -len(link)

        output.sort(key=rank, reverse=True)
        return output[:100]

    @staticmethod
    def _is_allowed_domain(url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        if not host:
            return False
        return any(host == domain or host.endswith(f".{domain}") for domain in ALLOWED_SOURCE_DOMAINS)
