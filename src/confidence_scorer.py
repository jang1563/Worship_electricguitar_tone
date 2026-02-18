"""
신뢰도 점수 계산 모듈

톤 추천의 신뢰도를 0-100 점수로 계산하고 ConfidenceLevel에 매핑

v2: 이진(실행 여부) 점수 → 품질 기반 점수로 개선
- 오디오 분석: amp_confidence, gain_confidence, source_type 반영
- Demucs 분리: 분리 성공 + 에너지 비율 반영
- 섹션 감지: 감지된 구간 수와 구조 다양성 반영
"""

import logging
from dataclasses import dataclass, field
from typing import Optional, Any, Dict, List

from .description_parser import ConfidenceLevel, ParsedCredits

logger = logging.getLogger(__name__)

# 점수 가중치 (총합 100)
SCORE_AUDIO_ANALYSIS_MAX = 35   # 오디오 분석 품질에 따라 0-35
SCORE_ENHANCED_ANALYSIS_MAX = 15  # Demucs 분리 품질에 따라 0-15
SCORE_YOUTUBE_METADATA_MAX = 15   # YouTube 메타데이터 품질에 따라 0-15
SCORE_MUSICIAN_CREDITS_MAX = 15   # 크레딧 추출 품질에 따라 0-15
SCORE_STYLE_MATCH_MAX = 10        # 스타일 매칭 성공 여부
SCORE_SECTION_DETECTION_MAX = 10  # 섹션 감지 품질에 따라 0-10


@dataclass
class ConfidenceBreakdown:
    """신뢰도 점수 상세 내역"""
    audio_analysis_score: int = 0
    enhanced_analysis_score: int = 0
    youtube_metadata_score: int = 0
    musician_credits_score: int = 0
    style_match_score: int = 0
    section_detection_score: int = 0

    # 품질 상세 (디버그/설명용)
    quality_details: Dict[str, str] = field(default_factory=dict)

    @property
    def total_score(self) -> int:
        return (
            self.audio_analysis_score
            + self.enhanced_analysis_score
            + self.youtube_metadata_score
            + self.musician_credits_score
            + self.style_match_score
            + self.section_detection_score
        )

    @property
    def confidence_level(self) -> ConfidenceLevel:
        return map_score_to_level(self.total_score)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_score": self.total_score,
            "level": self.confidence_level.value,
            "breakdown": {
                "audio_analysis": self.audio_analysis_score,
                "enhanced_analysis": self.enhanced_analysis_score,
                "youtube_metadata": self.youtube_metadata_score,
                "musician_credits": self.musician_credits_score,
                "style_match": self.style_match_score,
                "section_detection": self.section_detection_score,
            },
            "quality_details": self.quality_details,
        }


def map_score_to_level(score: int) -> ConfidenceLevel:
    """점수 → ConfidenceLevel 매핑"""
    if score >= 80:
        return ConfidenceLevel.HIGH
    elif score >= 50:
        return ConfidenceLevel.MEDIUM
    elif score >= 25:
        return ConfidenceLevel.LOW
    else:
        return ConfidenceLevel.GUESS


def calculate_confidence(
    audio_analysis: Optional[Any] = None,
    enhanced_analysis_used: bool = False,
    video_title: Optional[str] = None,
    video_channel: Optional[str] = None,
    parsed_credits: Optional[ParsedCredits] = None,
    style_matched: bool = False,
    section_detection_result: Optional[Any] = None,
) -> ConfidenceBreakdown:
    """
    톤 추천 신뢰도 점수 계산 (품질 기반)

    Args:
        audio_analysis: 오디오 분석 결과 (ToneCharacteristics)
        enhanced_analysis_used: Demucs 기타 분리 사용 여부
        video_title: YouTube 영상 제목
        video_channel: YouTube 채널명
        parsed_credits: 설명란 파싱 결과
        style_matched: 스타일 매칭 성공 여부
        section_detection_result: 섹션 감지 결과
    """
    breakdown = ConfidenceBreakdown()

    # 1. 오디오 분석 품질 (0-35점)
    if audio_analysis is not None:
        score, detail = _score_audio_quality(audio_analysis)
        breakdown.audio_analysis_score = score
        breakdown.quality_details["audio_analysis"] = detail

    # 2. Enhanced 분석 - Demucs 분리 품질 (0-15점)
    if enhanced_analysis_used:
        score, detail = _score_demucs_quality(audio_analysis)
        breakdown.enhanced_analysis_score = score
        breakdown.quality_details["enhanced_analysis"] = detail

    # 3. YouTube 메타데이터 (0-15점)
    if video_title or video_channel:
        score, detail = _score_metadata_quality(video_title, video_channel)
        breakdown.youtube_metadata_score = score
        breakdown.quality_details["youtube_metadata"] = detail

    # 4. 세션 크레딧 (0-15점)
    if parsed_credits:
        score, detail = _score_credits_quality(parsed_credits)
        breakdown.musician_credits_score = score
        breakdown.quality_details["musician_credits"] = detail

    # 5. 스타일 매칭 (+10)
    if style_matched:
        breakdown.style_match_score = SCORE_STYLE_MATCH_MAX

    # 6. 섹션 감지 품질 (0-10점)
    if section_detection_result is not None:
        score, detail = _score_section_quality(section_detection_result)
        breakdown.section_detection_score = score
        breakdown.quality_details["section_detection"] = detail

    logger.info(f"신뢰도 점수: {breakdown.total_score}/100 → {breakdown.confidence_level.value}")
    return breakdown


def _score_audio_quality(analysis: Any) -> tuple:
    """
    오디오 분석 품질 점수 (0-35)

    source_type, amp_confidence, gain_confidence, fallback 사용 여부 등 반영
    """
    base_score = 15  # 분석이 실행되었다는 것만으로 기본 15점

    # metadata가 있으면 품질 정보 활용
    metadata = getattr(analysis, "metadata", None)
    details = []

    # source_type 보너스: guitar_isolated > full_mix
    if metadata and metadata.source_type == "guitar_isolated":
        base_score += 10
        details.append("기타 분리 완료")
    else:
        base_score += 3  # full_mix는 약간만
        details.append("풀 믹스 분석")

    # amp_confidence (0-1) → 0-5점
    amp_conf = getattr(analysis, "amp_confidence", 0.0)
    amp_score = int(amp_conf * 5)
    base_score += amp_score
    if amp_conf > 0:
        details.append(f"앰프 신뢰도 {amp_conf:.0%}")

    # gain_confidence (0-1) → 0-5점
    gain_conf = getattr(analysis, "gain_confidence", 0.0)
    gain_score = int(gain_conf * 5)
    base_score += gain_score
    if gain_conf > 0:
        details.append(f"게인 신뢰도 {gain_conf:.0%}")

    # fallback 사용 시 감점
    if metadata and metadata.fallback_used:
        base_score = max(10, base_score - 5)
        details.append("일부 폴백 사용")

    # warnings 있으면 감점
    if metadata and metadata.warnings:
        penalty = min(5, len(metadata.warnings))
        base_score = max(10, base_score - penalty)
        details.append(f"경고 {len(metadata.warnings)}건")

    score = min(SCORE_AUDIO_ANALYSIS_MAX, base_score)
    return score, "; ".join(details) if details else "기본 분석"


def _score_demucs_quality(analysis: Any) -> tuple:
    """Demucs 분리 품질 점수 (0-15)"""
    metadata = getattr(analysis, "metadata", None)

    if metadata and metadata.source_type == "guitar_isolated":
        return SCORE_ENHANCED_ANALYSIS_MAX, "Demucs 기타 분리 성공"
    else:
        # enhanced_analysis_used=True인데 실제 분리가 안 된 경우
        return 5, "Demucs 시도했으나 풀 믹스 분석"


def _score_metadata_quality(
    video_title: Optional[str],
    video_channel: Optional[str],
) -> tuple:
    """YouTube 메타데이터 품질 점수 (0-15)"""
    score = 0
    details = []

    if video_title:
        score += 8
        details.append("제목 있음")
    if video_channel:
        score += 7
        details.append("채널 있음")

    return min(SCORE_YOUTUBE_METADATA_MAX, score), "; ".join(details)


def _score_credits_quality(credits: ParsedCredits) -> tuple:
    """크레딧 품질 점수 (0-15)"""
    score = 0
    details = []

    if credits.electric_guitarist:
        score += 10
        details.append(f"일렉기타: {credits.electric_guitarist}")
    if credits.acoustic_guitarist:
        score += 5
        details.append(f"어쿠스틱: {credits.acoustic_guitarist}")
    if getattr(credits, "guitarist", None):
        score += 8
        details.append(f"기타: {credits.guitarist}")

    if score == 0:
        return 0, "기타리스트 정보 없음"

    return min(SCORE_MUSICIAN_CREDITS_MAX, score), "; ".join(details)


def _score_section_quality(result: Any) -> tuple:
    """섹션 감지 품질 점수 (0-10)"""
    sections = getattr(result, "sections", [])

    if not sections:
        return 0, "구간 없음"

    n = len(sections)

    # 구간 수: 3-10개가 이상적 → 만점, 너무 적거나 많으면 감점
    if 3 <= n <= 10:
        count_score = 5
    elif n < 3:
        count_score = 2
    else:
        count_score = 3

    # 구간 다양성: 서로 다른 타입 수
    section_types = set()
    for s in sections:
        st = getattr(s, "section_type", None)
        if st is not None:
            section_types.add(st.value if hasattr(st, "value") else str(st))

    diversity = len(section_types)
    if diversity >= 4:
        diversity_score = 5
    elif diversity >= 3:
        diversity_score = 4
    elif diversity >= 2:
        diversity_score = 3
    else:
        diversity_score = 1

    score = min(SCORE_SECTION_DETECTION_MAX, count_score + diversity_score)
    return score, f"{n}개 구간, {diversity}종류"
