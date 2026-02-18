"""
HLX 프리셋 내보내기 모듈

POD Go Edit에서 직접 로드 가능한 .pgp (POD Go Preset) 파일을 생성합니다.
HLX 포맷은 Line 6 Helix 계열의 공통 JSON 포맷이며,
POD Go는 .pgp 확장자를 사용하지만 내부 구조는 동일합니다.

References:
    - GitHub: jyanes83/Line6-Helix-Bundle-Parser
    - GitHub: WillTheDev/UnTangle
    - Line 6 CustomTone 샘플 분석
"""

import json
import copy
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Union
from enum import Enum
from pathlib import Path

from .bpm_sync import calculate_synced_times, note_value_to_ms
from .model_validator import validate_model_id

logger = logging.getLogger(__name__)


# === 상수 정의 ===

POD_GO_DEVICE_ID = 2162695
HLX_SCHEMA_VERSION = 6
HLX_SCHEMA_NAME = "L6Preset"
POD_GO_APP_NAME = "POD Go Edit"
POD_GO_APP_VERSION = 33554432  # v2.00


class BlockType(Enum):
    """이펙트 블록 타입"""
    VOLUME = "volume"
    WAH = "wah"
    DISTORTION = "distortion"
    DYNAMICS = "dynamics"
    AMP = "amp"
    CAB = "cab"
    IR = "ir"
    EQ = "eq"
    MODULATION = "modulation"
    DELAY = "delay"
    REVERB = "reverb"
    FX_LOOP = "fxloop"
    SPLIT = "split"
    MERGE = "merge"


# === 모델 ID 매핑 ===

class ModelIDMapper:
    """
    내부 모델명을 Line 6 HD2 모델 ID로 변환

    POD Go/Helix 프리셋에서 사용하는 실제 모델 ID는
    "HD2_AmpXXX", "HD2_CabXXX" 형식입니다.
    """

    # 앰프 모델 매핑 (내부명 → HD2 ID)
    AMP_MAP = {
        # Clean Amps
        "us_double_nrm": "HD2_AmpUSDoubleNrm",
        "us_double_vib": "HD2_AmpUSDoubleVib",
        "us_deluxe_nrm": "HD2_AmpUSDeluxeNrm",
        "us_deluxe_vib": "HD2_AmpUSDeluxeVib",
        "us_princess": "HD2_AmpUSPrincess",
        "us_super_nrm": "HD2_AmpUSSuperNrm",
        "jazz_rivet_120": "HD2_AmpJazzRivet120",
        "whowatt_100": "HD2_AmpWhoWatt100",
        "soup_pro": "HD2_AmpSoupPro",
        "divided_duo": "HD2_AmpDividedDuo",
        "interstate_zed": "HD2_AmpInterstateZed",

        # Vox Style
        "essex_a15": "HD2_AmpEssexA15",
        "essex_a30": "HD2_AmpEssexA30",
        "a30_fawn_nrm": "HD2_AmpA30FawnNrm",
        "a30_fawn_brt": "HD2_AmpA30FawnBrt",

        # Marshall Style
        "brit_plexi_nrm": "HD2_AmpBritPlexiNrm",
        "brit_plexi_brt": "HD2_AmpBritPlexiBrt",
        "brit_plexi_jump": "HD2_AmpBritPlexiJump",
        "brit_2204": "HD2_AmpBrit2204",
        "brit_2203": "HD2_AmpBrit2203",

        # High Gain
        "german_mahadeva": "HD2_AmpGermanMahadeva",
        "german_ubersonic": "HD2_AmpGermanUbersonic",   # official Line 6 name
        "german_uberschall": "HD2_AmpGermanUberschall",  # official Line 6 name
        "cali_iv_rhythm1": "HD2_AmpCaliIVRhythm1",
        "cali_iv_rhythm2": "HD2_AmpCaliIVRhythm2",
        "cali_iv_lead": "HD2_AmpCaliIVLead",
        "cali_texas_ch1": "HD2_AmpCaliTexasCh1",
        "solo_lead_crunch": "HD2_AmpSoloLeadCrunch",
        "placater_clean": "HD2_AmpPlacaterClean",
        "placater_dirty": "HD2_AmpPlacaterDirty",
        "derailed_ingrid": "HD2_AmpDerailedIngrid",
        "revv_gen_purple": "HD2_AmpRevvGenPurple",
        "revv_gen_red": "HD2_AmpRevvGenRed",

        # Matchless
        "matchstick_ch1": "HD2_AmpMatchstickCh1",
        "matchstick_ch2": "HD2_AmpMatchstickCh2",
        "matchstick_jump": "HD2_AmpMatchstickJump",

        # Line 6 Original
        "litigator": "HD2_AmpLitigator",
        "clarity": "HD2_AmpClarity",
        "aristocrat": "HD2_AmpAristocrat",
        "carillon": "HD2_AmpCarillon",
        "voltage": "HD2_AmpVoltage",
        "kinetic": "HD2_AmpKinetic",
        "oblivion": "HD2_AmpOblivion",
    }

    # 캐비닛 모델 매핑
    CAB_MAP = {
        # 1x12
        "1x12_us_deluxe": "HD2_CabMicIr_1x12USDeluxe",
        "1x12_blue_bell": "HD2_CabMicIr_1x12BlueBell",
        "1x12_match_h30": "HD2_CabMicIr_1x12MatchH30",
        "1x12_match_g25": "HD2_CabMicIr_1x12MatchG25",
        "1x12_interstate": "HD2_CabMicIr_1x12Interstate",

        # 2x12
        "2x12_double_c12n": "HD2_CabMicIr_2x12DoubleC12N",
        "2x12_silver_bell": "HD2_CabMicIr_2x12SilverBell",
        "2x12_blue_bell": "HD2_CabMicIr_2x12BlueBell",
        "2x12_match_h30": "HD2_CabMicIr_2x12MatchH30",

        # 4x12
        "4x12_cali_v30": "HD2_CabMicIr_4x12CaliV30",
        "4x12_greenback25": "HD2_CabMicIr_4x12Greenback25",
        "4x12_greenback30": "HD2_CabMicIr_4x12Greenback30",
    }

    # 마이크 모델 매핑
    MIC_MAP = {
        # Dynamic
        "57_dynamic": "HD2_Mic57Dynamic",
        "421_dynamic": "HD2_Mic421Dynamic",
        "7_dynamic": "HD2_Mic7Dynamic",
        "906_dynamic": "HD2_Mic906Dynamic",
        "30_dynamic": "HD2_Mic30Dynamic",

        # Condenser
        "67_condenser": "HD2_Mic67Condenser",
        "67_cond": "HD2_Mic67Condenser",       # pod_go_models.json alias
        "87_condenser": "HD2_Mic87Condenser",
        "414_condenser": "HD2_Mic414Condenser",
        "414_cond": "HD2_Mic414Condenser",      # pod_go_models.json alias
        "47_cond_fet": "HD2_Mic47CondFET",

        # Ribbon
        "160_ribbon": "HD2_Mic160Ribbon",
        "4038_ribbon": "HD2_Mic4038Ribbon",
        "121_ribbon": "HD2_Mic121Ribbon",
        "84_ribbon": "HD2_Mic84Ribbon",
    }

    # 이펙트 모델 매핑
    EFFECT_MAP = {
        # Dynamics
        "la_studio_comp": "HD2_CompLAStudioComp",
        "deluxe_comp": "HD2_CompDeluxeComp",
        "red_squeeze": "HD2_CompRedSqueeze",
        "kinky_comp": "HD2_CompKinkyComp",
        "noise_gate": "HD2_GateHardGate",
        "hard_gate": "HD2_GateHardGate",

        # Distortion
        "scream_808": "HD2_DistScream808",
        "minotaur": "HD2_DistMinotaur",
        "teemah": "HD2_DistTeemah",
        "klon": "HD2_DistKlonCentaur",
        "kinky_boost": "HD2_DistKinkyBoost",
        "obsidian_7000": "HD2_DistObsidian7000",
        "heir_apparent": "HD2_DistHeirApparent",

        # Modulation
        "script_mod_phase": "HD2_ModScriptModPhase",
        "ubiquitous_vibe": "HD2_ModUbiquitousVibe",
        "trinity_chorus": "HD2_ModTrinityChorStereo",
        "chorus": "HD2_ModTrinityChorStereo",
        "tremolo": "HD2_ModHarmTremolo",
        "optical_tremolo": "HD2_ModOpticalTrem",
        "rotary": "HD2_Mod122Rotary",

        # Delay
        "simple_delay": "HD2_DelaySimple",
        "transistor_tape": "HD2_DelayTransistorTape",
        "vintage_digital": "HD2_DelayVintageDigital",
        "dual_delay": "HD2_DelayDualDelay",
        "multi_pass": "HD2_DelayMultiPass",
        "adriatic_delay": "HD2_DelayAdriatic",
        "bucket_brigade": "HD2_DelayBucketBrigade",
        "elephant_man": "HD2_DelayElephantMan",

        # Reverb
        "glitz": "HD2_ReverbGlitz",
        "ganymede": "HD2_ReverbGanymede",
        "searchlights": "HD2_ReverbSearchlights",
        "plateaux": "HD2_ReverbPlateaux",
        "double_tank": "HD2_ReverbDoubleTank",
        "spring": "HD2_ReverbSpring",
        "particle_verb": "HD2_ReverbParticleVerb",
        "room": "HD2_ReverbRoom",
        "chamber": "HD2_ReverbChamber",
        "hall": "HD2_ReverbHall",

        # EQ
        "parametric_eq": "HD2_EQ_STATIC_ParametricStereo",
        "graphic_eq": "HD2_EQ_STATIC_10BandGraphic",
        "simple_eq": "HD2_EQ_STATIC_SimpleEQ",
        "low_mid_high_eq": "HD2_EQ_STATIC_LowMidHighEQ",
        "cali_eq": "HD2_EQ_STATIC_CaliQ",

        # Volume/Wah
        "volume_pedal": "HD2_VolPanVolStereo",
        "wah_fassel": "HD2_WahFasselStereo",
        "wah_chrome": "HD2_WahChromeStereo",
        "wah_weeper": "HD2_WahWeeperStereo",
        "wah_uk_wah_846": "HD2_WahUKWah846Stereo",
    }

    @classmethod
    def get_amp_id(cls, internal_name: str) -> str:
        """내부 앰프명을 HD2 모델 ID로 변환"""
        normalized = internal_name.lower().replace(" ", "_").replace("-", "_")
        return cls.AMP_MAP.get(normalized, f"HD2_Amp{internal_name}")

    @classmethod
    def get_cab_id(cls, internal_name: str) -> str:
        """내부 캐비닛명을 HD2 모델 ID로 변환"""
        normalized = internal_name.lower().replace(" ", "_").replace("-", "_")
        return cls.CAB_MAP.get(normalized, f"HD2_CabMicIr_{internal_name}")

    @classmethod
    def get_mic_id(cls, internal_name: str) -> str:
        """내부 마이크명을 HD2 모델 ID로 변환"""
        normalized = internal_name.lower().replace(" ", "_").replace("-", "_")
        return cls.MIC_MAP.get(normalized, f"HD2_Mic{internal_name}")

    @classmethod
    def get_effect_id(cls, internal_name: str) -> str:
        """내부 이펙트명을 HD2 모델 ID로 변환"""
        normalized = internal_name.lower().replace(" ", "_").replace("-", "_")
        return cls.EFFECT_MAP.get(normalized, f"HD2_{internal_name}")


# === 파라미터 변환 ===

class ParameterTransformer:
    """
    파라미터 값 변환

    내부에서 사용하는 0-10 스케일을 Line 6의 0-1 스케일로 변환하고,
    노트 값(1/4, 1/8 등)을 밀리초로 변환합니다.
    """

    # 템포 기반 노트 값 (120 BPM 기준 ms)
    NOTE_VALUES_MS = {
        "1/1": 2000,
        "1/2": 1000,
        "1/2d": 1500,  # dotted
        "1/4": 500,
        "1/4d": 750,
        "1/4t": 333,   # triplet
        "1/8": 250,
        "1/8d": 375,
        "1/8t": 167,
        "1/16": 125,
        "1/16d": 188,
        "1/16t": 83,
    }

    @classmethod
    def normalize_0_10_to_0_1(cls, value: float) -> float:
        """0-10 스케일을 0-1로 변환"""
        return max(0.0, min(1.0, value / 10.0))

    @classmethod
    def normalize_0_1_to_0_10(cls, value: float) -> float:
        """0-1 스케일을 0-10으로 변환"""
        return max(0.0, min(10.0, value * 10.0))

    @classmethod
    def note_to_ms(cls, note: str, tempo: float = 120.0) -> float:
        """노트 값을 밀리초로 변환 (bpm_sync 모듈 사용)"""
        return note_value_to_ms(note, tempo)

    @classmethod
    def ms_to_seconds(cls, ms: float) -> float:
        """밀리초를 초로 변환"""
        return ms / 1000.0

    @classmethod
    def hz_to_value(cls, hz: float, min_hz: float = 20, max_hz: float = 20000) -> float:
        """Hz 값을 0-1 범위로 변환 (로그 스케일)"""
        import math
        if hz <= min_hz:
            return 0.0
        if hz >= max_hz:
            return 1.0
        return math.log(hz / min_hz) / math.log(max_hz / min_hz)


# === HLX 블록 생성 ===

@dataclass
class HLXBlock:
    """HLX 프리셋의 개별 블록"""
    model: str
    enabled: bool = True
    parameters: Dict[str, Any] = field(default_factory=dict)
    position: int = 0  # 시그널 체인 위치

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        block_dict = {
            "@enabled": self.enabled,
            "@model": self.model,
            "@position": self.position,
        }
        # 파라미터 추가
        for key, value in self.parameters.items():
            block_dict[key] = value
        return block_dict


@dataclass
class HLXSnapshot:
    """스냅샷 설정"""
    name: str = "SNAPSHOT 1"
    valid: bool = True
    blocks: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    controllers: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        snapshot = {
            "@name": self.name,
            "@valid": self.valid,
        }
        snapshot.update(self.blocks)
        if self.controllers:
            snapshot["controllers"] = self.controllers
        return snapshot


# === HLX JSON 빌더 ===

class HLXJSONBuilder:
    """
    HLX JSON 구조 생성

    POD Go Edit에서 로드 가능한 완전한 프리셋 JSON을 생성합니다.
    """

    def __init__(self, preset_name: str = "Worship Tone"):
        self.preset_name = preset_name
        self.blocks: List[HLXBlock] = []
        self.snapshots: List[HLXSnapshot] = [
            HLXSnapshot(name="SNAPSHOT 1", valid=True),
            HLXSnapshot(name="SNAPSHOT 2", valid=False),
            HLXSnapshot(name="SNAPSHOT 3", valid=False),
            HLXSnapshot(name="SNAPSHOT 4", valid=False),
        ]
        self.tempo: float = 120.0
        self.current_snapshot: int = 0
        self.footswitches: Dict[str, Any] = {}

    def add_block(self, block: HLXBlock) -> None:
        """블록 추가"""
        self.blocks.append(block)

    def set_tempo(self, tempo: float) -> None:
        """템포 설정"""
        self.tempo = max(20.0, min(250.0, tempo))

    def set_snapshot_name(self, index: int, name: str) -> None:
        """스냅샷 이름 설정"""
        if 0 <= index < len(self.snapshots):
            self.snapshots[index].name = name
            self.snapshots[index].valid = True

    def _build_meta(self) -> Dict[str, Any]:
        """메타데이터 생성"""
        return {
            "@name": self.preset_name,
            "application": POD_GO_APP_NAME,
            "appversion": POD_GO_APP_VERSION,
            "build_sha": "v1.40-70-worship",
        }

    def _build_global(self) -> Dict[str, Any]:
        """글로벌 설정 생성"""
        return {
            "@current_snapshot": self.current_snapshot,
            "@cursor_group": "block0",
            "@cursor_position": 0,
            "@tempo": self.tempo,
            "@topology": 0,
            "@pedalstate": 2,
        }

    def _build_dsp0(self) -> Dict[str, Any]:
        """DSP0 블록 구성"""
        dsp = {}

        # 기본 볼륨/와 블록 (항상 존재)
        default_blocks = [
            HLXBlock(
                model="HD2_VolPanVolStereo",
                enabled=True,
                position=0,
                parameters={
                    "Pedal": 1.0,
                    "VolumeTaper": 0,
                    "Min": 0.0,
                    "Max": 1.0,
                }
            ),
            HLXBlock(
                model="HD2_WahFasselStereo",
                enabled=False,
                position=1,
                parameters={
                    "Pedal": 0.5,
                    "FcLow": 400,
                    "FcHigh": 2200,
                    "Mix": 1.0,
                }
            ),
        ]

        # 기본 블록 추가
        for i, block in enumerate(default_blocks):
            dsp[f"block{i}"] = block.to_dict()

        # 사용자 정의 블록 추가 (위치 6부터)
        for i, block in enumerate(self.blocks):
            block.position = i + 6
            dsp[f"block{i + 6}"] = block.to_dict()

        return dsp

    def _build_snapshots(self) -> Dict[str, Any]:
        """스냅샷 구성"""
        result = {}
        for i, snapshot in enumerate(self.snapshots):
            # 각 블록의 활성화 상태 설정
            for j, block in enumerate(self.blocks):
                block_key = f"block{j + 6}"
                snapshot.blocks[block_key] = {
                    "@enabled": block.enabled,
                }
            result[f"snapshot{i}"] = snapshot.to_dict()
        return result

    def _build_footswitches(self) -> Dict[str, Any]:
        """풋스위치 할당"""
        footswitch = {}
        for i, block in enumerate(self.blocks):
            footswitch[f"fs{i + 1}"] = {
                "@label": block.model.split("_")[-1][:8],  # 짧은 레이블
                "index": i + 6,
                "type": "block",
            }
        return footswitch

    def build(self) -> Dict[str, Any]:
        """완전한 HLX JSON 생성"""
        tone = {
            "meta": self._build_meta(),
            "global": self._build_global(),
            "dsp0": self._build_dsp0(),
            **self._build_snapshots(),
            "footswitch": self._build_footswitches(),
            "controller": {},
        }

        return {
            "version": HLX_SCHEMA_VERSION,
            "schema": HLX_SCHEMA_NAME,
            "data": {
                "device": POD_GO_DEVICE_ID,
                "meta": self._build_meta(),
                "tone": tone,
            },
        }


# === 체인 → HLX 변환 ===

def convert_chain_to_hlx(
    chain: Dict[str, Any],
    preset_name: str = "Worship Tone",
    tempo: float = 120.0,
) -> Dict[str, Any]:
    """
    POD Go 체인 설정을 HLX JSON으로 변환

    Args:
        chain: 내부 포맷의 체인 설정 (pod_go_chain_report.py 출력)
        preset_name: 프리셋 이름
        tempo: 템포 (BPM)

    Returns:
        HLX JSON 딕셔너리
    """
    builder = HLXJSONBuilder(preset_name)
    builder.set_tempo(tempo)

    # 체인 순회하며 블록 생성
    signal_chain = chain.get("signal_chain", [])

    for item in signal_chain:
        block_type = item.get("type", "").lower()
        model_name = item.get("model", "")
        settings = item.get("settings", {})
        enabled = item.get("on", True)

        # 모델 ID 검증 (경고만, 변환은 계속 진행)
        is_valid, msg = validate_model_id(model_name)
        if not is_valid:
            logger.warning(f"모델 검증: {msg}")

        # 모델 ID 변환
        if block_type == "amp":
            model_id = ModelIDMapper.get_amp_id(model_name)
        elif block_type in ("cab", "cabinet"):
            model_id = ModelIDMapper.get_cab_id(model_name)
        else:
            model_id = ModelIDMapper.get_effect_id(model_name)

        # 파라미터 변환
        hlx_params = {}

        # 0-10 스케일 파라미터 (/ 10.0 → 0-1)
        SCALE_0_10 = {
            "drive", "bass", "mid", "treble", "master", "presence",
            "level", "gain", "attack", "release", "threshold", "ratio",
            "ch_vol", "sensitivity", "tone", "output", "sustain",
        }
        # 0-100 퍼센트 파라미터 (/ 100.0 → 0-1)
        SCALE_PERCENT = {"mix", "feedback"}
        # 변환하지 않는 파라미터 (Hz, ms, 인치, 초, dB 등)
        PASSTHROUGH = {
            "time", "distance", "low_cut", "high_cut", "predelay",
            "decay", "speed", "sag", "bias", "bias_x",
            "fc_low", "fc_high", "early_reflections",
            # EQ: Hz/dB 값은 그대로 전달
            "low_freq", "mid_freq", "high_freq", "low_mid_freq", "high_mid_freq",
            "low_gain", "mid_gain", "high_gain", "low_mid_gain", "high_mid_gain",
            "mid_q", "low_mid_q", "high_mid_q",
            "80hz", "240hz", "750hz", "2200hz", "6600hz",
        }

        for key, value in settings.items():
            k_lower = key.lower()
            if isinstance(value, (int, float)):
                if k_lower in SCALE_0_10:
                    hlx_params[key.capitalize()] = ParameterTransformer.normalize_0_10_to_0_1(value)
                elif k_lower in SCALE_PERCENT:
                    hlx_params[key.capitalize()] = max(0.0, min(1.0, value / 100.0))
                elif k_lower in PASSTHROUGH:
                    hlx_params[key.capitalize()] = value
                else:
                    hlx_params[key.capitalize()] = value
            else:
                hlx_params[key.capitalize()] = value

        # 블록 생성 및 추가
        block = HLXBlock(
            model=model_id,
            enabled=enabled,
            parameters=hlx_params,
        )
        builder.add_block(block)

    return builder.build()


class _NumpyEncoder(json.JSONEncoder):
    """numpy 타입 JSON 직렬화 지원"""
    def default(self, obj):
        try:
            import numpy as np
            if isinstance(obj, (np.integer,)):
                return int(obj)
            if isinstance(obj, (np.floating,)):
                return float(obj)
            if isinstance(obj, np.ndarray):
                return obj.tolist()
        except ImportError:
            pass
        return super().default(obj)


def export_hlx_json(
    chain: Dict[str, Any],
    preset_name: str = "Worship Tone",
    tempo: float = 120.0,
    pretty: bool = True,
) -> str:
    """
    HLX JSON 문자열 생성

    Args:
        chain: 체인 설정
        preset_name: 프리셋 이름
        tempo: 템포
        pretty: 정렬된 출력 여부

    Returns:
        JSON 문자열
    """
    hlx_data = convert_chain_to_hlx(chain, preset_name, tempo)

    if pretty:
        return json.dumps(hlx_data, indent=2, ensure_ascii=False, cls=_NumpyEncoder)
    return json.dumps(hlx_data, ensure_ascii=False, cls=_NumpyEncoder)


def export_hlx_file(
    chain: Dict[str, Any],
    output_path: Union[str, Path],
    preset_name: str = "Worship Tone",
    tempo: float = 120.0,
) -> Path:
    """
    HLX 파일로 내보내기

    Args:
        chain: 체인 설정
        output_path: 출력 파일 경로 (.pgp 확장자 권장)
        preset_name: 프리셋 이름
        tempo: 템포

    Returns:
        저장된 파일 경로
    """
    output_path = Path(output_path)

    # 확장자 확인 (.pgp for POD Go)
    if output_path.suffix.lower() not in (".pgp", ".hlx"):
        output_path = output_path.with_suffix(".pgp")

    hlx_json = export_hlx_json(chain, preset_name, tempo, pretty=True)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(hlx_json)

    return output_path


# === 검증 ===

POD_GO_MAX_BLOCKS = 9  # POD Go 최대 블록 수


def validate_hlx_structure(hlx_json: Dict[str, Any]) -> List[str]:
    """
    HLX 구조 검증

    검증 항목:
    - 스키마 버전 및 디바이스 ID
    - 필수 섹션 (meta, global, dsp0, snapshot0)
    - 블록 수 제한 (POD Go: 최대 9개)
    - 모델 ID 형식 (HD2_ 접두사)
    - 파라미터 값 범위 (0.0 - 1.0)
    - 스냅샷 참조 유효성
    - 블록 위치 중복 검사

    Args:
        hlx_json: HLX JSON 딕셔너리

    Returns:
        오류 메시지 목록 (비어있으면 유효)
    """
    errors = []

    # 1. 스키마 기본 검증
    if hlx_json.get("version") != HLX_SCHEMA_VERSION:
        errors.append(f"잘못된 버전: {hlx_json.get('version')} (expected: {HLX_SCHEMA_VERSION})")

    if hlx_json.get("schema") != HLX_SCHEMA_NAME:
        errors.append(f"잘못된 스키마: {hlx_json.get('schema')}")

    data = hlx_json.get("data", {})
    if data.get("device") != POD_GO_DEVICE_ID:
        errors.append(f"잘못된 디바이스 ID: {data.get('device')}")

    tone = data.get("tone", {})

    # 2. 필수 섹션 확인
    required_sections = ["meta", "global", "dsp0", "snapshot0"]
    for section in required_sections:
        if section not in tone:
            errors.append(f"{section} 섹션 누락")

    if "dsp0" not in tone:
        return errors  # dsp0 없으면 이후 검증 불가

    dsp0 = tone["dsp0"]

    # 3. 블록 수 제한 검증
    block_keys = [k for k in dsp0 if k.startswith("block")]
    if len(block_keys) > POD_GO_MAX_BLOCKS:
        errors.append(f"블록 수 초과: {len(block_keys)}개 (최대 {POD_GO_MAX_BLOCKS}개)")

    # 4. 모델 ID 형식 검증 및 파라미터 범위 검사
    seen_positions = set()
    all_model_ids = set()
    all_model_ids.update(ModelIDMapper.AMP_MAP.values())
    all_model_ids.update(ModelIDMapper.CAB_MAP.values())
    all_model_ids.update(ModelIDMapper.MIC_MAP.values())
    all_model_ids.update(ModelIDMapper.EFFECT_MAP.values())

    for block_key in block_keys:
        block = dsp0.get(block_key, {})
        if not isinstance(block, dict):
            continue

        # 모델 ID 검증
        model_id = block.get("@model")
        if model_id:
            if not isinstance(model_id, str) or not model_id.startswith("HD2_"):
                errors.append(f"{block_key}: 잘못된 모델 ID 형식 '{model_id}' (HD2_ 접두사 필요)")

        # 블록 위치 중복 검사
        position = block.get("@position")
        if position is not None:
            if position in seen_positions:
                errors.append(f"{block_key}: 위치 {position} 중복")
            seen_positions.add(position)

        # 파라미터 값 범위 검사 (@ 접두사가 아닌 파라미터)
        # 특수 범위 파라미터 (Hz, ms, dB 등)
        WIDE_RANGE_PARAMS = {
            "FcLow", "FcHigh", "Low_cut", "High_cut", "low_cut", "high_cut",
            "Distance", "distance", "Predelay", "predelay",
            "Decay", "decay", "Time", "time",
            "Sag", "sag", "Bias", "bias", "Bias_x", "bias_x",
            "Speed", "speed", "Early_reflections", "early_reflections",
            # EQ 파라미터 (Hz, dB)
            "Low_freq", "Mid_freq", "High_freq", "Low_mid_freq", "High_mid_freq",
            "Low_gain", "Mid_gain", "High_gain", "Low_mid_gain", "High_mid_gain",
            "Mid_q", "Low_mid_q", "High_mid_q",
            # 그래픽 EQ 밴드 (dB)
            "80Hz", "240Hz", "750Hz", "2200Hz", "6600Hz",
        }
        for param_key, param_val in block.items():
            if param_key.startswith("@"):
                continue
            if param_key in WIDE_RANGE_PARAMS:
                continue  # 비표준 범위 파라미터는 건너뜀
            if isinstance(param_val, (int, float)):
                if param_val < 0.0 or param_val > 1.0:
                    errors.append(
                        f"{block_key}.{param_key}: 값 {param_val}이 범위 밖 (0.0-1.0)"
                    )

    # 5. 스냅샷 참조 검증
    for snap_idx in range(4):
        snap_key = f"snapshot{snap_idx}"
        snapshot = tone.get(snap_key, {})
        if not snapshot:
            continue

        # 스냅샷 내 블록 참조가 dsp0에 존재하는지 확인
        blocks_section = snapshot.get("blocks", {})
        if isinstance(blocks_section, dict):
            for ref_block_key in blocks_section:
                if ref_block_key not in dsp0 and ref_block_key.startswith("block"):
                    errors.append(
                        f"{snap_key}: 존재하지 않는 블록 참조 '{ref_block_key}'"
                    )

    # 6. 글로벌 세팅 검증
    global_section = tone.get("global", {})
    tempo = global_section.get("@tempo")
    if tempo is not None:
        if not isinstance(tempo, (int, float)) or tempo < 20 or tempo > 250:
            errors.append(f"글로벌 템포 범위 밖: {tempo} (20-250 BPM)")

    return errors


# === 헬퍼 함수 ===

def create_worship_preset(
    style: str = "ambient",
    amp_model: str = "litigator",
    cab_model: str = "2x12_silver_bell",
    tempo: float = 120.0,
    preset_name: str = "Worship Tone",
) -> Dict[str, Any]:
    """
    워십 스타일 프리셋 생성 헬퍼

    Args:
        style: 워십 스타일 (ambient, modern, bluesy, high_energy)
        amp_model: 앰프 모델 내부명
        cab_model: 캐비닛 모델 내부명
        tempo: 템포
        preset_name: 프리셋 이름

    Returns:
        HLX JSON 딕셔너리
    """
    # 스타일별 기본 설정
    style_configs = {
        "ambient": {
            "comp": ("la_studio_comp", {"attack": 7, "release": 5, "level": 5}),
            "delay": ("transistor_tape", {"time": "1/4d", "feedback": 0.35, "mix": 0.4}),
            "reverb": ("glitz", {"decay": 7, "predelay": 80, "mix": 0.5}),
        },
        "modern": {
            "comp": ("deluxe_comp", {"attack": 5, "release": 5, "level": 6}),
            "delay": ("dual_delay", {"time": "1/4", "feedback": 0.3, "mix": 0.35}),
            "reverb": ("ganymede", {"decay": 5, "predelay": 60, "mix": 0.4}),
        },
        "bluesy": {
            "comp": ("red_squeeze", {"attack": 3, "release": 4, "level": 5}),
            "delay": ("vintage_digital", {"time": "1/8", "feedback": 0.25, "mix": 0.25}),
            "reverb": ("spring", {"decay": 4, "mix": 0.3}),
        },
        "high_energy": {
            "comp": ("kinky_comp", {"attack": 2, "release": 3, "level": 7}),
            "delay": ("simple_delay", {"time": "1/8", "feedback": 0.2, "mix": 0.2}),
            "reverb": ("room", {"decay": 3, "mix": 0.25}),
        },
    }

    config = style_configs.get(style, style_configs["modern"])

    # 체인 구성
    chain = {
        "signal_chain": [
            {
                "type": "dynamics",
                "model": config["comp"][0],
                "settings": config["comp"][1],
                "on": True,
            },
            {
                "type": "amp",
                "model": amp_model,
                "settings": {
                    "drive": 4.5,
                    "bass": 5,
                    "mid": 6,
                    "treble": 5.5,
                    "master": 7,
                    "presence": 5,
                    "sag": 5,
                    "bias": 6,
                },
                "on": True,
            },
            {
                "type": "cab",
                "model": cab_model,
                "settings": {
                    "mic": "57_dynamic",
                    "distance": 2,
                    "low_cut": 80,
                    "high_cut": 8000,
                },
                "on": True,
            },
            {
                "type": "delay",
                "model": config["delay"][0],
                "settings": config["delay"][1],
                "on": True,
            },
            {
                "type": "reverb",
                "model": config["reverb"][0],
                "settings": config["reverb"][1],
                "on": True,
            },
        ],
    }

    return convert_chain_to_hlx(chain, preset_name, tempo)


# === 테스트 ===

if __name__ == "__main__":
    print("=" * 60)
    print("HLX Exporter 테스트")
    print("=" * 60)

    # 앰비언트 프리셋 생성
    preset = create_worship_preset(
        style="ambient",
        amp_model="litigator",
        cab_model="2x12_silver_bell",
        tempo=72,
        preset_name="Sunday Morning Ambient",
    )

    # 검증
    errors = validate_hlx_structure(preset)
    if errors:
        print("검증 오류:")
        for error in errors:
            print(f"  - {error}")
    else:
        print("검증 통과")

    # JSON 출력
    print("\n생성된 HLX JSON (일부):")
    print(json.dumps(preset["data"]["meta"], indent=2))
    print("...")

    # 파일 저장 테스트
    # output = export_hlx_file(
    #     {"signal_chain": []},
    #     "test_preset.pgp",
    #     "Test Preset"
    # )
    # print(f"\n파일 저장됨: {output}")
