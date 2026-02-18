"""통합 테스트 - 파이프라인 전체 흐름 검증

모듈 간 연동을 테스트합니다:
- 기타 타입 감지 → 템플릿 선택 → 보정 적용
- 아티스트 감지 → 스타일 매핑 → 템플릿 생성
- 체인 → HLX 변환 → 검증
- 설명란 파싱 → 크레딧 추출
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.tone_templates import (
    GuitarType,
    WorshipStyle,
    detect_style_from_artist,
    get_template_for_style,
    apply_guitar_corrections,
    ARTIST_STYLE_MAP,
)
from src.tone_assistant import (
    detect_guitar_type,
    ToneRecommendation,
    format_recommendation_as_markdown,
)
from src.description_parser import (
    parse_description,
    parse_song_info_from_title,
    ConfidenceLevel,
)
from src.hlx_exporter import (
    convert_chain_to_hlx,
    validate_hlx_structure,
    export_hlx_json,
    create_worship_preset,
    ModelIDMapper,
)
from src.config import GUITAR_MODEL_KEYWORDS, DEFAULT_LLM_MODELS
from src.errors import ErrorMessages


class TestGuitarToTemplateFlow:
    """기타 모델 → 타입 감지 → 템플릿 → 보정 전체 흐름"""

    @pytest.mark.parametrize("model,expected_type", [
        ("멕시코 펜더 스트랫 SSS", GuitarType.SSS),
        ("펜더 스트랫 HSS", GuitarType.HSS),
        ("깁슨 레스폴", GuitarType.HH),
        ("Gretsch Electromatic", GuitarType.FILTERTRON),
        ("펜더 텔레캐스터", GuitarType.SINGLE),
        ("Casino P90", GuitarType.P90),
    ])
    def test_guitar_detection_to_template(self, model, expected_type):
        """기타 감지 → 모든 스타일 템플릿에 보정 적용"""
        detected = detect_guitar_type(model)
        assert detected == expected_type

        for style in WorshipStyle:
            template = get_template_for_style(style)
            corrected = apply_guitar_corrections(template, detected)

            # 보정된 템플릿이 여전히 유효한 시그널 체인을 가짐
            assert len(corrected.signal_chain) > 0
            amp_blocks = [b for b in corrected.signal_chain if b.block_type == "amp"]
            assert len(amp_blocks) >= 1

    def test_sss_always_gets_ribbon_mic(self):
        """SSS 기타는 항상 121 Ribbon 마이크로 보정"""
        for style in WorshipStyle:
            template = get_template_for_style(style)
            corrected = apply_guitar_corrections(template, GuitarType.SSS)
            cab_block = next(
                (b for b in corrected.signal_chain if b.block_type == "cab"), None
            )
            if cab_block and "mic" in cab_block.settings:
                assert "121 Ribbon" in str(cab_block.settings["mic"].value)


class TestArtistToStyleFlow:
    """아티스트 감지 → 스타일 → 템플릿 전체 흐름"""

    @pytest.mark.parametrize("artist,expected_style", [
        ("GIFTED", WorshipStyle.AMBIENT),
        ("팀룩워십", WorshipStyle.BLUESY_ROCK),
        ("Hillsong United", WorshipStyle.MODERN_WORSHIP),
        ("Planetshakers", WorshipStyle.HIGH_ENERGY),
        ("어노인팅", WorshipStyle.TRADITIONAL),
    ])
    def test_artist_to_template(self, artist, expected_style):
        """아티스트 감지 → 올바른 스타일 템플릿"""
        style = detect_style_from_artist(artist)
        assert style == expected_style

        template = get_template_for_style(style)
        assert template.style == expected_style

    def test_artist_map_loaded_from_json(self):
        """JSON 데이터 파일에서 아티스트 맵이 로드됨"""
        assert len(ARTIST_STYLE_MAP) > 50  # 충분한 엔트리 로드
        assert "gifted" in ARTIST_STYLE_MAP
        assert "hillsong" in ARTIST_STYLE_MAP

    def test_all_styles_have_artists(self):
        """모든 스타일에 최소 1개 아티스트가 매핑됨"""
        for style in WorshipStyle:
            artists = [k for k, v in ARTIST_STYLE_MAP.items() if v == style]
            assert len(artists) > 0, f"No artists mapped to {style.value}"


class TestChainToHLXFlow:
    """체인 → HLX 변환 → 검증 전체 흐름"""

    def test_template_to_hlx_roundtrip(self):
        """간단한 체인 dict → HLX JSON → 검증 (POD Go 제한 준수)"""
        # POD Go 제한 내의 최소 체인 (기본 블록 2개 + 사용자 5개 = 7)
        chain_dict = {
            "signal_chain": [
                {"type": "dynamics", "model": "la_studio_comp", "settings": {"attack": 5.0}, "on": True},
                {"type": "amp", "model": "litigator", "settings": {"drive": 4.5, "bass": 5.0, "mid": 6.0}, "on": True},
                {"type": "cab", "model": "1x12_us_deluxe", "settings": {}, "on": True},
                {"type": "delay", "model": "simple_delay", "settings": {"mix": 3.5}, "on": True},
                {"type": "reverb", "model": "glitz", "settings": {"mix": 4.0}, "on": True},
            ]
        }

        # HLX 변환
        hlx = convert_chain_to_hlx(chain_dict, "Test Modern", 120.0)

        # 검증
        errors = validate_hlx_structure(hlx)
        assert len(errors) == 0, f"HLX validation errors: {errors}"

    @pytest.mark.parametrize("style", ["ambient", "modern", "bluesy", "high_energy"])
    def test_worship_preset_valid(self, style):
        """모든 스타일 프리셋이 유효한 HLX 생성"""
        preset = create_worship_preset(style=style, tempo=72.0)
        errors = validate_hlx_structure(preset)
        assert len(errors) == 0, f"Style {style}: {errors}"

    def test_hlx_json_export_parseable(self):
        """HLX JSON 문자열이 유효한 JSON"""
        import json
        chain = {
            "signal_chain": [
                {"type": "amp", "model": "litigator", "settings": {"drive": 4.5}, "on": True},
                {"type": "cab", "model": "1x12_us_deluxe", "settings": {}, "on": True},
                {"type": "delay", "model": "transistor_tape", "settings": {"mix": 3.5}, "on": True},
                {"type": "reverb", "model": "glitz", "settings": {"mix": 4.0}, "on": True},
            ]
        }
        json_str = export_hlx_json(chain, "Full Chain Test", 85.0)
        parsed = json.loads(json_str)
        assert parsed["version"] == 6
        assert parsed["data"]["device"] == 2162695


class TestDescriptionToCreditsFlow:
    """설명란 파싱 → 크레딧 → ToneRecommendation 포맷 흐름"""

    FULL_DESCRIPTION = """
NUMBERS SUMMER CAMP 1st Day [GIFTED Live]

Worship Leader : 이오늘
Vocal : 서동현, 이하영
E. Guitar : 최종호
A. Guitar : 이하영
Key : 이신영
Bass : 이정민
Drum : 김우찬

Chord Arranged by 박찬영
Mixed by 최종호
Venue : 수원 시은소교회
"""

    def test_full_credits_extraction(self):
        """전체 크레딧 추출 + 곡 정보"""
        credits = parse_description(
            self.FULL_DESCRIPTION,
            "GIFTED | 주를 바라보며"
        )
        song_info = parse_song_info_from_title("GIFTED | 주를 바라보며")

        assert credits.electric_guitarist.value == "최종호"
        assert credits.venue.value == "수원 시은소교회"
        assert song_info["team"] == "GIFTED"
        assert song_info["song"] == "주를 바라보며"

    def test_credits_to_dict_for_display(self):
        """크레딧 → dict → 디스플레이 가능"""
        credits = parse_description(self.FULL_DESCRIPTION)
        d = credits.to_dict()
        assert isinstance(d, dict)
        assert "electric_guitarist" in d

    def test_format_recommendation_markdown(self):
        """ToneRecommendation → 마크다운 포맷"""
        rec = ToneRecommendation(
            youtube_url="https://www.youtube.com/watch?v=test",
            guitar_type=GuitarType.SSS,
            guitar_model="멕시코 펜더 스트랫 SSS",
            detected_style=WorshipStyle.AMBIENT,
            tone_template=get_template_for_style(WorshipStyle.AMBIENT),
        )
        md = format_recommendation_as_markdown(rec)
        assert "톤 세팅 추천 결과" in md
        assert "Signal Chain" in md


class TestConfigIntegration:
    """config.py 상수 사용 통합 테스트"""

    def test_guitar_keywords_match_enum(self):
        """config의 GUITAR_MODEL_KEYWORDS가 GuitarType enum과 일치"""
        for key in GUITAR_MODEL_KEYWORDS:
            assert key in GuitarType.__members__, f"{key} not in GuitarType"

    def test_default_llm_models_have_providers(self):
        """LLM 기본 모델이 모든 프로바이더에 정의됨"""
        assert "claude" in DEFAULT_LLM_MODELS
        assert "openai" in DEFAULT_LLM_MODELS
        assert "gemini" in DEFAULT_LLM_MODELS


class TestErrorMessages:
    """에러 메시지 모듈 테스트"""

    def test_all_messages_are_korean(self):
        """모든 에러 메시지가 한국어 포함"""
        korean_pattern = r'[\uac00-\ud7af]'
        import re
        for attr in dir(ErrorMessages):
            if attr.startswith("_"):
                continue
            msg = getattr(ErrorMessages, attr)
            if isinstance(msg, str):
                assert re.search(korean_pattern, msg), \
                    f"ErrorMessages.{attr} has no Korean: '{msg}'"

    def test_messages_not_empty(self):
        """모든 에러 메시지가 비어있지 않음"""
        for attr in dir(ErrorMessages):
            if attr.startswith("_"):
                continue
            msg = getattr(ErrorMessages, attr)
            if isinstance(msg, str):
                assert len(msg) > 5, f"ErrorMessages.{attr} too short"
