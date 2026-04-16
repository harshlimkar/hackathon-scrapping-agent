"""
agent/llm_client.py
-------------------
Thin wrapper around Ollama's HTTP API.
All prompt construction and retry logic lives here.
"""

import json
import re
from typing import Any, Dict, Optional

import requests
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type

from config.settings import (
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT_SEC,
    MAX_TOKENS,
    TEMPERATURE,
    RETRY_ATTEMPTS,
    RETRY_WAIT_SECONDS,
)
from utils.logger import get_logger

log = get_logger("llm_client")


class LLMClient:
    """Wraps Ollama chat completion and exposes typed extraction helpers."""

    def __init__(self, model: Optional[str] = None, base_url: Optional[str] = None):
        self.model = model or OLLAMA_MODEL
        self.base_url = (base_url or OLLAMA_BASE_URL).rstrip("/")
        self.timeout_sec = OLLAMA_TIMEOUT_SEC

    # ── Low-level call ──────────────────────────────────────────────────────

    @retry(
        stop=stop_after_attempt(RETRY_ATTEMPTS),
        wait=wait_fixed(RETRY_WAIT_SECONDS),
        retry=retry_if_exception_type((requests.RequestException, ValueError)),
        reraise=True,
    )
    def _call(self, system: str, user: str) -> str:
        """Raw API call. Returns assistant text content."""
        endpoint = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": user,
            "system": system,
            "stream": False,
            "options": {
                "temperature": TEMPERATURE,
                "num_predict": MAX_TOKENS,
            },
        }
        log.debug("Calling Ollama [model=%s, endpoint=%s]", self.model, endpoint)

        try:
            response = requests.post(endpoint, json=payload, timeout=self.timeout_sec)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            raise requests.RequestException(
                "Could not reach Ollama. Ensure it is running and the model is pulled "
                f"(base_url={self.base_url}, model={self.model})."
            ) from exc

        text = (data.get("response") or "").strip()
        if not text:
            raise ValueError("Ollama returned an empty response.")

        log.debug("LLM response (first 300 chars): %s", text[:300])
        return text

    # ── JSON extraction helper ──────────────────────────────────────────────

    def extract_json(self, system: str, user: str) -> Dict[str, Any]:
        """
        Call the LLM, then parse the JSON it returns.
        Strips markdown fences if present.
        Returns an empty dict on parse failure.
        """
        try:
            raw = self._call(system, user)
        except (requests.RequestException, ValueError) as exc:
            log.warning("LLM call failed, continuing with regex-only extraction: %s", exc)
            return {}

        # strip ```json … ``` fences
        cleaned = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            log.warning("JSON parse failed for LLM response. Raw: %s", raw[:500])
            return {}

    # ── Named extraction prompts ────────────────────────────────────────────

    def extract_hackathon_info(self, text: str, context_label: str = "text") -> Dict[str, Any]:
        """
        Ask the LLM to extract name/organizer/email/phone from `text`.
        Returns a dict with those four keys (empty string if not found).
        """
        system = (
            "You are a precise data extraction assistant. "
            "Your ONLY job is to extract factual contact information from text. "
            "NEVER invent, guess, or hallucinate data. "
            "If a field is not present in the text, return an empty string for that field. "
            "Always respond with valid JSON only — no prose, no markdown fences."
        )
        user = f"""
Extract the following fields from the {context_label} below.
Return ONLY a JSON object with these exact keys:
  "name"      – hackathon / event name
  "organizer" – organizing college, company, or person
  "email"     – contact email address (or "" if absent)
  "phone"     – contact phone number (or "" if absent)

Rules:
- Extract ONLY what is explicitly written in the text.
- Do NOT guess, infer, or fabricate any value.
- If a field cannot be found, set it to "".

--- {context_label.upper()} START ---
{text}
--- {context_label.upper()} END ---

Respond with JSON only.
"""
        return self.extract_json(system, user)

    def analyse_links_for_contact(self, links: list[str], page_snippet: str) -> Optional[str]:
        """Pick the most likely contact URL from the candidate list."""
        if not links:
            return None

        system = (
            "You are a web navigation expert. "
            "Select the single most likely URL that contains contact information "
            "for a hackathon event. "
            "Return ONLY the chosen URL as plain text. Nothing else."
        )
        user = f"""
Page context:
{page_snippet[:500]}

Available URLs:
{chr(10).join(f'- {url}' for url in links[:20])}

Which URL is most likely to contain the organiser's contact details (email/phone)?
Return only the URL, or "none" if no URL looks relevant.
"""
        try:
            raw = self._call(system, user).strip()
        except (requests.RequestException, ValueError) as exc:
            log.warning("LLM link analysis unavailable, using ranked fallback links: %s", exc)
            return None

        if raw.lower() == "none" or not raw.startswith("http"):
            return None
        return raw
