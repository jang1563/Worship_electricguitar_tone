"""tone_assistant.py 유닛 테스트"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.tone_assistant import (
    detect_guitar_type,
    ToneRecommendation,
    GUITAR_MODEL_KEYWORDS,
)
from src.tone_templates import GuitarType, WorshipStyle
from src.description_parser import ConfidenceLevel


class TestDetectGuitarType:
    """기타 타입 감지 테스트"""

    def test_sss_detection(self):
        assert detect_guitar_type("멕시코 펜더 스트랫 SSS") == GuitarType.SSS
        assert detect_guitar_type("Fender Player Strat SSS") == GuitarType.SSS
        assert detect_guitar_type("멕펜 스트랫") == GuitarType.SSS

    def test_hss_detection(self):
        assert detect_guitar_type("Fender Strat HSS") == GuitarType.HSS

    def test_hh_detection(self):
        assert detect_guitar_type("Gibson Les Paul") == GuitarType.HH
        assert detect_guitar_type("레스폴") == GuitarType.HH
        assert detect_guitar_type("PRS Custom 24") == GuitarType.HH

    def test_filtertron_detection(self):
        assert detect_guitar_type("Gretsch Electromatic") == GuitarType.FILTERTRON
        assert detect_guitar_type("그레치 White Falcon") == GuitarType.FILTERTRON

    def test_p90_detection(self):
        assert detect_guitar_type("Epiphone Casino P90") == GuitarType.P90

    def test_single_tele_detection(self):
        assert detect_guitar_type("Fender Telecaster") == GuitarType.SINGLE
        assert detect_guitar_type("텔레캐스터") == GuitarType.SINGLE

    def test_unknown_defaults_to_sss(self):
        assert detect_guitar_type("Unknown Guitar Model") == GuitarType.SSS
        assert detect_guitar_type("") == GuitarType.SSS

    def test_case_insensitive(self):
        assert detect_guitar_type("FENDER TELECASTER") == GuitarType.SINGLE
        assert detect_guitar_type("gibson LES PAUL") == GuitarType.HH


class TestToneRecommendation:
    """ToneRecommendation 데이터클래스 테스트"""

    def test_basic_creation(self):
        rec = ToneRecommendation(
            youtube_url="https://youtube.com/watch?v=test",
            guitar_type=GuitarType.SSS,
            guitar_model="Fender Strat SSS",
        )
        assert rec.youtube_url == "https://youtube.com/watch?v=test"
        assert rec.guitar_type == GuitarType.SSS
        assert rec.overall_confidence == ConfidenceLevel.MEDIUM
        assert rec.warnings == []
        assert rec.info_messages == []

    def test_to_dict(self):
        rec = ToneRecommendation(
            youtube_url="https://youtube.com/watch?v=test",
            guitar_type=GuitarType.SSS,
            guitar_model="Fender Strat SSS",
        )
        d = rec.to_dict()
        assert d["input"]["youtube_url"] == "https://youtube.com/watch?v=test"
        assert d["input"]["guitar_type"] == "sss"
        assert d["confidence"] == ConfidenceLevel.MEDIUM.value

    def test_to_dict_with_none_fields(self):
        rec = ToneRecommendation(
            youtube_url="test",
            guitar_type=GuitarType.SSS,
            guitar_model="test",
        )
        d = rec.to_dict()
        assert d["video_info"]["title"] is None
        assert d["credits"] is None


class TestGuitarModelKeywords:
    """기타 모델 키워드 매핑 테스트"""

    def test_all_guitar_types_have_keywords(self):
        for guitar_type in GuitarType:
            assert guitar_type in GUITAR_MODEL_KEYWORDS, f"{guitar_type}: 키워드 누락"

    def test_no_empty_keyword_lists(self):
        for guitar_type, keywords in GUITAR_MODEL_KEYWORDS.items():
            assert len(keywords) > 0, f"{guitar_type}: 빈 키워드 리스트"

    def test_keywords_are_lowercase(self):
        for guitar_type, keywords in GUITAR_MODEL_KEYWORDS.items():
            for kw in keywords:
                assert kw == kw.lower(), f"{guitar_type}: '{kw}'가 소문자가 아님"
