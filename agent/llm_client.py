"""Dual-backend LLM client for Ollama and Groq."""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional

import requests
from requests.exceptions import ConnectionError, RequestException, Timeout

from config.settings import (
    GROQ_API_KEY,
    GROQ_MAX_TOKENS,
    GROQ_MODEL,
    LLM_BACKEND,
    OLLAMA_BASE_URL,
    OLLAMA_TIMEOUT_SEC,
    OLLAMA_MAX_TOKENS,
    OLLAMA_MODEL,
    OLLAMA_TEMPERATURE,
    RETRY_ATTEMPTS,
    RETRY_WAIT_SECONDS,
)
from utils.logger import get_logger

log = get_logger("llm_client")


def check_ollama_running(base_url: str = OLLAMA_BASE_URL) -> bool:
    try:
        response = requests.get(f"{base_url}/api/tags", timeout=5)
        return response.status_code == 200
    except Exception:
        return False


def check_model_available(model: str = OLLAMA_MODEL, base_url: str = OLLAMA_BASE_URL) -> bool:
    try:
        response = requests.get(f"{base_url}/api/tags", timeout=5)
        if response.status_code != 200:
            return False
        names = [item.get("name", "").split(":")[0] for item in response.json().get("models", [])]
        return model.split(":")[0] in names
    except Exception:
        return False


class LLMClient:
    """Single interface for Ollama and Groq."""

    def __init__(self, model: str = "", base_url: str = "", api_key: str = ""):
        self.backend = LLM_BACKEND
        self._model_override = model or None
        self._base_url_override = base_url or None
        self._api_key = api_key or ""
        if self.backend == "groq":
            self._init_groq()
        else:
            self._init_ollama()
        log.info("LLM backend = %s", self.backend.upper())

    def _init_ollama(self) -> None:
        self.model = self._model_override or OLLAMA_MODEL
        self.base_url = (self._base_url_override or OLLAMA_BASE_URL).rstrip("/")
        self.generate_url = f"{self.base_url}/api/generate"

        if not check_ollama_running(self.base_url):
            raise RuntimeError(
                "Cannot reach Ollama at: " + self.base_url + "\n"
                "Run Ollama or switch LLM_BACKEND=groq in .env."
            )

        if not check_model_available(self.model, self.base_url):
            raise RuntimeError(
                "Ollama model '" + self.model + "' is not available. Pull it with: ollama pull " + self.model
            )

    def _init_groq(self) -> None:
        key = self._api_key or GROQ_API_KEY
        if not key:
            raise RuntimeError("LLM_BACKEND=groq but GROQ_API_KEY is not set.")
        self.groq_api_key = key
        self.model = GROQ_MODEL

    def _call(self, prompt: str) -> str:
        if self.backend == "groq":
            return self._call_groq(prompt)
        return self._call_ollama(prompt)

    def _call_ollama(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": OLLAMA_TEMPERATURE, "num_predict": OLLAMA_MAX_TOKENS},
        }
        last_error: Optional[Exception] = None
        for attempt in range(1, RETRY_ATTEMPTS + 1):
            try:
                response = requests.post(self.generate_url, json=payload, timeout=OLLAMA_TIMEOUT_SEC)
                response.raise_for_status()
                return response.json().get("response", "").strip()
            except (ConnectionError, Timeout) as exc:
                last_error = exc
                if attempt < RETRY_ATTEMPTS:
                    time.sleep(RETRY_WAIT_SECONDS)
            except RequestException:
                return ""
        log.error("All Ollama retries exhausted: %s", last_error)
        return ""

    def _call_groq(self, prompt: str) -> str:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": GROQ_MAX_TOKENS,
            "temperature": 0.0,
        }
        last_error: Optional[Exception] = None
        for attempt in range(1, RETRY_ATTEMPTS + 1):
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=60)
                response.raise_for_status()
                return response.json()["choices"][0]["message"]["content"].strip()
            except (ConnectionError, Timeout) as exc:
                last_error = exc
                if attempt < RETRY_ATTEMPTS:
                    time.sleep(RETRY_WAIT_SECONDS)
            except (KeyError, RequestException):
                return ""
        log.error("All Groq retries exhausted: %s", last_error)
        return ""

    def _parse_json(self, raw: str) -> Dict[str, Any]:
        if not raw:
            return {}

        cleaned = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass

        match = re.search(r"\{.*?\}", raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass

        all_matches = list(re.finditer(r"\{.*?\}", raw, re.DOTALL))
        if all_matches:
            try:
                return json.loads(all_matches[-1].group())
            except json.JSONDecodeError:
                pass

        return {}

    def extract_hackathon_info(self, text: str, context_label: str = "text") -> Dict[str, str]:
        prompt = (
            "You are a data extraction assistant. Your ONLY job is to find specific fields in the text below.\n\n"
            "Rules: extract only explicit information, do not guess, and reply with a single JSON object.\n\n"
            f"Fields to extract from the {context_label}: name, organizer, email, phone.\n\n"
            f"--- {context_label.upper()} START ---\n{text[:4000]}\n--- {context_label.upper()} END ---\n\n"
            'Reply with only this JSON: {"name": "", "organizer": "", "email": "", "phone": ""}'
        )

        parsed = self._parse_json(self._call(prompt))
        return {
            "name": str(parsed.get("name", "")).strip(),
            "organizer": str(parsed.get("organizer", "")).strip(),
            "email": str(parsed.get("email", "")).strip(),
            "phone": str(parsed.get("phone", "")).strip(),
        }

    def analyse_links_for_contact(self, links: List[str], page_snippet: str) -> Optional[str]:
        if not links:
            return None

        links_text = "\n".join(f"- {url}" for url in links[:20])
        prompt = (
            "You help find contact information on websites.\n\n"
            f"Page context:\n{page_snippet[:400]}\n\n"
            f"URLs available:\n{links_text}\n\n"
            "Which ONE URL is most likely to contain an email or phone number? Reply with ONLY the URL or none."
        )

        raw = self._call(prompt).strip()
        if not raw or raw.lower() == "none":
            return None
        return raw.strip() if raw.startswith("http") else None
