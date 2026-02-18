"""tone_templates.py 유닛 테스트"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.tone_templates import (
    GuitarType,
    WorshipStyle,
    ToneTemplate,
    EffectBlock,
    RecommendedSetting,
    SnapshotConfig,
    get_template_for_style,
    detect_style_from_artist,
    apply_guitar_corrections,
    GUITAR_CORRECTIONS,
    ARTIST_STYLE_MAP,
)
from src.description_parser import ConfidenceLevel


class TestGuitarType:
    """기타 타입 열거형 테스트"""

    def test_all_types_exist(self):
        assert GuitarType.SSS.value == "sss"
        assert GuitarType.HSS.value == "hss"
        assert GuitarType.HH.value == "hh"
        assert GuitarType.P90.value == "p90"
        assert GuitarType.FILTERTRON.value == "filtertron"
        assert GuitarType.SINGLE.value == "single"


class TestWorshipStyle:
    """워십 스타일 열거형 테스트"""

    def test_all_styles_exist(self):
        assert WorshipStyle.AMBIENT.value == "ambient"
        assert WorshipStyle.MODERN_WORSHIP.value == "modern"
        assert WorshipStyle.BLUESY_ROCK.value == "bluesy"
        assert WorshipStyle.TRADITIONAL.value == "traditional"
        assert WorshipStyle.HIGH_ENERGY.value == "high_energy"


class TestGetTemplateForStyle:
    """스타일별 템플릿 생성 테스트"""

    @pytest.mark.parametrize("style", list(WorshipStyle))
    def test_all_styles_return_valid_template(self, style):
        template = get_template_for_style(style)
        assert isinstance(template, ToneTemplate)
        assert template.style == style
        assert template.name != ""
        assert template.description != ""

    @pytest.mark.parametrize("style", list(WorshipStyle))
    def test_template_has_signal_chain(self, style):
        template = get_template_for_style(style)
        assert len(template.signal_chain) >= 5  # 최소 5개 블록

    @pytest.mark.parametrize("style", list(WorshipStyle))
    def test_template_has_amp_block(self, style):
        template = get_template_for_style(style)
        amp_blocks = [b for b in template.signal_chain if b.block_type == "amp"]
        assert len(amp_blocks) == 1, f"{style}: amp 블록이 정확히 1개여야 함"

    @pytest.mark.parametrize("style", list(WorshipStyle))
    def test_template_has_snapshots(self, style):
        template = get_template_for_style(style)
        assert len(template.snapshots) >= 2

    @pytest.mark.parametrize("style", list(WorshipStyle))
    def test_template_has_physical_settings(self, style):
        template = get_template_for_style(style)
        assert template.recommended_pickup != ""
        assert template.recommended_tone_knob != ""
        assert template.recommended_volume != ""

    def test_ambient_template_high_reverb(self):
        template = get_template_for_style(WorshipStyle.AMBIENT)
        reverb_blocks = [b for b in template.signal_chain if b.block_type == "reverb"]
        assert len(reverb_blocks) >= 1

    def test_high_energy_template_has_drive(self):
        template = get_template_for_style(WorshipStyle.HIGH_ENERGY)
        drive_blocks = [b for b in template.signal_chain if b.block_type == "distortion"]
        assert len(drive_blocks) >= 1


class TestDetectStyleFromArtist:
    """아티스트 스타일 감지 테스트"""

    def test_known_artists(self):
        assert detect_style_from_artist("Hillsong") is not None
        assert detect_style_from_artist("GIFTED") is not None

    def test_case_insensitive(self):
        result1 = detect_style_from_artist("hillsong")
        result2 = detect_style_from_artist("HILLSONG")
        result3 = detect_style_from_artist("Hillsong")
        assert result1 == result2 == result3

    def test_unknown_artist(self):
        result = detect_style_from_artist("Unknown Random Band 12345")
        assert result is None

    def test_korean_artists(self):
        # 마커스, 팀룩 등 한국 팀
        for artist in ["마커스", "팀룩"]:
            if artist.lower() in [k.lower() for k in ARTIST_STYLE_MAP]:
                result = detect_style_from_artist(artist)
                assert result is not None


class TestApplyGuitarCorrections:
    """기타 타입 보정 테스트"""

    def test_sss_corrections_applied(self):
        template = get_template_for_style(WorshipStyle.MODERN_WORSHIP)
        corrected = apply_guitar_corrections(template, GuitarType.SSS)
        assert corrected is not None
        # SSS 보정: 고음 줄이기, 미드 부스팅 등

    def test_hh_corrections_applied(self):
        template = get_template_for_style(WorshipStyle.MODERN_WORSHIP)
        corrected = apply_guitar_corrections(template, GuitarType.HH)
        assert corrected is not None

    @pytest.mark.parametrize("guitar_type", list(GuitarType))
    def test_all_guitar_types_have_corrections(self, guitar_type):
        """모든 기타 타입에 대한 보정 데이터 존재 확인"""
        assert guitar_type in GUITAR_CORRECTIONS, f"{guitar_type}: 보정 데이터 누락"

    @pytest.mark.parametrize("guitar_type", list(GuitarType))
    def test_corrections_dont_crash(self, guitar_type):
        template = get_template_for_style(WorshipStyle.MODERN_WORSHIP)
        corrected = apply_guitar_corrections(template, guitar_type)
        assert isinstance(corrected, ToneTemplate)
        assert len(corrected.signal_chain) > 0


class TestArtistStyleMap:
    """아티스트-스타일 매핑 테스트"""

    def test_map_not_empty(self):
        assert len(ARTIST_STYLE_MAP) > 0

    def test_all_values_are_valid_styles(self):
        for artist, style in ARTIST_STYLE_MAP.items():
            assert isinstance(style, WorshipStyle), f"{artist}: 잘못된 스타일 {style}"
