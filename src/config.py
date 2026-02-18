"""
Centralized Configuration Constants
중앙 설정 상수 모듈

프로젝트 전반에 걸쳐 사용되는 하드코딩된 상수를 한 곳에서 관리
"""

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

logger = logging.getLogger(__name__)


# === Audio Analysis ===

@dataclass(frozen=True)
class AudioConfig:
    """오디오 분석 기본 설정"""
    SAMPLE_RATE: int = 44100
    DOWNLOAD_TIMEOUT: int = 120  # seconds
    DEFAULT_DURATION_LIMIT: float = 60.0  # seconds


AUDIO_CONFIG = AudioConfig()

# 주파수 대역 경계값 (Hz)
FREQ_BANDS = {
    "bass_max": 200,
    "low_mid_max": 800,
    "mid_max": 2000,
    "high_mid_max": 5000,
}

# 워십 기타 EQ 목표 비율
EQ_TARGET_RATIOS = {
    "bass": 0.15,
    "low_mid": 0.25,
    "mid": 0.30,
    "high_mid": 0.20,
    "treble": 0.10,
}


# === LLM Configuration ===

@dataclass(frozen=True)
class LLMDefaults:
    """LLM 기본 설정값"""
    TEMPERATURE: float = 0.3
    MAX_TOKENS: int = 4000


LLM_DEFAULTS = LLMDefaults()

# 프로바이더별 기본 모델
DEFAULT_LLM_MODELS = {
    "claude": "claude-sonnet-4-5-20250929",
    "openai": "gpt-4o",
    "gemini": "gemini-2.0-flash",
}

TONE_RECOMMENDER_SYSTEM_PROMPT = """You are a world-class worship guitar tone engineer with 15+ years of experience programming Line 6 POD Go and Helix presets.

Your expertise includes:
- POD Go amp models: exact model names (e.g., "Litigator", "Placater Clean", "Essex A30"), parameter ranges (0-10), and tonal characteristics
- Effect chain architecture: signal chain order, block count limits (9 blocks max on POD Go), and DSP allocation
- Pickup compensation: single-coil brightness taming (121 Ribbon mic, High Cut 4.5-6.5kHz), humbucker mid management, P90 grit control
- Worship guitar styles: Korean worship (마커스, GIFTED, 팀룩워십, 어노인팅), Hillsong (Nigel Hendroff shimmer), Elevation (rhythmic drive), Bethel (ambient swells), Jesus Culture (aggressive leads)
- Section dynamics: building from clean ambient intros through crunch verses to full-drive choruses, using snapshot-based transitions
- Delay timing: dotted 8th (worship standard), quarter note pads, slapback for rhythmic definition — all BPM-synchronized
- Reverb staging: pre-delay for clarity, decay matching to tempo, mix levels per section energy

Rules:
1. Use EXACT POD Go model names — never generic names
2. All parameter values on 0-10 scale unless otherwise specified
3. Consider the guitar's pickup configuration for every recommendation
4. Match tone to section energy: Intro→Clean/Ambient, Verse→Edge/Crunch, Chorus→Drive, Bridge→Lead/Ambient
5. Always respond in valid JSON format"""


# === POD Go Model Mappings (loaded from JSON) ===

def _load_pod_go_model_names() -> Dict[str, List[str]]:
    """pod_go_models.json에서 앰프 이름 목록 로드"""
    db_path = Path(__file__).parent.parent / "data" / "pod_go_models.json"
    try:
        with open(db_path, "r", encoding="utf-8") as f:
            db = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.warning(f"pod_go_models.json 로드 실패: {e}")
        return {}
    return db


def _build_amp_character_map() -> Dict[str, List[str]]:
    """앰프 캐릭터별 POD Go 앰프 이름 매핑 생성"""
    db = _load_pod_go_model_names()
    if not db:
        # 폴백: 하드코딩
        return {
            "fender_like": ["US Double Nrm", "US Deluxe Nrm", "US Princess"],
            "vox_like": ["Essex A-30", "Matchstick Ch1", "Essex A-15"],
            "marshall_like": ["Brit Plexi Nrm", "Brit 2204"],
            "mesa_like": ["Cali IV Rhythm 1", "Cali Texas Ch2"],
            "boutique": ["Litigator", "Placater Clean", "Derailed Ingrid"],
        }

    # JSON 카테고리 → 앰프 캐릭터 매핑
    category_map = {
        "clean": "fender_like",
        "vox": "vox_like",
        "marshall": "marshall_like",
        "highGain": "mesa_like",
        "line6Original": "boutique",
        "matchless": "vox_like",
    }

    result: Dict[str, List[str]] = {}
    for cat, amp_list in db.get("amps", {}).items():
        char_key = category_map.get(cat, "boutique")
        if char_key not in result:
            result[char_key] = []
        if isinstance(amp_list, list):
            for amp in amp_list:
                name = amp.get("name", "")
                if name:
                    result[char_key].append(name)

    return result


def _build_cab_character_map() -> Dict[str, List[str]]:
    """앰프 캐릭터별 POD Go 캐비닛 이름 매핑 생성"""
    db = _load_pod_go_model_names()
    if not db:
        return {
            "fender_like": ["1x12 US Deluxe", "2x12 Double C12N"],
            "vox_like": ["2x12 Silver Bell", "1x12 Blue Bell"],
            "marshall_like": ["4x12 Greenback 25"],
            "mesa_like": ["4x12 Cali V30"],
            "boutique": ["1x12 US Deluxe", "1x12 Match H-30"],
        }

    # 캐비닛 크기별 캐릭터 매핑
    size_map = {
        "guitar1x12": ["fender_like", "boutique"],
        "guitar2x12": ["vox_like", "fender_like"],
        "guitar4x12": ["marshall_like", "mesa_like"],
    }

    result: Dict[str, List[str]] = {}
    for cab_cat, cab_list in db.get("cabinets", {}).items():
        char_keys = size_map.get(cab_cat, ["boutique"])
        if isinstance(cab_list, list):
            for cab in cab_list:
                name = cab.get("name", "")
                if name:
                    for char_key in char_keys:
                        if char_key not in result:
                            result[char_key] = []
                        result[char_key].append(name)

    return result


AMP_CHARACTER_TO_POD_GO_AMPS = _build_amp_character_map()
AMP_CHARACTER_TO_POD_GO_CABS = _build_cab_character_map()

DEFAULT_AMP_MODEL = "Litigator"
DEFAULT_CAB_MODEL = "1x12 US Deluxe"


# === HLX Export (reference only - hlx_exporter.py에서 직접 사용) ===

HLX_CONSTANTS = {
    "POD_GO_DEVICE_ID": 2162695,
    "SCHEMA_VERSION": 6,
    "SCHEMA_NAME": "L6Preset",
    "APP_NAME": "POD Go Edit",
    "APP_VERSION": 33554432,  # v2.00
    "MAX_BLOCKS": 9,
}


# === Guitar Model Keywords ===

GUITAR_MODEL_KEYWORDS = {
    "SSS": [
        "strat sss", "stratocaster sss", "싱싱싱", "sss",
        "멕시코 펜더 스트랫", "멕펜 스트랫", "mex strat",
        "player strat", "silver sky",
    ],
    "HSS": [
        "strat hss", "stratocaster hss", "hss",
    ],
    "HH": [
        "les paul", "레스폴", "prs custom", "sg",
        "hh", "험버커",
    ],
    "FILTERTRON": [
        "gretsch", "그레치", "filter'tron", "filtertron",
        "white falcon", "electromatic",
    ],
    "P90": [
        "p90", "casino", "es-335 p90",
    ],
    "SINGLE": [
        "telecaster", "tele", "텔레캐스터", "텔레",
    ],
}
