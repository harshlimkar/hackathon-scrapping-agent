"""Regex helpers for email and phone extraction."""

from __future__ import annotations

import re
from typing import List, Tuple

from config.settings import EMAIL_PATTERN, PHONE_PATTERN

EMAIL_REGEX = re.compile(EMAIL_PATTERN, re.IGNORECASE)
PHONE_REGEX = re.compile(PHONE_PATTERN, re.IGNORECASE)


def find_emails(text: str) -> List[str]:
	if not text:
		return []
	matches = re.findall(EMAIL_PATTERN, text, re.IGNORECASE)
	seen = set()
	result = []
	for match in matches:
		lowered = match.lower()
		if lowered not in seen:
			seen.add(lowered)
			result.append(match)
	return result


def find_phones(text: str) -> List[str]:
	if not text:
		return []
	matches = re.findall(PHONE_PATTERN, text)
	seen = set()
	result = []
	for match in matches:
		clean = re.sub(r"[\s\-().]", "", match)
		if clean and clean not in seen:
			seen.add(clean)
			result.append(match.strip())
	return result


def quick_extract(text: str) -> Tuple[str, str]:
	emails = find_emails(text)
	phones = find_phones(text)
	return (emails[0] if emails else ""), (phones[0] if phones else "")


def clean_phone(raw: str) -> str:
	return re.sub(r"[^\d+]", "", raw)
