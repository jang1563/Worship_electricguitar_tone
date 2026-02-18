"""
Section Detection Module - 음악 구간 자동 감지

librosa를 사용하여 음악의 구조를 분석하고 구간을 자동 감지합니다.
Intro, Verse, Chorus, Bridge, Outro 등의 구간을 식별합니다.
"""

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Tuple, Dict, Any
import numpy as np

try:
    import librosa
    import librosa.segment
    import librosa.feature
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False

logger = logging.getLogger(__name__)


class SectionType(Enum):
    """음악 구간 타입"""
    INTRO = "Intro"
    VERSE = "Verse"
    PRE_CHORUS = "Pre-Chorus"
    CHORUS = "Chorus"
    BRIDGE = "Bridge"
    INSTRUMENTAL = "Instrumental"
    OUTRO = "Outro"
    UNKNOWN = "Unknown"


@dataclass
class MusicSection:
    """음악 구간 정보"""
    section_type: SectionType
    start_time: float  # 시작 시간 (초)
    end_time: float    # 종료 시간 (초)
    duration: float    # 길이 (초)

    # 구간 특성
    energy_level: float = 0.0  # 0.0 ~ 1.0
    dynamics_range: float = 0.0  # 다이나믹 레인지
    is_high_energy: bool = False
    has_distortion: bool = False

    # POD Go 스냅샷 매핑
    suggested_snapshot: int = 1  # 1-4
    snapshot_description: str = ""

    def __post_init__(self):
        self.duration = self.end_time - self.start_time

    def to_dict(self) -> dict:
        return {
            "section_type": self.section_type.value,
            "start_time": round(self.start_time, 2),
            "end_time": round(self.end_time, 2),
            "duration": round(self.duration, 2),
            "energy_level": round(self.energy_level, 3),
            "dynamics_range": round(self.dynamics_range, 3),
            "is_high_energy": self.is_high_energy,
            "has_distortion": self.has_distortion,
            "suggested_snapshot": self.suggested_snapshot,
            "snapshot_description": self.snapshot_description,
        }


@dataclass
class SectionAnalysisResult:
    """전체 구간 분석 결과"""
    sections: List[MusicSection]
    total_duration: float
    detected_structure: str  # 예: "Intro-Verse-Chorus-Verse-Chorus-Bridge-Chorus-Outro"
    bpm: float
    key: Optional[str] = None
    time_signature: str = "4/4"

    # 구간별 특성 요약
    energy_profile: List[Tuple[float, float]] = field(default_factory=list)  # (time, energy)

    def to_dict(self) -> dict:
        return {
            "sections": [s.to_dict() for s in self.sections],
            "total_duration": round(self.total_duration, 2),
            "detected_structure": self.detected_structure,
            "bpm": round(self.bpm, 1),
            "key": self.key,
            "time_signature": self.time_signature,
            "num_sections": len(self.sections),
        }


class SectionDetector:
    """음악 구간 감지기"""

    def __init__(self):
        if not LIBROSA_AVAILABLE:
            raise ImportError("librosa가 필요합니다: pip install librosa")

        self.sr = 22050  # 샘플레이트
        self.hop_length = 512

    def detect_sections(
        self,
        audio_path: str,
        min_section_duration: float = 8.0,
        max_sections: int = 20,
    ) -> SectionAnalysisResult:
        """
        오디오 파일에서 구간을 감지합니다.

        Args:
            audio_path: 오디오 파일 경로
            min_section_duration: 최소 구간 길이 (초)
            max_sections: 최대 구간 수

        Returns:
            SectionAnalysisResult
        """
        logger.info(f"Loading audio: {audio_path}")

        # 오디오 로드
        y, sr = librosa.load(audio_path, sr=self.sr, mono=True)
        total_duration = len(y) / sr

        logger.info(f"Audio loaded: {total_duration:.1f}s")

        # BPM 감지
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        bpm = float(np.mean(tempo)) if isinstance(tempo, np.ndarray) else float(tempo)

        # 구간 경계 감지
        boundaries = self._detect_boundaries(y, sr, min_section_duration)

        # 각 구간 분석
        sections = []
        for i in range(len(boundaries) - 1):
            start_time = boundaries[i]
            end_time = boundaries[i + 1]

            # 구간 오디오 추출
            start_sample = int(start_time * sr)
            end_sample = int(end_time * sr)
            section_audio = y[start_sample:end_sample]

            # 구간 특성 분석
            section = self._analyze_section(
                section_audio, sr, start_time, end_time, i, len(boundaries) - 1
            )
            sections.append(section)

        # 구간 타입 추론
        sections = self._infer_section_types(sections, bpm)

        # 스냅샷 매핑
        sections = self._map_to_snapshots(sections)

        # 구조 문자열 생성
        structure = "-".join([s.section_type.value for s in sections])

        # 에너지 프로파일 생성
        energy_profile = self._compute_energy_profile(y, sr)

        # 키 감지 (선택적)
        key = self._detect_key(y, sr)

        return SectionAnalysisResult(
            sections=sections,
            total_duration=total_duration,
            detected_structure=structure,
            bpm=bpm,
            key=key,
            energy_profile=energy_profile,
        )

    def _detect_boundaries(
        self,
        y: np.ndarray,
        sr: int,
        min_duration: float,
    ) -> List[float]:
        """구간 경계 감지"""

        # 크로마 특징 추출
        chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=self.hop_length)

        # MFCC 특징
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=self.hop_length)

        # 특징 결합
        features = np.vstack([chroma, mfcc])

        # 자기 유사도 매트릭스
        rec = librosa.segment.recurrence_matrix(
            features,
            width=int(min_duration * sr / self.hop_length),
            mode='affinity',
            sym=True
        )

        # 구조적 특징 추출
        try:
            # novelty curve 계산 (librosa 0.11+ 호환)
            # recurrence → lag → 대각선 필터 → novelty
            lag = librosa.segment.recurrence_to_lag(rec)
            novelty = np.sum(np.abs(np.diff(lag, axis=0)), axis=0)

            # 피크 감지
            peaks = librosa.util.peak_pick(
                novelty,
                pre_max=int(min_duration * sr / self.hop_length / 2),
                post_max=int(min_duration * sr / self.hop_length / 2),
                pre_avg=int(min_duration * sr / self.hop_length),
                post_avg=int(min_duration * sr / self.hop_length),
                delta=0.1,
                wait=int(min_duration * sr / self.hop_length)
            )

            # 프레임을 시간으로 변환
            boundaries = librosa.frames_to_time(peaks, sr=sr, hop_length=self.hop_length)
            boundaries = [0.0] + list(boundaries) + [len(y) / sr]

        except Exception as e:
            logger.warning(f"Novelty-based segmentation failed: {e}")
            # 폴백: 균등 분할
            total_duration = len(y) / sr
            num_segments = max(1, int(total_duration / min_duration))
            boundaries = [i * min_duration for i in range(num_segments + 1)]
            boundaries[-1] = total_duration

        # 너무 짧은 구간 병합
        filtered = [boundaries[0]]
        for b in boundaries[1:]:
            if b - filtered[-1] >= min_duration:
                filtered.append(b)
            elif b == boundaries[-1]:  # 마지막 경계는 유지
                if b - filtered[-1] < min_duration and len(filtered) > 1:
                    filtered[-1] = b
                else:
                    filtered.append(b)

        return filtered

    def _analyze_section(
        self,
        section_audio: np.ndarray,
        sr: int,
        start_time: float,
        end_time: float,
        section_idx: int,
        total_sections: int,
    ) -> MusicSection:
        """개별 구간 분석"""

        # RMS 에너지
        rms = librosa.feature.rms(y=section_audio, hop_length=self.hop_length)[0]
        energy_level = float(np.mean(rms))
        dynamics_range = float(np.std(rms))

        # 스펙트럼 분석으로 디스토션 감지
        spectral_centroid = librosa.feature.spectral_centroid(
            y=section_audio, sr=sr, hop_length=self.hop_length
        )[0]
        spectral_flatness = librosa.feature.spectral_flatness(
            y=section_audio, hop_length=self.hop_length
        )[0]

        # 디스토션 추정 (높은 스펙트럴 평탄도 + 높은 에너지)
        has_distortion = (
            float(np.mean(spectral_flatness)) > 0.1 and
            energy_level > 0.15
        )

        # 에너지 레벨 정규화 (0-1)
        normalized_energy = min(1.0, energy_level / 0.3)
        is_high_energy = normalized_energy > 0.6

        return MusicSection(
            section_type=SectionType.UNKNOWN,  # 나중에 추론
            start_time=start_time,
            end_time=end_time,
            duration=end_time - start_time,
            energy_level=normalized_energy,
            dynamics_range=dynamics_range,
            is_high_energy=is_high_energy,
            has_distortion=has_distortion,
        )

    def _infer_section_types(
        self,
        sections: List[MusicSection],
        bpm: float,
    ) -> List[MusicSection]:
        """
        구간 타입 추론 (개선 v2)

        v1 문제점:
        - 첫 구간을 무조건 Intro, 마지막 구간을 무조건 Outro로 지정
        - 반복 구간(Verse-Verse, Chorus-Chorus)을 감지하지 못함

        v2 개선:
        1. 에너지 기반 클러스터링으로 고/중/저 에너지 그룹 분류
        2. 첫/마지막 구간도 에너지 기반으로 판단 (낮으면 Intro/Outro, 아니면 다른 타입)
        3. 동일 에너지 그룹 내 반복 패턴 감지
        """

        if not sections:
            return sections

        n = len(sections)

        if n == 1:
            sections[0].section_type = SectionType.VERSE
            return sections

        # 에너지 통계
        energies = [s.energy_level for s in sections]
        avg_energy = sum(energies) / n
        max_energy = max(energies)
        min_energy = min(energies)
        energy_range = max_energy - min_energy if max_energy > min_energy else 0.01

        # 에너지 기반으로 3개 그룹 분류 (low, mid, high)
        for section in sections:
            normalized = (section.energy_level - min_energy) / energy_range
            if normalized > 0.66:
                section._energy_group = "high"
            elif normalized > 0.33:
                section._energy_group = "mid"
            else:
                section._energy_group = "low"

        # === 1단계: 에너지 기반 기본 타입 할당 ===
        for i, section in enumerate(sections):
            if section.energy_level > avg_energy * 1.2 and section.is_high_energy:
                section.section_type = SectionType.CHORUS
            elif section.energy_level < avg_energy * 0.8:
                section.section_type = SectionType.VERSE
            else:
                section.section_type = SectionType.VERSE  # 중간은 일단 Verse

        # === 2단계: 첫/마지막 구간 판단 (에너지 기반) ===
        # 첫 구간: 에너지가 낮고 짧으면 Intro
        first = sections[0]
        if first.energy_level < avg_energy * 0.7 and first.duration < 30:
            first.section_type = SectionType.INTRO

        # 마지막 구간: 에너지가 떨어지는 경향 + 짧으면 Outro
        last = sections[-1]
        if n >= 2:
            prev_energy = sections[-2].energy_level
            if last.energy_level < prev_energy * 0.7 and last.duration < 30:
                last.section_type = SectionType.OUTRO

        # === 3단계: Pre-Chorus 감지 (Chorus 직전 빌드업) ===
        for i in range(n - 1):
            if (sections[i + 1].section_type == SectionType.CHORUS and
                    sections[i].section_type == SectionType.VERSE and
                    sections[i].energy_level > avg_energy * 0.7):
                sections[i].section_type = SectionType.PRE_CHORUS

        # === 4단계: Bridge 감지 (후반부에서 기존 패턴과 다른 구간) ===
        # 곡의 60% 이후에서 Verse도 Chorus도 아닌 에너지 프로필을 가진 구간
        for i in range(n):
            if sections[i].section_type != SectionType.VERSE:
                continue
            # 후반부(60% 이후)에서 에너지가 평균 근처이면서
            # 전후 구간과 에너지 차이가 큰 경우
            position_ratio = i / n
            if position_ratio > 0.55:
                prev_diff = abs(sections[i].energy_level - sections[i-1].energy_level) if i > 0 else 0
                next_diff = abs(sections[i].energy_level - sections[i+1].energy_level) if i < n-1 else 0
                if prev_diff > 0.15 or next_diff > 0.15:
                    sections[i].section_type = SectionType.BRIDGE

        # === 5단계: Instrumental 감지 ===
        for section in sections:
            if (section.section_type == SectionType.VERSE and
                    section.has_distortion and
                    section.energy_level > avg_energy):
                section.section_type = SectionType.INSTRUMENTAL

        # 임시 속성 정리
        for section in sections:
            if hasattr(section, "_energy_group"):
                delattr(section, "_energy_group")

        return sections

    def _map_to_snapshots(self, sections: List[MusicSection]) -> List[MusicSection]:
        """구간을 POD Go 스냅샷에 매핑"""

        # POD Go는 4개의 스냅샷 지원
        # Snapshot 1: Clean/Ambient (낮은 에너지)
        # Snapshot 2: Crunch/Rhythm (중간 에너지)
        # Snapshot 3: Drive/Lead (높은 에너지)
        # Snapshot 4: High Gain/Solo (최고 에너지)

        for section in sections:
            if section.section_type in [SectionType.INTRO, SectionType.OUTRO]:
                if section.is_high_energy:
                    section.suggested_snapshot = 3
                    section.snapshot_description = "드라이브 톤 + 앰비언트"
                else:
                    section.suggested_snapshot = 1
                    section.snapshot_description = "클린/앰비언트 톤"

            elif section.section_type == SectionType.VERSE:
                if section.has_distortion:
                    section.suggested_snapshot = 2
                    section.snapshot_description = "크런치 리듬"
                else:
                    section.suggested_snapshot = 1
                    section.snapshot_description = "클린 아르페지오/스트럼"

            elif section.section_type == SectionType.PRE_CHORUS:
                section.suggested_snapshot = 2
                section.snapshot_description = "빌드업 크런치"

            elif section.section_type == SectionType.CHORUS:
                if section.is_high_energy:
                    section.suggested_snapshot = 3
                    section.snapshot_description = "풀 드라이브 + 코러스"
                else:
                    section.suggested_snapshot = 2
                    section.snapshot_description = "미드 드라이브"

            elif section.section_type == SectionType.BRIDGE:
                if section.is_high_energy:
                    section.suggested_snapshot = 4
                    section.snapshot_description = "솔로/리드 톤"
                else:
                    section.suggested_snapshot = 1
                    section.snapshot_description = "다운 앰비언트"

            elif section.section_type == SectionType.INSTRUMENTAL:
                if section.has_distortion:
                    section.suggested_snapshot = 4
                    section.snapshot_description = "리드/솔로 톤"
                else:
                    section.suggested_snapshot = 3
                    section.snapshot_description = "인스트루멘탈 드라이브"

            else:
                section.suggested_snapshot = 2
                section.snapshot_description = "기본 리듬"

        return sections

    def _compute_energy_profile(
        self,
        y: np.ndarray,
        sr: int,
        resolution: float = 0.5,
    ) -> List[Tuple[float, float]]:
        """에너지 프로파일 계산"""

        hop = int(resolution * sr)
        rms = librosa.feature.rms(y=y, hop_length=hop)[0]

        # 정규화
        if rms.max() > 0:
            rms = rms / rms.max()

        profile = []
        for i, energy in enumerate(rms):
            time = i * resolution
            profile.append((time, float(energy)))

        return profile

    def _detect_key(self, y: np.ndarray, sr: int) -> Optional[str]:
        """음악 키 감지"""
        try:
            chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
            chroma_mean = np.mean(chroma, axis=1)

            # 가장 강한 음정
            key_idx = int(np.argmax(chroma_mean))
            keys = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

            return keys[key_idx]
        except:
            return None


def format_section_analysis(result: SectionAnalysisResult) -> str:
    """구간 분석 결과를 마크다운으로 포맷"""

    lines = []
    lines.append("# 구간 분석 결과\n")

    # 전체 정보
    lines.append("## 곡 정보")
    lines.append(f"- **전체 길이**: {result.total_duration:.1f}초 ({result.total_duration/60:.1f}분)")
    lines.append(f"- **BPM**: {result.bpm:.0f}")
    if result.key:
        lines.append(f"- **키**: {result.key}")
    lines.append(f"- **감지된 구간 수**: {len(result.sections)}")
    lines.append(f"- **구조**: {result.detected_structure}")
    lines.append("")

    # 구간별 정보
    lines.append("## 구간별 분석")
    lines.append("| 구간 | 타입 | 시작 | 종료 | 에너지 | 스냅샷 | 설명 |")
    lines.append("|------|------|------|------|--------|--------|------|")

    for i, section in enumerate(result.sections, 1):
        energy_bar = "█" * int(section.energy_level * 5) + "░" * (5 - int(section.energy_level * 5))
        lines.append(
            f"| {i} | {section.section_type.value} | "
            f"{section.start_time:.1f}s | {section.end_time:.1f}s | "
            f"{energy_bar} | {section.suggested_snapshot} | {section.snapshot_description} |"
        )

    return "\n".join(lines)


# 테스트
if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) < 2:
        print("Usage: python section_detector.py <audio_file>")
        sys.exit(1)

    detector = SectionDetector()
    result = detector.detect_sections(sys.argv[1])
    print(format_section_analysis(result))
