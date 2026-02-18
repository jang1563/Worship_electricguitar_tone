"""
오디오 분석기

YouTube 영상에서 오디오를 다운로드하고 톤 특성 분석
- 스펙트럼 분석 (저/중/고음 비율)
- 게인 레벨 추정 (클린, 크런치, 하이게인)
- 앰프 타입 추론
- 이펙터 감지 (리버브, 딜레이)
- BPM 분석
"""

import os
import subprocess
import tempfile
import logging
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Tuple, Any
from enum import Enum
import json

import numpy as np

from .config import AUDIO_CONFIG, FREQ_BANDS, EQ_TARGET_RATIOS, AMP_CHARACTER_TO_POD_GO_AMPS, AMP_CHARACTER_TO_POD_GO_CABS, DEFAULT_AMP_MODEL, DEFAULT_CAB_MODEL

logger = logging.getLogger(__name__)


class GainLevel(Enum):
    """게인 레벨"""
    CLEAN = "clean"
    EDGE_OF_BREAKUP = "edge_of_breakup"
    CRUNCH = "crunch"
    OVERDRIVE = "overdrive"
    HIGH_GAIN = "high_gain"


class AmpCharacter(Enum):
    """앰프 캐릭터"""
    FENDER_LIKE = "fender"      # 밝고 찰랑거림
    VOX_LIKE = "vox"            # 짱거리고 미드가 두툼
    MARSHALL_LIKE = "marshall"  # 크런치하고 밝음
    MESA_LIKE = "mesa"          # 꽉 차고 타이트
    BOUTIQUE = "boutique"       # 클리어하고 다이내믹


class EffectType(Enum):
    """감지된 이펙트 타입"""
    REVERB_SHORT = "short_reverb"
    REVERB_LONG = "long_reverb"
    DELAY_SLAPBACK = "slapback_delay"
    DELAY_DOTTED_8TH = "dotted_8th_delay"
    DELAY_QUARTER = "quarter_delay"
    MODULATION = "modulation"
    COMPRESSION = "compression"


@dataclass
class AnalysisMetadata:
    """분석 메타데이터 — 추정/실측 구분"""
    source_type: str = "full_mix"          # "guitar_isolated" | "full_mix"
    is_estimated: bool = False             # True이면 추정값 (실측이 아님)
    estimation_method: str = ""            # 추정 방법 설명
    fallback_used: bool = False            # True이면 기본값 폴백 사용
    warnings: List[str] = field(default_factory=list)  # 분석 경고 목록


@dataclass
class SpectralAnalysis:
    """스펙트럼 분석 결과"""
    # 주파수 대역별 에너지 비율 (0-1)
    bass_ratio: float       # ~200Hz
    low_mid_ratio: float    # 200-800Hz
    mid_ratio: float        # 800-2kHz
    high_mid_ratio: float   # 2-5kHz
    treble_ratio: float     # 5kHz~

    # 스펙트럼 특성
    spectral_centroid: float    # 밝기 지표 (Hz)
    spectral_rolloff: float     # 고음 한계 (Hz)
    spectral_flatness: float    # 톤 순도 (0-1)

    # EQ 추천
    eq_suggestion: Dict[str, float] = field(default_factory=dict)


@dataclass
class DynamicsAnalysis:
    """다이내믹 분석 결과"""
    # RMS 레벨
    rms_mean: float
    rms_std: float

    # 다이내믹 레인지
    dynamic_range_db: float

    # 컴프레션 추정
    estimated_compression: float  # 0-1 (1 = 강하게 압축됨)

    # 게인 추정
    estimated_gain_level: GainLevel
    gain_confidence: float


@dataclass
class TemporalAnalysis:
    """시간적 분석 결과"""
    # BPM
    bpm: float
    bpm_confidence: float

    # 리버브 추정
    reverb_time: float  # RT60 추정 (초)
    reverb_level: float  # 0-1

    # 딜레이 추정
    delay_detected: bool
    delay_time_ms: Optional[float]
    delay_feedback: Optional[float]


@dataclass
class TransientAnalysis:
    """트랜지언트/어택 분석 결과"""
    # Onset Detection Metrics
    onset_count: int                    # 총 온셋(어택) 개수
    onset_density: float                # 온셋 밀도 (onsets per second)
    onset_strength_mean: float          # 평균 온셋 강도 (0-1)
    onset_strength_std: float           # 온셋 강도 표준편차

    # Attack Characteristics
    attack_sharpness: float             # 어택 날카로움 (0-1, 1=매우 날카로움)
    attack_time_ms: float               # 평균 어택 시간 (ms)
    attack_consistency: float           # 어택 일관성 (0-1)

    # Sustain Characteristics
    sustain_ratio: float                # 서스테인 비율 (sustain/total energy)
    decay_rate: float                   # 감쇠율 (dB/sec)

    # Percussiveness
    percussiveness: float               # 타악적 성격 (0-1, 높을수록 타악적)
    transient_energy_ratio: float       # 트랜지언트 에너지 비율

    # Volume Swell Detection (Ambient Style)
    volume_swell_detected: bool         # 볼륨 스웰 감지 여부
    volume_swell_count: int             # 볼륨 스웰 횟수
    swell_rise_time_ms: float           # 평균 스웰 상승 시간 (ms)
    ambient_score: float                # 앰비언트 스타일 점수 (0-1)

    # POD Go Parameter Suggestions (derived)
    suggested_sag: float                # 추천 Sag 값 (0-10)
    suggested_bias: float               # 추천 Bias 값 (0-10)
    suggested_comp_attack: float        # 추천 컴프레서 Attack 값 (0-10)


@dataclass
class ToneCharacteristics:
    """최종 톤 특성 분석 결과"""
    # 스펙트럼
    spectral: SpectralAnalysis

    # 다이내믹
    dynamics: DynamicsAnalysis

    # 시간적
    temporal: TemporalAnalysis

    # 추론된 특성
    amp_character: AmpCharacter
    amp_confidence: float

    detected_effects: List[EffectType] = field(default_factory=list)

    # 추천 POD Go 세팅
    suggested_amp_models: List[str] = field(default_factory=list)
    suggested_cab_models: List[str] = field(default_factory=list)

    # 분석 메타데이터
    audio_duration: float = 0.0
    sample_rate: int = 44100
    analysis_version: str = "2.0"

    # 트랜지언트 분석 (옵션 - 하위 호환성)
    transient: Optional[TransientAnalysis] = None

    # 분석 소스/품질 메타데이터
    metadata: Optional[AnalysisMetadata] = None

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환 (JSON 직렬화용)"""
        result = {
            "spectral": {
                "bass_ratio": self.spectral.bass_ratio,
                "low_mid_ratio": self.spectral.low_mid_ratio,
                "mid_ratio": self.spectral.mid_ratio,
                "high_mid_ratio": self.spectral.high_mid_ratio,
                "treble_ratio": self.spectral.treble_ratio,
                "spectral_centroid": self.spectral.spectral_centroid,
                "spectral_rolloff": self.spectral.spectral_rolloff,
                "spectral_flatness": self.spectral.spectral_flatness,
                "eq_suggestion": self.spectral.eq_suggestion,
            },
            "dynamics": {
                "rms_mean": self.dynamics.rms_mean,
                "rms_std": self.dynamics.rms_std,
                "dynamic_range_db": self.dynamics.dynamic_range_db,
                "estimated_compression": self.dynamics.estimated_compression,
                "estimated_gain_level": self.dynamics.estimated_gain_level.value,
                "gain_confidence": self.dynamics.gain_confidence,
            },
            "temporal": {
                "bpm": self.temporal.bpm,
                "bpm_confidence": self.temporal.bpm_confidence,
                "reverb_time": self.temporal.reverb_time,
                "reverb_level": self.temporal.reverb_level,
                "delay_detected": self.temporal.delay_detected,
                "delay_time_ms": self.temporal.delay_time_ms,
                "delay_feedback": self.temporal.delay_feedback,
            },
            "amp_character": self.amp_character.value,
            "amp_confidence": self.amp_confidence,
            "detected_effects": [e.value for e in self.detected_effects],
            "suggested_amp_models": self.suggested_amp_models,
            "suggested_cab_models": self.suggested_cab_models,
            "audio_duration": self.audio_duration,
            "sample_rate": self.sample_rate,
            "analysis_version": self.analysis_version,
        }

        # 트랜지언트 분석 결과 추가 (있는 경우)
        if self.transient:
            result["transient"] = {
                "onset_count": self.transient.onset_count,
                "onset_density": self.transient.onset_density,
                "onset_strength_mean": self.transient.onset_strength_mean,
                "onset_strength_std": self.transient.onset_strength_std,
                "attack_sharpness": self.transient.attack_sharpness,
                "attack_time_ms": self.transient.attack_time_ms,
                "attack_consistency": self.transient.attack_consistency,
                "sustain_ratio": self.transient.sustain_ratio,
                "decay_rate": self.transient.decay_rate,
                "percussiveness": self.transient.percussiveness,
                "transient_energy_ratio": self.transient.transient_energy_ratio,
                "volume_swell_detected": self.transient.volume_swell_detected,
                "volume_swell_count": self.transient.volume_swell_count,
                "swell_rise_time_ms": self.transient.swell_rise_time_ms,
                "ambient_score": self.transient.ambient_score,
                "suggested_sag": self.transient.suggested_sag,
                "suggested_bias": self.transient.suggested_bias,
                "suggested_comp_attack": self.transient.suggested_comp_attack,
            }

        # 분석 메타데이터 추가
        if self.metadata:
            result["metadata"] = {
                "source_type": self.metadata.source_type,
                "is_estimated": self.metadata.is_estimated,
                "estimation_method": self.metadata.estimation_method,
                "fallback_used": self.metadata.fallback_used,
                "warnings": self.metadata.warnings,
            }

        return result


class AudioAnalyzer:
    """YouTube 오디오 분석기"""

    def __init__(self, use_essentia: bool = True):
        """
        Args:
            use_essentia: essentia 라이브러리 사용 여부
        """
        self.use_essentia = use_essentia
        self._check_dependencies()

    def _check_dependencies(self):
        """필수 라이브러리 확인"""
        try:
            import librosa
            self.librosa = librosa
            logger.info("librosa loaded successfully")
        except ImportError:
            raise ImportError("librosa가 필요합니다: pip install librosa")

        if self.use_essentia:
            try:
                import essentia.standard as es
                self.essentia = es
                logger.info("essentia loaded successfully")
            except ImportError:
                logger.warning("essentia를 찾을 수 없습니다. librosa만 사용합니다.")
                self.use_essentia = False

    def download_audio(self, youtube_url: str, output_dir: Optional[str] = None) -> str:
        """
        YouTube에서 오디오 다운로드

        Args:
            youtube_url: YouTube URL
            output_dir: 출력 디렉토리 (None이면 임시 디렉토리)

        Returns:
            다운로드된 오디오 파일 경로
        """
        if output_dir is None:
            output_dir = tempfile.mkdtemp(prefix="worship_tone_")

        output_template = os.path.join(output_dir, "audio.%(ext)s")

        cmd = [
            "yt-dlp",
            "-x",  # 오디오만 추출
            "--audio-format", "wav",  # WAV 포맷
            "--audio-quality", "0",    # 최고 품질
            "-o", output_template,
            "--no-playlist",
            youtube_url
        ]

        logger.info(f"Downloading audio from: {youtube_url}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
                timeout=AUDIO_CONFIG.DOWNLOAD_TIMEOUT
            )

            # 다운로드된 파일 찾기
            audio_file = os.path.join(output_dir, "audio.wav")
            if os.path.exists(audio_file):
                logger.info(f"Audio downloaded: {audio_file}")
                return audio_file

            # 다른 확장자 시도
            for ext in ["wav", "opus", "m4a", "mp3"]:
                alt_file = os.path.join(output_dir, f"audio.{ext}")
                if os.path.exists(alt_file):
                    logger.info(f"Audio downloaded: {alt_file}")
                    return alt_file

            raise FileNotFoundError(f"다운로드된 오디오 파일을 찾을 수 없습니다: {output_dir}")

        except subprocess.TimeoutExpired:
            raise RuntimeError(f"오디오 다운로드 시간 초과 ({AUDIO_CONFIG.DOWNLOAD_TIMEOUT}초)")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"오디오 다운로드 실패: {e.stderr}")

    def analyze(self, audio_path: str, duration_limit: float = 60.0,
                source_type: str = "full_mix") -> ToneCharacteristics:
        """
        오디오 파일 분석

        Args:
            audio_path: 오디오 파일 경로
            duration_limit: 분석할 최대 시간 (초)
            source_type: 오디오 소스 타입 ("guitar_isolated" | "full_mix")

        Returns:
            ToneCharacteristics 분석 결과
        """
        logger.info(f"Analyzing audio: {audio_path} (source: {source_type})")

        # 오디오 로드 (모노, 44.1kHz)
        y, sr = self.librosa.load(audio_path, sr=AUDIO_CONFIG.SAMPLE_RATE, mono=True, duration=duration_limit)

        # 메타데이터 초기화
        self._reverb_estimated = False
        warnings = []

        if source_type == "full_mix":
            warnings.append("풀 믹스 분석: 다른 악기(드럼, 베이스 등)가 결과에 영향을 줄 수 있습니다")

        # 1. 스펙트럼 분석
        spectral = self._analyze_spectrum(y, sr)

        # 2. 다이내믹 분석
        dynamics = self._analyze_dynamics(y, sr)

        # 2.5 트랜지언트/어택 분석
        transient = self._analyze_transients(y, sr)

        # 3. 시간적 분석 (BPM, 리버브, 딜레이)
        temporal = self._analyze_temporal(y, sr)

        if self._reverb_estimated:
            warnings.append("리버브 추정 실패: 리버브 관련 값이 0으로 설정됨")

        # 4. 앰프 캐릭터 추론
        amp_char, amp_conf = self._infer_amp_character(spectral, dynamics)

        # 기타 분리된 경우 앰프 신뢰도 상향 가능
        if source_type == "guitar_isolated":
            amp_conf = min(0.8, amp_conf * 1.5)
        else:
            warnings.append("앰프 캐릭터 추론은 풀 믹스 기반 추정입니다 (실제 앰프 감지 아님)")

        # 5. 이펙트 감지
        effects = self._detect_effects(y, sr, temporal)

        # 6. POD Go 모델 추천
        suggested_amps, suggested_cabs = self._suggest_pod_go_models(
            amp_char, spectral, dynamics
        )

        # 트랜지언트 분석 폴백 여부 확인
        transient_fallback = (transient is not None and transient.onset_count == 0)
        if transient_fallback:
            warnings.append("트랜지언트 분석 실패: 기본 중립값 사용 중")

        metadata = AnalysisMetadata(
            source_type=source_type,
            is_estimated=(source_type == "full_mix"),
            estimation_method="librosa 스펙트럼/다이내믹 분석" if source_type == "full_mix" else "기타 분리 후 분석",
            fallback_used=transient_fallback or self._reverb_estimated,
            warnings=warnings,
        )

        return ToneCharacteristics(
            spectral=spectral,
            dynamics=dynamics,
            temporal=temporal,
            amp_character=amp_char,
            amp_confidence=amp_conf,
            detected_effects=effects,
            suggested_amp_models=suggested_amps,
            suggested_cab_models=suggested_cabs,
            audio_duration=len(y) / sr,
            sample_rate=sr,
            transient=transient,
            metadata=metadata,
        )

    def _analyze_spectrum(self, y: np.ndarray, sr: int) -> SpectralAnalysis:
        """스펙트럼 분석"""
        # STFT 계산
        D = np.abs(self.librosa.stft(y))
        freqs = self.librosa.fft_frequencies(sr=sr)

        # 주파수 대역별 에너지 계산 (config.py에서 경계값 관리)
        bass_mask = freqs <= FREQ_BANDS["bass_max"]
        low_mid_mask = (freqs > FREQ_BANDS["bass_max"]) & (freqs <= FREQ_BANDS["low_mid_max"])
        mid_mask = (freqs > FREQ_BANDS["low_mid_max"]) & (freqs <= FREQ_BANDS["mid_max"])
        high_mid_mask = (freqs > FREQ_BANDS["mid_max"]) & (freqs <= FREQ_BANDS["high_mid_max"])
        treble_mask = freqs > FREQ_BANDS["high_mid_max"]

        total_energy = np.sum(D)

        bass_ratio = np.sum(D[bass_mask, :]) / total_energy
        low_mid_ratio = np.sum(D[low_mid_mask, :]) / total_energy
        mid_ratio = np.sum(D[mid_mask, :]) / total_energy
        high_mid_ratio = np.sum(D[high_mid_mask, :]) / total_energy
        treble_ratio = np.sum(D[treble_mask, :]) / total_energy

        # 스펙트럼 특성
        centroid = np.mean(self.librosa.feature.spectral_centroid(y=y, sr=sr))
        rolloff = np.mean(self.librosa.feature.spectral_rolloff(y=y, sr=sr, roll_percent=0.85))
        flatness = np.mean(self.librosa.feature.spectral_flatness(y=y))

        # EQ 추천 계산
        eq_suggestion = self._suggest_eq(bass_ratio, low_mid_ratio, mid_ratio, high_mid_ratio, treble_ratio)

        return SpectralAnalysis(
            bass_ratio=float(bass_ratio),
            low_mid_ratio=float(low_mid_ratio),
            mid_ratio=float(mid_ratio),
            high_mid_ratio=float(high_mid_ratio),
            treble_ratio=float(treble_ratio),
            spectral_centroid=float(centroid),
            spectral_rolloff=float(rolloff),
            spectral_flatness=float(flatness),
            eq_suggestion=eq_suggestion,
        )

    def _suggest_eq(self, bass: float, low_mid: float, mid: float, high_mid: float, treble: float) -> Dict[str, float]:
        """스펙트럼 밸런스 기반 EQ 추천"""
        # 목표 비율 (워십 기타 기준, config.py에서 관리)
        target = EQ_TARGET_RATIOS

        # 차이 계산 (dB 단위로 변환)
        def ratio_to_db(actual: float, target: float) -> float:
            if actual <= 0 or target <= 0:
                return 0.0
            return 10 * np.log10(target / actual)

        return {
            "low_gain": round(ratio_to_db(bass, target["bass"]), 1),
            "low_mid_gain": round(ratio_to_db(low_mid, target["low_mid"]), 1),
            "mid_gain": round(ratio_to_db(mid, target["mid"]), 1),
            "high_mid_gain": round(ratio_to_db(high_mid, target["high_mid"]), 1),
            "high_gain": round(ratio_to_db(treble, target["treble"]), 1),
        }

    def _analyze_dynamics(self, y: np.ndarray, sr: int) -> DynamicsAnalysis:
        """다이내믹 분석"""
        # RMS 계산
        rms = self.librosa.feature.rms(y=y)[0]
        rms_mean = np.mean(rms)
        rms_std = np.std(rms)

        # 다이내믹 레인지
        db_values = 20 * np.log10(rms + 1e-10)
        dynamic_range = np.percentile(db_values, 95) - np.percentile(db_values, 5)

        # 컴프레션 추정 (다이내믹 레인지가 좁으면 컴프레션 강함)
        # 일반적인 기타 다이내믹 레인지: 15-30dB
        compression = 1 - min(dynamic_range / 30, 1.0)

        # 게인 레벨 추정
        gain_level, gain_conf = self._estimate_gain_level(y, sr, rms_mean, rms_std)

        return DynamicsAnalysis(
            rms_mean=float(rms_mean),
            rms_std=float(rms_std),
            dynamic_range_db=float(dynamic_range),
            estimated_compression=float(compression),
            estimated_gain_level=gain_level,
            gain_confidence=gain_conf,
        )

    def _estimate_gain_level(self, y: np.ndarray, sr: int, rms_mean: float, rms_std: float) -> Tuple[GainLevel, float]:
        """
        게인 레벨 추정 (다중 지표 가중 평균)

        4가지 독립적 지표를 결합하여 게인 레벨 추정:
        1. Zero-crossing rate (디스토션 → 높은 ZCR)
        2. Harmonic ratio (디스토션 → 낮은 하모닉 비율)
        3. Spectral flatness (디스토션 → 높은 평탄도)
        4. Dynamic range (게인 높을수록 → 좁은 다이내믹)

        각 지표를 0-1 범위로 정규화 후 가중 평균.
        """
        # 1. Zero-crossing rate
        zcr = float(np.mean(self.librosa.feature.zero_crossing_rate(y)))

        # 2. Harmonic/Percussive 분리
        y_harmonic, y_percussive = self.librosa.effects.hpss(y)
        harmonic_energy = np.sum(np.abs(y_harmonic))
        percussive_energy = np.sum(np.abs(y_percussive))
        harmonic_ratio = harmonic_energy / (harmonic_energy + percussive_energy + 1e-10)

        # 3. Spectral flatness (디스토션 = 더 flat한 스펙트럼)
        flatness = float(np.mean(self.librosa.feature.spectral_flatness(y=y)))

        # 4. Dynamic range (Crest factor)
        rms_vals = self.librosa.feature.rms(y=y)[0]
        crest_factor = rms_std / (rms_mean + 1e-10)

        # --- 각 지표를 0-1 게인 점수로 변환 ---
        # ZCR: 0.02(clean) ~ 0.2+(high gain)
        zcr_score = min(1.0, max(0.0, (zcr - 0.02) / 0.18))

        # Harmonic ratio: 0.9(clean) ~ 0.4(high gain) → 반전
        harmonic_score = min(1.0, max(0.0, (0.9 - harmonic_ratio) / 0.5))

        # Spectral flatness: 0.01(clean) ~ 0.2(high gain)
        flatness_score = min(1.0, max(0.0, (flatness - 0.01) / 0.19))

        # Crest factor: 높으면 다이내믹 → 클린, 낮으면 게인
        # 0.1(high gain) ~ 0.6(clean) → 반전
        crest_score = min(1.0, max(0.0, (0.6 - crest_factor) / 0.5))

        # 가중 평균 (각 지표의 신뢰도를 다르게)
        weights = {
            "zcr": 0.25,
            "harmonic": 0.30,
            "flatness": 0.25,
            "crest": 0.20,
        }
        gain_score = (
            zcr_score * weights["zcr"] +
            harmonic_score * weights["harmonic"] +
            flatness_score * weights["flatness"] +
            crest_score * weights["crest"]
        )

        # 점수→게인 레벨 매핑
        if gain_score < 0.15:
            gain = GainLevel.CLEAN
        elif gain_score < 0.30:
            gain = GainLevel.EDGE_OF_BREAKUP
        elif gain_score < 0.50:
            gain = GainLevel.CRUNCH
        elif gain_score < 0.70:
            gain = GainLevel.OVERDRIVE
        else:
            gain = GainLevel.HIGH_GAIN

        # 신뢰도: 지표들의 일치도 (표준편차가 작으면 일치 → 높은 신뢰도)
        scores = [zcr_score, harmonic_score, flatness_score, crest_score]
        score_std = float(np.std(scores))
        # 일치도: std=0 → conf=0.9, std=0.3+ → conf=0.4
        confidence = max(0.4, min(0.9, 0.9 - score_std * 1.5))

        return gain, confidence

    def _analyze_transients(self, y: np.ndarray, sr: int) -> TransientAnalysis:
        """
        트랜지언트/어택 분석

        Uses librosa.onset functions for onset detection and
        envelope analysis for attack/sustain characteristics.

        Args:
            y: Audio signal
            sr: Sample rate

        Returns:
            TransientAnalysis with all transient metrics
        """
        try:
            # 1. Onset Detection
            onset_env = self.librosa.onset.onset_strength(y=y, sr=sr)
            onset_frames = self.librosa.onset.onset_detect(
                y=y, sr=sr, onset_envelope=onset_env,
                backtrack=True, units='frames'
            )
            onset_times = self.librosa.frames_to_time(onset_frames, sr=sr)

            # 2. Calculate onset metrics
            duration = len(y) / sr
            onset_count = len(onset_frames)
            onset_density = onset_count / duration if duration > 0 else 0

            # Onset strength statistics
            onset_strength_mean = float(np.mean(onset_env)) if len(onset_env) > 0 else 0.0
            onset_strength_std = float(np.std(onset_env)) if len(onset_env) > 0 else 0.0

            # 3. Attack characteristics
            attack_sharpness, attack_time_ms, attack_consistency = \
                self._calculate_attack_characteristics(y, sr, onset_frames, onset_env)

            # 4. Sustain characteristics
            sustain_ratio, decay_rate = \
                self._calculate_sustain_characteristics(y, sr, onset_frames)

            # 5. Percussiveness (via harmonic-percussive separation)
            percussiveness, transient_energy_ratio = \
                self._calculate_percussiveness(y, sr, onset_frames)

            # 6. Volume swell detection (for ambient style)
            swell_detected, swell_count, swell_rise_time, ambient_score = \
                self._detect_volume_swells(y, sr, onset_env)

            # 7. Derive POD Go parameter suggestions
            suggested_sag, suggested_bias, suggested_comp_attack = \
                self._derive_transient_pod_go_params(
                    attack_sharpness, percussiveness,
                    sustain_ratio, ambient_score
                )

            return TransientAnalysis(
                onset_count=onset_count,
                onset_density=onset_density,
                onset_strength_mean=onset_strength_mean,
                onset_strength_std=onset_strength_std,
                attack_sharpness=attack_sharpness,
                attack_time_ms=attack_time_ms,
                attack_consistency=attack_consistency,
                sustain_ratio=sustain_ratio,
                decay_rate=decay_rate,
                percussiveness=percussiveness,
                transient_energy_ratio=transient_energy_ratio,
                volume_swell_detected=swell_detected,
                volume_swell_count=swell_count,
                swell_rise_time_ms=swell_rise_time,
                ambient_score=ambient_score,
                suggested_sag=suggested_sag,
                suggested_bias=suggested_bias,
                suggested_comp_attack=suggested_comp_attack,
            )
        except (ValueError, IndexError, FloatingPointError) as e:
            logger.warning(f"Transient analysis failed: {e}")
            # 분석 실패 시 중립적 기본값 반환 — 모든 값이 0 또는 중립
            # (사용처에서 onset_count=0으로 폴백 여부 판단 가능)
            return TransientAnalysis(
                onset_count=0,
                onset_density=0.0,
                onset_strength_mean=0.0,
                onset_strength_std=0.0,
                attack_sharpness=0.0,
                attack_time_ms=0.0,
                attack_consistency=0.0,
                sustain_ratio=0.0,
                decay_rate=0.0,
                percussiveness=0.0,
                transient_energy_ratio=0.0,
                volume_swell_detected=False,
                volume_swell_count=0,
                swell_rise_time_ms=0.0,
                ambient_score=0.0,
                suggested_sag=5.0,
                suggested_bias=5.0,
                suggested_comp_attack=5.0,
            )

    def _calculate_attack_characteristics(
        self, y: np.ndarray, sr: int,
        onset_frames: np.ndarray, onset_env: np.ndarray
    ) -> Tuple[float, float, float]:
        """
        어택 특성 계산

        Returns:
            (attack_sharpness, attack_time_ms, attack_consistency)
        """
        if len(onset_frames) < 2:
            return 0.5, 10.0, 0.5  # Default values

        # Calculate attack sharpness from onset envelope slope
        attack_slopes = []
        attack_times = []

        hop_length = 512
        for onset_frame in onset_frames[:50]:  # Limit for performance
            # Find peak after onset
            start = onset_frame
            end = min(onset_frame + int(sr * 0.05 / hop_length), len(onset_env) - 1)

            if end <= start:
                continue

            segment = onset_env[start:end]
            if len(segment) < 2:
                continue

            peak_idx = np.argmax(segment)
            if peak_idx > 0:
                slope = (segment[peak_idx] - segment[0]) / peak_idx
                attack_slopes.append(slope)
                attack_times.append(peak_idx * hop_length / sr * 1000)  # ms

        if not attack_slopes:
            return 0.5, 10.0, 0.5

        # Normalize sharpness to 0-1
        mean_slope = np.mean(attack_slopes)
        attack_sharpness = min(1.0, mean_slope / 0.5)  # 0.5 as reference max

        attack_time_ms = float(np.mean(attack_times))
        attack_consistency = 1.0 - min(1.0, np.std(attack_times) / (np.mean(attack_times) + 1e-10))

        return float(attack_sharpness), attack_time_ms, float(attack_consistency)

    def _calculate_sustain_characteristics(
        self, y: np.ndarray, sr: int, onset_frames: np.ndarray
    ) -> Tuple[float, float]:
        """
        서스테인 특성 계산

        Returns:
            (sustain_ratio, decay_rate)
        """
        # RMS envelope
        rms = self.librosa.feature.rms(y=y)[0]

        if len(onset_frames) == 0 or len(rms) == 0:
            return 0.5, 10.0

        # For each onset, measure decay
        decay_rates = []
        sustain_energies = []

        hop_length = 512
        for i, onset_frame in enumerate(onset_frames[:30]):
            # Define segment: onset to next onset or 2 seconds
            if i < len(onset_frames) - 1:
                end_frame = min(onset_frames[i + 1], onset_frame + int(2 * sr / hop_length))
            else:
                end_frame = min(len(rms), onset_frame + int(2 * sr / hop_length))

            if end_frame <= onset_frame + 5:
                continue

            if onset_frame >= len(rms) or end_frame > len(rms):
                continue

            segment = rms[onset_frame:end_frame]

            # Find peak and measure decay
            peak_idx = np.argmax(segment)
            if peak_idx >= len(segment) - 1:
                continue

            post_peak = segment[peak_idx:]
            if len(post_peak) < 5:
                continue

            # Calculate decay rate (dB per second)
            peak_db = 20 * np.log10(post_peak[0] + 1e-10)
            end_db = 20 * np.log10(post_peak[-1] + 1e-10)
            time_span = len(post_peak) * hop_length / sr

            if time_span > 0:
                decay_rate = (peak_db - end_db) / time_span
                decay_rates.append(max(0, decay_rate))

            # Sustain energy ratio
            if len(segment) > peak_idx + 5:
                attack_energy = np.sum(segment[:peak_idx + 1] ** 2)
                sustain_energy = np.sum(segment[peak_idx + 1:] ** 2)
                total = attack_energy + sustain_energy
                if total > 0:
                    sustain_energies.append(sustain_energy / total)

        sustain_ratio = float(np.mean(sustain_energies)) if sustain_energies else 0.5
        decay_rate = float(np.mean(decay_rates)) if decay_rates else 10.0

        return sustain_ratio, decay_rate

    def _calculate_percussiveness(
        self, y: np.ndarray, sr: int, onset_frames: np.ndarray
    ) -> Tuple[float, float]:
        """
        타악적 성격 계산 (HPSS 기반)

        Returns:
            (percussiveness, transient_energy_ratio)
        """
        # Harmonic-Percussive Source Separation
        y_harmonic, y_percussive = self.librosa.effects.hpss(y)

        # Energy ratio
        harmonic_energy = np.sum(y_harmonic ** 2)
        percussive_energy = np.sum(y_percussive ** 2)
        total_energy = harmonic_energy + percussive_energy + 1e-10

        percussiveness = percussive_energy / total_energy

        # Transient energy (first 50ms of each onset)
        transient_energy = 0
        window_samples = int(sr * 0.05)  # 50ms window

        for onset in onset_frames[:50]:
            onset_sample = int(onset * 512)  # Convert frame to sample (hop_length=512)
            end = min(onset_sample + window_samples, len(y))
            if onset_sample < len(y):
                transient_energy += np.sum(y[onset_sample:end] ** 2)

        total_signal_energy = np.sum(y ** 2) + 1e-10
        transient_energy_ratio = transient_energy / total_signal_energy

        return float(percussiveness), float(transient_energy_ratio)

    def _detect_volume_swells(
        self, y: np.ndarray, sr: int, onset_env: np.ndarray
    ) -> Tuple[bool, int, float, float]:
        """
        볼륨 스웰 감지 (앰비언트 스타일 식별용)

        Returns:
            (swell_detected, swell_count, avg_rise_time_ms, ambient_score)
        """
        try:
            from scipy.ndimage import gaussian_filter1d

            # RMS envelope with longer hop for swell detection
            rms = self.librosa.feature.rms(y=y, hop_length=2048)[0]

            if len(rms) < 10:
                return False, 0, 0.0, 0.0

            # Smooth the envelope
            rms_smooth = gaussian_filter1d(rms, sigma=5)

            # Find gradual rises (volume swells)
            # A swell is a gradual rise over 200ms-2s with low onset strength
            swells = []
            hop_length = 2048
            min_rise_frames = int(0.2 * sr / hop_length)  # 200ms
            max_rise_frames = int(2.0 * sr / hop_length)  # 2s

            # Scale onset_env to match rms frames
            onset_hop = 512
            scale_factor = hop_length / onset_hop

            i = 0
            while i < len(rms_smooth) - min_rise_frames:
                segment = rms_smooth[i:min(i + max_rise_frames, len(rms_smooth))]
                if len(segment) < min_rise_frames:
                    break

                local_min_val = rms_smooth[i]
                peak_idx = i

                # Look for peak
                for j in range(1, len(segment)):
                    if rms_smooth[i + j] > rms_smooth[peak_idx]:
                        peak_idx = i + j
                    elif rms_smooth[i + j] < rms_smooth[peak_idx] * 0.8:
                        break

                rise_frames = peak_idx - i

                if min_rise_frames <= rise_frames <= max_rise_frames:
                    rise_ratio = rms_smooth[peak_idx] / (local_min_val + 1e-10)

                    # Check if onset strength is low during rise (no attack)
                    onset_start = int(i * scale_factor)
                    onset_end = int(peak_idx * scale_factor)
                    onset_segment = onset_env[onset_start:onset_end] if onset_end < len(onset_env) else []
                    avg_onset = np.mean(onset_segment) if len(onset_segment) > 0 else 0
                    mean_onset = np.mean(onset_env)

                    if rise_ratio > 2.0 and avg_onset < mean_onset * 0.5:
                        swells.append({
                            'start': i,
                            'peak': peak_idx,
                            'rise_time': rise_frames * hop_length / sr * 1000
                        })
                        i = peak_idx + min_rise_frames
                        continue

                i += 1

            swell_count = len(swells)
            swell_detected = swell_count >= 3

            avg_rise_time = float(np.mean([s['rise_time'] for s in swells])) if swells else 0.0

            # Ambient score based on swell presence and low percussiveness
            duration = len(y) / sr
            swell_frequency = swell_count / duration if duration > 0 else 0
            ambient_score = min(1.0, swell_frequency / 0.5)  # 0.5 swells/sec = max

            return swell_detected, swell_count, avg_rise_time, float(ambient_score)

        except (ValueError, IndexError, FloatingPointError) as e:
            logger.warning(f"Volume swell detection failed: {e}")
            return False, 0, 0.0, 0.0

    def _derive_transient_pod_go_params(
        self, attack_sharpness: float, percussiveness: float,
        sustain_ratio: float, ambient_score: float
    ) -> Tuple[float, float, float]:
        """
        트랜지언트 특성에서 POD Go 파라미터 도출

        Sag: Higher = more compression/squish (inversely related to attack sharpness)
        Bias: Higher = warmer/softer attack, Lower = tighter/snappier
        Comp Attack: Higher = slower attack, lets transients through

        Returns:
            (suggested_sag, suggested_bias, suggested_comp_attack)
        """
        # Sag: 0-10 scale
        # Sharp attack + percussive = low sag (tight response)
        # Soft attack + sustained = high sag (squishy feel)
        sag = 5.0 + (sustain_ratio - 0.5) * 4.0 - attack_sharpness * 3.0
        sag = max(2.0, min(8.0, sag))

        # Bias: 0-10 scale
        # Ambient/swell style = higher bias (warmer)
        # Percussive/attack = moderate bias
        if ambient_score > 0.5:
            bias = 6.5 + ambient_score * 2.0  # 6.5-8.5 for ambient
        else:
            bias = 5.0 + sustain_ratio * 2.0 - percussiveness * 1.5
        bias = max(4.0, min(8.0, bias))

        # Comp Attack: 0-10 scale (higher = slower)
        # Sharp attacks need fast comp (low value) or very slow (high value to preserve)
        # Swells need slow comp (high value)
        if ambient_score > 0.5:
            comp_attack = 7.0 + ambient_score * 2.0  # Slow for swells
        elif attack_sharpness > 0.7:
            comp_attack = 2.0 + (1 - attack_sharpness) * 3.0  # Fast to tame
        else:
            comp_attack = 4.0 + sustain_ratio * 3.0  # Moderate
        comp_attack = max(1.0, min(9.0, comp_attack))

        return float(sag), float(bias), float(comp_attack)

    def _analyze_temporal(self, y: np.ndarray, sr: int) -> TemporalAnalysis:
        """시간적 분석 (BPM, 리버브, 딜레이)"""
        # BPM 추정
        tempo, beat_frames = self.librosa.beat.beat_track(y=y, sr=sr)

        # BPM 신뢰도 (비트 프레임 간 일관성)
        if len(beat_frames) > 2:
            beat_intervals = np.diff(beat_frames)
            tempo_conf = 1 - (np.std(beat_intervals) / (np.mean(beat_intervals) + 1e-10))
            tempo_conf = max(0, min(1, tempo_conf))
        else:
            tempo_conf = 0.3

        # 리버브 추정 (에너지 감쇠 분석)
        reverb_time, reverb_level = self._estimate_reverb(y, sr)

        # 딜레이 추정 (자기상관 분석)
        delay_detected, delay_time, delay_feedback = self._estimate_delay(y, sr)

        # tempo가 numpy array인 경우 처리
        if isinstance(tempo, np.ndarray):
            tempo_value = float(tempo[0]) if len(tempo) > 0 else 120.0
        else:
            tempo_value = float(tempo)

        return TemporalAnalysis(
            bpm=tempo_value,
            bpm_confidence=float(tempo_conf),
            reverb_time=reverb_time,
            reverb_level=reverb_level,
            delay_detected=delay_detected,
            delay_time_ms=delay_time,
            delay_feedback=delay_feedback,
        )

    def _estimate_reverb(self, y: np.ndarray, sr: int) -> Tuple[float, float]:
        """
        리버브 추정 (다중 피크 에너지 감쇠 분석)

        주의: 풀 믹스에서는 다른 악기의 서스테인도 포함되어 정확도가 낮음.
        기타 트랙이 분리된 경우 훨씬 정확함.
        """
        try:
            # 여러 구간에서 에너지 감쇠를 측정하여 평균
            rms = self.librosa.feature.rms(y=y, hop_length=512)[0]

            if len(rms) < 50:
                self._reverb_estimated = True
                return 0.0, 0.0  # 너무 짧은 오디오 — 분석 불가, 0으로 반환

            # 피크 찾기 (오디오에서 강한 어택 위치)
            from scipy.signal import find_peaks
            peaks, properties = find_peaks(rms, height=np.percentile(rms, 75), distance=int(sr / 512 * 0.5))

            if len(peaks) < 3:
                self._reverb_estimated = True
                return 0.0, 0.0  # 피크 부족 — 분석 불가

            # 각 피크 이후의 감쇠를 측정
            decay_times = []
            tail_levels = []
            hop_time = 512 / sr  # 한 프레임당 시간

            for peak_idx in peaks[:20]:  # 최대 20개 피크 분석
                # 피크 이후 구간 (최대 2초)
                end_idx = min(peak_idx + int(2.0 / hop_time), len(rms))
                decay = rms[peak_idx:end_idx]

                if len(decay) < 10:
                    continue

                peak_val = decay[0]
                if peak_val < 1e-6:
                    continue

                decay_norm = decay / peak_val

                # -20dB (에너지 1%) 도달 시간 찾기
                threshold = 0.1  # -20dB ≈ 10%
                below = np.where(decay_norm < threshold)[0]

                if len(below) > 0:
                    t_decay = below[0] * hop_time
                    # RT60 추정: -20dB 시간 * 3
                    rt60_est = t_decay * 3.0
                    decay_times.append(rt60_est)
                    tail_levels.append(float(decay_norm[min(below[0], len(decay_norm)-1)]))
                else:
                    # 2초 내에 -20dB에 도달하지 않음 = 긴 리버브
                    tail_level = float(decay_norm[-1])
                    if tail_level > 0.1:
                        decay_times.append(4.0)  # 긴 리버브로 추정
                        tail_levels.append(tail_level)

            if not decay_times:
                self._reverb_estimated = True
                return 0.0, 0.0  # 감쇠 측정 실패

            # 중앙값 사용 (이상치 제거)
            rt60 = float(np.median(decay_times))
            reverb_level = 1.0 - float(np.median(tail_levels))

            # 범위 제한
            rt60 = max(0.0, min(rt60, 8.0))
            reverb_level = max(0.0, min(reverb_level, 1.0))

            self._reverb_estimated = False
            return rt60, reverb_level

        except (ValueError, IndexError, FloatingPointError) as e:
            logger.warning(f"Reverb estimation failed: {e}")
            self._reverb_estimated = True
            return 0.0, 0.0

    def _estimate_delay(self, y: np.ndarray, sr: int) -> Tuple[bool, Optional[float], Optional[float]]:
        """
        딜레이 추정 (자기상관 + 피크 검증)

        주의: 자기상관은 반복되는 리듬 패턴도 감지할 수 있어 오감지 가능.
        여러 구간에서 일관된 피크가 나타나는지 교차 검증합니다.
        """
        try:
            # 여러 구간에서 자기상관 분석하여 교차 검증
            segment_length = min(sr * 4, len(y))  # 4초 세그먼트
            n_segments = min(3, len(y) // segment_length)

            if n_segments < 1:
                return False, None, None

            detected_delays = []

            for seg_idx in range(n_segments):
                start = seg_idx * segment_length
                end = start + segment_length
                segment = y[start:end]

                # 자기상관 계산
                autocorr = np.correlate(segment, segment, mode='full')
                autocorr = autocorr[len(autocorr)//2:]
                autocorr = autocorr / (autocorr[0] + 1e-10)

                # 150-600ms 범위에서 피크 찾기
                min_lag = int(sr * 0.15)
                max_lag = int(sr * 0.6)

                if max_lag >= len(autocorr):
                    continue

                search_range = autocorr[min_lag:max_lag]

                if len(search_range) == 0:
                    continue

                # 상위 피크들 찾기
                from scipy.signal import find_peaks
                peaks, props = find_peaks(search_range, height=0.2, prominence=0.05)

                if len(peaks) > 0:
                    best_peak = peaks[np.argmax(props["peak_heights"])]
                    peak_value = float(search_range[best_peak])
                    delay_ms = float((best_peak + min_lag) / sr * 1000)
                    detected_delays.append((delay_ms, peak_value))

            if not detected_delays:
                return False, None, None

            # 교차 검증: 여러 세그먼트에서 유사한 딜레이 타임이 감지되었는지
            if n_segments >= 2 and len(detected_delays) >= 2:
                times = [d[0] for d in detected_delays]
                time_std = np.std(times)
                time_mean = np.mean(times)

                # 세그먼트 간 딜레이 타임 차이가 30ms 이내여야 진짜 딜레이
                if time_std > 30:
                    return False, None, None

                avg_strength = np.mean([d[1] for d in detected_delays])
                return True, float(time_mean), float(avg_strength)
            elif len(detected_delays) == 1:
                delay_ms, strength = detected_delays[0]
                # 단일 세그먼트면 더 높은 임계값 적용
                if strength > 0.3:
                    return True, delay_ms, strength

            return False, None, None

        except (ValueError, IndexError, FloatingPointError) as e:
            logger.warning(f"Delay estimation failed: {e}")
            return False, None, None

    def _infer_amp_character(self, spectral: SpectralAnalysis, dynamics: DynamicsAnalysis) -> Tuple[AmpCharacter, float]:
        """
        앰프 캐릭터 추론 (톤 캐릭터 매칭)

        [중요] 이 분석은 오디오의 스펙트럼 특성을 "가장 유사한 앰프 캐릭터"에 매칭합니다.
        실제로 어떤 앰프가 사용되었는지를 감지하는 것이 아니라,
        오디오의 톤 특성이 어떤 앰프의 캐릭터에 가까운지를 추정합니다.

        풀 믹스 분석 시 다른 악기의 영향으로 정확도가 낮습니다.
        기타 트랙이 분리된 경우 더 신뢰할 수 있습니다.
        """
        centroid = spectral.spectral_centroid
        mid_ratio = spectral.mid_ratio
        high_mid_ratio = spectral.high_mid_ratio
        bass_ratio = spectral.bass_ratio

        # 연속 점수 계산 (이진 임계값 대신 그라데이션)
        scores = {
            AmpCharacter.FENDER_LIKE: 0.0,
            AmpCharacter.VOX_LIKE: 0.0,
            AmpCharacter.MARSHALL_LIKE: 0.0,
            AmpCharacter.MESA_LIKE: 0.0,
            AmpCharacter.BOUTIQUE: 0.0,
        }

        # Fender: 밝은 톤, 높은 centroid, 하이미드 강조
        scores[AmpCharacter.FENDER_LIKE] += min(1.0, max(0.0, (centroid - 2000) / 1000))
        scores[AmpCharacter.FENDER_LIKE] += min(1.0, max(0.0, (high_mid_ratio - 0.15) / 0.10))

        # Vox: 미드 두툼, 중간 밝기
        scores[AmpCharacter.VOX_LIKE] += min(1.0, max(0.0, (mid_ratio - 0.25) / 0.15))
        mid_centroid = 1.0 - abs(centroid - 2100) / 1000
        scores[AmpCharacter.VOX_LIKE] += max(0.0, mid_centroid)

        # Marshall: 크런치 게인 + 밝은 미드
        gain_score = {
            GainLevel.CRUNCH: 1.0, GainLevel.OVERDRIVE: 0.8,
            GainLevel.EDGE_OF_BREAKUP: 0.4, GainLevel.HIGH_GAIN: 0.3,
        }.get(dynamics.estimated_gain_level, 0.0)
        scores[AmpCharacter.MARSHALL_LIKE] += gain_score
        scores[AmpCharacter.MARSHALL_LIKE] += min(1.0, max(0.0, (high_mid_ratio - 0.15) / 0.10))

        # Mesa: 타이트 + 하이게인 + 강한 저음
        mesa_gain = {
            GainLevel.HIGH_GAIN: 1.0, GainLevel.OVERDRIVE: 0.6,
        }.get(dynamics.estimated_gain_level, 0.0)
        scores[AmpCharacter.MESA_LIKE] += mesa_gain
        scores[AmpCharacter.MESA_LIKE] += min(1.0, max(0.0, (bass_ratio - 0.15) / 0.10))

        # Boutique: 넓은 다이내믹 + 클리어
        scores[AmpCharacter.BOUTIQUE] += min(1.0, max(0.0, (dynamics.dynamic_range_db - 15) / 15))
        scores[AmpCharacter.BOUTIQUE] += min(1.0, max(0.0, (0.4 - dynamics.estimated_compression) / 0.3))

        # 최고 점수 선택
        best_char = max(scores, key=scores.get)
        max_score = scores[best_char]
        total_score = sum(scores.values())

        if total_score > 0:
            raw_confidence = max_score / total_score
        else:
            raw_confidence = 0.2

        # 신뢰도 상한: 앰프 캐릭터 추론은 본질적으로 추정이므로 최대 0.5
        # 기타 분리된 경우 caller가 별도로 조정 가능
        confidence = min(0.5, raw_confidence)

        return best_char, confidence

    def _detect_effects(self, y: np.ndarray, sr: int, temporal: TemporalAnalysis) -> List[EffectType]:
        """이펙트 감지"""
        effects = []

        # 리버브 감지
        if temporal.reverb_time > 0:
            if temporal.reverb_time < 1.5:
                effects.append(EffectType.REVERB_SHORT)
            else:
                effects.append(EffectType.REVERB_LONG)

        # 딜레이 감지
        if temporal.delay_detected and temporal.delay_time_ms:
            delay_ms = temporal.delay_time_ms

            # BPM 기반 딜레이 타입 추정
            if temporal.bpm > 0:
                beat_ms = 60000 / temporal.bpm
                dotted_8th = beat_ms * 0.75
                quarter = beat_ms

                if abs(delay_ms - dotted_8th) < 50:
                    effects.append(EffectType.DELAY_DOTTED_8TH)
                elif abs(delay_ms - quarter) < 50:
                    effects.append(EffectType.DELAY_QUARTER)
                elif delay_ms < 150:
                    effects.append(EffectType.DELAY_SLAPBACK)

        return effects

    def _suggest_pod_go_models(
        self,
        amp_char: AmpCharacter,
        spectral: SpectralAnalysis,
        dynamics: DynamicsAnalysis
    ) -> Tuple[List[str], List[str]]:
        """POD Go 모델 추천"""
        amps = []
        cabs = []

        # 앰프/캐비닛 추천 (config.py에서 관리)
        amp_map = {
            AmpCharacter[k.upper()]: v
            for k, v in AMP_CHARACTER_TO_POD_GO_AMPS.items()
        }
        cab_map = {
            AmpCharacter[k.upper()]: v
            for k, v in AMP_CHARACTER_TO_POD_GO_CABS.items()
        }

        amps = amp_map.get(amp_char, [DEFAULT_AMP_MODEL])
        cabs = cab_map.get(amp_char, [DEFAULT_CAB_MODEL])

        return amps, cabs

    def analyze_from_youtube(
        self,
        youtube_url: str,
        duration_limit: Optional[float] = None,
        cleanup: bool = True,
        use_demucs: bool = True,
    ) -> ToneCharacteristics:
        """
        YouTube URL에서 직접 분석

        Args:
            youtube_url: YouTube URL
            duration_limit: 분석할 최대 시간 (초), None이면 전체 분석
            cleanup: 분석 후 임시 파일 삭제 여부
            use_demucs: Demucs 기타 분리 사용 여부 (가능한 경우)

        Returns:
            ToneCharacteristics 분석 결과
        """
        audio_path = None
        output_dir = None

        try:
            output_dir = tempfile.mkdtemp(prefix="worship_tone_")
            audio_path = self.download_audio(youtube_url, output_dir)

            # Demucs 기타 분리 시도
            analysis_path = audio_path
            source_type = "full_mix"

            if use_demucs:
                try:
                    from .demucs_separator import get_separator
                    separator = get_separator()

                    if separator.is_available:
                        logger.info("Demucs 기타 분리 시도 중...")
                        sep_result = separator.separate(audio_path, output_dir)

                        if sep_result.is_separated:
                            analysis_path = sep_result.analysis_path
                            source_type = "guitar_isolated"
                            logger.info(f"기타 분리 성공: {sep_result.message}")
                        else:
                            logger.info(f"기타 분리 불가, 풀 믹스 분석: {sep_result.message}")
                    else:
                        logger.info("Demucs 미설치, 풀 믹스로 분석")
                except ImportError:
                    logger.info("Demucs 모듈 없음, 풀 믹스로 분석")

            # duration_limit이 None이거나 0이면 전체 분석
            if duration_limit is None or duration_limit <= 0:
                result = self.analyze_full(analysis_path, source_type=source_type)
            else:
                result = self.analyze(analysis_path, duration_limit=duration_limit, source_type=source_type)

            return result
        finally:
            if cleanup and output_dir and os.path.exists(output_dir):
                import shutil
                shutil.rmtree(output_dir, ignore_errors=True)

    def analyze_full(self, audio_path: str, source_type: str = "full_mix") -> ToneCharacteristics:
        """
        전체 오디오 분석 (시간 제한 없음)

        Args:
            audio_path: 오디오 파일 경로
            source_type: 오디오 소스 타입 ("guitar_isolated" | "full_mix")

        Returns:
            ToneCharacteristics 분석 결과
        """
        logger.info(f"Analyzing full audio: {audio_path} (source: {source_type})")

        # 오디오 로드 (모노, 44.1kHz) - 전체 파일
        y, sr = self.librosa.load(audio_path, sr=44100, mono=True, duration=None)

        logger.info(f"Loaded audio: {len(y)/sr:.1f} seconds")

        # 메타데이터 초기화
        self._reverb_estimated = False
        warnings = []

        if source_type == "full_mix":
            warnings.append("풀 믹스 분석: 다른 악기(드럼, 베이스 등)가 결과에 영향을 줄 수 있습니다")

        # 1. 스펙트럼 분석
        spectral = self._analyze_spectrum(y, sr)

        # 2. 다이내믹 분석
        dynamics = self._analyze_dynamics(y, sr)

        # 2.5 트랜지언트/어택 분석
        transient = self._analyze_transients(y, sr)

        # 3. 시간적 분석 (BPM, 리버브, 딜레이)
        temporal = self._analyze_temporal(y, sr)

        if self._reverb_estimated:
            warnings.append("리버브 추정 실패: 리버브 관련 값이 0으로 설정됨")

        # 4. 앰프 캐릭터 추론
        amp_char, amp_conf = self._infer_amp_character(spectral, dynamics)

        if source_type == "guitar_isolated":
            amp_conf = min(0.8, amp_conf * 1.5)
        else:
            warnings.append("앰프 캐릭터 추론은 풀 믹스 기반 추정입니다 (실제 앰프 감지 아님)")

        # 5. 이펙트 감지
        effects = self._detect_effects(y, sr, temporal)

        # 6. POD Go 모델 추천
        amp_models, cab_models = self._suggest_pod_go_models(amp_char, spectral, dynamics)

        transient_fallback = (transient is not None and transient.onset_count == 0)
        if transient_fallback:
            warnings.append("트랜지언트 분석 실패: 기본 중립값 사용 중")

        metadata = AnalysisMetadata(
            source_type=source_type,
            is_estimated=(source_type == "full_mix"),
            estimation_method="librosa 스펙트럼/다이내믹 분석" if source_type == "full_mix" else "기타 분리 후 분석",
            fallback_used=transient_fallback or self._reverb_estimated,
            warnings=warnings,
        )

        return ToneCharacteristics(
            spectral=spectral,
            dynamics=dynamics,
            temporal=temporal,
            amp_character=amp_char,
            amp_confidence=amp_conf,
            detected_effects=effects,
            suggested_amp_models=amp_models,
            suggested_cab_models=cab_models,
            audio_duration=len(y) / sr,
            sample_rate=sr,
            transient=transient,
            metadata=metadata,
        )


def format_analysis_report(analysis: ToneCharacteristics) -> str:
    """분석 결과를 마크다운 형식으로 포맷"""
    lines = []

    lines.append("# 🎸 오디오 분석 결과\n")

    # 스펙트럼
    lines.append("## 📊 스펙트럼 분석")
    lines.append(f"- **Spectral Centroid**: {analysis.spectral.spectral_centroid:.0f} Hz (밝기 지표)")
    lines.append(f"- **저음 (Bass)**: {analysis.spectral.bass_ratio*100:.1f}%")
    lines.append(f"- **중저음 (Low-Mid)**: {analysis.spectral.low_mid_ratio*100:.1f}%")
    lines.append(f"- **중음 (Mid)**: {analysis.spectral.mid_ratio*100:.1f}%")
    lines.append(f"- **중고음 (High-Mid)**: {analysis.spectral.high_mid_ratio*100:.1f}%")
    lines.append(f"- **고음 (Treble)**: {analysis.spectral.treble_ratio*100:.1f}%")
    lines.append("")

    # EQ 추천
    if analysis.spectral.eq_suggestion:
        lines.append("### EQ 추천 (원본 밸런스 보정)")
        for band, gain in analysis.spectral.eq_suggestion.items():
            direction = "↑" if gain > 0 else "↓" if gain < 0 else "="
            lines.append(f"- **{band}**: {gain:+.1f} dB {direction}")
        lines.append("")

    # 다이내믹
    lines.append("## 🎚️ 다이내믹 분석")
    lines.append(f"- **게인 레벨**: {analysis.dynamics.estimated_gain_level.value} ({analysis.dynamics.gain_confidence*100:.0f}% 신뢰도)")
    lines.append(f"- **다이내믹 레인지**: {analysis.dynamics.dynamic_range_db:.1f} dB")
    lines.append(f"- **컴프레션 추정**: {analysis.dynamics.estimated_compression*100:.0f}%")
    lines.append("")

    # 트랜지언트/어택 분석 (NEW)
    if analysis.transient:
        t = analysis.transient
        lines.append("## 🎯 트랜지언트/어택 분석")
        lines.append(f"- **온셋 밀도**: {t.onset_density:.2f}/초 ({t.onset_count}개)")
        lines.append(f"- **어택 날카로움**: {t.attack_sharpness*100:.0f}%")
        lines.append(f"- **평균 어택 시간**: {t.attack_time_ms:.1f}ms")
        lines.append(f"- **서스테인 비율**: {t.sustain_ratio*100:.0f}%")
        lines.append(f"- **타악적 성격**: {t.percussiveness*100:.0f}%")

        if t.volume_swell_detected:
            lines.append(f"- **🌊 볼륨 스웰 감지**: {t.volume_swell_count}회 (평균 {t.swell_rise_time_ms:.0f}ms)")
            lines.append(f"- **앰비언트 점수**: {t.ambient_score*100:.0f}%")

        lines.append("")
        lines.append("### POD Go 추천 (트랜지언트 기반)")
        lines.append(f"- **Sag**: {t.suggested_sag:.1f}")
        lines.append(f"- **Bias**: {t.suggested_bias:.1f}")
        lines.append(f"- **Comp Attack**: {t.suggested_comp_attack:.1f}")
        lines.append("")

    # 시간적 분석
    lines.append("## ⏱️ 시간적 분석")
    lines.append(f"- **BPM**: {analysis.temporal.bpm:.0f} ({analysis.temporal.bpm_confidence*100:.0f}% 신뢰도)")
    lines.append(f"- **리버브**: ~{analysis.temporal.reverb_time:.1f}초, 레벨 {analysis.temporal.reverb_level*100:.0f}%")
    if analysis.temporal.delay_detected:
        lines.append(f"- **딜레이**: {analysis.temporal.delay_time_ms:.0f}ms, 피드백 {analysis.temporal.delay_feedback*100:.0f}%")
    lines.append("")

    # 앰프 추론
    lines.append("## 🔊 앰프 캐릭터 추론")
    source_label = ""
    if analysis.metadata:
        source_label = " [기타 분리 분석]" if analysis.metadata.source_type == "guitar_isolated" else " [풀 믹스 추정]"
    lines.append(f"- **추정 앰프 타입**: {analysis.amp_character.value} ({analysis.amp_confidence*100:.0f}% 신뢰도){source_label}")
    if analysis.metadata and analysis.metadata.source_type == "full_mix":
        lines.append(f"  - ⚠️ 풀 믹스 기반 추정이므로 실제 앰프와 다를 수 있습니다")
    lines.append("")

    # 이펙트 감지
    if analysis.detected_effects:
        lines.append("## 🎛️ 감지된 이펙트")
        for effect in analysis.detected_effects:
            lines.append(f"- {effect.value}")
        lines.append("")

    # POD Go 추천
    lines.append("## 🎸 POD Go 추천")
    lines.append("### 앰프")
    for amp in analysis.suggested_amp_models:
        lines.append(f"- {amp}")
    lines.append("### 캐비닛")
    for cab in analysis.suggested_cab_models:
        lines.append(f"- {cab}")

    # 메타데이터 및 경고
    if analysis.metadata:
        lines.append("")
        lines.append("## 📋 분석 메타데이터")
        source_desc = "기타 트랙 분리 분석 (Demucs)" if analysis.metadata.source_type == "guitar_isolated" else "풀 믹스 분석"
        lines.append(f"- **분석 소스**: {source_desc}")
        if analysis.metadata.fallback_used:
            lines.append(f"- ⚠️ 일부 값이 분석 실패로 기본값을 사용합니다")
        if analysis.metadata.warnings:
            lines.append("- **경고:**")
            for w in analysis.metadata.warnings:
                lines.append(f"  - {w}")

    return "\n".join(lines)


# === 테스트 ===
if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) < 2:
        print("Usage: python audio_analyzer.py <youtube_url>")
        print("Example: python audio_analyzer.py https://www.youtube.com/watch?v=...")
        sys.exit(1)

    analyzer = AudioAnalyzer(use_essentia=False)  # essentia 없이 테스트

    try:
        result = analyzer.analyze_from_youtube(sys.argv[1])
        print(format_analysis_report(result))
    except Exception as e:
        print(f"분석 오류: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
