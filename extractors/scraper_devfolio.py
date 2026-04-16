"""Devfolio scraper using API first, Selenium fallback."""

from __future__ import annotations

import time
from typing import Dict, List, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from config.settings import REQUEST_HEADERS, REQUEST_TIMEOUT, SELENIUM_HEADLESS, SELENIUM_PAGE_WAIT_SECS
from utils.logger import get_logger
from utils.location_filter import is_tamil_nadu_hackathon

log = get_logger("scraper.devfolio")

BASE_URL = "https://devfolio.co"
LISTING_URL = "https://devfolio.co/hackathons"
API_URL = "https://api.devfolio.co/api/hackathons"


class DevfolioScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(REQUEST_HEADERS)
        self.session.headers.update({"Accept": "application/json, text/plain, */*", "Referer": "https://devfolio.co/", "Origin": "https://devfolio.co"})

    def get_hackathons(self, max_items: int = 30) -> List[Dict]:
        results = self._try_api(max_items)
        if not results:
            results = self._selenium_fallback(max_items)
        return results

    def _try_api(self, max_items: int) -> List[Dict]:
        params = {"limit": max(max_items * 4, max_items), "offset": 0, "status": "open"}
        try:
            response = self.session.get(API_URL, params=params, timeout=REQUEST_TIMEOUT)
            if response.status_code != 200:
                return []

            data = response.json()
            hackathons = data.get("results", data.get("data", []))
            results = []
            for hackathon in hackathons:
                slug = hackathon.get("slug", "")
                name = hackathon.get("name", hackathon.get("title", ""))
                url = f"https://{slug}.devfolio.co" if slug else ""
                desc = hackathon.get("description", hackathon.get("tagline", ""))
                page_text = (
                    f"{name}\n{desc}\nSlug: {slug}\nEmail: {hackathon.get('contact_email','')}\n"
                    f"Phone: {hackathon.get('contact_phone','')}\nWebsite: {hackathon.get('website','')}\n"
                    f"Organisation: {hackathon.get('organisation','')}\nTags: {', '.join(hackathon.get('tags', []))}\n"
                )

                if url:
                    detail = self._scrape_detail_page(url)
                    if detail:
                        page_text += "\n" + detail.get("page_text", "")
                        desc = detail.get("description", "") or desc

                row = {
                    "name": name,
                    "url": url or LISTING_URL,
                    "platform": "devfolio",
                    "page_text": page_text[:8000],
                    "description": desc[:2000],
                    "links": [url] if url else [],
                }

                if is_tamil_nadu_hackathon(
                    row.get("name", ""),
                    row.get("description", ""),
                    row.get("page_text", ""),
                    row.get("url", ""),
                ):
                    results.append(row)
                    if len(results) >= max_items:
                        break
                time.sleep(0.5)
            return results
        except Exception:
            return []

    def _selenium_fallback(self, max_items: int) -> List[Dict]:
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.chrome.service import Service
            from webdriver_manager.chrome import ChromeDriverManager
        except ImportError:
            return []

        driver = None
        results = []
        try:
            options = Options()
            if SELENIUM_HEADLESS:
                options.add_argument("--headless=new")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--disable-gpu")
            options.add_argument("--window-size=1920,1080")
            options.add_argument(f"user-agent={REQUEST_HEADERS['User-Agent']}")
            options.add_argument("--log-level=3")
            options.add_experimental_option("excludeSwitches", ["enable-logging"])

            driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
            driver.set_page_load_timeout(60)
            driver.get(LISTING_URL)
            time.sleep(SELENIUM_PAGE_WAIT_SECS)

            for _ in range(5):
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(1.5)

            soup = BeautifulSoup(driver.page_source, "html.parser")
            links = self._extract_card_links_from_soup(soup, max_items * 4)
            for url in links:
                detail = self._scrape_detail_page(url)
                if detail and is_tamil_nadu_hackathon(
                    detail.get("name", ""),
                    detail.get("description", ""),
                    detail.get("page_text", ""),
                    detail.get("url", ""),
                ):
                    results.append(detail)
                if len(results) >= max_items:
                    break
                time.sleep(1.0)
        except Exception as exc:
            log.error("Devfolio Selenium error: %s", exc, exc_info=True)
        finally:
            if driver:
                driver.quit()
        return results

    def _extract_card_links_from_soup(self, soup: BeautifulSoup, max_items: int) -> List[str]:
        links = []
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if "/hackathons/" in href and href not in links:
                full = urljoin(BASE_URL, href) if not href.startswith("http") else href
                if full not in links:
                    links.append(full)
            if len(links) >= max_items:
                break
        return links

    def _scrape_detail_page(self, url: str) -> Optional[Dict]:
        try:
            response = self.session.get(url, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
        except Exception:
            return None

        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()

        page_text = soup.get_text(separator="\n", strip=True)

        name = ""
        h1 = soup.find("h1")
        if h1:
            name = h1.get_text(strip=True)
        if not name and soup.find("title"):
            name = soup.find("title").get_text(strip=True).split("|")[0].strip()

        desc = ""
        for tag in soup.find_all(["div", "p", "section"]):
            classes = " ".join(tag.get("class", []))
            text = tag.get_text(strip=True)
            if any(keyword in classes.lower() for keyword in ["desc", "about", "content", "hero"]):
                if len(text) > 80:
                    desc = text[:2000]
                    break

        links = []
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if href.startswith("http"):
                links.append(href)

        return {
            "name": name,
            "url": url,
            "platform": "devfolio",
            "page_text": page_text[:8000],
            "description": desc,
            "links": list(dict.fromkeys(links))[:40],
        }
