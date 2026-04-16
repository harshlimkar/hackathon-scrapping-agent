"""Batch URL processor."""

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
    def __init__(self, max_workers: int = 3, model: str = "", base_url: str = ""):
        self.max_workers = max_workers
        self.model = model
        self.base_url = base_url

    def process_urls(self, urls: List[str]) -> List[Dict]:
        results: List[Dict] = []
        log.info("Batch: processing %d URLs with %d workers", len(urls), self.max_workers)

        def process_one(url: str) -> Dict:
            pipeline = HackathonPipeline(model=self.model, base_url=self.base_url)
            try:
                result = pipeline.run_from_url(url)
                row = result.to_dict()
                row["url"] = url
                row["error"] = None
                return row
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
            futures = {executor.submit(process_one, url): url for url in urls}
            for future in as_completed(futures):
                results.append(future.result())

        return results

    def save_json(self, results: List[Dict], filename: str = "results.json", output_dir: Path = OUTPUT_DIR) -> Path:
        path = output_dir / filename
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(results, fh, indent=2, ensure_ascii=False)
        return path

    def save_csv(self, results: List[Dict], filename: str = "results.csv", output_dir: Path = OUTPUT_DIR) -> Path:
        path = output_dir / filename
        fieldnames = ["url", "name", "organizer", "email", "phone", "source", "confidence", "error"]
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(results)
        return path
