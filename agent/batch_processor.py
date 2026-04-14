"""Process a list of URLs concurrently and save results to JSON/CSV."""

from __future__ import annotations

import csv
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List

from agent.pipeline import HackathonPipeline
from config.settings import OUTPUT_DIR
from utils.logger import get_logger

log = get_logger("batch_processor")


class BatchProcessor:
    def __init__(self, max_workers: int = 3, model: str = "", base_url: str = "", api_key: str = ""):
        self.max_workers = max_workers
        self.model = model
        self.base_url = base_url
        self.api_key = api_key

    def process_urls(self, urls: List[str]) -> List[Dict]:
        results: List[Dict] = []
        log.info("Batch: processing %d URLs with %d workers", len(urls), self.max_workers)

        def _process_one(url: str) -> Dict:
            pipeline = HackathonPipeline(model=self.model, base_url=self.base_url, api_key=self.api_key)
            try:
                result = pipeline.run_from_url(url)
                data = result.to_dict()
                data["url"] = url
                data["error"] = None
                return data
            except Exception as exc:
                log.error("Batch error for %s: %s", url, exc)
                return {
                    "url": url,
                    "name": "",
                    "organizer": "",
                    "email": "",
                    "phone": "",
                    "source": "error",
                    "confidence": 0.0,
                    "error": str(exc),
                }

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {executor.submit(_process_one, url): url for url in urls}
            for future in as_completed(futures):
                result_dict = future.result()
                results.append(result_dict)
                log.info("Done: %s", result_dict.get("url", "")[:60])

        return results

    def save_json(self, results: List[Dict], filename: str = "results.json", output_dir: Path = OUTPUT_DIR) -> Path:
        path = output_dir / filename
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(results, handle, indent=2, ensure_ascii=False)
        return path

    def save_csv(self, results: List[Dict], filename: str = "results.csv", output_dir: Path = OUTPUT_DIR) -> Path:
        path = output_dir / filename
        fieldnames = ["url", "name", "organizer", "email", "phone", "source", "confidence", "error"]
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(results)
        return path
"""
agent/batch_processor.py
-------------------------
Process a list of URLs concurrently and save results to JSON/CSV.
Uses threading (not asyncio) to stay compatible with requests library.
"""

from __future__ import annotations
import json
import csv
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional

from utils.models import ExtractionResult
from utils.logger import get_logger
from agent.pipeline import HackathonPipeline
from config.settings import OUTPUT_DIR

log = get_logger("batch_processor")


class BatchProcessor:
    """
    Run the pipeline on multiple URLs in parallel.

    Example:
        bp = BatchProcessor(max_workers=5)
        results = bp.process_urls(["https://...", "https://..."])
        bp.save_json(results)
        bp.save_csv(results)
    """

    def __init__(self, max_workers: int = 3, model: str = "", base_url: str = ""):
        self.max_workers = max_workers
        self.model       = model
        self.base_url    = base_url

    def process_urls(self, urls: List[str]) -> List[Dict]:
        """
        Process all URLs and return list of result dicts.
        Errors are captured per-URL and do not crash the batch.
        """
        results: List[Dict] = []
        log.info("Batch: processing %d URLs with %d workers", len(urls), self.max_workers)

        # Each worker gets its own pipeline (own LLM client)
        def _process_one(url: str) -> Dict:
            pipeline = HackathonPipeline(model=self.model, base_url=self.base_url)
            try:
                result = pipeline.run_from_url(url)
                d = result.to_dict()
                d["url"] = url
                d["error"] = None
                return d
            except Exception as exc:
                log.error("Batch error for %s: %s", url, exc)
                return {
                    "url": url, "name": "", "organizer": "",
                    "email": "", "phone": "",
                    "source": "error", "confidence": 0.0,
                    "error": str(exc),
                }

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {executor.submit(_process_one, url): url for url in urls}
            for future in as_completed(futures):
                result_dict = future.result()
                results.append(result_dict)
                log.info(
                    "  Done: %s → email=%r conf=%.2f",
                    result_dict["url"][:60],
                    result_dict.get("email"),
                    result_dict.get("confidence", 0),
                )

        log.info("Batch complete. %d results.", len(results))
        return results

    # ─── Output helpers ───────────────────────────────────────────────────────

    def save_json(
        self,
        results: List[Dict],
        filename: str = "results.json",
        output_dir: Path = OUTPUT_DIR,
    ) -> Path:
        path = output_dir / filename
        with open(path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        log.info("Saved JSON → %s", path)
        return path

    def save_csv(
        self,
        results: List[Dict],
        filename: str = "results.csv",
        output_dir: Path = OUTPUT_DIR,
    ) -> Path:
        if not results:
            log.warning("No results to save.")
            return output_dir / filename

        path = output_dir / filename
        fieldnames = ["url", "name", "organizer", "email", "phone",
                      "source", "confidence", "error"]

        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(results)

        log.info("Saved CSV  → %s", path)
        return path
