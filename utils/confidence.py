"""Confidence scoring for extraction results."""

from __future__ import annotations

from config.settings import CONFIDENCE_HIGH, CONFIDENCE_LOW, CONFIDENCE_MEDIUM, CONFIDENCE_NONE
from utils.models import ExtractionResult, SourceType


def compute_confidence(result: ExtractionResult) -> float:
    has_email = bool(result.email)
    has_phone = bool(result.phone)
    has_name = bool(result.name)
    has_org = bool(result.organizer)

    direct_sources = {SourceType.DIRECT}
    ocr_desc_sources = {SourceType.DESCRIPTION, SourceType.POSTER_OCR}
    ext_sources = {SourceType.EXTERNAL_LINK}

    email_src = result.per_field_source.email
    phone_src = result.per_field_source.phone

    if has_email and has_phone and email_src in direct_sources and phone_src in direct_sources:
        return CONFIDENCE_HIGH

    if (has_email or has_phone) and (email_src in direct_sources or phone_src in direct_sources):
        return 0.75

    if has_email and has_phone and (email_src in ocr_desc_sources and phone_src in ocr_desc_sources):
        return CONFIDENCE_MEDIUM

    if (has_email or has_phone) and (email_src in ocr_desc_sources or phone_src in ocr_desc_sources):
        return 0.60

    if (has_email or has_phone) and (email_src in ext_sources or phone_src in ext_sources):
        return 0.55

    if has_name or has_org:
        return CONFIDENCE_LOW

    return CONFIDENCE_NONE
