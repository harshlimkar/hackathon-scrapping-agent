"""Central configuration for the hackathon agent."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = BASE_DIR / "logs"
OUTPUT_DIR = BASE_DIR / "output"

LOG_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

LLM_BACKEND = os.getenv("LLM_BACKEND", "ollama").lower()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")
OLLAMA_TEMPERATURE = 0.0
OLLAMA_MAX_TOKENS = 1024
OLLAMA_TIMEOUT_SEC = int(os.getenv("OLLAMA_TIMEOUT_SEC", "60"))
MAX_TOKENS = int(os.getenv("MAX_TOKENS", str(OLLAMA_MAX_TOKENS)))
TEMPERATURE = float(os.getenv("TEMPERATURE", str(OLLAMA_TEMPERATURE)))

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama3-8b-8192")
GROQ_MAX_TOKENS = 1024

MAX_STRATEGY_CYCLES = 4
RETRY_ATTEMPTS = 3
RETRY_WAIT_SECONDS = 2

CONFIDENCE_HIGH = 0.90
CONFIDENCE_MEDIUM = 0.70
CONFIDENCE_LOW = 0.40
CONFIDENCE_NONE = 0.00

PLATFORM_URLS = {
    "knowafest": "https://www.knowafest.com/explore/competitions/hackathons",
    "unstop": "https://unstop.com/hackathons",
    "devfolio": "https://devfolio.co/hackathons",
}

# Default count for scrape mode. Can be overridden by CLI --max.
DEFAULT_SCRAPE_MAX = int(os.getenv("DEFAULT_SCRAPE_MAX", "100"))

# Tamil Nadu focused discovery keywords.
TAMIL_NADU_LOCATION_KEYWORDS = (
    "tamil nadu",
    "chennai",
    "coimbatore",
    "madurai",
    "tiruchirappalli",
    "trichy",
    "salem",
    "vellore",
    "erode",
    "tirunelveli",
    "thanjavur",
    "kanyakumari",
    "cuddalore",
    "tiruppur",
    "hosur",
    "theni",
    "namakkal",
    "dindigul",
    "karur",
    "thoothukudi",
    "tuticorin",
    "ooty",
    "udhagamandalam",
)

REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "20"))
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

ALLOWED_SOURCE_DOMAINS = (
    "knowafest.com",
    "unstop.com",
    "devfolio.co",
)

SELENIUM_HEADLESS = os.getenv("SELENIUM_HEADLESS", "true").lower() in {"1", "true", "yes", "y"}
SELENIUM_PAGE_WAIT_SECS = int(os.getenv("SELENIUM_PAGE_WAIT_SECS", "8"))
SELENIUM_SCROLL_PAUSE = float(os.getenv("SELENIUM_SCROLL_PAUSE", "1.5"))

EMAIL_PATTERN = r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
PHONE_PATTERN = (
    r"(?:"
    r"\+?91[\s\-]?\d{10}"
    r"|(?:\+?1[\s\-]?)?\(?\d{3}\)?[\s\-]\d{3}[\s\-]\d{4}"
    r"|\b\d{10}\b"
    r"|\+\d{1,3}[\s\-]\d{6,12}"
    r")"
)

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = LOG_DIR / "agent.log"
