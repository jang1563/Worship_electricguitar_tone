"""
audio_analyzer.py 유닛 테스트

librosa를 모킹하여 핵심 분석 로직 검증
"""

import numpy as np
import pytest
from unittest.mock import MagicMock, patch

from src.audio_analyzer import (
    AudioAnalyzer,
    GainLevel,
    AmpCharacter,
    EffectType,
    SpectralAnalysis,
    DynamicsAnalysis,
    TemporalAnalysis,
    TransientAnalysis,
    ToneCharacteristics,
    AnalysisMetadata,
    format_analysis_report,
)


# ============================================================
# Fixtures
# ============================================================

@pytest.fixture
def mock_librosa():
    """librosa를 모킹한 AudioAnalyzer 생성용"""
    with patch.dict("sys.modules", {"librosa": MagicMock()}):
        import importlib
        import src.audio_analyzer as aa
        importlib.reload(aa)
        yield
        importlib.reload(aa)


@pytest.fixture
def analyzer():
    """librosa를 직접 주입한 AudioAnalyzer"""
    with patch("src.audio_analyzer.AudioAnalyzer._check_dependencies") as mock_check:
        a = AudioAnalyzer.__new__(AudioAnalyzer)
        a.use_essentia = False

        # 최소한의 librosa mock
        mock_lib = MagicMock()
        a.librosa = mock_lib
        return a


@pytest.fixture
def sample_spectral():
    return SpectralAnalysis(
        bass_ratio=0.15,
        low_mid_ratio=0.25,
        mid_ratio=0.30,
        high_mid_ratio=0.20,
        treble_ratio=0.10,
        spectral_centroid=2500.0,
        spectral_rolloff=8000.0,
        spectral_flatness=0.05,
        eq_suggestion={"low_gain": 0.0, "mid_gain": 0.0, "high_gain": 0.0},
    )


@pytest.fixture
def sample_dynamics():
    return DynamicsAnalysis(
        rms_mean=0.1,
        rms_std=0.03,
        dynamic_range_db=20.0,
        estimated_compression=0.33,
        estimated_gain_level=GainLevel.CRUNCH,
        gain_confidence=0.7,
    )


@pytest.fixture
def sample_temporal():
    return TemporalAnalysis(
        bpm=120.0,
        bpm_confidence=0.85,
        reverb_time=1.8,
        reverb_level=0.6,
        delay_detected=True,
        delay_time_ms=375.0,
        delay_feedback=0.4,
    )


@pytest.fixture
def sample_transient():
    return TransientAnalysis(
        onset_count=50,
        onset_density=2.5,
        onset_strength_mean=0.4,
        onset_strength_std=0.1,
        attack_sharpness=0.6,
        attack_time_ms=15.0,
        attack_consistency=0.7,
        sustain_ratio=0.55,
        decay_rate=12.0,
        percussiveness=0.3,
        transient_energy_ratio=0.15,
        volume_swell_detected=False,
        volume_swell_count=0,
        swell_rise_time_ms=0.0,
        ambient_score=0.1,
        suggested_sag=5.0,
        suggested_bias=5.5,
        suggested_comp_attack=5.0,
    )


@pytest.fixture
def sample_tone(sample_spectral, sample_dynamics, sample_temporal, sample_transient):
    return ToneCharacteristics(
        spectral=sample_spectral,
        dynamics=sample_dynamics,
        temporal=sample_temporal,
        amp_character=AmpCharacter.FENDER_LIKE,
        amp_confidence=0.45,
        detected_effects=[EffectType.REVERB_LONG, EffectType.DELAY_DOTTED_8TH],
        suggested_amp_models=["US Double Nrm"],
        suggested_cab_models=["1x12 US Deluxe"],
        audio_duration=30.0,
        sample_rate=44100,
        transient=sample_transient,
        metadata=AnalysisMetadata(
            source_type="full_mix",
            is_estimated=True,
            estimation_method="librosa 스펙트럼/다이내믹 분석",
        ),
    )


# ============================================================
# Enum Tests
# ============================================================

class TestGainLevel:
    def test_all_values(self):
        assert GainLevel.CLEAN.value == "clean"
        assert GainLevel.EDGE_OF_BREAKUP.value == "edge_of_breakup"
        assert GainLevel.CRUNCH.value == "crunch"
        assert GainLevel.OVERDRIVE.value == "overdrive"
        assert GainLevel.HIGH_GAIN.value == "high_gain"


class TestAmpCharacter:
    def test_all_values(self):
        assert AmpCharacter.FENDER_LIKE.value == "fender"
        assert AmpCharacter.VOX_LIKE.value == "vox"
        assert AmpCharacter.MARSHALL_LIKE.value == "marshall"
        assert AmpCharacter.MESA_LIKE.value == "mesa"
        assert AmpCharacter.BOUTIQUE.value == "boutique"


class TestEffectType:
    def test_all_effects_exist(self):
        assert len(EffectType) == 7


# ============================================================
# EQ Suggestion Tests
# ============================================================

class TestSuggestEq:
    def test_perfect_balance_yields_zero(self, analyzer):
        """목표 비율과 동일하면 EQ 보정이 0이어야 함"""
        eq = analyzer._suggest_eq(0.15, 0.25, 0.30, 0.20, 0.10)
        for val in eq.values():
            assert val == 0.0

    def test_bass_heavy_suggests_cut(self, analyzer):
        """저음이 과하면 low_gain이 음수여야 함"""
        eq = analyzer._suggest_eq(0.40, 0.25, 0.20, 0.10, 0.05)
        assert eq["low_gain"] < 0

    def test_treble_deficient_suggests_boost(self, analyzer):
        """고음이 부족하면 high_gain이 양수여야 함"""
        eq = analyzer._suggest_eq(0.20, 0.30, 0.35, 0.10, 0.05)
        assert eq["high_gain"] > 0

    def test_zero_ratio_returns_zero(self, analyzer):
        """비율이 0이면 0 반환 (log(0) 방지)"""
        eq = analyzer._suggest_eq(0.0, 0.25, 0.30, 0.20, 0.10)
        assert eq["low_gain"] == 0.0


# ============================================================
# Gain Level Estimation Tests
# ============================================================

class TestEstimateGainLevel:
    def test_returns_gain_and_confidence(self, analyzer):
        """게인 레벨과 신뢰도 튜플 반환"""
        # Mock librosa functions
        y = np.random.randn(44100).astype(np.float32)
        sr = 44100

        analyzer.librosa.feature.zero_crossing_rate.return_value = np.array([[0.05]])
        analyzer.librosa.effects.hpss.return_value = (y * 0.8, y * 0.2)
        analyzer.librosa.feature.spectral_flatness.return_value = np.array([[0.05]])
        analyzer.librosa.feature.rms.return_value = np.array([[0.1]])

        gain, conf = analyzer._estimate_gain_level(y, sr, 0.1, 0.03)

        assert isinstance(gain, GainLevel)
        assert 0.0 <= conf <= 1.0

    def test_high_zcr_increases_gain(self, analyzer):
        """높은 zero-crossing rate → 높은 게인 점수"""
        y = np.random.randn(44100).astype(np.float32)
        sr = 44100

        # Low ZCR → clean
        analyzer.librosa.feature.zero_crossing_rate.return_value = np.array([[0.02]])
        analyzer.librosa.effects.hpss.return_value = (y * 0.9, y * 0.1)
        analyzer.librosa.feature.spectral_flatness.return_value = np.array([[0.01]])
        analyzer.librosa.feature.rms.return_value = np.array([[0.1]])
        gain_low, _ = analyzer._estimate_gain_level(y, sr, 0.1, 0.05)

        # High ZCR → higher gain
        analyzer.librosa.feature.zero_crossing_rate.return_value = np.array([[0.20]])
        analyzer.librosa.effects.hpss.return_value = (y * 0.4, y * 0.6)
        analyzer.librosa.feature.spectral_flatness.return_value = np.array([[0.20]])
        analyzer.librosa.feature.rms.return_value = np.array([[0.1]])
        gain_high, _ = analyzer._estimate_gain_level(y, sr, 0.1, 0.01)

        gain_order = [GainLevel.CLEAN, GainLevel.EDGE_OF_BREAKUP,
                      GainLevel.CRUNCH, GainLevel.OVERDRIVE, GainLevel.HIGH_GAIN]
        assert gain_order.index(gain_high) >= gain_order.index(gain_low)


# ============================================================
# Amp Character Inference Tests
# ============================================================

class TestInferAmpCharacter:
    def test_returns_character_and_confidence(self, analyzer, sample_spectral, sample_dynamics):
        char, conf = analyzer._infer_amp_character(sample_spectral, sample_dynamics)
        assert isinstance(char, AmpCharacter)
        assert 0.0 <= conf <= 0.5  # 최대 0.5 제한

    def test_high_centroid_favors_fender(self, analyzer, sample_dynamics):
        """높은 spectral centroid → Fender-like 캐릭터"""
        spectral = SpectralAnalysis(
            bass_ratio=0.10,
            low_mid_ratio=0.20,
            mid_ratio=0.25,
            high_mid_ratio=0.30,
            treble_ratio=0.15,
            spectral_centroid=3500.0,
            spectral_rolloff=10000.0,
            spectral_flatness=0.03,
        )
        # Clean gain for fender
        dynamics = DynamicsAnalysis(
            rms_mean=0.08,
            rms_std=0.04,
            dynamic_range_db=25.0,
            estimated_compression=0.15,
            estimated_gain_level=GainLevel.CLEAN,
            gain_confidence=0.8,
        )
        char, _ = analyzer._infer_amp_character(spectral, dynamics)
        assert char in (AmpCharacter.FENDER_LIKE, AmpCharacter.BOUTIQUE)

    def test_high_gain_high_bass_favors_mesa(self, analyzer):
        """하이게인 + 강한 저음 → Mesa-like"""
        spectral = SpectralAnalysis(
            bass_ratio=0.30,
            low_mid_ratio=0.25,
            mid_ratio=0.20,
            high_mid_ratio=0.15,
            treble_ratio=0.10,
            spectral_centroid=1800.0,
            spectral_rolloff=6000.0,
            spectral_flatness=0.15,
        )
        dynamics = DynamicsAnalysis(
            rms_mean=0.2,
            rms_std=0.01,
            dynamic_range_db=8.0,
            estimated_compression=0.75,
            estimated_gain_level=GainLevel.HIGH_GAIN,
            gain_confidence=0.8,
        )
        char, _ = analyzer._infer_amp_character(spectral, dynamics)
        assert char == AmpCharacter.MESA_LIKE

    def test_confidence_never_exceeds_half(self, analyzer, sample_spectral, sample_dynamics):
        """앰프 추론 신뢰도는 최대 0.5"""
        _, conf = analyzer._infer_amp_character(sample_spectral, sample_dynamics)
        assert conf <= 0.5


# ============================================================
# Effect Detection Tests
# ============================================================

class TestDetectEffects:
    def test_short_reverb(self, analyzer):
        y = np.zeros(44100, dtype=np.float32)
        temporal = TemporalAnalysis(
            bpm=120.0, bpm_confidence=0.8,
            reverb_time=1.0, reverb_level=0.5,
            delay_detected=False, delay_time_ms=None, delay_feedback=None,
        )
        effects = analyzer._detect_effects(y, 44100, temporal)
        assert EffectType.REVERB_SHORT in effects

    def test_long_reverb(self, analyzer):
        y = np.zeros(44100, dtype=np.float32)
        temporal = TemporalAnalysis(
            bpm=120.0, bpm_confidence=0.8,
            reverb_time=2.5, reverb_level=0.7,
            delay_detected=False, delay_time_ms=None, delay_feedback=None,
        )
        effects = analyzer._detect_effects(y, 44100, temporal)
        assert EffectType.REVERB_LONG in effects

    def test_dotted_8th_delay(self, analyzer):
        """120 BPM에서 375ms → dotted 8th"""
        y = np.zeros(44100, dtype=np.float32)
        temporal = TemporalAnalysis(
            bpm=120.0, bpm_confidence=0.8,
            reverb_time=0.0, reverb_level=0.0,
            delay_detected=True, delay_time_ms=375.0, delay_feedback=0.4,
        )
        effects = analyzer._detect_effects(y, 44100, temporal)
        assert EffectType.DELAY_DOTTED_8TH in effects

    def test_quarter_delay(self, analyzer):
        """120 BPM에서 500ms → quarter"""
        y = np.zeros(44100, dtype=np.float32)
        temporal = TemporalAnalysis(
            bpm=120.0, bpm_confidence=0.8,
            reverb_time=0.0, reverb_level=0.0,
            delay_detected=True, delay_time_ms=500.0, delay_feedback=0.3,
        )
        effects = analyzer._detect_effects(y, 44100, temporal)
        assert EffectType.DELAY_QUARTER in effects

    def test_slapback_delay(self, analyzer):
        """짧은 딜레이 → slapback"""
        y = np.zeros(44100, dtype=np.float32)
        temporal = TemporalAnalysis(
            bpm=120.0, bpm_confidence=0.8,
            reverb_time=0.0, reverb_level=0.0,
            delay_detected=True, delay_time_ms=80.0, delay_feedback=0.2,
        )
        effects = analyzer._detect_effects(y, 44100, temporal)
        assert EffectType.DELAY_SLAPBACK in effects

    def test_no_effects(self, analyzer):
        y = np.zeros(44100, dtype=np.float32)
        temporal = TemporalAnalysis(
            bpm=120.0, bpm_confidence=0.8,
            reverb_time=0.0, reverb_level=0.0,
            delay_detected=False, delay_time_ms=None, delay_feedback=None,
        )
        effects = analyzer._detect_effects(y, 44100, temporal)
        assert effects == []


# ============================================================
# POD Go Model Suggestion Tests
# ============================================================

class TestSuggestPodGoModels:
    def test_returns_amps_and_cabs(self, analyzer, sample_spectral, sample_dynamics):
        amps, cabs = analyzer._suggest_pod_go_models(
            AmpCharacter.FENDER_LIKE, sample_spectral, sample_dynamics
        )
        assert isinstance(amps, list)
        assert isinstance(cabs, list)
        assert len(amps) > 0
        assert len(cabs) > 0

    def test_all_characters_have_models(self, analyzer, sample_spectral, sample_dynamics):
        for char in AmpCharacter:
            amps, cabs = analyzer._suggest_pod_go_models(char, sample_spectral, sample_dynamics)
            assert len(amps) > 0, f"No amps for {char}"
            assert len(cabs) > 0, f"No cabs for {char}"


# ============================================================
# Transient POD Go Params Tests
# ============================================================

class TestDeriveTransientPodGoParams:
    def test_sharp_attack_low_sag(self, analyzer):
        """날카로운 어택 → 낮은 Sag"""
        sag, _, _ = analyzer._derive_transient_pod_go_params(
            attack_sharpness=0.9, percussiveness=0.8,
            sustain_ratio=0.2, ambient_score=0.0
        )
        assert sag <= 4.0

    def test_ambient_high_bias(self, analyzer):
        """높은 앰비언트 점수 → 높은 Bias"""
        _, bias, _ = analyzer._derive_transient_pod_go_params(
            attack_sharpness=0.2, percussiveness=0.1,
            sustain_ratio=0.8, ambient_score=0.8
        )
        assert bias >= 6.0

    def test_ambient_slow_comp(self, analyzer):
        """높은 앰비언트 점수 → 느린 컴프레서 Attack"""
        _, _, comp = analyzer._derive_transient_pod_go_params(
            attack_sharpness=0.2, percussiveness=0.1,
            sustain_ratio=0.8, ambient_score=0.8
        )
        assert comp >= 7.0

    def test_all_params_in_range(self, analyzer):
        """모든 파라미터가 지정 범위 내"""
        sag, bias, comp = analyzer._derive_transient_pod_go_params(
            attack_sharpness=0.5, percussiveness=0.5,
            sustain_ratio=0.5, ambient_score=0.3
        )
        assert 2.0 <= sag <= 8.0
        assert 4.0 <= bias <= 8.0
        assert 1.0 <= comp <= 9.0


# ============================================================
# ToneCharacteristics.to_dict Tests
# ============================================================

class TestToneCharacteristicsToDict:
    def test_basic_keys(self, sample_tone):
        d = sample_tone.to_dict()
        assert "spectral" in d
        assert "dynamics" in d
        assert "temporal" in d
        assert "amp_character" in d
        assert d["amp_character"] == "fender"
        assert d["analysis_version"] == "2.0"

    def test_transient_included(self, sample_tone):
        d = sample_tone.to_dict()
        assert "transient" in d
        assert d["transient"]["onset_count"] == 50
        assert d["transient"]["attack_sharpness"] == 0.6

    def test_metadata_included(self, sample_tone):
        d = sample_tone.to_dict()
        assert "metadata" in d
        assert d["metadata"]["source_type"] == "full_mix"
        assert d["metadata"]["is_estimated"] is True

    def test_without_transient(self, sample_spectral, sample_dynamics, sample_temporal):
        tone = ToneCharacteristics(
            spectral=sample_spectral,
            dynamics=sample_dynamics,
            temporal=sample_temporal,
            amp_character=AmpCharacter.BOUTIQUE,
            amp_confidence=0.3,
        )
        d = tone.to_dict()
        assert "transient" not in d
        assert "metadata" not in d

    def test_effects_serialized(self, sample_tone):
        d = sample_tone.to_dict()
        assert "long_reverb" in d["detected_effects"]
        assert "dotted_8th_delay" in d["detected_effects"]


# ============================================================
# Format Analysis Report Tests
# ============================================================

class TestFormatAnalysisReport:
    def test_returns_markdown(self, sample_tone):
        report = format_analysis_report(sample_tone)
        assert "# " in report
        assert "오디오 분석 결과" in report

    def test_contains_spectral_section(self, sample_tone):
        report = format_analysis_report(sample_tone)
        assert "스펙트럼 분석" in report
        assert "Bass" in report

    def test_contains_dynamics_section(self, sample_tone):
        report = format_analysis_report(sample_tone)
        assert "다이내믹 분석" in report
        assert "crunch" in report

    def test_contains_transient_section(self, sample_tone):
        report = format_analysis_report(sample_tone)
        assert "트랜지언트" in report
        assert "Sag" in report

    def test_contains_temporal_section(self, sample_tone):
        report = format_analysis_report(sample_tone)
        assert "BPM" in report
        assert "120" in report

    def test_contains_amp_character(self, sample_tone):
        report = format_analysis_report(sample_tone)
        assert "앰프 캐릭터" in report
        assert "fender" in report

    def test_contains_effects(self, sample_tone):
        report = format_analysis_report(sample_tone)
        assert "이펙트" in report

    def test_contains_metadata_warnings(self, sample_tone):
        sample_tone.metadata.warnings = ["테스트 경고"]
        report = format_analysis_report(sample_tone)
        assert "테스트 경고" in report

    def test_without_delay(self, sample_spectral, sample_dynamics):
        temporal = TemporalAnalysis(
            bpm=90.0, bpm_confidence=0.7,
            reverb_time=0.0, reverb_level=0.0,
            delay_detected=False, delay_time_ms=None, delay_feedback=None,
        )
        tone = ToneCharacteristics(
            spectral=sample_spectral,
            dynamics=sample_dynamics,
            temporal=temporal,
            amp_character=AmpCharacter.BOUTIQUE,
            amp_confidence=0.3,
        )
        report = format_analysis_report(tone)
        assert "딜레이" not in report or "delay_time" not in report


# ============================================================
# AnalysisMetadata Tests
# ============================================================

class TestAnalysisMetadata:
    def test_defaults(self):
        m = AnalysisMetadata()
        assert m.source_type == "full_mix"
        assert m.is_estimated is False
        assert m.warnings == []

    def test_custom_values(self):
        m = AnalysisMetadata(
            source_type="guitar_isolated",
            is_estimated=False,
            estimation_method="Demucs",
            fallback_used=True,
            warnings=["test"],
        )
        assert m.source_type == "guitar_isolated"
        assert m.fallback_used is True
        assert len(m.warnings) == 1
