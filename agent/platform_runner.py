"""Run the agent across hackathon platforms and save results."""

from __future__ import annotations

import csv
import importlib
import json
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Optional

from agent.orchestrator import HackathonAgent
from config.settings import OUTPUT_DIR, PLATFORM_URLS
from utils.logger import get_logger
from utils.models import AgentInput
from utils.location_filter import is_tamil_nadu_hackathon

log = get_logger("platform_runner")

SCRAPER_MAP = {
    "knowafest": "extractors.scraper_knowafest.KnowaFestScraper",
    "unstop": "extractors.scraper_unstop.UnstopScraper",
    "devfolio": "extractors.scraper_devfolio.DevfolioScraper",
}


def _load_scraper(platform: str):
    module_path, class_name = SCRAPER_MAP[platform].rsplit(".", 1)
    module = importlib.import_module(module_path)
    return getattr(module, class_name)()


class PlatformRunner:
    def __init__(self):
        self.agent = HackathonAgent()

    def run(self, platforms: List[str] = None, max_per_platform: int = 20, workers: int = 1) -> List[Dict]:
        if platforms is None:
            platforms = list(SCRAPER_MAP.keys())

        invalid = [platform for platform in platforms if platform not in SCRAPER_MAP]
        if invalid:
            raise ValueError(f"Unknown platforms: {invalid}. Valid: {list(SCRAPER_MAP)}")

        all_hackathons: List[Dict] = []
        for platform in platforms:
            log.info("Scraping platform: %s (max=%d)", platform.upper(), max_per_platform)
            try:
                scraper = _load_scraper(platform)
                # Over-fetch to compensate for Tamil Nadu filtering and to
                # keep enough upcoming events after pruning non-TN items.
                requested = max(max_per_platform * 6, max_per_platform, 20)
                hackathons = scraper.get_hackathons(max_items=requested)
                filtered = [h for h in hackathons if self._is_tn(h)]
                kept = filtered[:max_per_platform]
                log.info(
                    "%s: scraped=%d filtered_tn=%d kept=%d",
                    platform.upper(), len(hackathons), len(filtered), len(kept)
                )
                all_hackathons.extend(kept)
            except Exception as exc:
                log.error("Scraper failed for %s: %s", platform, exc, exc_info=True)

        if not all_hackathons:
            log.warning("No hackathons scraped from any platform.")
            return []

        return self._extract_all(all_hackathons, workers)

    @staticmethod
    def _is_tn(hackathon: Dict) -> bool:
        return is_tamil_nadu_hackathon(
            hackathon.get("name", ""),
            hackathon.get("description", ""),
            hackathon.get("page_text", ""),
            hackathon.get("url", ""),
        )

    def _extract_all(self, hackathons: List[Dict], workers: int) -> List[Dict]:
        def _process_one(hackathon: Dict) -> Dict:
            try:
                inp = AgentInput(
                    page_text=hackathon.get("page_text", ""),
                    description_text=hackathon.get("description", ""),
                    ocr_text="",
                    external_links=hackathon.get("links", []),
                    source_url=hackathon.get("url", ""),
                )
                result = self.agent.run(inp)
                data = result.to_dict()
                if not data.get("name") and hackathon.get("name"):
                    data["name"] = hackathon["name"]
                data["platform"] = hackathon.get("platform", "unknown")
                data["url"] = hackathon.get("url", "")
                return data
            except Exception as exc:
                log.error("Extraction error for %s: %s", hackathon.get("url"), exc)
                return {
                    "name": hackathon.get("name", ""),
                    "organizer": "",
                    "email": "",
                    "phone": "",
                    "source": "error",
                    "confidence": 0.0,
                    "platform": hackathon.get("platform", ""),
                    "url": hackathon.get("url", ""),
                    "error": str(exc),
                }

        results: List[Dict] = []
        if workers <= 1:
            for index, hackathon in enumerate(hackathons, 1):
                log.info("[%d/%d] Extracting: %s", index, len(hackathons), hackathon.get("url", "")[:60])
                results.append(_process_one(hackathon))
        else:
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = {executor.submit(_process_one, hackathon): hackathon for hackathon in hackathons}
                for future in as_completed(futures):
                    results.append(future.result())

        return results

    def save(self, results: List[Dict], json_path: Optional[str] = None, csv_path: Optional[str] = None) -> None:
        if not results:
            log.warning("No results to save.")
            return

        json_file = Path(json_path) if json_path else OUTPUT_DIR / "hackathons.json"
        csv_file = Path(csv_path) if csv_path else OUTPUT_DIR / "hackathons.csv"

        def _fallback_path(path: Path) -> Path:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            return path.with_name(f"{path.stem}_{stamp}{path.suffix}")

        try:
            with open(json_file, "w", encoding="utf-8") as handle:
                json.dump(results, handle, indent=2, ensure_ascii=False)
        except PermissionError:
            alt_json = _fallback_path(json_file)
            with open(alt_json, "w", encoding="utf-8") as handle:
                json.dump(results, handle, indent=2, ensure_ascii=False)
            log.warning("JSON file was locked; saved to %s", alt_json)

        fieldnames = ["platform", "name", "organizer", "email", "phone", "source", "confidence", "url", "strategies_tried", "cycle_count"]
        try:
            with open(csv_file, "w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
                writer.writeheader()
                for record in results:
                    if isinstance(record.get("strategies_tried"), list):
                        record = dict(record)
                        record["strategies_tried"] = ", ".join(record["strategies_tried"])
                    writer.writerow(record)
        except PermissionError:
            alt_csv = _fallback_path(csv_file)
            with open(alt_csv, "w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
                writer.writeheader()
                for record in results:
                    if isinstance(record.get("strategies_tried"), list):
                        record = dict(record)
                        record["strategies_tried"] = ", ".join(record["strategies_tried"])
                    writer.writerow(record)
            log.warning("CSV file was locked; saved to %s", alt_csv)
