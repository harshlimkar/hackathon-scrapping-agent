"""Pydantic models and enums used across the agent."""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SourceType(str, Enum):
    DIRECT = "direct"
    DESCRIPTION = "description"
    PATTERN = "pattern"
    POSTER_OCR = "poster_ocr"
    EXTERNAL_LINK = "external_link"
    NOT_FOUND = "not_found"


class StrategyName(str, Enum):
    DIRECT_EXTRACTION = "direct_extraction"
    DESCRIPTION_ANALYSIS = "description_analysis"
    PATTERN_INFERENCE = "pattern_inference"
    POSTER_OCR = "poster_ocr"
    EXTERNAL_LINK_CRAWL = "external_link_crawl"

    DIRECT = DIRECT_EXTRACTION
    DESCRIPTION = DESCRIPTION_ANALYSIS
    PATTERN = PATTERN_INFERENCE
    EXTERNAL_LINK = EXTERNAL_LINK_CRAWL


class PerFieldSource(BaseModel):
    model_config = ConfigDict(use_enum_values=False)

    name: SourceType = SourceType.NOT_FOUND
    organizer: SourceType = SourceType.NOT_FOUND
    email: SourceType = SourceType.NOT_FOUND
    phone: SourceType = SourceType.NOT_FOUND


class AgentInput(BaseModel):
    page_text: str = ""
    description_text: str = ""
    ocr_text: str = ""
    external_links: List[str] = Field(default_factory=list)
    image_path: Optional[str] = None
    source_url: Optional[str] = None


class ExtractionResult(BaseModel):
    model_config = ConfigDict(use_enum_values=False)

    name: str = ""
    organizer: str = ""
    email: str = ""
    phone: str = ""
    source: SourceType = SourceType.NOT_FOUND
    confidence: float = 0.0
    strategies_tried: List[str] = Field(default_factory=list)
    cycle_count: int = 0
    per_field_source: PerFieldSource = Field(default_factory=PerFieldSource)
    raw_llm_responses: List[str] = Field(default_factory=list, exclude=True)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "organizer": self.organizer,
            "email": self.email,
            "phone": self.phone,
            "source": self.source.value,
            "confidence": round(self.confidence, 2),
            "strategies_tried": self.strategies_tried,
            "cycle_count": self.cycle_count,
        }


class StrategyResult(BaseModel):
    strategy: StrategyName
    success: bool = False
    name: str = ""
    organizer: str = ""
    email: str = ""
    phone: str = ""
    source: SourceType = SourceType.NOT_FOUND
    notes: str = ""

