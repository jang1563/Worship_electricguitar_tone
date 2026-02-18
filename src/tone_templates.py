"""
톤 템플릿 매처

장르/스타일 + 기타 타입 → POD Go 세팅 추천
"""

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Any
from enum import Enum
from .description_parser import ConfidenceLevel

try:
    from .audio_analyzer import TransientAnalysis
except ImportError:
    TransientAnalysis = None  # type: ignore

logger = logging.getLogger(__name__)


# === 기타 타입 정의 ===

class GuitarType(Enum):
    """기타 픽업 타입"""
    SSS = "sss"              # 싱글 x 3 (Strat)
    HSS = "hss"              # 험버커 + 싱글 x 2
    HH = "hh"                # 험버커 x 2 (Les Paul)
    P90 = "p90"              # P90 x 2
    FILTERTRON = "filtertron"  # Gretsch Filter'Tron
    SINGLE = "single"        # 싱글 x 2 (Tele)


class WorshipStyle(Enum):
    """워십 스타일"""
    AMBIENT = "ambient"           # 몽환적, 공간감 (GIFTED 스타일)
    MODERN_WORSHIP = "modern"     # 모던 워십 (Hillsong, Elevation)
    BLUESY_ROCK = "bluesy"        # 블루지한 락 (팀룩워십)
    TRADITIONAL = "traditional"   # 전통 CCM
    HIGH_ENERGY = "high_energy"   # 하이 에너지 (Planetshakers)


# === 추천 항목 ===

@dataclass
class RecommendedSetting:
    """추천 세팅 (값 + 신뢰도 + 출처)"""
    value: Any
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM
    source: str = "장르 기반 추론"
    note: str = ""
    # 요약에 포함할지 여부 (False면 상세 보기에서만 표시)
    is_essential: bool = True


@dataclass
class EffectBlock:
    """이펙트 블록 설정"""
    block_type: str           # "dynamics", "distortion", "amp", etc.
    model: RecommendedSetting
    # 주요 설정 (요약에 표시)
    settings: Dict[str, RecommendedSetting] = field(default_factory=dict)
    # 세부 설정 (상세 보기에서만 표시)
    advanced_settings: Dict[str, RecommendedSetting] = field(default_factory=dict)
    on_by_default: bool = True


@dataclass
class SnapshotConfig:
    """스냅샷 설정"""
    name: str
    description: str
    block_states: Dict[str, bool]  # 블록명 → ON/OFF
    parameter_overrides: Dict[str, Dict[str, Any]] = field(default_factory=dict)


@dataclass
class ToneTemplate:
    """완전한 톤 템플릿"""
    name: str
    style: WorshipStyle
    description: str

    # 시그널 체인
    signal_chain: List[EffectBlock]

    # 스냅샷
    snapshots: List[SnapshotConfig]

    # 물리 세팅
    recommended_pickup: str = "2단 (브릿지+미들)"
    recommended_tone_knob: str = "7-8"
    recommended_volume: str = "10 (풀)"

    # 메타
    reference_songs: List[str] = field(default_factory=list)
    reference_artists: List[str] = field(default_factory=list)
    style_notes: Optional[str] = None


# === 기타 타입별 보정 규칙 ===

GUITAR_CORRECTIONS = {
    GuitarType.SSS: {
        "description": "싱글 픽업 (Stratocaster SSS)",
        "issues": ["고음이 쏜다", "출력이 낮다", "미드가 스쿱됨", "잡음 있음"],
        "corrections": {
            "cab_mic": RecommendedSetting(
                "121 Ribbon",
                ConfidenceLevel.HIGH,
                "싱글 픽업 특성 보완",
                "고음을 부드럽게 깎아줌"
            ),
            "cab_high_cut": RecommendedSetting(
                "5.5 kHz",
                ConfidenceLevel.HIGH,
                "싱글 픽업 특성 보완",
                "4.5-6.5kHz 범위에서 조절"
            ),
            "amp_mid": RecommendedSetting(
                "+1.5",
                ConfidenceLevel.HIGH,
                "싱글 픽업 특성 보완",
                "스쿱된 미드 보강"
            ),
            "input_gate": RecommendedSetting(
                True,
                ConfidenceLevel.HIGH,
                "싱글 픽업 특성 보완",
                "Threshold -45dB 권장"
            ),
            "tone_knob": RecommendedSetting(
                "7-8",
                ConfidenceLevel.HIGH,
                "싱글 픽업 특성 보완",
                "기타 본체에서 고음 감소"
            ),
        },
        "hum_canceling_positions": ["2단 (브릿지+미들)", "4단 (넥+미들)"],
    },
    GuitarType.HSS: {
        "description": "HSS (브릿지 험버커)",
        "issues": ["클린/크런치는 SSS와 유사"],
        "corrections": {
            "cab_mic": RecommendedSetting(
                "121 Ribbon",
                ConfidenceLevel.MEDIUM,
                "싱글 픽업 위치에서 사용 시"
            ),
            "input_gate": RecommendedSetting(
                True,
                ConfidenceLevel.MEDIUM,
                "싱글 픽업 위치에서 사용 시"
            ),
        },
    },
    GuitarType.HH: {
        "description": "험버커 x 2 (Les Paul, PRS)",
        "issues": ["너무 뭉뚱그려짐", "출력이 높음"],
        "corrections": {
            "cab_mic": RecommendedSetting(
                "57 Dynamic",
                ConfidenceLevel.MEDIUM,
                "험버커 특성",
                "어택 유지"
            ),
            "cab_high_cut": RecommendedSetting(
                "8-10 kHz",
                ConfidenceLevel.MEDIUM,
                "험버커 특성",
                "개방감 유지"
            ),
            "amp_treble": RecommendedSetting(
                "+0.5",
                ConfidenceLevel.LOW,
                "험버커 특성",
                "필요시 Treble 부스트"
            ),
        },
    },
    GuitarType.FILTERTRON: {
        "description": "Filter'Tron (Gretsch)",
        "issues": ["피드백 주의", "고음 풍부"],
        "corrections": {
            "input_gate": RecommendedSetting(
                True,
                ConfidenceLevel.HIGH,
                "할로우바디 특성"
            ),
            "amp_drive": RecommendedSetting(
                "-1.0",
                ConfidenceLevel.MEDIUM,
                "Gretsch 특성",
                "낮은 게인에서 진가 발휘"
            ),
        },
    },
    GuitarType.P90: {
        "description": "P90 픽업 (Casino, SG Special)",
        "issues": ["와이드 주파수", "그리티한 톤", "잡음 있음"],
        "corrections": {
            "cab_mic": RecommendedSetting(
                "57 Dynamic",
                ConfidenceLevel.MEDIUM,
                "P90 특성",
                "P90의 넓은 주파수를 잡아줌"
            ),
            "input_gate": RecommendedSetting(
                True,
                ConfidenceLevel.HIGH,
                "P90 특성",
                "싱글코일 구조라 잡음 있음"
            ),
            "amp_mid": RecommendedSetting(
                "+0.5",
                ConfidenceLevel.LOW,
                "P90 특성",
                "미드가 풍부하지만 약간 부스트"
            ),
        },
    },
    GuitarType.SINGLE: {
        "description": "싱글 x 2 (Telecaster)",
        "issues": ["트위치한 고음", "밝고 날카로움"],
        "corrections": {
            "cab_mic": RecommendedSetting(
                "121 Ribbon",
                ConfidenceLevel.HIGH,
                "텔레캐스터 특성",
                "브릿지 픽업 밝기 완화"
            ),
            "cab_high_cut": RecommendedSetting(
                "6.0 kHz",
                ConfidenceLevel.MEDIUM,
                "텔레캐스터 특성",
                "5.0-7.0kHz 범위에서 조절"
            ),
            "input_gate": RecommendedSetting(
                True,
                ConfidenceLevel.MEDIUM,
                "텔레캐스터 특성",
                "높은 게인에서 필요"
            ),
            "tone_knob": RecommendedSetting(
                "6-7",
                ConfidenceLevel.MEDIUM,
                "텔레캐스터 특성",
                "기타 본체에서 고음 약간 감소"
            ),
        },
    },
}


# === 스타일별 기본 템플릿 ===

def create_ambient_template() -> ToneTemplate:
    """앰비언트 워십 템플릿 (GIFTED 스타일)"""
    return ToneTemplate(
        name="앰비언트 워십",
        style=WorshipStyle.AMBIENT,
        description="몽환적이고 넓은 공간감, 볼륨 스웰 활용",
        signal_chain=[
            EffectBlock(
                block_type="dynamics",
                model=RecommendedSetting("Kinky Comp", ConfidenceLevel.MEDIUM, "앰비언트 스타일"),
                settings={
                    "sensitivity": RecommendedSetting(3.0, note="부드러운 압축"),
                    "level": RecommendedSetting(5.0),
                    "attack": RecommendedSetting(3.0, note="Slow - 어택 살림"),
                },
                advanced_settings={
                    "sustain": RecommendedSetting(4.0),
                    "mix": RecommendedSetting(100),
                    "trails": RecommendedSetting("On"),
                }
            ),
            EffectBlock(
                block_type="distortion",
                model=RecommendedSetting("Teemah!", ConfidenceLevel.HIGH, "앰비언트 스타일"),
                settings={
                    "gain": RecommendedSetting(1.5, note="클린~미세 크런치"),
                    "bass": RecommendedSetting(5.0),
                    "treble": RecommendedSetting(3.0, note="고음 깎기"),
                    "level": RecommendedSetting(5.5),
                },
                advanced_settings={
                    "clip": RecommendedSetting("Sym", note="대칭 클리핑"),
                    "mix": RecommendedSetting(100),
                }
            ),
            EffectBlock(
                block_type="amp",
                model=RecommendedSetting("Litigator", ConfidenceLevel.HIGH, "앰비언트 워십 표준"),
                settings={
                    "drive": RecommendedSetting(3.5),
                    "bass": RecommendedSetting(4.5),
                    "mid": RecommendedSetting(6.5),
                    "treble": RecommendedSetting(4.0),
                    "presence": RecommendedSetting(3.0),
                    "ch_vol": RecommendedSetting(8.0),
                },
                advanced_settings={
                    "sag": RecommendedSetting(5.0, note="적당한 컴프레션"),
                    "hum": RecommendedSetting(0.0, note="험 제거"),
                    "ripple": RecommendedSetting(5.0),
                    "bias": RecommendedSetting(7.0, note="따뜻한 톤"),
                    "bias_x": RecommendedSetting(5.0),
                }
            ),
            EffectBlock(
                block_type="cab",
                model=RecommendedSetting("1x12 US Deluxe", ConfidenceLevel.MEDIUM),
                settings={
                    "mic": RecommendedSetting("121 Ribbon", note="싱글픽업에 최적"),
                    "distance": RecommendedSetting(2.5, note="인치"),
                    "high_cut": RecommendedSetting(5.5, note="kHz"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(80, note="Hz - 먹먹함 제거"),
                    "early_reflections": RecommendedSetting(20),
                    "level": RecommendedSetting(0.0, note="dB"),
                }
            ),
            EffectBlock(
                block_type="eq",
                model=RecommendedSetting("Parametric", ConfidenceLevel.MEDIUM, "POD Go 기본"),
                settings={
                    "low_freq": RecommendedSetting(100, note="Hz"),
                    "low_gain": RecommendedSetting(1.0, note="dB"),
                    "high_freq": RecommendedSetting(4000, note="Hz"),
                    "high_gain": RecommendedSetting(-1.5, note="dB - 고음 살짝 감소"),
                },
                advanced_settings={
                    "mid_freq": RecommendedSetting(800, note="Hz"),
                    "mid_q": RecommendedSetting(1.4),
                    "mid_gain": RecommendedSetting(0.5, note="dB"),
                    "level": RecommendedSetting(0.0, note="dB"),
                }
            ),
            EffectBlock(
                block_type="delay",
                model=RecommendedSetting("Transistor Tape", ConfidenceLevel.HIGH, "앰비언트 필수"),
                settings={
                    "time": RecommendedSetting("1/4", note="느긋하게"),
                    "feedback": RecommendedSetting(45, note="%"),
                    "mix": RecommendedSetting(35, note="%"),
                },
                advanced_settings={
                    "wow_flutter": RecommendedSetting(3.0, note="테이프 느낌"),
                    "low_cut": RecommendedSetting(80, note="Hz"),
                    "high_cut": RecommendedSetting(4000, note="Hz"),
                    "spread": RecommendedSetting(50, note="스테레오 폭"),
                    "level": RecommendedSetting(0.0, note="dB"),
                    "trails": RecommendedSetting("On"),
                }
            ),
            EffectBlock(
                block_type="reverb",
                model=RecommendedSetting("Glitz", ConfidenceLevel.HIGH, "앰비언트 필수"),
                settings={
                    "decay": RecommendedSetting(6.0, note="초 - 매우 길게"),
                    "predelay": RecommendedSetting(20, note="ms"),
                    "mix": RecommendedSetting(45, note="%"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(100, note="Hz"),
                    "high_cut": RecommendedSetting(4000, note="Hz"),
                    "modulation": RecommendedSetting(30, note="%"),
                    "level": RecommendedSetting(0.0, note="dB"),
                    "trails": RecommendedSetting("On"),
                }
            ),
        ],
        snapshots=[
            SnapshotConfig(
                name="Clean/Verse",
                description="고요한 시작",
                block_states={"Teemah!": False, "Delay": True, "Reverb": True},
                parameter_overrides={
                    "Reverb": {"mix": 50},
                    "Delay": {"mix": 30},
                }
            ),
            SnapshotConfig(
                name="Chorus",
                description="감정 고조",
                block_states={"Teemah!": True, "Delay": True, "Reverb": True},
                parameter_overrides={
                    "Teemah!": {"gain": 2.5},
                    "Reverb": {"mix": 40},
                }
            ),
            SnapshotConfig(
                name="Lead/Solo",
                description="터지는 구간",
                block_states={"Teemah!": True, "Delay": True, "Reverb": True},
                parameter_overrides={
                    "Teemah!": {"gain": 4.0},
                    "Delay": {"mix": 40},
                }
            ),
        ],
        recommended_pickup="5단 (넥) 또는 4단",
        recommended_tone_knob="6-7 (더 따뜻하게)",
        reference_songs=["주를 바라보며", "내 마음을 가득 채운"],
        reference_artists=["GIFTED", "Bethel Music"],
    )


def create_modern_worship_template() -> ToneTemplate:
    """모던 워십 템플릿 (Hillsong, Elevation 스타일)"""
    return ToneTemplate(
        name="모던 워십",
        style=WorshipStyle.MODERN_WORSHIP,
        description="밝고 찰랑거리면서 꽉 찬 사운드",
        signal_chain=[
            EffectBlock(
                block_type="dynamics",
                model=RecommendedSetting("Kinky Comp", ConfidenceLevel.MEDIUM),
                settings={
                    "sensitivity": RecommendedSetting(3.5),
                    "level": RecommendedSetting(5.0),
                    "attack": RecommendedSetting(2.0, note="Fast - 펀치감"),
                },
                advanced_settings={
                    "sustain": RecommendedSetting(5.0),
                    "mix": RecommendedSetting(100),
                    "trails": RecommendedSetting("On"),
                }
            ),
            EffectBlock(
                block_type="distortion",
                model=RecommendedSetting("Teemah!", ConfidenceLevel.HIGH),
                settings={
                    "gain": RecommendedSetting(3.0),
                    "bass": RecommendedSetting(5.0),
                    "treble": RecommendedSetting(4.0),
                    "level": RecommendedSetting(6.0),
                },
                advanced_settings={
                    "clip": RecommendedSetting("Asym", note="비대칭 - 좀 더 거친 질감"),
                    "mix": RecommendedSetting(100),
                }
            ),
            EffectBlock(
                block_type="distortion_2",
                model=RecommendedSetting("Minotaur", ConfidenceLevel.MEDIUM, "솔로 부스트용"),
                settings={
                    "gain": RecommendedSetting(4.5),
                    "treble": RecommendedSetting(6.0),
                    "output": RecommendedSetting(7.0),
                },
                advanced_settings={
                    "bass": RecommendedSetting(5.0),
                    "mix": RecommendedSetting(100),
                },
                on_by_default=False
            ),
            EffectBlock(
                block_type="amp",
                model=RecommendedSetting("Matchstick Ch1", ConfidenceLevel.HIGH, "모던 워십 표준"),
                settings={
                    "drive": RecommendedSetting(4.5),
                    "bass": RecommendedSetting(5.0),
                    "mid": RecommendedSetting(7.0),
                    "treble": RecommendedSetting(6.0),
                    "presence": RecommendedSetting(5.0),
                    "ch_vol": RecommendedSetting(8.0),
                },
                advanced_settings={
                    "sag": RecommendedSetting(4.0, note="빠른 반응"),
                    "hum": RecommendedSetting(0.0),
                    "ripple": RecommendedSetting(5.0),
                    "bias": RecommendedSetting(6.0),
                    "bias_x": RecommendedSetting(5.0),
                }
            ),
            EffectBlock(
                block_type="cab",
                model=RecommendedSetting("2x12 Silver Bell", ConfidenceLevel.HIGH),
                settings={
                    "mic": RecommendedSetting("121 Ribbon"),
                    "distance": RecommendedSetting(2.0, note="인치"),
                    "high_cut": RecommendedSetting(6.5, note="kHz"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(80, note="Hz"),
                    "early_reflections": RecommendedSetting(15),
                    "level": RecommendedSetting(0.0, note="dB"),
                }
            ),
            EffectBlock(
                block_type="eq",
                model=RecommendedSetting("Parametric", ConfidenceLevel.MEDIUM, "POD Go 기본"),
                settings={
                    "low_freq": RecommendedSetting(100, note="Hz"),
                    "low_gain": RecommendedSetting(0.5, note="dB"),
                    "high_freq": RecommendedSetting(3500, note="Hz"),
                    "high_gain": RecommendedSetting(-1.0, note="dB"),
                },
                advanced_settings={
                    "mid_freq": RecommendedSetting(1000, note="Hz"),
                    "mid_q": RecommendedSetting(1.0),
                    "mid_gain": RecommendedSetting(1.5, note="dB - 미드 부스트"),
                    "level": RecommendedSetting(0.0, note="dB"),
                }
            ),
            EffectBlock(
                block_type="delay",
                model=RecommendedSetting("Simple Delay", ConfidenceLevel.HIGH),
                settings={
                    "time": RecommendedSetting("1/8 Dot", note="점8분음표 (워십 국룰)"),
                    "feedback": RecommendedSetting(35, note="%"),
                    "mix": RecommendedSetting(25, note="%"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(100, note="Hz"),
                    "high_cut": RecommendedSetting(5000, note="Hz"),
                    "level": RecommendedSetting(0.0, note="dB"),
                    "trails": RecommendedSetting("On"),
                }
            ),
            EffectBlock(
                block_type="reverb",
                model=RecommendedSetting("Hall", ConfidenceLevel.MEDIUM),
                settings={
                    "decay": RecommendedSetting(4.0, note="초"),
                    "predelay": RecommendedSetting(15, note="ms"),
                    "mix": RecommendedSetting(30, note="%"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(100, note="Hz"),
                    "high_cut": RecommendedSetting(6000, note="Hz"),
                    "modulation": RecommendedSetting(20, note="%"),
                    "level": RecommendedSetting(0.0, note="dB"),
                    "trails": RecommendedSetting("On"),
                }
            ),
        ],
        snapshots=[
            SnapshotConfig(
                name="Clean",
                description="깔끔한 기본",
                block_states={"Teemah!": True, "Minotaur": False},
                parameter_overrides={"Teemah!": {"gain": 2.0}}
            ),
            SnapshotConfig(
                name="Rhythm",
                description="찰랑거리는 배킹",
                block_states={"Teemah!": True, "Minotaur": False},
                parameter_overrides={"Teemah!": {"gain": 4.0}}
            ),
            SnapshotConfig(
                name="Lead",
                description="두툼한 솔로",
                block_states={"Teemah!": True, "Minotaur": True},
            ),
        ],
        recommended_pickup="2단 (브릿지+미들)",
        reference_songs=["주와 함께 걸어가네", "What A Beautiful Name"],
        reference_artists=["팀룩워십", "Hillsong", "Elevation"],
    )


def create_bluesy_rock_template() -> ToneTemplate:
    """블루지한 락 템플릿 (팀룩워십 스타일)"""
    return ToneTemplate(
        name="블루지 락 워십",
        style=WorshipStyle.BLUESY_ROCK,
        description="따뜻하면서 심지가 굵은 톤, 블루스 솔로",
        signal_chain=[
            EffectBlock(
                block_type="dynamics",
                model=RecommendedSetting("Kinky Comp", ConfidenceLevel.MEDIUM),
                settings={
                    "sensitivity": RecommendedSetting(3.5),
                    "level": RecommendedSetting(5.5),
                    "attack": RecommendedSetting(2.0, note="Fast"),
                },
                advanced_settings={
                    "sustain": RecommendedSetting(6.0),
                    "mix": RecommendedSetting(100),
                    "trails": RecommendedSetting("On"),
                }
            ),
            EffectBlock(
                block_type="distortion",
                model=RecommendedSetting("Teemah!", ConfidenceLevel.HIGH),
                settings={
                    "gain": RecommendedSetting(3.5),
                    "bass": RecommendedSetting(5.5),
                    "treble": RecommendedSetting(4.5),
                    "level": RecommendedSetting(6.5),
                },
                advanced_settings={
                    "clip": RecommendedSetting("Asym"),
                    "mix": RecommendedSetting(100),
                }
            ),
            EffectBlock(
                block_type="amp",
                model=RecommendedSetting("Litigator", ConfidenceLevel.HIGH),
                settings={
                    "drive": RecommendedSetting(4.5),
                    "bass": RecommendedSetting(6.5),
                    "mid": RecommendedSetting(7.5),
                    "treble": RecommendedSetting(5.0),
                    "presence": RecommendedSetting(4.0),
                    "ch_vol": RecommendedSetting(8.0),
                },
                advanced_settings={
                    "sag": RecommendedSetting(5.5, note="블루스 느낌"),
                    "hum": RecommendedSetting(0.0),
                    "ripple": RecommendedSetting(5.0),
                    "bias": RecommendedSetting(7.5, note="따뜻한 톤"),
                    "bias_x": RecommendedSetting(5.0),
                }
            ),
            EffectBlock(
                block_type="cab",
                model=RecommendedSetting("1x12 US Deluxe", ConfidenceLevel.HIGH),
                settings={
                    "mic": RecommendedSetting("121 Ribbon"),
                    "distance": RecommendedSetting(3.0, note="인치"),
                    "high_cut": RecommendedSetting(6.5, note="kHz"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(70, note="Hz"),
                    "early_reflections": RecommendedSetting(25),
                    "level": RecommendedSetting(0.0, note="dB"),
                }
            ),
            EffectBlock(
                block_type="eq",
                model=RecommendedSetting("Parametric", ConfidenceLevel.MEDIUM, "POD Go 기본"),
                settings={
                    "low_freq": RecommendedSetting(110, note="Hz"),
                    "low_gain": RecommendedSetting(1.5, note="dB - 저음 부스트"),
                    "high_freq": RecommendedSetting(3500, note="Hz"),
                    "high_gain": RecommendedSetting(-1.5, note="dB"),
                },
                advanced_settings={
                    "mid_freq": RecommendedSetting(700, note="Hz"),
                    "mid_q": RecommendedSetting(1.2),
                    "mid_gain": RecommendedSetting(2.0, note="dB - 미드 두텁게"),
                    "level": RecommendedSetting(0.0, note="dB"),
                }
            ),
            EffectBlock(
                block_type="delay",
                model=RecommendedSetting("Simple Delay", ConfidenceLevel.HIGH),
                settings={
                    "time": RecommendedSetting("1/8 Dot"),
                    "feedback": RecommendedSetting(35, note="%"),
                    "mix": RecommendedSetting(25, note="%"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(100, note="Hz"),
                    "high_cut": RecommendedSetting(5000, note="Hz"),
                    "level": RecommendedSetting(0.0, note="dB"),
                    "trails": RecommendedSetting("On"),
                }
            ),
            EffectBlock(
                block_type="reverb",
                model=RecommendedSetting("Plate", ConfidenceLevel.MEDIUM),
                settings={
                    "decay": RecommendedSetting(4.0, note="초"),
                    "predelay": RecommendedSetting(10, note="ms"),
                    "mix": RecommendedSetting(30, note="%"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(100, note="Hz"),
                    "high_cut": RecommendedSetting(7000, note="Hz"),
                    "modulation": RecommendedSetting(15, note="%"),
                    "level": RecommendedSetting(0.0, note="dB"),
                    "trails": RecommendedSetting("On"),
                }
            ),
        ],
        snapshots=[
            SnapshotConfig(
                name="Intro/Riff",
                description="옥타브 리프",
                block_states={"Teemah!": True},
                parameter_overrides={
                    "Teemah!": {"gain": 3.0},
                    "Delay": {"mix": 20},
                }
            ),
            SnapshotConfig(
                name="Chorus",
                description="후렴 배킹",
                block_states={"Teemah!": True},
                parameter_overrides={
                    "Teemah!": {"gain": 4.5},
                    "Delay": {"mix": 25},
                }
            ),
            SnapshotConfig(
                name="Solo",
                description="블루지한 솔로",
                block_states={"Teemah!": True},
                parameter_overrides={
                    "Teemah!": {"gain": 6.5, "level": 7.5},
                    "EQ": {"level": 2.0},
                    "Delay": {"mix": 35},
                }
            ),
        ],
        recommended_pickup="2단 (브릿지+미들) 또는 1단",
        reference_songs=["주와 함께 걸어가네"],
        reference_artists=["팀룩워십"],
    )


def create_traditional_template() -> ToneTemplate:
    """전통 CCM 템플릿 (어노인팅 스타일)"""
    return ToneTemplate(
        name="전통 CCM",
        style=WorshipStyle.TRADITIONAL,
        description="클린하고 따뜻한 톤, 감성적이고 서정적",
        signal_chain=[
            EffectBlock(
                block_type="dynamics",
                model=RecommendedSetting("Deluxe Comp", ConfidenceLevel.MEDIUM, "전통 CCM"),
                settings={
                    "threshold": RecommendedSetting(-20.0),
                    "ratio": RecommendedSetting(2.5),
                    "attack": RecommendedSetting(3.0, note="Slow - 자연스러운 어택"),
                },
                advanced_settings={
                    "release": RecommendedSetting(200),
                    "knee": RecommendedSetting(20.0),
                    "mix": RecommendedSetting(100),
                }
            ),
            EffectBlock(
                block_type="distortion",
                model=RecommendedSetting("Teemah!", ConfidenceLevel.MEDIUM),
                settings={
                    "gain": RecommendedSetting(1.0, note="거의 클린"),
                    "bass": RecommendedSetting(5.0),
                    "treble": RecommendedSetting(5.0),
                    "level": RecommendedSetting(5.0),
                },
                advanced_settings={
                    "clip": RecommendedSetting("Sym"),
                    "mix": RecommendedSetting(100),
                },
                on_by_default=False
            ),
            EffectBlock(
                block_type="amp",
                model=RecommendedSetting("US Deluxe Nrm", ConfidenceLevel.HIGH, "전통 CCM 표준"),
                settings={
                    "drive": RecommendedSetting(3.0, note="클린 위주"),
                    "bass": RecommendedSetting(5.0),
                    "mid": RecommendedSetting(6.0),
                    "treble": RecommendedSetting(5.5),
                    "presence": RecommendedSetting(4.0),
                    "ch_vol": RecommendedSetting(7.0),
                },
                advanced_settings={
                    "sag": RecommendedSetting(5.0),
                    "hum": RecommendedSetting(0.0),
                    "ripple": RecommendedSetting(5.0),
                    "bias": RecommendedSetting(6.0),
                    "bias_x": RecommendedSetting(5.0),
                }
            ),
            EffectBlock(
                block_type="cab",
                model=RecommendedSetting("1x12 US Deluxe", ConfidenceLevel.HIGH),
                settings={
                    "mic": RecommendedSetting("57 Dynamic", note="밸런스"),
                    "distance": RecommendedSetting(2.0, note="인치"),
                    "high_cut": RecommendedSetting(8.0, note="kHz - 밝게"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(80, note="Hz"),
                    "early_reflections": RecommendedSetting(15),
                    "level": RecommendedSetting(0.0, note="dB"),
                }
            ),
            EffectBlock(
                block_type="eq",
                model=RecommendedSetting("Parametric", ConfidenceLevel.MEDIUM),
                settings={
                    "low_freq": RecommendedSetting(100, note="Hz"),
                    "low_gain": RecommendedSetting(0.0, note="dB"),
                    "high_freq": RecommendedSetting(5000, note="Hz"),
                    "high_gain": RecommendedSetting(0.0, note="dB - 자연스럽게"),
                },
                advanced_settings={
                    "mid_freq": RecommendedSetting(1000, note="Hz"),
                    "mid_q": RecommendedSetting(1.0),
                    "mid_gain": RecommendedSetting(0.0, note="dB"),
                    "level": RecommendedSetting(0.0, note="dB"),
                }
            ),
            EffectBlock(
                block_type="delay",
                model=RecommendedSetting("Simple Delay", ConfidenceLevel.MEDIUM),
                settings={
                    "time": RecommendedSetting("1/8", note="짧게"),
                    "feedback": RecommendedSetting(25, note="%"),
                    "mix": RecommendedSetting(20, note="% - 적게"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(100, note="Hz"),
                    "high_cut": RecommendedSetting(6000, note="Hz"),
                    "level": RecommendedSetting(0.0, note="dB"),
                    "trails": RecommendedSetting("On"),
                }
            ),
            EffectBlock(
                block_type="reverb",
                model=RecommendedSetting("Room", ConfidenceLevel.MEDIUM),
                settings={
                    "decay": RecommendedSetting(2.5, note="초 - 짧게"),
                    "predelay": RecommendedSetting(10, note="ms"),
                    "mix": RecommendedSetting(25, note="%"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(100, note="Hz"),
                    "high_cut": RecommendedSetting(8000, note="Hz"),
                    "modulation": RecommendedSetting(10, note="%"),
                    "level": RecommendedSetting(0.0, note="dB"),
                    "trails": RecommendedSetting("On"),
                }
            ),
        ],
        snapshots=[
            SnapshotConfig(
                name="Clean",
                description="깔끔한 클린",
                block_states={"Teemah!": False},
                parameter_overrides={
                    "Reverb": {"mix": 25},
                }
            ),
            SnapshotConfig(
                name="Light Crunch",
                description="살짝 걸린 톤",
                block_states={"Teemah!": True},
                parameter_overrides={
                    "Teemah!": {"gain": 2.0},
                }
            ),
            SnapshotConfig(
                name="Solo",
                description="부드러운 솔로",
                block_states={"Teemah!": True},
                parameter_overrides={
                    "Teemah!": {"gain": 3.0, "level": 6.0},
                    "Delay": {"mix": 30},
                }
            ),
        ],
        recommended_pickup="4단 (넥+미들) 또는 5단 (넥)",
        recommended_tone_knob="6-8",
        reference_songs=["나의 가는 길", "주님은 우리의 기업"],
        reference_artists=["어노인팅", "소원"],
    )


def create_high_energy_template() -> ToneTemplate:
    """하이 에너지 템플릿 (Planetshakers 스타일)"""
    return ToneTemplate(
        name="하이 에너지 워십",
        style=WorshipStyle.HIGH_ENERGY,
        description="펀치감 있고 공격적인 톤, 록 영향",
        signal_chain=[
            EffectBlock(
                block_type="dynamics",
                model=RecommendedSetting("Kinky Comp", ConfidenceLevel.MEDIUM),
                settings={
                    "sensitivity": RecommendedSetting(4.5, note="강한 압축"),
                    "level": RecommendedSetting(6.0),
                    "attack": RecommendedSetting(1.0, note="Fast - 펀치감"),
                },
                advanced_settings={
                    "sustain": RecommendedSetting(7.0),
                    "mix": RecommendedSetting(100),
                    "trails": RecommendedSetting("On"),
                }
            ),
            EffectBlock(
                block_type="distortion",
                model=RecommendedSetting("Scream 808", ConfidenceLevel.HIGH, "미드 부스트"),
                settings={
                    "gain": RecommendedSetting(4.0),
                    "tone": RecommendedSetting(6.0),
                    "level": RecommendedSetting(7.0),
                },
                advanced_settings={
                    "mix": RecommendedSetting(100),
                }
            ),
            EffectBlock(
                block_type="distortion_2",
                model=RecommendedSetting("Minotaur", ConfidenceLevel.HIGH, "리드 부스트"),
                settings={
                    "gain": RecommendedSetting(5.0),
                    "treble": RecommendedSetting(7.0),
                    "output": RecommendedSetting(8.0),
                },
                advanced_settings={
                    "bass": RecommendedSetting(5.0),
                    "mix": RecommendedSetting(100),
                },
                on_by_default=False
            ),
            EffectBlock(
                block_type="amp",
                model=RecommendedSetting("Placater Dirty", ConfidenceLevel.HIGH, "하이 에너지 표준"),
                settings={
                    "drive": RecommendedSetting(5.5),
                    "bass": RecommendedSetting(5.0),
                    "mid": RecommendedSetting(6.5),
                    "treble": RecommendedSetting(7.0),
                    "presence": RecommendedSetting(6.0),
                    "ch_vol": RecommendedSetting(7.0),
                },
                advanced_settings={
                    "sag": RecommendedSetting(3.0, note="타이트한 반응"),
                    "hum": RecommendedSetting(0.0),
                    "ripple": RecommendedSetting(5.0),
                    "bias": RecommendedSetting(5.0),
                    "bias_x": RecommendedSetting(5.0),
                }
            ),
            EffectBlock(
                block_type="cab",
                model=RecommendedSetting("4x12 Greenback 25", ConfidenceLevel.HIGH),
                settings={
                    "mic": RecommendedSetting("57 Dynamic", note="어택 강조"),
                    "distance": RecommendedSetting(1.5, note="인치"),
                    "high_cut": RecommendedSetting(8.0, note="kHz"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(80, note="Hz"),
                    "early_reflections": RecommendedSetting(10),
                    "level": RecommendedSetting(0.0, note="dB"),
                }
            ),
            EffectBlock(
                block_type="eq",
                model=RecommendedSetting("Cali Q Graphic", ConfidenceLevel.MEDIUM),
                settings={
                    "80Hz": RecommendedSetting(-2.0, note="dB - 저음 정리"),
                    "240Hz": RecommendedSetting(0.0, note="dB"),
                    "750Hz": RecommendedSetting(2.0, note="dB - 펀치"),
                    "2200Hz": RecommendedSetting(1.5, note="dB - 어택"),
                },
                advanced_settings={
                    "6600Hz": RecommendedSetting(0.0, note="dB"),
                    "level": RecommendedSetting(0.0, note="dB"),
                }
            ),
            EffectBlock(
                block_type="delay",
                model=RecommendedSetting("Simple Delay", ConfidenceLevel.HIGH),
                settings={
                    "time": RecommendedSetting("1/8 Dot", note="점8분음표"),
                    "feedback": RecommendedSetting(30, note="%"),
                    "mix": RecommendedSetting(20, note="% - 적게"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(150, note="Hz"),
                    "high_cut": RecommendedSetting(4000, note="Hz"),
                    "level": RecommendedSetting(0.0, note="dB"),
                    "trails": RecommendedSetting("On"),
                }
            ),
            EffectBlock(
                block_type="reverb",
                model=RecommendedSetting("Plate", ConfidenceLevel.MEDIUM),
                settings={
                    "decay": RecommendedSetting(3.0, note="초"),
                    "predelay": RecommendedSetting(10, note="ms"),
                    "mix": RecommendedSetting(25, note="%"),
                },
                advanced_settings={
                    "low_cut": RecommendedSetting(150, note="Hz"),
                    "high_cut": RecommendedSetting(6000, note="Hz"),
                    "modulation": RecommendedSetting(15, note="%"),
                    "level": RecommendedSetting(0.0, note="dB"),
                    "trails": RecommendedSetting("On"),
                }
            ),
        ],
        snapshots=[
            SnapshotConfig(
                name="Clean/Verse",
                description="클린 시작",
                block_states={"Scream 808": False, "Minotaur": False},
                parameter_overrides={
                    "Amp": {"drive": 3.0},
                }
            ),
            SnapshotConfig(
                name="Crunch/Chorus",
                description="크런치 리듬",
                block_states={"Scream 808": True, "Minotaur": False},
                parameter_overrides={
                    "Scream 808": {"gain": 4.0},
                }
            ),
            SnapshotConfig(
                name="High Gain/Bridge",
                description="풀 게인",
                block_states={"Scream 808": True, "Minotaur": True},
                parameter_overrides={
                    "Scream 808": {"gain": 5.0},
                    "Delay": {"mix": 25},
                }
            ),
        ],
        recommended_pickup="1단 (브릿지) 또는 2단",
        recommended_tone_knob="8-10 (밝게)",
        reference_songs=["The Anthem", "This Is Our Time"],
        reference_artists=["Planetshakers", "Hillsong Y&F"],
    )


# === 템플릿 매칭 ===

STYLE_TEMPLATES = {
    WorshipStyle.AMBIENT: create_ambient_template,
    WorshipStyle.MODERN_WORSHIP: create_modern_worship_template,
    WorshipStyle.BLUESY_ROCK: create_bluesy_rock_template,
    WorshipStyle.TRADITIONAL: create_traditional_template,
    WorshipStyle.HIGH_ENERGY: create_high_energy_template,
}

# === 아티스트 → 스타일 매핑 (JSON 데이터 파일에서 로드) ===

_STYLE_STRING_MAP = {
    "ambient": WorshipStyle.AMBIENT,
    "modern": WorshipStyle.MODERN_WORSHIP,
    "bluesy": WorshipStyle.BLUESY_ROCK,
    "traditional": WorshipStyle.TRADITIONAL,
    "high_energy": WorshipStyle.HIGH_ENERGY,
}


def _load_artist_style_map() -> Dict[str, WorshipStyle]:
    """JSON 데이터 파일에서 아티스트 → 스타일 매핑 로드"""
    data_file = Path(__file__).parent.parent / "data" / "artist_style_map.json"
    result: Dict[str, WorshipStyle] = {}

    try:
        with open(data_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        for section_key, section in data.items():
            if section_key.startswith("_"):
                continue  # _comment, _styles 등 메타 필드 무시
            if not isinstance(section, dict):
                continue
            for artist_key, style_str in section.items():
                style = _STYLE_STRING_MAP.get(style_str)
                if style:
                    result[artist_key] = style

        logger.debug(f"Loaded {len(result)} artist-style mappings from {data_file}")
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.warning(f"Failed to load artist_style_map.json: {e}, using empty map")

    return result


ARTIST_STYLE_MAP: Dict[str, WorshipStyle] = _load_artist_style_map()


def detect_style_from_artist(artist: str) -> Optional[WorshipStyle]:
    """아티스트명에서 스타일 추론"""
    artist_lower = artist.lower()
    for key, style in ARTIST_STYLE_MAP.items():
        if key in artist_lower:
            return style
    return None


def get_template_for_style(style: WorshipStyle) -> ToneTemplate:
    """스타일에 맞는 템플릿 반환"""
    template_func = STYLE_TEMPLATES.get(style, create_modern_worship_template)
    return template_func()


def apply_guitar_corrections(template: ToneTemplate, guitar_type: GuitarType) -> ToneTemplate:
    """기타 타입에 따른 보정 적용"""
    corrections = GUITAR_CORRECTIONS.get(guitar_type, {})

    if not corrections:
        return template

    # 캐비닛 마이크 보정
    if "cab_mic" in corrections.get("corrections", {}):
        for block in template.signal_chain:
            if block.block_type == "cab":
                block.settings["mic"] = corrections["corrections"]["cab_mic"]

    # High Cut 보정
    if "cab_high_cut" in corrections.get("corrections", {}):
        for block in template.signal_chain:
            if block.block_type == "cab":
                block.settings["high_cut"] = corrections["corrections"]["cab_high_cut"]

    # 톤 노브 추천
    if "tone_knob" in corrections.get("corrections", {}):
        template.recommended_tone_knob = str(corrections["corrections"]["tone_knob"].value)

    # 픽업 추천 (험 캔슬링 위치)
    if "hum_canceling_positions" in corrections:
        template.recommended_pickup = corrections["hum_canceling_positions"][0]

    return template


def apply_audio_analysis_to_template(
    template: ToneTemplate,
    suggested_amps: List[str],
    suggested_cabs: List[str],
    amp_character: str = "",
    gain_level: str = "",
    eq_suggestions: Optional[Dict[str, float]] = None,
) -> ToneTemplate:
    """
    오디오 분석 결과를 템플릿에 적용하여 일관성 보장

    Args:
        template: 기본 톤 템플릿
        suggested_amps: 오디오 분석에서 추천한 앰프 목록
        suggested_cabs: 오디오 분석에서 추천한 캐비닛 목록
        amp_character: 감지된 앰프 캐릭터 (fender, vox, marshall 등)
        gain_level: 감지된 게인 레벨 (clean, crunch, overdrive 등)
        eq_suggestions: EQ 보정 추천값

    Returns:
        수정된 ToneTemplate
    """
    import copy
    modified = copy.deepcopy(template)

    # 앰프 모델 교체
    if suggested_amps:
        primary_amp = suggested_amps[0]
        for block in modified.signal_chain:
            if block.block_type == "amp":
                block.model = RecommendedSetting(
                    primary_amp,
                    ConfidenceLevel.HIGH,
                    "오디오 분석 기반 추천",
                    f"감지된 캐릭터: {amp_character}" if amp_character else ""
                )

                # 게인 레벨에 따른 드라이브 조정
                if gain_level:
                    gain_map = {
                        "clean": 2.5,
                        "edge_of_breakup": 3.5,
                        "crunch": 4.5,
                        "overdrive": 5.5,
                        "high_gain": 6.5,
                    }
                    if gain_level.lower() in gain_map:
                        block.settings["drive"] = RecommendedSetting(
                            gain_map[gain_level.lower()],
                            ConfidenceLevel.HIGH,
                            "오디오 분석 기반"
                        )

    # 캐비닛 모델 교체
    if suggested_cabs:
        primary_cab = suggested_cabs[0]
        for block in modified.signal_chain:
            if block.block_type == "cab":
                block.model = RecommendedSetting(
                    primary_cab,
                    ConfidenceLevel.HIGH,
                    "오디오 분석 기반 추천"
                )

    # EQ 추천 적용
    if eq_suggestions:
        for block in modified.signal_chain:
            if block.block_type == "eq":
                eq_band_map = {
                    "bass": "low_gain",
                    "low_mid": "low_mid_gain",
                    "mid": "mid_gain",
                    "high_mid": "high_mid_gain",
                    "treble": "high_gain",
                }
                for band, gain in eq_suggestions.items():
                    param_name = eq_band_map.get(band.lower())
                    if param_name:
                        if param_name in block.settings:
                            current = block.settings[param_name].value
                            block.settings[param_name] = RecommendedSetting(
                                current + gain,
                                ConfidenceLevel.HIGH,
                                "오디오 분석 EQ 보정"
                            )
                        elif param_name in block.advanced_settings:
                            current = block.advanced_settings[param_name].value
                            block.advanced_settings[param_name] = RecommendedSetting(
                                current + gain,
                                ConfidenceLevel.HIGH,
                                "오디오 분석 EQ 보정"
                            )

    return modified


def adjust_template_for_transients(
    template: ToneTemplate,
    transient: "TransientAnalysis"
) -> ToneTemplate:
    """
    트랜지언트 분석 결과를 기반으로 템플릿 파라미터 조정

    트랜지언트 특성(어택, 서스테인, 볼륨 스웰)을 분석하여
    앰프의 Sag/Bias 및 컴프레서 Attack 파라미터를 자동 조정합니다.

    Args:
        template: 기본 톤 템플릿
        transient: 트랜지언트 분석 결과 (TransientAnalysis 객체)

    Returns:
        트랜지언트 특성에 맞게 조정된 ToneTemplate

    Examples:
        - 앰비언트 스타일 (높은 스웰, 부드러운 어택):
          → High Sag (6-8), High Bias (7-8), Slow Comp Attack
        - 타악적 스타일 (빠른 어택, 높은 percussiveness):
          → Low Sag (2-4), Mid Bias (5-6), Fast Comp Attack
    """
    import copy
    modified = copy.deepcopy(template)

    # 앰프 블록에 Sag/Bias 적용
    for block in modified.signal_chain:
        if block.block_type == "amp":
            # Sag 설정 (트랜지언트 분석 기반)
            block.advanced_settings["sag"] = RecommendedSetting(
                transient.suggested_sag,
                ConfidenceLevel.HIGH,
                "트랜지언트 분석 기반",
                f"어택 날카로움: {transient.attack_sharpness:.2f}"
            )

            # Bias 설정
            block.advanced_settings["bias"] = RecommendedSetting(
                transient.suggested_bias,
                ConfidenceLevel.HIGH,
                "트랜지언트 분석 기반",
                f"서스테인 비율: {transient.sustain_ratio:.2f}"
            )

            # Bias X 설정 (Bias와 연동)
            bias_x = max(3.0, min(7.0, transient.suggested_bias - 1.0))
            block.advanced_settings["bias_x"] = RecommendedSetting(
                bias_x,
                ConfidenceLevel.MEDIUM,
                "Bias 값 연동"
            )

    # 컴프레서 블록에 Attack 적용
    for block in modified.signal_chain:
        if block.block_type == "dynamics":
            model_value = block.model.value if hasattr(block.model, 'value') else block.model

            # 컴프레서 모델인 경우에만 어택 조정
            if "comp" in model_value.lower() or "la studio" in model_value.lower():
                block.settings["attack"] = RecommendedSetting(
                    transient.suggested_comp_attack,
                    ConfidenceLevel.HIGH,
                    "트랜지언트 분석 기반",
                    f"앰비언트 점수: {transient.ambient_score:.2f}"
                )

                # 앰비언트 스타일에서는 릴리즈도 길게
                if transient.ambient_score > 0.5:
                    block.settings["release"] = RecommendedSetting(
                        7.0,  # 느린 릴리즈
                        ConfidenceLevel.MEDIUM,
                        "앰비언트 스타일 감지",
                        "볼륨 스웰과 자연스러운 다이내믹스를 위해"
                    )

    # 앰비언트 스타일 자동 전환
    if transient.ambient_score > 0.6 and transient.volume_swell_detected:
        # 앰비언트 스타일로 판단 시 추가 조정
        modified.style_notes = modified.style_notes or ""
        modified.style_notes += "\n\n🎵 **트랜지언트 분석 결과:**\n"
        modified.style_notes += f"- 볼륨 스웰 감지됨 ({transient.volume_swell_count}회)\n"
        modified.style_notes += f"- 앰비언트 점수: {transient.ambient_score:.0%}\n"
        modified.style_notes += "- 앰프 Sag/Bias를 앰비언트에 최적화함"

        # 딜레이/리버브 강화 (있는 경우)
        for block in modified.signal_chain:
            if block.block_type == "delay":
                if "mix" in block.settings:
                    current_mix = block.settings["mix"].value
                    # 기존보다 10-15% 더 웨트하게
                    new_mix = min(10.0, current_mix + 1.0)
                    block.settings["mix"] = RecommendedSetting(
                        new_mix,
                        ConfidenceLevel.MEDIUM,
                        "앰비언트 스타일 보정"
                    )

            if block.block_type == "reverb":
                if "mix" in block.settings:
                    current_mix = block.settings["mix"].value
                    new_mix = min(10.0, current_mix + 1.5)
                    block.settings["mix"] = RecommendedSetting(
                        new_mix,
                        ConfidenceLevel.MEDIUM,
                        "앰비언트 스타일 보정"
                    )

    # 타악적 스타일 감지
    elif transient.attack_sharpness > 0.7 and transient.percussiveness > 0.4:
        modified.style_notes = modified.style_notes or ""
        modified.style_notes += "\n\n🎸 **트랜지언트 분석 결과:**\n"
        modified.style_notes += f"- 타악적 연주 스타일 감지됨\n"
        modified.style_notes += f"- 어택 날카로움: {transient.attack_sharpness:.0%}\n"
        modified.style_notes += f"- 퍼커시브니스: {transient.percussiveness:.0%}\n"
        modified.style_notes += "- 앰프 Sag를 낮춰 빠른 응답 설정"

        # 게이트 강화 (있는 경우)
        for block in modified.signal_chain:
            if block.block_type == "dynamics":
                model_value = block.model.value if hasattr(block.model, 'value') else block.model
                if "gate" in model_value.lower():
                    if "decay" in block.settings:
                        block.settings["decay"] = RecommendedSetting(
                            3.0,  # 빠른 디케이
                            ConfidenceLevel.MEDIUM,
                            "타악적 스타일 보정"
                        )

    return modified


# === 테스트 ===
if __name__ == "__main__":
    print("=" * 60)
    print("톤 템플릿 매칭 테스트")
    print("=" * 60)

    # 1. 아티스트로 스타일 감지
    test_artists = ["GIFTED", "팀룩워십", "Hillsong United", "마커스워십"]
    for artist in test_artists:
        style = detect_style_from_artist(artist)
        print(f"{artist} → {style.value if style else 'Unknown'}")

    print("\n" + "=" * 60)
    print("앰비언트 템플릿 (SSS 기타 보정 적용)")
    print("=" * 60)

    template = get_template_for_style(WorshipStyle.AMBIENT)
    template = apply_guitar_corrections(template, GuitarType.SSS)

    print(f"이름: {template.name}")
    print(f"픽업 추천: {template.recommended_pickup}")
    print(f"톤 노브: {template.recommended_tone_knob}")
    print(f"\n시그널 체인:")
    for block in template.signal_chain:
        print(f"  - {block.block_type}: {block.model.value}")
