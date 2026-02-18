"""BPM 동기화 모듈 테스트"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.bpm_sync import (
    calculate_synced_times,
    note_value_to_ms,
    apply_bpm_to_delay_params,
    get_worship_delay_preset,
    SyncedTimes,
)


class TestCalculateSyncedTimes:
    """BPM 계산 테스트"""

    def test_120bpm_quarter_note(self):
        """120 BPM → 1/4 = 500ms"""
        times = calculate_synced_times(120)
        assert times.quarter == 500.0

    def test_120bpm_eighth_dotted(self):
        """120 BPM → 점8분 = 375ms (워십 표준)"""
        times = calculate_synced_times(120)
        assert times.eighth_dotted == 375.0

    def test_120bpm_whole_note(self):
        """120 BPM → 1/1 = 2000ms"""
        times = calculate_synced_times(120)
        assert times.whole == 2000.0

    def test_60bpm_quarter_note(self):
        """60 BPM → 1/4 = 1000ms"""
        times = calculate_synced_times(60)
        assert times.quarter == 1000.0

    def test_worship_standard_is_dotted_eighth(self):
        """worship_standard == eighth_dotted"""
        times = calculate_synced_times(100)
        assert times.worship_standard == times.eighth_dotted

    def test_bpm_clamped_low(self):
        """BPM 하한 20"""
        times = calculate_synced_times(5)
        assert times.bpm == 20.0

    def test_bpm_clamped_high(self):
        """BPM 상한 250"""
        times = calculate_synced_times(300)
        assert times.bpm == 250.0

    def test_to_dict_keys(self):
        """to_dict가 올바른 키를 반환"""
        times = calculate_synced_times(120)
        d = times.to_dict()
        expected_keys = {"1/1", "1/2", "1/2d", "1/4", "1/4d", "1/4t",
                         "1/8", "1/8d", "1/8t", "1/16", "1/16d"}
        assert set(d.keys()) == expected_keys

    def test_triplet_values(self):
        """트리플렛 값 검증"""
        times = calculate_synced_times(120)
        # 1/4t = 2/3 of quarter
        assert abs(times.quarter_triplet - 500 * 2/3) < 0.01
        # 1/8t = 1/3 of quarter
        assert abs(times.eighth_triplet - 500 / 3) < 0.01

    def test_frozen_dataclass(self):
        """SyncedTimes는 불변"""
        times = calculate_synced_times(120)
        with pytest.raises(AttributeError):
            times.bpm = 130  # type: ignore


class TestNoteValueToMs:
    """노트 값 문자열 → ms 변환 테스트"""

    def test_standard_notation(self):
        """'1/8d' 표준 표기법"""
        ms = note_value_to_ms("1/8d", 120)
        assert ms == 375.0

    def test_dotted_8th_text(self):
        """'dotted 8th' 텍스트 표기법"""
        ms = note_value_to_ms("dotted 8th", 120)
        assert ms == 375.0

    def test_1_8_dot_text(self):
        """'1/8 Dot' 텍스트 표기법"""
        ms = note_value_to_ms("1/8 Dot", 120)
        assert ms == 375.0

    def test_quarter_text(self):
        """'quarter' 텍스트"""
        ms = note_value_to_ms("quarter", 120)
        assert ms == 500.0

    def test_unknown_defaults_to_quarter(self):
        """알 수 없는 노트 → 1/4 기본값"""
        ms = note_value_to_ms("unknown_note", 120)
        assert ms == 500.0

    def test_case_insensitive(self):
        """대소문자 무시"""
        ms1 = note_value_to_ms("1/8D", 120)
        ms2 = note_value_to_ms("1/8d", 120)
        assert ms1 == ms2


class TestApplyBpmToDelayParams:
    """딜레이 파라미터에 BPM 적용"""

    def test_adds_time_ms(self):
        """time_ms 필드 추가"""
        result = apply_bpm_to_delay_params(
            {"time": "1/8d", "feedback": 35, "mix": 25},
            bpm=120,
        )
        assert "time_ms" in result
        assert result["time_ms"] == 375.0

    def test_preserves_original_settings(self):
        """원래 설정 보존"""
        result = apply_bpm_to_delay_params(
            {"time": "1/8d", "feedback": 35},
            bpm=120,
        )
        assert result["feedback"] == 35

    def test_numeric_time_not_converted(self):
        """숫자 시간은 변환 안 함"""
        result = apply_bpm_to_delay_params(
            {"time": 350.0, "mix": 25},
            bpm=120,
        )
        assert "time_ms" not in result


class TestGetWorshipDelayPreset:
    """워십 딜레이 프리셋 테스트"""

    @pytest.mark.parametrize("style", ["ambient", "modern", "bluesy", "traditional", "high_energy"])
    def test_all_styles_return_valid_preset(self, style):
        """모든 스타일이 유효한 프리셋 반환"""
        preset = get_worship_delay_preset(120, style)
        assert "time_ms" in preset
        assert "bpm" in preset
        assert preset["bpm"] == 120

    def test_modern_uses_dotted_eighth(self):
        """modern 스타일 → 점8분"""
        preset = get_worship_delay_preset(120, "modern")
        assert preset["time_note"] == "1/8d"

    def test_ambient_uses_quarter(self):
        """ambient 스타일 → 1/4"""
        preset = get_worship_delay_preset(120, "ambient")
        assert preset["time_note"] == "1/4"

    def test_unknown_style_falls_back_to_modern(self):
        """알 수 없는 스타일 → modern 폴백"""
        preset = get_worship_delay_preset(120, "unknown_style")
        assert preset["time_note"] == "1/8d"
