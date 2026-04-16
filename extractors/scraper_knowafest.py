"""KnowaFest scraper."""

from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from typing import Dict, List
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from config.settings import REQUEST_HEADERS, REQUEST_TIMEOUT
from utils.logger import get_logger
from utils.location_filter import is_tamil_nadu_hackathon

log = get_logger("scraper.knowafest")

BASE_URL = "https://www.knowafest.com"
LISTING_URL = "https://www.knowafest.com/explore/competitions/hackathons"
FEED_URL = "https://www.knowafest.com/fests-feed.php"
CSE_BASE = "https://cse.google.co.in/cse?cx=partner-pub-3412711701166152:6951528116&ie=UTF-8"
CSE_QUERY_URLS = [
    f"{CSE_BASE}&q=hackathon+",
    f"{CSE_BASE}&q=hackathon+chennai",
    f"{CSE_BASE}&q=hackathon+tamil+nadu",
]
CSE_PAGE_STARTS = (0, 10, 20, 30, 40)


class KnowaFestScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(REQUEST_HEADERS)

    def get_hackathons(self, max_items: int = 30) -> List[Dict]:
        listing_links = self._get_listing_links(max_items)
        results = []
        for link in listing_links:
            data = self._scrape_detail(link)
            if data and is_tamil_nadu_hackathon(
                data.get("name", ""),
                data.get("description", ""),
                data.get("page_text", ""),
                data.get("url", ""),
            ):
                results.append(data)
            if len(results) >= max_items:
                break
            time.sleep(0.8)
        return results

    def _get_listing_links(self, max_items: int) -> List[str]:
        # Use multiple sources: RSS first, then the KnowaFest CSE search page,
        # and finally the listing page as a fallback.
        sources = [
            ("RSS", self._get_links_from_feed(max_items)),
            ("CSE", self._get_links_from_cse(max_items)),
            ("listing", self._get_links_from_listing(max_items)),
        ]

        merged: List[str] = []
        seen: set[str] = set()
        for label, links in sources:
            if links:
                log.info("KnowaFest: %s source yielded %d links", label, len(links))
            for link in links:
                if link not in seen:
                    seen.add(link)
                    merged.append(link)
                if len(merged) >= max_items * 6:
                    return merged

        return merged

    def _get_links_from_cse(self, max_items: int) -> List[str]:
        links: List[str] = []

        for base_query_url in CSE_QUERY_URLS:
            for start in CSE_PAGE_STARTS:
                query_url = base_query_url if start == 0 else f"{base_query_url}&start={start}"
                try:
                    resp = self.session.get(query_url, timeout=REQUEST_TIMEOUT)
                    resp.raise_for_status()
                except Exception as exc:
                    log.warning("KnowaFest CSE fetch failed for %s: %s", query_url, exc)
                    continue

                html = resp.text

                # Prefer explicit KnowaFest event URLs from the result page HTML.
                for match in re.findall(r"https?://www\.knowafest\.com/explore/events/[^\"'<>\s]+", html, re.IGNORECASE):
                    cleaned = match.split("&amp;")[0].strip()
                    if cleaned not in links:
                        links.append(cleaned)
                    if len(links) >= max_items:
                        return links

                soup = BeautifulSoup(html, "html.parser")
                for anchor in soup.find_all("a", href=True):
                    href = anchor["href"].strip()
                    if "/explore/events/" in href.lower():
                        full = urljoin(BASE_URL, href)
                        if full not in links:
                            links.append(full)
                        if len(links) >= max_items:
                            return links

        return links

    def _get_links_from_listing(self, max_items: int) -> List[str]:
        try:
            resp = self.session.get(LISTING_URL, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except Exception:
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        links = []
        for anchor in soup.find_all("a", href=True):
            href = (anchor.get("href") or "").strip()
            full_url = urljoin(BASE_URL, href)

            # Keep only actual event detail pages.
            if "/explore/events/" in full_url.lower():
                if full_url not in links:
                    links.append(full_url)
            if len(links) >= max_items:
                break
        return links

    def _get_links_from_feed(self, max_items: int) -> List[str]:
        try:
            resp = self.session.get(FEED_URL, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            root = ET.fromstring(resp.text)
        except Exception as exc:
            log.warning("KnowaFest RSS fetch failed: %s", exc)
            return []

        channel = root.find("channel")
        if channel is None:
            return []

        links: List[str] = []
        for item in channel.findall("item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            desc = (item.findtext("description") or "").strip()
            hay = f"{title} {desc} {link}".lower()

            if "hackathon" not in hay and "hackfest" not in hay:
                continue
            if "/explore/events/" not in link.lower():
                continue
            if not is_tamil_nadu_hackathon(title, desc, link):
                continue

            if link not in links:
                links.append(link)
            if len(links) >= max_items:
                break

        return links

    def _scrape_detail(self, url: str) -> Dict | None:
        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except Exception:
            return None

        soup = BeautifulSoup(resp.text, "html.parser")
        name = ""
        h1 = soup.find("h1")
        if h1:
            name = h1.get_text(strip=True)
        if not name and soup.find("title"):
            name = soup.find("title").get_text(strip=True).split("|")[0].strip()

        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        page_text = soup.get_text(separator="\n", strip=True)

        description = ""
        for block in soup.find_all(["div", "section", "p"]):
            classes = " ".join(block.get("class", []))
            text = block.get_text(strip=True)
            if any(keyword in classes.lower() for keyword in ["desc", "about", "detail", "content"]):
                if len(text) > 80:
                    description = text[:2000]
                    break

        page_links = []
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if href.startswith("http"):
                page_links.append(href)
            elif href.startswith("/"):
                page_links.append(urljoin(BASE_URL, href))

        return {
            "name": name,
            "url": url,
            "platform": "knowafest",
            "page_text": page_text[:8000],
            "description": description,
            "links": list(dict.fromkeys(page_links))[:40],
        }
