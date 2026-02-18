"""
BPM 동기화 딜레이/모듈레이션 타임 자동 계산 모듈

감지된 BPM에서 딜레이 타임(ms), 모듈레이션 스피드를 자동 계산합니다.
워십 기타에서 자주 사용하는 점8분음표(dotted 8th), 4분음표 등을 지원합니다.
"""

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class SyncedTimes:
    """BPM 동기화된 시간값"""
    bpm: float

    # 기본 노트값 (ms)
    whole: float          # 1/1
    half: float           # 1/2
    half_dotted: float    # 1/2d
    quarter: float        # 1/4
    quarter_dotted: float # 1/4d
    quarter_triplet: float  # 1/4t
    eighth: float         # 1/8
    eighth_dotted: float  # 1/8d (워십 표준)
    eighth_triplet: float # 1/8t
    sixteenth: float      # 1/16
    sixteenth_dotted: float  # 1/16d

    @property
    def worship_standard(self) -> float:
        """워십 표준 딜레이 = 점8분음표"""
        return self.eighth_dotted

    def to_dict(self) -> Dict[str, float]:
        """POD Go 파라미터용 딕셔너리"""
        return {
            "1/1": self.whole,
            "1/2": self.half,
            "1/2d": self.half_dotted,
            "1/4": self.quarter,
            "1/4d": self.quarter_dotted,
            "1/4t": self.quarter_triplet,
            "1/8": self.eighth,
            "1/8d": self.eighth_dotted,
            "1/8t": self.eighth_triplet,
            "1/16": self.sixteenth,
            "1/16d": self.sixteenth_dotted,
        }


def calculate_synced_times(bpm: float) -> SyncedTimes:
    """
    BPM에서 모든 노트값의 밀리초를 계산

    Args:
        bpm: 분당 비트 수 (20-250)

    Returns:
        SyncedTimes 객체
    """
    bpm = max(20.0, min(250.0, bpm))

    # 1 beat = 60000 / bpm (ms)
    beat_ms = 60000.0 / bpm

    return SyncedTimes(
        bpm=bpm,
        whole=beat_ms * 4,
        half=beat_ms * 2,
        half_dotted=beat_ms * 3,        # 2 + 1
        quarter=beat_ms,
        quarter_dotted=beat_ms * 1.5,   # 1 + 0.5
        quarter_triplet=beat_ms * (2/3),
        eighth=beat_ms / 2,
        eighth_dotted=beat_ms * 0.75,   # 0.5 + 0.25
        eighth_triplet=beat_ms / 3,
        sixteenth=beat_ms / 4,
        sixteenth_dotted=beat_ms * 0.375,  # 0.25 + 0.125
    )


def note_value_to_ms(note: str, bpm: float) -> float:
    """
    노트 값 문자열을 BPM 기준 밀리초로 변환

    Args:
        note: 노트값 ("1/8d", "1/4", "1/8 Dot" 등)
        bpm: BPM

    Returns:
        밀리초
    """
    times = calculate_synced_times(bpm)
    note_map = times.to_dict()

    # 정규화
    raw = note.lower().strip()
    has_dot = "dot" in raw

    # "dotted 8th" / "dotted eighth" 변환 (문자열 변환 전에 체크)
    if "8th" in raw or "eighth" in raw:
        return note_map["1/8d"] if has_dot else note_map["1/8"]
    elif "quarter" in raw:
        return note_map["1/4d"] if has_dot else note_map["1/4"]

    # "1/8 Dot" → "1/8d" 등 표준 표기법
    normalized = raw.replace(" dot", "d").replace(" ", "")

    return note_map.get(normalized, times.quarter)


def apply_bpm_to_delay_params(
    delay_settings: Dict,
    bpm: float,
) -> Dict:
    """
    딜레이 설정에 BPM 동기화 적용

    Args:
        delay_settings: {"time": "1/8d", "feedback": 35, "mix": 25, ...}
        bpm: 감지된 BPM

    Returns:
        time_ms가 추가된 딕셔너리
    """
    result = dict(delay_settings)
    time_val = result.get("time", "")

    if isinstance(time_val, str):
        ms = note_value_to_ms(time_val, bpm)
        result["time_ms"] = round(ms, 1)
        result["time_note"] = time_val
        result["bpm"] = bpm

    return result


def get_worship_delay_preset(bpm: float, style: str = "modern") -> Dict:
    """
    워십 스타일별 BPM 동기화 딜레이 프리셋

    Args:
        bpm: BPM
        style: "ambient", "modern", "bluesy", "traditional", "high_energy"

    Returns:
        딜레이 설정 딕셔너리
    """
    times = calculate_synced_times(bpm)

    presets = {
        "ambient": {
            "time_ms": round(times.quarter, 1),
            "time_note": "1/4",
            "feedback": 45,
            "mix": 35,
            "note": "느긋한 쿼터 딜레이 (앰비언트)",
        },
        "modern": {
            "time_ms": round(times.eighth_dotted, 1),
            "time_note": "1/8d",
            "feedback": 35,
            "mix": 25,
            "note": "점8분 딜레이 (워십 표준)",
        },
        "bluesy": {
            "time_ms": round(times.eighth_dotted, 1),
            "time_note": "1/8d",
            "feedback": 30,
            "mix": 20,
            "note": "점8분 딜레이 (블루지)",
        },
        "traditional": {
            "time_ms": round(times.eighth, 1),
            "time_note": "1/8",
            "feedback": 25,
            "mix": 20,
            "note": "짧은 8분 딜레이 (전통)",
        },
        "high_energy": {
            "time_ms": round(times.eighth_dotted, 1),
            "time_note": "1/8d",
            "feedback": 30,
            "mix": 20,
            "note": "점8분 딜레이 (에너지)",
        },
    }

    preset = presets.get(style, presets["modern"])
    preset["bpm"] = bpm
    return preset
