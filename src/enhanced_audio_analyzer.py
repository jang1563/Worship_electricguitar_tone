"""
향상된 오디오 분석기

기존 audio_analyzer.py를 확장하여 추가 기능 제공:
1. Demucs 기반 기타 트랙 분리 (GPU 지원)
2. 하모닉 분석 (2차/3차 배음 비율) - 앰프 캐릭터 정밀 감지
3. 구간별 게인 추적 - 곡 전체의 다이내믹 맵
4. 레퍼런스 톤 매칭 - 알려진 톤 DB와 비교
"""

import os
import subprocess
import tempfile
import logging
import json
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Tuple, Any
from enum import Enum
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

# Demucs 사용 가능 여부 체크
DEMUCS_AVAILABLE = False
try:
    import torch
    import torchaudio
    DEMUCS_AVAILABLE = True
    logger.info(f"PyTorch available: {torch.__version__}, CUDA: {torch.cuda.is_available()}")
except ImportError:
    logger.warning("PyTorch/torchaudio not available. Demucs separation disabled.")


# ============================================================
# 데이터 클래스 정의
# ============================================================

@dataclass
class HarmonicAnalysis:
    """하모닉 분석 결과 - 앰프 캐릭터 정밀 감지용"""
    fundamental_freq: float          # 기본 주파수 (Hz)
    second_harmonic_ratio: float     # 2차 배음 비율 (짝수 배음 - 진공관 특성)
    third_harmonic_ratio: float      # 3차 배음 비율 (홀수 배음 - 트랜지스터 특성)
    harmonic_distortion_total: float # THD
    even_odd_ratio: float            # 짝수/홀수 배음 비율

    # 앰프 타입 추론
    amp_warmth: float                # 따뜻함 (0-1, 짝수 배음 기반)
    amp_bite: float                  # 물어뜯는 느낌 (0-1, 홀수 배음 기반)
    amp_clarity: float               # 명료도 (0-1, 낮은 THD)


@dataclass
class SectionGain:
    """구간별 게인 정보"""
    start_time: float       # 시작 시간 (초)
    end_time: float         # 종료 시간 (초)
    section_type: str       # 구간 타입 (intro, verse, chorus, bridge, outro)
    avg_gain_level: float   # 평균 게인 레벨 (0-1)
    peak_gain_level: float  # 피크 게인 레벨
    gain_character: str     # clean, crunch, overdrive, high_gain
    dynamics_range: float   # 다이내믹 레인지 (dB)


@dataclass
class SectionAnalysis:
    """구간별 분석 결과"""
    sections: List[SectionGain]
    total_sections: int
    dominant_gain_character: str
    gain_progression: str  # building, steady, dynamic, decreasing


@dataclass
class ToneFingerprint:
    """톤 지문 - 레퍼런스 매칭용"""
    spectral_shape: List[float]     # 20개 밴드 스펙트럼
    harmonic_profile: List[float]   # 배음 프로파일
    dynamic_envelope: List[float]   # 다이내믹 엔벨로프
    transient_attack: float         # 어택 특성
    sustain_character: float        # 서스테인 특성

    def to_vector(self) -> np.ndarray:
        """비교용 벡터 변환"""
        return np.concatenate([
            self.spectral_shape,
            self.harmonic_profile,
            self.dynamic_envelope,
            [self.transient_attack, self.sustain_character]
        ])


@dataclass
class ReferenceMatch:
    """레퍼런스 톤 매칭 결과"""
    reference_name: str
    artist: str
    song: str
    similarity_score: float  # 0-1
    matched_characteristics: List[str]
    suggested_settings: Dict[str, Any]


@dataclass
class EnhancedToneAnalysis:
    """향상된 톤 분석 결과"""
    # 기본 분석 (audio_analyzer.py에서)
    spectral: Any  # SpectralAnalysis
    dynamics: Any  # DynamicsAnalysis
    temporal: Any  # TemporalAnalysis
    amp_character: Any  # AmpCharacter
    amp_confidence: float
    detected_effects: List[Any]

    # 향상된 분석
    harmonic: Optional[HarmonicAnalysis] = None
    sections: Optional[SectionAnalysis] = None
    tone_fingerprint: Optional[ToneFingerprint] = None
    reference_matches: List[ReferenceMatch] = field(default_factory=list)

    # 분리된 기타 트랙 사용 여부
    guitar_isolated: bool = False
    isolation_quality: float = 0.0


# ============================================================
# 레퍼런스 톤 데이터베이스
# ============================================================

# 워십 기타 레퍼런스 톤 DB (확장 가능)
REFERENCE_TONE_DB: Dict[str, Dict] = {
    "hillsong_edge_clean": {
        "artist": "Hillsong",
        "description": "Edge of breakup clean",
        "spectral_shape": [0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.35, 0.3, 0.25, 0.2,
                          0.18, 0.15, 0.12, 0.1, 0.08, 0.06, 0.04, 0.03, 0.02, 0.01],
        "harmonic_profile": [1.0, 0.4, 0.2, 0.15, 0.1, 0.08, 0.05, 0.03],
        "even_odd_ratio": 0.65,
        "gain_level": 0.3,
        "suggested_amp": "Litigator",
        "suggested_settings": {
            "amp": {"drive": 4.5, "bass": 5, "mid": 6, "treble": 6.5, "presence": 6},
            "comp": {"threshold": -15, "ratio": 3, "attack": 15, "release": 100},
            "delay": {"time_ms": 375, "feedback": 35, "mix": 25},
            "reverb": {"decay": 2.5, "mix": 30, "type": "hall"}
        }
    },
    "bethel_ambient": {
        "artist": "Bethel Music",
        "description": "Ambient pad-like guitar",
        "spectral_shape": [0.08, 0.1, 0.15, 0.2, 0.25, 0.28, 0.3, 0.28, 0.25, 0.22,
                          0.2, 0.18, 0.15, 0.12, 0.1, 0.08, 0.06, 0.05, 0.04, 0.03],
        "harmonic_profile": [1.0, 0.5, 0.35, 0.25, 0.18, 0.12, 0.08, 0.05],
        "even_odd_ratio": 0.7,
        "gain_level": 0.25,
        "suggested_amp": "US Deluxe Nrm",
        "suggested_settings": {
            "amp": {"drive": 3.5, "bass": 4.5, "mid": 5.5, "treble": 6, "presence": 5.5},
            "comp": {"threshold": -18, "ratio": 4, "attack": 20, "release": 150},
            "delay": {"time_ms": 450, "feedback": 45, "mix": 35},
            "reverb": {"decay": 4.0, "mix": 45, "type": "shimmer"}
        }
    },
    "elevation_drive": {
        "artist": "Elevation Worship",
        "description": "Modern worship drive",
        "spectral_shape": [0.12, 0.18, 0.22, 0.28, 0.32, 0.35, 0.33, 0.3, 0.25, 0.2,
                          0.17, 0.14, 0.11, 0.09, 0.07, 0.05, 0.04, 0.03, 0.02, 0.01],
        "harmonic_profile": [1.0, 0.55, 0.4, 0.3, 0.22, 0.15, 0.1, 0.06],
        "even_odd_ratio": 0.55,
        "gain_level": 0.5,
        "suggested_amp": "Placater Dirty",
        "suggested_settings": {
            "amp": {"drive": 5.5, "bass": 5.5, "mid": 6, "treble": 6, "presence": 6.5},
            "comp": {"threshold": -12, "ratio": 3.5, "attack": 10, "release": 80},
            "delay": {"time_ms": 350, "feedback": 30, "mix": 20},
            "reverb": {"decay": 2.0, "mix": 25, "type": "plate"}
        }
    },
    "jesus_culture_high_gain": {
        "artist": "Jesus Culture",
        "description": "High energy lead",
        "spectral_shape": [0.15, 0.2, 0.25, 0.3, 0.35, 0.38, 0.35, 0.3, 0.25, 0.2,
                          0.16, 0.13, 0.1, 0.08, 0.06, 0.04, 0.03, 0.02, 0.015, 0.01],
        "harmonic_profile": [1.0, 0.6, 0.45, 0.35, 0.28, 0.2, 0.14, 0.09],
        "even_odd_ratio": 0.5,
        "gain_level": 0.7,
        "suggested_amp": "Brit Plexi Brt",
        "suggested_settings": {
            "amp": {"drive": 7, "bass": 6, "mid": 7, "treble": 6.5, "presence": 7},
            "comp": {"threshold": -10, "ratio": 4, "attack": 8, "release": 60},
            "delay": {"time_ms": 300, "feedback": 25, "mix": 18},
            "reverb": {"decay": 1.8, "mix": 20, "type": "room"}
        }
    },
    "maverick_bluesy": {
        "artist": "Maverick City",
        "description": "Bluesy gospel tone",
        "spectral_shape": [0.14, 0.18, 0.23, 0.28, 0.32, 0.34, 0.32, 0.28, 0.24, 0.2,
                          0.17, 0.14, 0.11, 0.09, 0.07, 0.05, 0.04, 0.03, 0.02, 0.01],
        "harmonic_profile": [1.0, 0.5, 0.38, 0.28, 0.2, 0.14, 0.09, 0.05],
        "even_odd_ratio": 0.6,
        "gain_level": 0.45,
        "suggested_amp": "US Princess",
        "suggested_settings": {
            "amp": {"drive": 5, "bass": 5.5, "mid": 5.5, "treble": 6, "presence": 5.5},
            "comp": {"threshold": -14, "ratio": 3, "attack": 12, "release": 90},
            "delay": {"time_ms": 320, "feedback": 28, "mix": 22},
            "reverb": {"decay": 2.2, "mix": 28, "type": "spring"}
        }
    }
}


# ============================================================
# Demucs 기타 트랙 분리 (demucs_separator 모듈 위임)
# ============================================================

# GuitarSeparator는 demucs_separator.py에 통합됨
try:
    from .demucs_separator import GuitarSeparator as _DemucsGuitarSeparator
    _DEMUCS_SEP_AVAILABLE = True
except ImportError:
    _DEMUCS_SEP_AVAILABLE = False


class GuitarSeparator:
    """Demucs를 이용한 기타 트랙 분리 (demucs_separator.py에 위임)"""

    def __init__(self, model_name: str = "htdemucs", use_gpu: bool = True):
        self._delegate = None
        if _DEMUCS_SEP_AVAILABLE and DEMUCS_AVAILABLE:
            self._delegate = _DemucsGuitarSeparator(model_name=model_name)

    def separate(self, audio_path: str, output_dir: Optional[str] = None) -> Optional[str]:
        """기타 트랙 분리 → 파일 경로 반환"""
        if self._delegate is None:
            logger.warning("Demucs not available, returning original audio")
            return None

        result = self._delegate.separate(audio_path, output_dir)
        if result.is_separated and result.guitar_path:
            return result.guitar_path
        return None

    def estimate_isolation_quality(self, original_path: str, isolated_path: str) -> float:
        """분리 품질 추정 (0-1)"""
        try:
            import librosa
            y_orig, sr = librosa.load(original_path, sr=22050, duration=30)
            y_iso, _ = librosa.load(isolated_path, sr=22050, duration=30)
            orig_energy = np.sum(y_orig ** 2)
            iso_energy = np.sum(y_iso ** 2)
            ratio = iso_energy / (orig_energy + 1e-10)
            if 0.1 <= ratio <= 0.5:
                return min(1.0, 0.8 + 0.2 * (1 - abs(ratio - 0.3) / 0.2))
            elif ratio < 0.1:
                return ratio / 0.1 * 0.5
            return max(0.0, min(1.0, max(0.5, 1 - (ratio - 0.5) / 0.5)))
        except Exception as e:
            logger.error(f"Quality estimation failed: {e}")
            return 0.5


# ============================================================
# 하모닉 분석기
# ============================================================

class HarmonicAnalyzer:
    """하모닉 분석 - 2차/3차 배음 비율로 앰프 캐릭터 감지"""

    def __init__(self):
        try:
            import librosa
            self.librosa = librosa
        except ImportError:
            raise ImportError("librosa required for harmonic analysis")

    def analyze(self, y: np.ndarray, sr: int) -> HarmonicAnalysis:
        """
        하모닉 분석 수행

        Args:
            y: 오디오 신호
            sr: 샘플레이트

        Returns:
            HarmonicAnalysis 결과
        """
        # 1. 기본 주파수 추출 (YIN 알고리즘)
        f0 = self._estimate_fundamental(y, sr)

        # 2. 스펙트럼 분석
        S = np.abs(self.librosa.stft(y))
        freqs = self.librosa.fft_frequencies(sr=sr)

        # 3. 배음 분석
        harmonics = self._analyze_harmonics(S, freqs, f0)

        # 4. THD 계산
        thd = self._calculate_thd(harmonics)

        # 5. 앰프 특성 계산
        warmth, bite, clarity = self._calculate_amp_characteristics(harmonics, thd)

        # 짝수/홀수 배음 비율
        even_harmonics = harmonics.get(2, 0) + harmonics.get(4, 0) + harmonics.get(6, 0)
        odd_harmonics = harmonics.get(3, 0) + harmonics.get(5, 0) + harmonics.get(7, 0)
        even_odd_ratio = even_harmonics / (odd_harmonics + even_harmonics + 1e-10)

        return HarmonicAnalysis(
            fundamental_freq=f0,
            second_harmonic_ratio=harmonics.get(2, 0),
            third_harmonic_ratio=harmonics.get(3, 0),
            harmonic_distortion_total=thd,
            even_odd_ratio=even_odd_ratio,
            amp_warmth=warmth,
            amp_bite=bite,
            amp_clarity=clarity
        )

    def _estimate_fundamental(self, y: np.ndarray, sr: int) -> float:
        """기본 주파수 추정"""
        try:
            # piptrack을 사용한 피치 추출
            pitches, magnitudes = self.librosa.piptrack(y=y, sr=sr, fmin=75, fmax=1000)

            # 가장 강한 피치 찾기
            pitch_values = []
            for t in range(magnitudes.shape[1]):
                idx = magnitudes[:, t].argmax()
                pitch = pitches[idx, t]
                if pitch > 0:
                    pitch_values.append(pitch)

            if pitch_values:
                # 중앙값 사용 (아웃라이어 제거)
                return float(np.median(pitch_values))

            return 200.0  # 기본값 (기타 평균 피치)

        except Exception as e:
            logger.warning(f"Fundamental frequency estimation failed: {e}")
            return 200.0

    def _analyze_harmonics(self, S: np.ndarray, freqs: np.ndarray, f0: float) -> Dict[int, float]:
        """배음 분석"""
        harmonics = {}

        # 스펙트럼 평균
        S_mean = np.mean(S, axis=1)

        # 기본 주파수 에너지
        f0_idx = np.argmin(np.abs(freqs - f0))
        f0_energy = S_mean[max(0, f0_idx-2):f0_idx+3].max()

        if f0_energy <= 0:
            return {2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 0}

        # 2~7차 배음 분석
        for n in range(2, 8):
            harmonic_freq = f0 * n
            if harmonic_freq >= freqs[-1]:
                harmonics[n] = 0
                continue

            h_idx = np.argmin(np.abs(freqs - harmonic_freq))
            h_energy = S_mean[max(0, h_idx-2):h_idx+3].max()

            harmonics[n] = h_energy / f0_energy

        return harmonics

    def _calculate_thd(self, harmonics: Dict[int, float]) -> float:
        """Total Harmonic Distortion 계산"""
        harmonic_power = sum(h ** 2 for h in harmonics.values())
        return np.sqrt(harmonic_power)

    def _calculate_amp_characteristics(
        self, harmonics: Dict[int, float], thd: float
    ) -> Tuple[float, float, float]:
        """앰프 특성 계산"""
        # Warmth: 짝수 배음 기반 (진공관 특성)
        warmth = (harmonics.get(2, 0) + harmonics.get(4, 0) * 0.5) / 1.5
        warmth = min(1.0, warmth)

        # Bite: 홀수 배음 기반 (트랜지스터/클리핑 특성)
        bite = (harmonics.get(3, 0) + harmonics.get(5, 0) * 0.7) / 1.7
        bite = min(1.0, bite)

        # Clarity: THD가 낮을수록 명료함
        clarity = max(0, 1 - thd)

        return warmth, bite, clarity


# ============================================================
# 구간별 게인 추적
# ============================================================

class SectionGainTracker:
    """구간별 게인 추적 및 분석"""

    def __init__(self, section_duration: float = 10.0):
        """
        Args:
            section_duration: 구간 길이 (초)
        """
        self.section_duration = section_duration

        try:
            import librosa
            self.librosa = librosa
        except ImportError:
            raise ImportError("librosa required")

    def analyze(self, y: np.ndarray, sr: int) -> SectionAnalysis:
        """구간별 분석 수행"""
        total_duration = len(y) / sr
        sections = []

        # 구간별 분석
        for i, start in enumerate(np.arange(0, total_duration, self.section_duration)):
            end = min(start + self.section_duration, total_duration)

            start_sample = int(start * sr)
            end_sample = int(end * sr)
            y_section = y[start_sample:end_sample]

            if len(y_section) < sr:  # 최소 1초
                continue

            section = self._analyze_section(y_section, sr, start, end, i)
            sections.append(section)

        # 전체 분석
        dominant_character = self._find_dominant_character(sections)
        progression = self._analyze_progression(sections)

        return SectionAnalysis(
            sections=sections,
            total_sections=len(sections),
            dominant_gain_character=dominant_character,
            gain_progression=progression
        )

    def _analyze_section(
        self, y: np.ndarray, sr: int, start: float, end: float, index: int
    ) -> SectionGain:
        """단일 구간 분석"""
        # RMS 기반 게인 레벨
        rms = self.librosa.feature.rms(y=y)[0]
        avg_gain = float(np.mean(rms))
        peak_gain = float(np.max(rms))

        # 다이내믹 레인지
        db_values = 20 * np.log10(rms + 1e-10)
        dynamics = float(np.percentile(db_values, 95) - np.percentile(db_values, 5))

        # 게인 캐릭터 결정
        zcr = np.mean(self.librosa.feature.zero_crossing_rate(y))

        if avg_gain < 0.05 and zcr < 0.05:
            character = "clean"
        elif avg_gain < 0.1 or zcr < 0.08:
            character = "edge_of_breakup"
        elif avg_gain < 0.2 or zcr < 0.12:
            character = "crunch"
        elif avg_gain < 0.35:
            character = "overdrive"
        else:
            character = "high_gain"

        # 구간 타입 추정 (위치 기반 간단한 추정)
        total_sections = max(1, int((end - start) / self.section_duration) + index)
        position_ratio = index / total_sections

        if position_ratio < 0.1:
            section_type = "intro"
        elif position_ratio > 0.9:
            section_type = "outro"
        elif avg_gain > np.percentile([s.avg_gain_level for s in []] or [avg_gain], 75):
            section_type = "chorus"
        elif avg_gain < np.percentile([s.avg_gain_level for s in []] or [avg_gain], 25):
            section_type = "verse"
        else:
            section_type = "bridge"

        return SectionGain(
            start_time=start,
            end_time=end,
            section_type=section_type,
            avg_gain_level=avg_gain,
            peak_gain_level=peak_gain,
            gain_character=character,
            dynamics_range=dynamics
        )

    def _find_dominant_character(self, sections: List[SectionGain]) -> str:
        """가장 많이 등장하는 게인 캐릭터"""
        if not sections:
            return "clean"

        from collections import Counter
        characters = [s.gain_character for s in sections]
        return Counter(characters).most_common(1)[0][0]

    def _analyze_progression(self, sections: List[SectionGain]) -> str:
        """게인 진행 패턴 분석"""
        if len(sections) < 3:
            return "steady"

        gains = [s.avg_gain_level for s in sections]

        # 추세 계산
        x = np.arange(len(gains))
        slope = np.polyfit(x, gains, 1)[0]

        # 변동성 계산
        variance = np.var(gains)

        if variance > 0.01:
            return "dynamic"
        elif slope > 0.005:
            return "building"
        elif slope < -0.005:
            return "decreasing"
        else:
            return "steady"


# ============================================================
# 레퍼런스 톤 매칭
# ============================================================

class ReferenceToneMatcher:
    """레퍼런스 톤 DB와 비교하여 가장 유사한 톤 찾기"""

    def __init__(self, reference_db: Optional[Dict] = None):
        self.reference_db = reference_db or REFERENCE_TONE_DB

    def create_fingerprint(
        self,
        spectral: Any,
        harmonic: Optional[HarmonicAnalysis],
        dynamics: Any
    ) -> ToneFingerprint:
        """톤 지문 생성"""
        # 스펙트럼 형태 (20 밴드)
        spectral_shape = [
            spectral.bass_ratio,
            spectral.low_mid_ratio,
            spectral.mid_ratio,
            spectral.high_mid_ratio,
            spectral.treble_ratio
        ]
        # 20 밴드로 보간
        spectral_shape = np.interp(
            np.linspace(0, 4, 20),
            np.arange(5),
            spectral_shape
        ).tolist()

        # 하모닉 프로파일
        if harmonic:
            harmonic_profile = [
                1.0,  # fundamental
                harmonic.second_harmonic_ratio,
                harmonic.third_harmonic_ratio,
                harmonic.second_harmonic_ratio * 0.5,  # 4th 추정
                harmonic.third_harmonic_ratio * 0.5,   # 5th 추정
                harmonic.second_harmonic_ratio * 0.25,
                harmonic.third_harmonic_ratio * 0.25,
                0.1
            ]
        else:
            harmonic_profile = [1.0, 0.4, 0.2, 0.15, 0.1, 0.08, 0.05, 0.03]

        # 다이내믹 엔벨로프 (10 포인트)
        dynamic_envelope = [
            dynamics.rms_mean,
            dynamics.rms_std,
            dynamics.dynamic_range_db / 30,
            dynamics.estimated_compression,
            dynamics.gain_confidence
        ]
        # 10 포인트로 확장
        dynamic_envelope = dynamic_envelope + [0.0] * 5

        # 어택/서스테인
        transient_attack = 1 - dynamics.estimated_compression
        sustain_character = dynamics.rms_mean / (dynamics.rms_std + 0.001)
        sustain_character = min(1.0, sustain_character / 10)

        return ToneFingerprint(
            spectral_shape=spectral_shape,
            harmonic_profile=harmonic_profile,
            dynamic_envelope=dynamic_envelope,
            transient_attack=transient_attack,
            sustain_character=sustain_character
        )

    def match(self, fingerprint: ToneFingerprint, top_k: int = 3) -> List[ReferenceMatch]:
        """레퍼런스 DB에서 매칭"""
        matches = []

        for ref_name, ref_data in self.reference_db.items():
            similarity = self._calculate_similarity(fingerprint, ref_data)

            matched_chars = self._find_matched_characteristics(fingerprint, ref_data)

            matches.append(ReferenceMatch(
                reference_name=ref_name,
                artist=ref_data.get("artist", "Unknown"),
                song=ref_data.get("description", ""),
                similarity_score=similarity,
                matched_characteristics=matched_chars,
                suggested_settings=ref_data.get("suggested_settings", {})
            ))

        # 점수 순 정렬
        matches.sort(key=lambda x: x.similarity_score, reverse=True)

        return matches[:top_k]

    def _calculate_similarity(self, fingerprint: ToneFingerprint, ref_data: Dict) -> float:
        """코사인 유사도 기반 매칭"""
        # 레퍼런스 벡터 구성
        ref_spectral = np.array(ref_data.get("spectral_shape", [0.2] * 20))
        ref_harmonic = np.array(ref_data.get("harmonic_profile", [1.0, 0.4, 0.2] + [0.1] * 5))

        # 입력 벡터
        fp_spectral = np.array(fingerprint.spectral_shape)
        fp_harmonic = np.array(fingerprint.harmonic_profile)

        # 코사인 유사도
        def cosine_sim(a, b):
            return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-10)

        spectral_sim = cosine_sim(fp_spectral, ref_spectral)
        harmonic_sim = cosine_sim(fp_harmonic, ref_harmonic)

        # 가중 평균
        return float(spectral_sim * 0.6 + harmonic_sim * 0.4)

    def _find_matched_characteristics(
        self, fingerprint: ToneFingerprint, ref_data: Dict
    ) -> List[str]:
        """매칭된 특성 찾기"""
        matched = []

        # 게인 레벨 매칭
        ref_gain = ref_data.get("gain_level", 0.5)
        fp_gain = fingerprint.dynamic_envelope[0]  # rms_mean
        if abs(ref_gain - fp_gain * 3) < 0.2:  # 스케일 조정
            matched.append("gain_level")

        # 짝수/홀수 배음 비율 매칭
        ref_eo = ref_data.get("even_odd_ratio", 0.5)
        fp_eo = sum(fingerprint.harmonic_profile[1::2]) / (
            sum(fingerprint.harmonic_profile[2::2]) + sum(fingerprint.harmonic_profile[1::2]) + 1e-10
        )
        if abs(ref_eo - fp_eo) < 0.15:
            matched.append("harmonic_character")

        # 밝기 매칭 (high frequencies)
        ref_bright = sum(ref_data.get("spectral_shape", [0.1] * 20)[15:])
        fp_bright = sum(fingerprint.spectral_shape[15:])
        if abs(ref_bright - fp_bright) < 0.05:
            matched.append("brightness")

        return matched


# ============================================================
# 통합 향상된 분석기
# ============================================================

class EnhancedAudioAnalyzer:
    """향상된 오디오 분석기 - 모든 기능 통합"""

    def __init__(
        self,
        use_demucs: bool = True,
        use_gpu: bool = True,
        section_duration: float = 10.0
    ):
        self.use_demucs = use_demucs and DEMUCS_AVAILABLE
        self.use_gpu = use_gpu

        # 컴포넌트 초기화
        if self.use_demucs:
            self.separator = GuitarSeparator(use_gpu=use_gpu)
        else:
            self.separator = None

        self.harmonic_analyzer = HarmonicAnalyzer()
        self.section_tracker = SectionGainTracker(section_duration)
        self.reference_matcher = ReferenceToneMatcher()

        # 기존 분석기 (audio_analyzer.py)
        from .audio_analyzer import AudioAnalyzer
        self.base_analyzer = AudioAnalyzer(use_essentia=False)

    def analyze(
        self,
        audio_path: str,
        duration_limit: Optional[float] = None,
        isolate_guitar: bool = True
    ) -> EnhancedToneAnalysis:
        """
        향상된 오디오 분석 수행

        Args:
            audio_path: 오디오 파일 경로
            duration_limit: 분석 시간 제한 (초)
            isolate_guitar: 기타 트랙 분리 사용 여부

        Returns:
            EnhancedToneAnalysis 결과
        """
        import librosa

        # 1. 기타 트랙 분리 (선택적)
        guitar_path = audio_path
        guitar_isolated = False
        isolation_quality = 0.0

        if isolate_guitar and self.separator:
            logger.info("Isolating guitar track with Demucs...")
            isolated_path = self.separator.separate(audio_path)
            if isolated_path:
                guitar_path = isolated_path
                guitar_isolated = True
                isolation_quality = self.separator.estimate_isolation_quality(
                    audio_path, isolated_path
                )
                logger.info(f"Guitar isolation quality: {isolation_quality:.2f}")

        # 2. 오디오 로드
        y, sr = librosa.load(guitar_path, sr=44100, mono=True, duration=duration_limit)

        # 3. 기본 분석 (audio_analyzer.py)
        if duration_limit:
            base_result = self.base_analyzer.analyze(guitar_path, duration_limit)
        else:
            base_result = self.base_analyzer.analyze_full(guitar_path)

        # 4. 하모닉 분석
        logger.info("Performing harmonic analysis...")
        harmonic = self.harmonic_analyzer.analyze(y, sr)

        # 5. 구간별 게인 추적
        logger.info("Tracking section-wise gain...")
        sections = self.section_tracker.analyze(y, sr)

        # 6. 톤 지문 생성 및 레퍼런스 매칭
        logger.info("Matching with reference tones...")
        fingerprint = self.reference_matcher.create_fingerprint(
            base_result.spectral, harmonic, base_result.dynamics
        )
        reference_matches = self.reference_matcher.match(fingerprint)

        return EnhancedToneAnalysis(
            spectral=base_result.spectral,
            dynamics=base_result.dynamics,
            temporal=base_result.temporal,
            amp_character=base_result.amp_character,
            amp_confidence=base_result.amp_confidence,
            detected_effects=base_result.detected_effects,
            harmonic=harmonic,
            sections=sections,
            tone_fingerprint=fingerprint,
            reference_matches=reference_matches,
            guitar_isolated=guitar_isolated,
            isolation_quality=isolation_quality
        )

    def analyze_from_youtube(
        self,
        youtube_url: str,
        duration_limit: Optional[float] = None,
        isolate_guitar: bool = True,
        cleanup: bool = True
    ) -> EnhancedToneAnalysis:
        """YouTube URL에서 직접 분석"""
        audio_path = None
        output_dir = None

        try:
            output_dir = tempfile.mkdtemp(prefix="enhanced_analysis_")
            audio_path = self.base_analyzer.download_audio(youtube_url, output_dir)

            result = self.analyze(
                audio_path,
                duration_limit=duration_limit,
                isolate_guitar=isolate_guitar
            )

            return result

        finally:
            if cleanup and output_dir and os.path.exists(output_dir):
                import shutil
                shutil.rmtree(output_dir, ignore_errors=True)


# ============================================================
# 포맷팅
# ============================================================

def format_enhanced_report(analysis: EnhancedToneAnalysis) -> str:
    """향상된 분석 결과를 마크다운으로 포맷"""
    lines = []

    lines.append("# 🎸 향상된 오디오 분석 결과\n")

    # 분리 정보
    if analysis.guitar_isolated:
        lines.append(f"✅ **기타 트랙 분리됨** (품질: {analysis.isolation_quality*100:.0f}%)")
        lines.append("")

    # 하모닉 분석
    if analysis.harmonic:
        h = analysis.harmonic
        lines.append("## 🎵 하모닉 분석")
        lines.append(f"- **기본 주파수**: {h.fundamental_freq:.0f} Hz")
        lines.append(f"- **2차 배음 (짝수)**: {h.second_harmonic_ratio*100:.1f}%")
        lines.append(f"- **3차 배음 (홀수)**: {h.third_harmonic_ratio*100:.1f}%")
        lines.append(f"- **THD**: {h.harmonic_distortion_total*100:.1f}%")
        lines.append(f"- **앰프 따뜻함**: {h.amp_warmth*100:.0f}%")
        lines.append(f"- **앰프 바이트**: {h.amp_bite*100:.0f}%")
        lines.append(f"- **명료도**: {h.amp_clarity*100:.0f}%")
        lines.append("")

    # 구간별 게인
    if analysis.sections:
        s = analysis.sections
        lines.append("## 📈 구간별 게인 추적")
        lines.append(f"- **총 구간**: {s.total_sections}개")
        lines.append(f"- **주요 게인 캐릭터**: {s.dominant_gain_character}")
        lines.append(f"- **진행 패턴**: {s.gain_progression}")
        lines.append("")
        lines.append("### 구간 상세")
        for section in s.sections[:5]:  # 처음 5개만
            lines.append(f"- **{section.start_time:.0f}-{section.end_time:.0f}초**: "
                        f"{section.gain_character} ({section.section_type})")
        lines.append("")

    # 레퍼런스 매칭
    if analysis.reference_matches:
        lines.append("## 🎯 레퍼런스 톤 매칭")
        for match in analysis.reference_matches:
            lines.append(f"### {match.artist} - {match.song}")
            lines.append(f"- **유사도**: {match.similarity_score*100:.0f}%")
            lines.append(f"- **매칭 특성**: {', '.join(match.matched_characteristics) or 'N/A'}")
            if match.suggested_settings:
                lines.append(f"- **추천 앰프**: {match.suggested_settings.get('amp', {}).get('drive', 'N/A')}")
            lines.append("")

    return "\n".join(lines)


# ============================================================
# 테스트
# ============================================================

if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)

    print("Enhanced Audio Analyzer")
    print(f"Demucs available: {DEMUCS_AVAILABLE}")

    if DEMUCS_AVAILABLE:
        print(f"CUDA available: {torch.cuda.is_available()}")

    if len(sys.argv) < 2:
        print("\nUsage: python enhanced_audio_analyzer.py <youtube_url>")
        sys.exit(1)

    analyzer = EnhancedAudioAnalyzer(use_demucs=DEMUCS_AVAILABLE, use_gpu=True)

    try:
        result = analyzer.analyze_from_youtube(sys.argv[1], duration_limit=60)
        print(format_enhanced_report(result))
    except Exception as e:
        print(f"Analysis error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
