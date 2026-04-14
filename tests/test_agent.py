"""Unit and integration tests for the Hackathon Intelligence Agent."""

from __future__ import annotations

import os
import sys
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.models import AgentInput, ExtractionResult, SourceType, StrategyName, PerFieldSource
from utils.patterns import find_emails, find_phones, quick_extract
from utils.confidence import compute_confidence


class TestPatterns:
    def test_email_extraction_standard(self):
        text = "Contact us at hello@example.com for more info."
        assert "hello@example.com" in find_emails(text)

    def test_email_extraction_multiple(self):
        text = "Email john@college.edu or support@hack.in"
        assert len(find_emails(text)) == 2

    def test_email_extraction_none(self):
        assert find_emails("No contact here.") == []

    def test_phone_indian_mobile(self):
        text = "Call us at +91 9876543210"
        assert len(find_phones(text)) >= 1

    def test_phone_plain_10_digit(self):
        text = "Phone: 9123456789"
        assert len(find_phones(text)) >= 1

    def test_phone_none(self):
        assert find_phones("No numbers here.") == []

    def test_quick_extract_both(self):
        email, phone = quick_extract("Email: test@hack.io  Phone: 9876543210")
        assert email == "test@hack.io"
        assert "9876543210" in phone

    def test_quick_extract_empty_text(self):
        email, phone = quick_extract("")
        assert email == ""
        assert phone == ""


class TestConfidence:
    def _make_result(self, email="", phone="", name="", organizer="", email_src=SourceType.NOT_FOUND, phone_src=SourceType.NOT_FOUND) -> ExtractionResult:
        result = ExtractionResult(email=email, phone=phone, name=name, organizer=organizer)
        result.per_field_source.email = email_src
        result.per_field_source.phone = phone_src
        return result

    def test_high_confidence_both_direct(self):
        result = self._make_result(email="a@b.com", phone="1234567890", email_src=SourceType.DIRECT, phone_src=SourceType.DIRECT)
        assert compute_confidence(result) >= 0.90

    def test_medium_confidence_both_ocr(self):
        result = self._make_result(email="a@b.com", phone="1234567890", email_src=SourceType.POSTER_OCR, phone_src=SourceType.POSTER_OCR)
        score = compute_confidence(result)
        assert 0.60 <= score <= 0.85

    def test_partial_confidence_email_only(self):
        result = self._make_result(email="a@b.com", email_src=SourceType.DIRECT)
        score = compute_confidence(result)
        assert 0.50 < score < 0.90

    def test_low_confidence_name_only(self):
        result = self._make_result(name="HackX 2025")
        assert compute_confidence(result) <= 0.50

    def test_zero_confidence_nothing(self):
        assert compute_confidence(ExtractionResult()) == 0.0


def _mock_llm(name="HackFest 2025", organizer="IIT Madras", email="hack@iitm.ac.in", phone="9123456789"):
    llm = MagicMock()
    llm.extract_hackathon_info.return_value = {"name": name, "organizer": organizer, "email": email, "phone": phone}
    llm.analyse_links_for_contact.return_value = None
    return llm


class TestDirectStrategy:
    def test_extracts_all_fields(self):
        from strategies.strategy_direct import DirectExtractionStrategy

        strategy = DirectExtractionStrategy(_mock_llm())
        result = strategy.run(AgentInput(page_text="Contact: hack@iitm.ac.in  9123456789  HackFest 2025"))
        assert result.success is True
        assert result.email != ""

    def test_empty_page_text(self):
        from strategies.strategy_direct import DirectExtractionStrategy

        strategy = DirectExtractionStrategy(_mock_llm(name="", organizer="", email="", phone=""))
        result = strategy.run(AgentInput(page_text=""))
        assert result.success is False


class TestDescriptionStrategy:
    def test_extracts_from_description(self):
        from strategies.strategy_description import DescriptionAnalysisStrategy

        strategy = DescriptionAnalysisStrategy(_mock_llm())
        result = strategy.run(AgentInput(description_text="Join HackFest at IIT Madras. Email: hack@iitm.ac.in"))
        assert result.success is True

    def test_empty_description(self):
        from strategies.strategy_description import DescriptionAnalysisStrategy

        strategy = DescriptionAnalysisStrategy(_mock_llm(email="", phone=""))
        result = strategy.run(AgentInput(description_text=""))
        assert result.success is False


class TestPatternStrategy:
    def test_finds_contact_in_combined_text(self):
        from strategies.strategy_pattern import PatternInferenceStrategy

        strategy = PatternInferenceStrategy(_mock_llm())
        result = strategy.run(AgentInput(page_text="Welcome to HackX", description_text="Contact us: organizer@hackx.com  9876543210"))
        assert result.success is True


class TestOCRStrategy:
    def test_uses_presupplied_ocr_text(self):
        from strategies.strategy_ocr import PosterOCRStrategy

        strategy = PosterOCRStrategy(_mock_llm())
        result = strategy.run(AgentInput(ocr_text="HACKATHON 2025\nContact: ocr@event.com\n9000000000"))
        assert result.success is True

    def test_empty_ocr(self):
        from strategies.strategy_ocr import PosterOCRStrategy

        strategy = PosterOCRStrategy(_mock_llm(email="", phone=""))
        result = strategy.run(AgentInput())
        assert result.success is False


class TestOrchestrator:
    def _make_agent(self, llm):
        from agent.orchestrator import HackathonAgent
        from strategies.strategy_direct import DirectExtractionStrategy
        from strategies.strategy_description import DescriptionAnalysisStrategy
        from strategies.strategy_pattern import PatternInferenceStrategy
        from strategies.strategy_ocr import PosterOCRStrategy
        from strategies.strategy_external_links import ExternalLinkCrawlStrategy

        agent = HackathonAgent.__new__(HackathonAgent)
        agent.llm = llm
        agent._strategies = [
            DirectExtractionStrategy(llm),
            DescriptionAnalysisStrategy(llm),
            PatternInferenceStrategy(llm),
            PosterOCRStrategy(llm),
            ExternalLinkCrawlStrategy(llm),
        ]
        return agent

    def test_full_run_success(self):
        agent = self._make_agent(_mock_llm())
        result = agent.run(AgentInput(page_text="HackFest 2025 by IIT Madras.\nEmail: hack@iitm.ac.in  Ph: 9123456789"))
        assert result.confidence > 0
        assert result.name != "" or result.email != ""

    def test_no_data_returns_zero_confidence(self):
        agent = self._make_agent(_mock_llm(name="", organizer="", email="", phone=""))
        result = agent.run(AgentInput())
        assert result.confidence == 0.0
        assert result.source == SourceType.NOT_FOUND

    def test_early_termination_when_both_found(self):
        agent = self._make_agent(_mock_llm())
        result = agent.run(AgentInput(page_text="Event: CodeSprint\nEmail: cs@uni.edu\nPhone: 9000000001"))
        assert result.cycle_count <= 3

    def test_result_to_dict_keys(self):
        agent = self._make_agent(_mock_llm())
        result = agent.run(AgentInput(page_text="hack@test.com 9876543210 HackX VIT"))
        data = result.to_dict()
        assert all(key in data for key in ["name", "organizer", "email", "phone", "source", "confidence"])
