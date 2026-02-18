"""
confidence_scorer.py 유닛 테스트

신뢰도 점수 계산 로직 검증
"""

import pytest
from unittest.mock import MagicMock
from dataclasses import dataclass, field
from typing import List, Optional

from src.confidence_scorer import (
    ConfidenceBreakdown,
    calculate_confidence,
    map_score_to_level,
    _score_audio_quality,
    _score_demucs_quality,
    _score_metadata_quality,
    _score_credits_quality,
    _score_section_quality,
    SCORE_AUDIO_ANALYSIS_MAX,
    SCORE_ENHANCED_ANALYSIS_MAX,
    SCORE_YOUTUBE_METADATA_MAX,
    SCORE_MUSICIAN_CREDITS_MAX,
    SCORE_STYLE_MATCH_MAX,
    SCORE_SECTION_DETECTION_MAX,
)
from src.description_parser import ConfidenceLevel


# ============================================================
# Helpers
# ============================================================

def _make_analysis(source_type="full_mix", amp_confidence=0.4,
                   fallback_used=False, warnings=None):
    """가짜 ToneCharacteristics 객체 생성"""
    metadata = MagicMock()
    metadata.source_type = source_type
    metadata.fallback_used = fallback_used
    metadata.warnings = warnings or []

    analysis = MagicMock()
    analysis.metadata = metadata
    analysis.amp_confidence = amp_confidence
    analysis.gain_confidence = 0.0  # gain_confidence는 dynamics 안에 있지만 getattr로 접근
    return analysis


def _make_credits(electric=None, acoustic=None, guitarist=None):
    """가짜 ParsedCredits 객체 생성"""
    c = MagicMock()
    c.electric_guitarist = electric
    c.acoustic_guitarist = acoustic
    c.guitarist = guitarist
    return c


def _make_sections(n_sections, n_types):
    """가짜 섹션 감지 결과 생성"""
    types = ["verse", "chorus", "bridge", "intro", "outro"]
    result = MagicMock()
    sections = []
    for i in range(n_sections):
        s = MagicMock()
        s.section_type = MagicMock()
        s.section_type.value = types[i % min(n_types, len(types))]
        sections.append(s)
    result.sections = sections
    return result


# ============================================================
# map_score_to_level Tests
# ============================================================

class TestMapScoreToLevel:
    def test_high(self):
        assert map_score_to_level(80) == ConfidenceLevel.HIGH
        assert map_score_to_level(100) == ConfidenceLevel.HIGH

    def test_medium(self):
        assert map_score_to_level(50) == ConfidenceLevel.MEDIUM
        assert map_score_to_level(79) == ConfidenceLevel.MEDIUM

    def test_low(self):
        assert map_score_to_level(25) == ConfidenceLevel.LOW
        assert map_score_to_level(49) == ConfidenceLevel.LOW

    def test_guess(self):
        assert map_score_to_level(0) == ConfidenceLevel.GUESS
        assert map_score_to_level(24) == ConfidenceLevel.GUESS


# ============================================================
# ConfidenceBreakdown Tests
# ============================================================

class TestConfidenceBreakdown:
    def test_total_score(self):
        b = ConfidenceBreakdown(
            audio_analysis_score=30,
            enhanced_analysis_score=10,
            youtube_metadata_score=10,
            musician_credits_score=10,
            style_match_score=10,
            section_detection_score=8,
        )
        assert b.total_score == 78

    def test_confidence_level_property(self):
        b = ConfidenceBreakdown(audio_analysis_score=35, style_match_score=10,
                                youtube_metadata_score=15, section_detection_score=10,
                                musician_credits_score=15, enhanced_analysis_score=15)
        assert b.confidence_level == ConfidenceLevel.HIGH

    def test_to_dict(self):
        b = ConfidenceBreakdown(audio_analysis_score=20)
        d = b.to_dict()
        assert "total_score" in d
        assert "level" in d
        assert "breakdown" in d
        assert d["breakdown"]["audio_analysis"] == 20

    def test_empty_breakdown_is_guess(self):
        b = ConfidenceBreakdown()
        assert b.total_score == 0
        assert b.confidence_level == ConfidenceLevel.GUESS


# ============================================================
# _score_audio_quality Tests
# ============================================================

class TestScoreAudioQuality:
    def test_guitar_isolated_higher_than_full_mix(self):
        iso = _make_analysis(source_type="guitar_isolated", amp_confidence=0.4)
        mix = _make_analysis(source_type="full_mix", amp_confidence=0.4)
        score_iso, _ = _score_audio_quality(iso)
        score_mix, _ = _score_audio_quality(mix)
        assert score_iso > score_mix

    def test_higher_amp_confidence_higher_score(self):
        low = _make_analysis(amp_confidence=0.1)
        high = _make_analysis(amp_confidence=0.9)
        score_low, _ = _score_audio_quality(low)
        score_high, _ = _score_audio_quality(high)
        assert score_high >= score_low

    def test_fallback_penalty(self):
        normal = _make_analysis(fallback_used=False)
        fallback = _make_analysis(fallback_used=True)
        score_normal, _ = _score_audio_quality(normal)
        score_fallback, _ = _score_audio_quality(fallback)
        assert score_fallback < score_normal

    def test_warnings_penalty(self):
        clean = _make_analysis(warnings=[])
        warn = _make_analysis(warnings=["w1", "w2", "w3"])
        score_clean, _ = _score_audio_quality(clean)
        score_warn, _ = _score_audio_quality(warn)
        assert score_warn < score_clean

    def test_never_exceeds_max(self):
        best = _make_analysis(source_type="guitar_isolated", amp_confidence=1.0)
        best.gain_confidence = 1.0
        score, _ = _score_audio_quality(best)
        assert score <= SCORE_AUDIO_ANALYSIS_MAX


# ============================================================
# _score_demucs_quality Tests
# ============================================================

class TestScoreDemucsQuality:
    def test_guitar_isolated_max_score(self):
        analysis = _make_analysis(source_type="guitar_isolated")
        score, detail = _score_demucs_quality(analysis)
        assert score == SCORE_ENHANCED_ANALYSIS_MAX

    def test_full_mix_partial_score(self):
        analysis = _make_analysis(source_type="full_mix")
        score, _ = _score_demucs_quality(analysis)
        assert 0 < score < SCORE_ENHANCED_ANALYSIS_MAX


# ============================================================
# _score_metadata_quality Tests
# ============================================================

class TestScoreMetadataQuality:
    def test_both_present_max(self):
        score, _ = _score_metadata_quality("제목", "채널")
        assert score == SCORE_YOUTUBE_METADATA_MAX

    def test_title_only(self):
        score, _ = _score_metadata_quality("제목", None)
        assert 0 < score < SCORE_YOUTUBE_METADATA_MAX

    def test_channel_only(self):
        score, _ = _score_metadata_quality(None, "채널")
        assert 0 < score < SCORE_YOUTUBE_METADATA_MAX

    def test_neither(self):
        score, _ = _score_metadata_quality(None, None)
        assert score == 0


# ============================================================
# _score_credits_quality Tests
# ============================================================

class TestScoreCreditsQuality:
    def test_electric_guitarist_present(self):
        credits = _make_credits(electric="홍길동")
        score, detail = _score_credits_quality(credits)
        assert score >= 10
        assert "일렉기타" in detail

    def test_acoustic_guitarist_present(self):
        credits = _make_credits(acoustic="김철수")
        score, _ = _score_credits_quality(credits)
        assert score >= 5

    def test_no_guitarist_zero(self):
        credits = _make_credits()
        score, detail = _score_credits_quality(credits)
        assert score == 0
        assert "없음" in detail

    def test_never_exceeds_max(self):
        credits = _make_credits(electric="A", acoustic="B", guitarist="C")
        score, _ = _score_credits_quality(credits)
        assert score <= SCORE_MUSICIAN_CREDITS_MAX


# ============================================================
# _score_section_quality Tests
# ============================================================

class TestScoreSectionQuality:
    def test_ideal_sections(self):
        result = _make_sections(n_sections=5, n_types=5)
        score, detail = _score_section_quality(result)
        assert score == SCORE_SECTION_DETECTION_MAX

    def test_few_sections_lower_score(self):
        result = _make_sections(n_sections=2, n_types=2)
        score, _ = _score_section_quality(result)
        assert score < SCORE_SECTION_DETECTION_MAX

    def test_low_diversity_lower_score(self):
        result = _make_sections(n_sections=5, n_types=1)
        score, _ = _score_section_quality(result)
        assert score < SCORE_SECTION_DETECTION_MAX

    def test_no_sections_zero(self):
        result = MagicMock()
        result.sections = []
        score, _ = _score_section_quality(result)
        assert score == 0

    def test_no_sections_attribute(self):
        """sections 속성이 없는 경우"""
        result = MagicMock(spec=[])
        score, _ = _score_section_quality(result)
        assert score == 0


# ============================================================
# calculate_confidence Integration Tests
# ============================================================

class TestCalculateConfidence:
    def test_all_components_present(self):
        analysis = _make_analysis(source_type="guitar_isolated", amp_confidence=0.5)
        credits = _make_credits(electric="테스터")
        sections = _make_sections(5, 4)

        breakdown = calculate_confidence(
            audio_analysis=analysis,
            enhanced_analysis_used=True,
            video_title="워십 기타",
            video_channel="테스트채널",
            parsed_credits=credits,
            style_matched=True,
            section_detection_result=sections,
        )

        assert breakdown.total_score > 50
        assert breakdown.audio_analysis_score > 0
        assert breakdown.enhanced_analysis_score > 0
        assert breakdown.youtube_metadata_score > 0
        assert breakdown.musician_credits_score > 0
        assert breakdown.style_match_score == SCORE_STYLE_MATCH_MAX
        assert breakdown.section_detection_score > 0

    def test_nothing_provided(self):
        breakdown = calculate_confidence()
        assert breakdown.total_score == 0
        assert breakdown.confidence_level == ConfidenceLevel.GUESS

    def test_audio_only(self):
        analysis = _make_analysis()
        breakdown = calculate_confidence(audio_analysis=analysis)
        assert breakdown.audio_analysis_score > 0
        assert breakdown.enhanced_analysis_score == 0

    def test_style_match_adds_fixed_score(self):
        b1 = calculate_confidence(style_matched=False)
        b2 = calculate_confidence(style_matched=True)
        assert b2.total_score - b1.total_score == SCORE_STYLE_MATCH_MAX

    def test_score_weights_sum_to_100(self):
        """가중치 합계 검증"""
        total = (SCORE_AUDIO_ANALYSIS_MAX + SCORE_ENHANCED_ANALYSIS_MAX +
                 SCORE_YOUTUBE_METADATA_MAX + SCORE_MUSICIAN_CREDITS_MAX +
                 SCORE_STYLE_MATCH_MAX + SCORE_SECTION_DETECTION_MAX)
        assert total == 100
