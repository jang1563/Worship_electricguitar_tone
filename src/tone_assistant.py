"""
Worship Electric Guitar Tone Assistant - 메인 통합 모듈

YouTube URL + 기타 모델 → 톤 세팅 추천

=== 오디오 분석 기반 동적 시스템 ===
- 오디오 분석이 PRIMARY 소스
- 아티스트/스타일 감지는 참고용 힌트로만 사용
"""

import logging
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

from .youtube_metadata import extract_metadata, VideoMetadata, YouTubeMetadataError
from .description_parser import (
    parse_description,
    parse_song_info_from_title,
    ParsedCredits,
    ConfidenceLevel,
)
from .tone_templates import (
    GuitarType,
    WorshipStyle,
    ToneTemplate,
    detect_style_from_artist,
    get_template_for_style,
    apply_guitar_corrections,
    apply_audio_analysis_to_template,
    GUITAR_CORRECTIONS,
)
from .config import GUITAR_MODEL_KEYWORDS as _GUITAR_KEYWORDS_CONFIG
from .confidence_scorer import calculate_confidence, ConfidenceBreakdown

# 오디오 분석 (필수)
try:
    from .audio_analyzer import AudioAnalyzer, ToneCharacteristics, format_analysis_report
    AUDIO_ANALYSIS_AVAILABLE = True
except ImportError:
    AUDIO_ANALYSIS_AVAILABLE = False
    AudioAnalyzer = None
    ToneCharacteristics = None

# 오디오 기반 동적 생성기
try:
    from .audio_driven_generator import (
        generate_settings_from_audio,
        audio_settings_to_template,
        analyze_and_generate,
    )
    AUDIO_DRIVEN_AVAILABLE = True
except ImportError:
    AUDIO_DRIVEN_AVAILABLE = False

logger = logging.getLogger(__name__)


@dataclass
class ToneRecommendation:
    """완전한 톤 추천 결과"""

    # 입력 정보
    youtube_url: str
    guitar_type: GuitarType
    guitar_model: str  # 사용자가 입력한 기타 모델명

    # 영상 정보
    video_metadata: Optional[VideoMetadata] = None
    parsed_credits: Optional[ParsedCredits] = None
    song_info: Optional[Dict[str, str]] = None

    # 오디오 분석 결과 (선택적)
    audio_analysis: Optional[Any] = None  # ToneCharacteristics

    # 추천 결과
    detected_style: Optional[WorshipStyle] = None
    tone_template: Optional[ToneTemplate] = None

    # 메시지
    warnings: List[str] = field(default_factory=list)
    info_messages: List[str] = field(default_factory=list)

    # 신뢰도
    overall_confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM
    confidence_breakdown: Optional[ConfidenceBreakdown] = None

    def to_dict(self) -> dict:
        """API 응답용 딕셔너리 변환"""
        return {
            "input": {
                "youtube_url": self.youtube_url,
                "guitar_type": self.guitar_type.value,
                "guitar_model": self.guitar_model,
            },
            "video_info": {
                "title": self.video_metadata.title if self.video_metadata else None,
                "channel": self.video_metadata.channel if self.video_metadata else None,
                "duration": self.video_metadata.duration if self.video_metadata else None,
            },
            "song_info": self.song_info,
            "credits": self.parsed_credits.to_dict() if self.parsed_credits else None,
            "detected_style": self.detected_style.value if self.detected_style else None,
            "template_name": self.tone_template.name if self.tone_template else None,
            "warnings": self.warnings,
            "info": self.info_messages,
            "confidence": self.overall_confidence.value,
            "confidence_breakdown": self.confidence_breakdown.to_dict() if self.confidence_breakdown else None,
        }


# === 기타 모델 파싱 ===

# config.py에서 키워드 로드 → GuitarType enum 키로 변환
GUITAR_MODEL_KEYWORDS = {
    GuitarType[k]: v for k, v in _GUITAR_KEYWORDS_CONFIG.items()
}


def detect_guitar_type(model_name: str) -> GuitarType:
    """기타 모델명에서 픽업 타입 추론"""
    model_lower = model_name.lower()

    for guitar_type, keywords in GUITAR_MODEL_KEYWORDS.items():
        for keyword in keywords:
            if keyword in model_lower:
                return guitar_type

    # 기본값: SSS (가장 보수적인 세팅)
    return GuitarType.SSS


# === 메인 함수 ===

def generate_tone_recommendation(
    youtube_url: str,
    guitar_model: str,
    guitar_type: Optional[GuitarType] = None,
    enable_audio_analysis: bool = True,  # 기본값 True로 변경
    audio_duration_limit: float = 0,     # 0 = 전체 분석
    audio_first: bool = True,            # 오디오 분석 우선 모드
) -> ToneRecommendation:
    """
    YouTube URL과 기타 모델로 톤 세팅 추천 생성

    === 오디오 분석 우선 모드 (audio_first=True) ===
    1. 오디오 분석이 PRIMARY 소스
    2. 아티스트/스타일은 참고용 힌트로만 사용
    3. 모든 세팅이 실제 오디오 특성에서 동적 생성

    Args:
        youtube_url: YouTube 영상 URL
        guitar_model: 기타 모델명 (예: "멕시코 펜더 스트랫 SSS")
        guitar_type: 기타 타입 (None이면 모델명에서 추론)
        enable_audio_analysis: 오디오 분석 활성화 (기본 True)
        audio_duration_limit: 오디오 분석 시간 제한 (0 = 전체)
        audio_first: 오디오 분석 우선 모드 (기본 True)

    Returns:
        ToneRecommendation 객체
    """

    # 1. 기타 타입 결정
    if guitar_type is None:
        guitar_type = detect_guitar_type(guitar_model)
        logger.info(f"Detected guitar type: {guitar_type.value}")

    result = ToneRecommendation(
        youtube_url=youtube_url,
        guitar_type=guitar_type,
        guitar_model=guitar_model,
    )

    # 2. YouTube 메타데이터 추출
    try:
        metadata = extract_metadata(youtube_url)
        result.video_metadata = metadata
        result.info_messages.append(f"영상 정보 추출 완료: {metadata.title}")
        logger.info(f"Extracted metadata: {metadata.title}")
    except YouTubeMetadataError as e:
        result.warnings.append(f"영상 정보를 가져올 수 없습니다: {e}")
        result.overall_confidence = ConfidenceLevel.LOW
        logger.warning(f"Metadata extraction failed: {e}")

    # 3. 설명란 파싱 (참고용)
    if result.video_metadata:
        credits = parse_description(
            result.video_metadata.description,
            result.video_metadata.title
        )
        result.parsed_credits = credits

        if credits.electric_guitarist:
            result.info_messages.append(
                f"일렉 기타리스트 (참고): {credits.electric_guitarist.value}"
            )

        # 곡 정보 추출
        song_info = parse_song_info_from_title(result.video_metadata.title)
        result.song_info = song_info

    # 4. 스타일 감지 (참고용 힌트)
    style_hint = None
    artist_hint = None

    if result.video_metadata:
        artist_hint = result.video_metadata.channel
        style_hint = detect_style_from_artist(result.video_metadata.channel)
        if not style_hint and result.song_info and result.song_info.get("team"):
            style_hint = detect_style_from_artist(result.song_info["team"])
            artist_hint = result.song_info["team"]

    if style_hint:
        result.detected_style = style_hint
        result.info_messages.append(f"아티스트 스타일 힌트: {style_hint.value}")
    else:
        style_hint = WorshipStyle.MODERN_WORSHIP
        result.detected_style = style_hint

    # === 오디오 분석 우선 모드 ===
    if audio_first and enable_audio_analysis and AUDIO_ANALYSIS_AVAILABLE and AUDIO_DRIVEN_AVAILABLE:
        try:
            logger.info("=== 오디오 분석 우선 모드 ===")
            logger.info("Starting audio analysis (PRIMARY source)...")

            analyzer = AudioAnalyzer(use_essentia=False)
            audio_result = analyzer.analyze_from_youtube(
                youtube_url,
                duration_limit=audio_duration_limit if audio_duration_limit > 0 else None,
                cleanup=True
            )
            result.audio_analysis = audio_result

            result.info_messages.append(
                f"[PRIMARY] 오디오 분석 완료"
            )
            result.info_messages.append(
                f"  - 앰프 캐릭터: {audio_result.amp_character.value}"
            )
            result.info_messages.append(
                f"  - 게인 레벨: {audio_result.dynamics.estimated_gain_level.value}"
            )
            result.info_messages.append(
                f"  - BPM: {audio_result.temporal.bpm:.0f}"
            )

            # 오디오 분석에서 동적으로 템플릿 생성
            template = analyze_and_generate(
                audio_analysis=audio_result,
                guitar_type=guitar_type,
                artist_hint=artist_hint,
                style_hint=style_hint,
            )

            amp_block = next(
                (b for b in template.signal_chain if b.block_type == "amp"), None
            )
            amp_name = amp_block.model.value if amp_block else "Unknown"
            result.info_messages.append(
                f"[PRIMARY] 오디오 기반 동적 세팅 생성: {amp_name}"
            )

            # 기타 타입 보정
            template = apply_guitar_corrections(template, guitar_type)

            result.tone_template = template

            logger.info(f"Audio-driven template generated: {audio_result.amp_character.value}")

        except Exception as e:
            logger.warning(f"Audio analysis failed, falling back to style-based: {e}")
            result.warnings.append(f"오디오 분석 실패, 스타일 기반으로 폴백: {str(e)}")
            # 폴백: 스타일 기반 템플릿
            template = _generate_style_based_template(
                style_hint, guitar_type, result
            )
            result.tone_template = template

    else:
        # 오디오 분석 비활성화 또는 불가능: 스타일 기반 템플릿 사용
        if not AUDIO_ANALYSIS_AVAILABLE:
            result.warnings.append("오디오 분석 라이브러리가 설치되지 않았습니다 (pip install librosa)")

        template = _generate_style_based_template(
            style_hint, guitar_type, result
        )
        result.tone_template = template

    # === 신뢰도 점수 계산 (confidence_scorer 기반) ===
    confidence = calculate_confidence(
        audio_analysis=result.audio_analysis,
        enhanced_analysis_used=False,
        video_title=result.video_metadata.title if result.video_metadata else None,
        video_channel=result.video_metadata.channel if result.video_metadata else None,
        parsed_credits=result.parsed_credits,
        style_matched=(style_hint is not None and style_hint != WorshipStyle.MODERN_WORSHIP),
        section_detection_result=None,
    )
    result.confidence_breakdown = confidence
    result.overall_confidence = confidence.confidence_level

    return result


def _generate_style_based_template(
    style: WorshipStyle,
    guitar_type: GuitarType,
    result: ToneRecommendation,
) -> ToneTemplate:
    """스타일 기반 템플릿 생성 (폴백용)"""

    result.info_messages.append(f"[FALLBACK] 스타일 기반 템플릿: {style.value}")

    template = get_template_for_style(style)
    template = apply_guitar_corrections(template, guitar_type)

    if guitar_type in GUITAR_CORRECTIONS:
        corrections = GUITAR_CORRECTIONS[guitar_type]
        result.info_messages.append(
            f"기타 타입 보정: {corrections['description']}"
        )

    return template


def format_recommendation_as_markdown(rec: ToneRecommendation) -> str:
    """추천 결과를 마크다운 형식으로 포맷"""

    lines = []

    # 헤더
    lines.append("# 톤 세팅 추천 결과\n")

    # 영상 정보
    if rec.video_metadata:
        lines.append("## 영상 정보")
        lines.append(f"- **제목**: {rec.video_metadata.title}")
        lines.append(f"- **채널**: {rec.video_metadata.channel}")
        if rec.song_info:
            if rec.song_info.get("song"):
                lines.append(f"- **곡명**: {rec.song_info['song']}")
        lines.append("")

    # 크레딧
    if rec.parsed_credits:
        credits = rec.parsed_credits.to_dict()
        if credits:
            lines.append("## 세션 정보 (설명란에서 추출)")
            for key, value in credits.items():
                key_kr = {
                    "electric_guitarist": "일렉 기타",
                    "acoustic_guitarist": "어쿠스틱 기타",
                    "worship_leader": "워십 리더",
                    "keyboardist": "키보드",
                    "bassist": "베이스",
                    "drummer": "드럼",
                }.get(key, key)
                lines.append(f"- **{key_kr}**: {value}")
            lines.append("")

    # 기타 정보
    lines.append("## 사용 기타")
    lines.append(f"- **모델**: {rec.guitar_model}")
    lines.append(f"- **타입**: {rec.guitar_type.value}")
    lines.append("")

    # 스타일
    lines.append("## 감지된 스타일")
    lines.append(f"- {rec.detected_style.value if rec.detected_style else 'Unknown'}")
    lines.append(f"- 신뢰도: {rec.overall_confidence.value}")
    lines.append("")

    # 경고/정보
    if rec.warnings:
        lines.append("## ⚠️ 주의사항")
        for w in rec.warnings:
            lines.append(f"- {w}")
        lines.append("")

    # 톤 템플릿
    if rec.tone_template:
        template = rec.tone_template
        lines.append(f"## 추천 세팅: {template.name}")
        lines.append(f"_{template.description}_\n")

        # 시그널 체인
        lines.append("### Signal Chain")
        lines.append("| 순서 | 블록 | 모델 | 신뢰도 |")
        lines.append("|------|------|------|--------|")
        for i, block in enumerate(template.signal_chain, 1):
            lines.append(
                f"| {i} | {block.block_type} | {block.model.value} | {block.model.confidence.value} |"
            )
        lines.append("")

        # 물리 세팅
        lines.append("### 기타 물리 세팅")
        lines.append(f"- **픽업 위치**: {template.recommended_pickup}")
        lines.append(f"- **톤 노브**: {template.recommended_tone_knob}")
        lines.append(f"- **볼륨**: {template.recommended_volume}")
        lines.append("")

        # 스냅샷
        lines.append("### 스냅샷")
        for snap in template.snapshots:
            lines.append(f"- **{snap.name}**: {snap.description}")
        lines.append("")

    # 면책 조항
    lines.append("---")
    lines.append("*이 세팅은 영상 메타데이터, 장르 분석, 기타 특성을 기반으로 생성되었습니다.*")
    lines.append("*실제 연주자의 장비/세팅과 다를 수 있으니 연주하면서 조정해주세요.*")

    return "\n".join(lines)


# === 테스트 ===
if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)

    # 기본 테스트
    if len(sys.argv) < 2:
        # GIFTED 영상으로 테스트
        test_url = "https://www.youtube.com/watch?v=f-GNJSX3VPQ"
        test_guitar = "멕시코 펜더 스트랫 SSS"
    else:
        test_url = sys.argv[1]
        test_guitar = sys.argv[2] if len(sys.argv) > 2 else "멕시코 펜더 스트랫 SSS"

    print(f"테스트 URL: {test_url}")
    print(f"테스트 기타: {test_guitar}")
    print("=" * 60)

    try:
        result = generate_tone_recommendation(test_url, test_guitar)
        print(format_recommendation_as_markdown(result))
    except Exception as e:
        print(f"오류: {e}")
        import traceback
        traceback.print_exc()
