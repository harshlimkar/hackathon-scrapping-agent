"""Unstop scraper using Selenium."""

# pyright: reportMissingImports=false

from __future__ import annotations

import time
from typing import Dict, List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup  # type: ignore[import-not-found]

from config.settings import (
    REQUEST_HEADERS,
    SELENIUM_HEADLESS,
    SELENIUM_PAGE_WAIT_SECS,
    SELENIUM_SCROLL_PAUSE,
)
from utils.logger import get_logger
from utils.location_filter import is_tamil_nadu_hackathon

log = get_logger("scraper.unstop")

BASE_URL = "https://unstop.com"
LISTING_URL = "https://unstop.com/hackathons"


def _get_driver():
    from selenium import webdriver  # type: ignore[import-not-found]
    from selenium.webdriver.chrome.options import Options  # type: ignore[import-not-found]
    from selenium.webdriver.chrome.service import Service  # type: ignore[import-not-found]
    from webdriver_manager.chrome import ChromeDriverManager  # type: ignore[import-not-found]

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

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    driver.set_page_load_timeout(60)
    return driver


def _scroll_to_bottom(driver, pause: float = SELENIUM_SCROLL_PAUSE, max_scrolls: int = 8):
    last_height = driver.execute_script("return document.body.scrollHeight")
    for _ in range(max_scrolls):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(pause)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height


def _html_to_text_and_links(html: str, base: str) -> tuple[str, list[str]]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    text = soup.get_text(separator="\n", strip=True)

    links = []
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        if href.startswith("http"):
            links.append(href)
        elif href.startswith("/"):
            links.append(urljoin(base, href))
    return text, list(dict.fromkeys(links))[:50]


class UnstopScraper:
    def get_hackathons(self, max_items: int = 30) -> List[Dict]:
        driver = None
        results = []

        try:
            driver = _get_driver()
            driver.get(LISTING_URL)
            time.sleep(SELENIUM_PAGE_WAIT_SECS)
            _scroll_to_bottom(driver)

            soup = BeautifulSoup(driver.page_source, "html.parser")
            detail_links = self._extract_card_links(soup, max_items * 4)

            for url in detail_links:
                data = self._scrape_detail(driver, url)
                if data and is_tamil_nadu_hackathon(
                    data.get("name", ""),
                    data.get("description", ""),
                    data.get("page_text", ""),
                    data.get("url", ""),
                ):
                    results.append(data)
                if len(results) >= max_items:
                    break
                time.sleep(1.0)
        except ImportError:
            log.error("Selenium not installed or Chrome not found.")
        except Exception as exc:
            log.error("Unstop scraper error: %s", exc, exc_info=True)
        finally:
            if driver:
                driver.quit()

        return results

    def _extract_card_links(self, soup: BeautifulSoup, max_items: int) -> List[str]:
        links = []
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if "/p/" in href or "/competitions/" in href or "/hackathon" in href.lower():
                full = urljoin(BASE_URL, href) if not href.startswith("http") else href
                if full not in links and "unstop.com" in full:
                    links.append(full)
            if len(links) >= max_items:
                break
        return links

    def _scrape_detail(self, driver, url: str) -> Optional[Dict]:
        try:
            driver.get(url)
            time.sleep(SELENIUM_PAGE_WAIT_SECS)

            html = driver.page_source
            page_text, links = _html_to_text_and_links(html, BASE_URL)

            soup = BeautifulSoup(html, "html.parser")
            name = ""
            h1 = soup.find("h1")
            if h1:
                name = h1.get_text(strip=True)
            if not name and soup.find("title"):
                name = soup.find("title").get_text(strip=True).split("|")[0].strip()

            description = self._extract_description(soup)

            return {
                "name": name,
                "url": url,
                "platform": "unstop",
                "page_text": page_text[:8000],
                "description": description,
                "links": links,
            }
        except Exception:
            return None

    @staticmethod
    def _extract_description(soup: BeautifulSoup) -> str:
        for tag in soup.find_all(["div", "section", "p"]):
            classes = " ".join(tag.get("class", []))
            text = tag.get_text(strip=True)
            if any(keyword in classes.lower() for keyword in ["desc", "about", "overview", "detail"]):
                if len(text) > 80:
                    return text[:2000]
        return ""
