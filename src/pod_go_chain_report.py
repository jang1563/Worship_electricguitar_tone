"""
POD Go 전체 이펙트 체인 상세 리포트 생성기

이 모듈은 분석 결과를 POD Go에서 바로 따라할 수 있는
상세한 이펙트 체인 가이드로 변환합니다.

POD Go 하드웨어 제한: 최대 4개 이펙트 블록 + 1 Amp + 1 Cab = 총 6 블록

순서:
1. Compressor (이펙트 1)
2. Drive/Distortion (이펙트 2)
3. Amp
4. Cab
5. Delay (이펙트 3)
6. Reverb (이펙트 4)
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any
from enum import Enum

from .audio_driven_generator import AudioDrivenToneSettings
from .audio_analyzer import ToneCharacteristics
from .tone_templates import ToneTemplate, EffectBlock, SnapshotConfig


# ============================================================
# POD Go 블록 정의
# ============================================================

# POD Go 시그널 체인 슬롯 (하드웨어 제한: 4 이펙트 + Amp + Cab)
POD_GO_MAX_EFFECT_BLOCKS = 4
POD_GO_SLOTS = [
    "Input",
    "Block 1",  # Compressor (이펙트 1)
    "Block 2",  # Drive (이펙트 2)
    "Block 3",  # Amp
    "Block 4",  # Cab
    "Block 5",  # Delay (이펙트 3)
    "Block 6",  # Reverb (이펙트 4)
    "Output"
]


@dataclass
class PodGoBlock:
    """POD Go 블록 상세 정보"""
    slot: str               # 슬롯 위치 (Block 1, Block 2, ...)
    block_type: str         # 블록 타입 (drive, amp, cab, delay, reverb, etc.)
    model: str              # 모델 이름
    bypass: bool            # 바이패스 여부
    parameters: Dict[str, Any] = field(default_factory=dict)
    notes: str = ""         # 추가 설명
    position_in_path: int = 0  # 시그널 체인 내 순서


@dataclass
class PodGoChain:
    """POD Go 전체 체인 정보"""
    blocks: List[PodGoBlock]
    snapshots: List[SnapshotConfig]
    global_settings: Dict[str, Any]
    input_settings: Dict[str, Any]
    output_settings: Dict[str, Any]
    expression_pedal_assignments: List[Dict[str, Any]]


# ============================================================
# 체인 생성
# ============================================================

def create_pod_go_chain(
    settings: AudioDrivenToneSettings,
    bpm: float = 120.0,
    audio_analysis: Optional[ToneCharacteristics] = None,
) -> PodGoChain:
    """
    AudioDrivenToneSettings를 POD Go 체인으로 변환

    POD Go 하드웨어 제한: 최대 4 이펙트 블록 + 1 Amp + 1 Cab

    Args:
        settings: 오디오 분석 기반 세팅
        bpm: BPM (딜레이 싱크용)
        audio_analysis: 오디오 분석 결과 (앰프 EQ 보정에 사용)
    """
    blocks = []
    position = 0

    # === Input Settings ===
    input_settings = {
        "input_source": "Guitar In",
        "input_impedance": "1M",
        "input_pad": "Off",
        "guitar_in_z": "Auto",
    }

    # === Block 1: Compressor (이펙트 1/4) ===
    if settings.comp_attack > 6.0:
        attack_setting = "Slow"
    elif settings.comp_attack > 3.0:
        attack_setting = "Medium"
    else:
        attack_setting = "Fast"

    comp_params = {
        "sensitivity": round(settings.comp_sensitivity, 1),
        "level": round(settings.comp_level, 1),
        "attack": attack_setting,
        "attack_value": round(settings.comp_attack, 1),
        "knee": "Medium",
        "mix": 100,
    }

    if settings.comp_model == "Kinky Comp":
        comp_params["sustain"] = 5.0
        comp_params["tone"] = 5.0
        comp_params["output"] = round(settings.comp_level, 1)
    elif settings.comp_model == "LA Studio Comp":
        comp_params["peak_reduction"] = 4.0
        comp_params["gain"] = round(settings.comp_level, 1)
    elif settings.comp_model == "Deluxe Comp":
        comp_params["threshold"] = -15.0
        comp_params["ratio"] = "4:1"
        comp_params["attack_ms"] = round(settings.comp_attack * 5 + 1, 0)
        comp_params["release"] = 100

    blocks.append(PodGoBlock(
        slot="Block 1",
        block_type="compressor",
        model=settings.comp_model,
        bypass=not settings.comp_on,
        parameters=comp_params,
        notes=_get_comp_note(settings.comp_model),
        position_in_path=position,
    ))
    position += 1

    # === Block 2: Drive/Distortion (이펙트 2/4) ===
    drive_params = {
        "gain": round(settings.drive_gain, 1),
        "tone": round(settings.drive_tone, 1),
        "level": round(settings.drive_level, 1),
    }

    if settings.drive_model == "Minotaur":
        drive_params["bass"] = 5.0
        drive_params["treble"] = 5.0
    elif settings.drive_model == "Teemah!":
        drive_params["bass"] = 5.0
        drive_params["treble"] = 5.5

    blocks.append(PodGoBlock(
        slot="Block 2",
        block_type="drive",
        model=settings.drive_model,
        bypass=not settings.drive_on,
        parameters=drive_params,
        notes=_get_drive_note(settings.drive_model),
        position_in_path=position,
    ))
    position += 1

    # === Block 3: Amp (EQ 보정 포함) ===
    # 오디오 분석 기반 EQ 보정값을 앰프 톤 노브에 반영
    eq_offsets = _compute_amp_eq_offsets(settings, audio_analysis)

    amp_params = {
        "drive": round(settings.amp_drive, 1),
        "bass": round(max(0, min(10, settings.amp_bass + eq_offsets.get("bass", 0))), 1),
        "mid": round(max(0, min(10, settings.amp_mid + eq_offsets.get("mid", 0))), 1),
        "treble": round(max(0, min(10, settings.amp_treble + eq_offsets.get("treble", 0))), 1),
        "presence": round(max(0, min(10, settings.amp_presence + eq_offsets.get("presence", 0))), 1),
        "ch_vol": round(settings.amp_ch_vol, 1),
        "master": 10.0,
    }

    amp_extra = _get_amp_extra_params(settings.amp_model)
    amp_params.update(amp_extra)

    # 트랜지언트 분석 기반 Sag/Bias 오버라이드
    amp_params["sag"] = round(settings.amp_sag, 1)
    amp_params["bias"] = round(settings.amp_bias, 1)
    amp_params["bias_x"] = round(settings.amp_bias_x, 1)

    eq_note = ""
    if any(v != 0 for v in eq_offsets.values()):
        adjustments = [f"{k} {'+' if v > 0 else ''}{v:.1f}" for k, v in eq_offsets.items() if v != 0]
        eq_note = f" | EQ 보정 반영: {', '.join(adjustments)}"

    blocks.append(PodGoBlock(
        slot="Block 3",
        block_type="amp",
        model=settings.amp_model,
        bypass=False,
        parameters=amp_params,
        notes=_get_amp_note(settings.amp_model) + eq_note,
        position_in_path=position,
    ))
    position += 1

    # === Block 4: Cab ===
    cab_params = {
        "mic": settings.cab_mic,
        "distance": round(settings.cab_distance, 1),
        "high_cut": round(settings.cab_high_cut, 1),
        "low_cut": round(settings.cab_low_cut, 0),
        "level": 0,
        "early_reflections": 20,
        "mic_angle": "0 deg",
    }

    blocks.append(PodGoBlock(
        slot="Block 4",
        block_type="cab",
        model=settings.cab_model,
        bypass=False,
        parameters=cab_params,
        notes=_get_cab_note(settings.cab_model, settings.cab_mic),
        position_in_path=position,
    ))
    position += 1

    # === Block 5: Delay (이펙트 3/4) ===
    # BPM 인식 딜레이 타입 선택
    delay_time = settings.delay_time
    if bpm > 0 and bpm < 80 and delay_time == "1/8 Dot":
        # 느린 곡에서 닷 8분은 너무 길 수 있음 → 1/4 추천
        delay_time = "1/4"

    delay_params = {
        "time": delay_time,
        "feedback": round(settings.delay_feedback, 0),
        "mix": round(settings.delay_mix, 0),
        "level": 0,
        "low_cut": 80,
        "high_cut": 5000,
        "modulation": 20,
    }

    if delay_time in ["1/8 Dot", "1/8", "1/4", "1/4 Dot"]:
        delay_params["sync"] = True
        delay_params["note_value"] = delay_time
        delay_params["tempo"] = round(bpm, 0)
        delay_ms = _note_value_to_ms(delay_time, bpm)
        delay_params["time_ms"] = f"{delay_ms:.0f}ms"
    else:
        delay_params["sync"] = False

    delay_extra = _get_delay_extra_params(settings.delay_model)
    delay_params.update(delay_extra)

    blocks.append(PodGoBlock(
        slot="Block 5",
        block_type="delay",
        model=settings.delay_model,
        bypass=not settings.delay_on,
        parameters=delay_params,
        notes=_get_delay_note(settings.delay_model, delay_time, bpm),
        position_in_path=position,
    ))
    position += 1

    # === Block 6: Reverb (이펙트 4/4) ===
    reverb_params = {
        "decay": round(settings.reverb_decay, 1),
        "mix": round(settings.reverb_mix, 0),
        "predelay": 20,
        "level": 0,
        "low_cut": 100,
        "high_cut": 8000,
        "modulation": 25,
        "diffusion": 70,
    }

    reverb_extra = _get_reverb_extra_params(settings.reverb_model)
    reverb_params.update(reverb_extra)

    blocks.append(PodGoBlock(
        slot="Block 6",
        block_type="reverb",
        model=settings.reverb_model,
        bypass=not settings.reverb_on,
        parameters=reverb_params,
        notes=_get_reverb_note(settings.reverb_model),
        position_in_path=position,
    ))

    # === Output Settings ===
    output_settings = {
        "output_level": 0,  # dB
        "phones_level": 0,
        "output_monitor": "Studio/Direct",
    }

    # === Global Settings ===
    global_settings = {
        "tempo": round(bpm, 0),
        "tempo_tap_average": 2,
        "variax_force_models": False,
    }

    # === Expression Pedal Assignments ===
    # Volume Pedal은 블록 대신 EXP 페달로 할당 (블록 절약)
    exp_assignments = [
        {
            "pedal": "EXP1",
            "target": "Main Output → Volume",
            "min": 0,
            "max": 100,
            "notes": "볼륨 페달 역할 (별도 블록 불필요)",
        },
        {
            "pedal": "EXP2",
            "target": f"{settings.reverb_model} → Mix",
            "min": 10,
            "max": 60,
        },
    ]

    # === Snapshots ===
    snapshots = _generate_snapshots_for_chain(settings)

    return PodGoChain(
        blocks=blocks,
        snapshots=snapshots,
        global_settings=global_settings,
        input_settings=input_settings,
        output_settings=output_settings,
        expression_pedal_assignments=exp_assignments,
    )


# ============================================================
# EQ → 앰프 톤 노브 보정 (별도 EQ 블록 대신 앰프에 반영)
# ============================================================

def _compute_amp_eq_offsets(
    settings: AudioDrivenToneSettings,
    audio_analysis: Optional[ToneCharacteristics] = None,
) -> Dict[str, float]:
    """
    스펙트럼 분석 결과를 앰프 Bass/Mid/Treble/Presence 오프셋으로 변환.

    POD Go는 4 이펙트 블록 제한이므로 별도 EQ 블록 대신
    앰프 톤 노브에 보정값을 반영합니다.

    Returns:
        {"bass": offset, "mid": offset, "treble": offset, "presence": offset}
        값은 앰프 노브에 더할 오프셋 (0-10 스케일 기준, ±1.5 범위)
    """
    offsets = {"bass": 0.0, "mid": 0.0, "treble": 0.0, "presence": 0.0}

    if audio_analysis is None:
        return offsets

    spectral = audio_analysis.spectral

    # 이상적 밸런스 대비 편차
    TARGET_BASS = 0.20
    TARGET_MID = 0.25
    TARGET_HIGH_MID = 0.20
    TARGET_TREBLE = 0.10

    bass_diff = spectral.bass_ratio - TARGET_BASS
    mid_diff = spectral.mid_ratio - TARGET_MID
    high_mid_diff = spectral.high_mid_ratio - TARGET_HIGH_MID
    treble_diff = spectral.treble_ratio - TARGET_TREBLE

    # 편차를 앰프 노브 오프셋으로 변환 (0-10 스케일, 최대 ±1.5)
    SCALE = 8.0
    MAX_OFFSET = 1.5

    offsets["bass"] = round(max(-MAX_OFFSET, min(MAX_OFFSET, -bass_diff * SCALE)), 1)
    offsets["mid"] = round(max(-MAX_OFFSET, min(MAX_OFFSET, -mid_diff * SCALE)), 1)
    offsets["treble"] = round(max(-MAX_OFFSET, min(MAX_OFFSET, -high_mid_diff * SCALE)), 1)

    # 센트로이드 기반 프레즌스 조정
    centroid = spectral.spectral_centroid
    if centroid > 2500:
        offsets["presence"] = round(max(-MAX_OFFSET, -0.5), 1)
    elif centroid < 1500:
        offsets["presence"] = round(min(MAX_OFFSET, 0.5), 1)

    # 하이게인 머드 컷: bass 추가 감소
    if settings.drive_on and settings.drive_gain > 5.0:
        offsets["bass"] = round(max(-MAX_OFFSET, offsets["bass"] - 0.5), 1)
        offsets["treble"] = round(min(MAX_OFFSET, offsets["treble"] + 0.3), 1)

    return offsets


def _get_comp_note(model: str) -> str:
    """컴프레서 모델 설명"""
    notes = {
        "Kinky Comp": "Ross Compressor 모델. 부드럽고 음악적인 컴프레션. 클린/크런치에서 서스테인 증가",
        "LA Studio Comp": "LA-2A 옵토 컴프레서 모델. 느리고 자연스러운 컴프레션. 보컬/어쿠스틱 느낌",
        "Deluxe Comp": "모던 스튜디오 컴프. 빠른 어택과 정확한 컨트롤",
        "Red Squeeze": "MXR Dyna Comp 모델. 펑키한 클라킹 사운드",
        "Rochester Comp": "Demeter Compulator 모델. 투명하고 다이내믹 유지",
    }
    return notes.get(model, "다이내믹 컴프레서. 픽킹 편차를 줄이고 서스테인 증가")


# ============================================================
# 모델별 추가 파라미터 및 노트
# ============================================================

def _get_drive_note(model: str) -> str:
    """드라이브 모델 설명"""
    notes = {
        "Minotaur": "Klon Centaur 모델. 투명한 부스트와 약간의 컴프레션. Gain 낮으면 클린 부스트, 높으면 스무스한 오버드라이브",
        "Teemah!": "Tim/Timmy 페달 모델. 픽킹 다이내믹에 민감. EQ flat으로 투명한 부스트",
        "Compulsive Drive": "Fulltone OCD 모델. 미드가 풍성한 크런치. LP 모드가 워십에 적합",
        "Scream 808": "Tube Screamer 모델. 미드 부스트 강조. 앰프 앞단 부스트로 최적",
        "Heir Apparent": "Analogman Prince of Tone 모델. 로우게인 투명 오버드라이브",
        "Stupor OD": "BOSS SD-1 모델. 저렴하지만 검증된 워크호스",
    }
    return notes.get(model, "오버드라이브/디스토션 페달")


def _get_amp_note(model: str) -> str:
    """앰프 모델 설명"""
    notes = {
        "Litigator": "Dumble Overdrive Special 모델. 투명하고 다이내믹한 클린/크런치. 워십 기타의 황금 표준",
        "US Double Nrm": "Fender Twin Reverb 모델. 깨끗하고 헤드룸 높음. 클린 톤의 기준",
        "US Deluxe Nrm": "Fender Deluxe Reverb 모델. Twin보다 따뜻하고 브레이크업 빠름",
        "US Princess": "Fender Princeton 모델. 가장 따뜻한 Fender 톤. 스튜디오 녹음에 최적",
        "Matchstick Ch1": "Matchless DC30 모델. 빈티지 Vox + 더 많은 헤드룸. 찰랑거리는 클린",
        "Matchstick Ch2": "Matchless DC30 Ch2. Ch1보다 게인 더 높음",
        "Brit Plexi Nrm": "Marshall 1959 Plexi 모델. 클래식 록 크런치. 프레즌스 조절 중요",
        "Brit Plexi Brt": "Marshall Plexi Bright 입력. 더 밝고 어택 강조",
        "Placater Clean": "Friedman BE-100 클린 채널. 모던 부티크 톤",
        "Placater Dirty": "Friedman BE-100 드라이브 채널. 타이트한 하이게인",
        "A30 Fawn Nrm": "Vox AC30 모델. 영국 톤의 대명사. 미드가 풍성",
        "Essex A-30": "또 다른 AC30 변형. A30 Fawn보다 약간 더 모던",
        "Grammatico Nrm": "Grammatico LaGrange 모델. Dumble 계열 부티크",
        "Cali Texas Ch1": "Mesa Lone Star 클린 채널. 미국 부티크 클린",
    }
    return notes.get(model, "기타 앰프 모델")


def _get_amp_extra_params(model: str) -> Dict[str, Any]:
    """앰프 모델별 추가 파라미터"""
    extras = {
        "Litigator": {"bright": True, "sag": 5.0, "hum": 0},
        "US Double Nrm": {"bright": False, "sag": 3.0},
        "US Deluxe Nrm": {"bright": True, "sag": 4.0},
        "Brit Plexi Nrm": {"bright": False, "sag": 5.0},
        "Brit Plexi Brt": {"bright": True, "sag": 5.0},
        "Matchstick Ch1": {"cut": 5.0, "sag": 4.5},
        "Placater Clean": {"bright": True, "sag": 4.0},
        "Placater Dirty": {"tight": True, "sag": 5.0},
    }
    return extras.get(model, {})


def _get_cab_note(model: str, mic: str) -> str:
    """캐비닛 및 마이크 설명"""
    cab_notes = {
        "1x12 US Deluxe": "Fender Deluxe 캐비닛. Jensen C12N 스피커. 중역이 따뜻함",
        "2x12 Double C12N": "Fender Twin 캐비닛. 헤드룸 높고 풀밴드에서 잘 섞임",
        "2x12 Silver Bell": "Vox AC30 실버벨. 상쾌하고 찰랑거림",
        "2x12 Blue Bell": "Vox AC30 블루벨 Celestion. 더 빈티지한 톤",
        "4x12 Greenback 25": "Marshall 캐비닛 + Celestion Greenback. 클래식 록/블루스",
        "4x12 1960 T75": "Marshall 1960 + Celestion G12T-75. 더 모던하고 밝음",
        "4x12 Cali V30": "Mesa 캐비닛 + Celestion V30. 타이트한 저음, 밝은 고음",
        "1x12 Celest 12H": "Celestion G12H30. 빈티지 브리티시 톤",
    }

    mic_notes = {
        "57 Dynamic": "Shure SM57. 어택과 미드 강조. 표준 선택",
        "121 Ribbon": "Royer 121. 부드럽고 자연스러운 고음. 싱글코일에 추천",
        "160 Ribbon": "Beyerdynamic M160. 121보다 밝고 현장감",
        "67 Condenser": "Neumann U67. 풀밴드 믹스에서 공간감",
        "414 Condenser": "AKG C414. 디테일한 고음",
    }

    cab_desc = cab_notes.get(model, "기타 캐비닛")
    mic_desc = mic_notes.get(mic, "마이크")

    return f"{cab_desc} | 마이크: {mic_desc}"


def _get_delay_note(model: str, time: str, bpm: float) -> str:
    """딜레이 설명"""
    time_ms = _note_value_to_ms(time, bpm)

    notes = {
        "Simple Delay": f"깔끔한 디지털 딜레이. {time} = {time_ms:.0f}ms @ {bpm:.0f}BPM",
        "Transistor Tape": f"테이프 에코 시뮬레이션. 따뜻하고 로파이. {time} = {time_ms:.0f}ms",
        "Dual Delay": f"스테레오 딜레이. L/R 타임 분리 가능. {time} = {time_ms:.0f}ms",
        "Mod/Chorus Echo": f"코러스가 섞인 딜레이. 80년대 느낌. {time} = {time_ms:.0f}ms",
        "Elephant Man": f"Memory Man 모델. 모듈레이션 딜레이. {time} = {time_ms:.0f}ms",
    }

    return notes.get(model, f"딜레이. {time} = {time_ms:.0f}ms @ {bpm:.0f}BPM")


def _get_delay_extra_params(model: str) -> Dict[str, Any]:
    """딜레이 모델별 추가 파라미터"""
    extras = {
        "Simple Delay": {"trails": True, "headroom": "Normal"},
        "Transistor Tape": {"wow/flutter": 3.0, "trails": True},
        "Dual Delay": {"trails": True, "spread": 50},
        "Mod/Chorus Echo": {"mod_speed": 3.0, "mod_depth": 30, "trails": True},
        "Elephant Man": {"mod_rate": 2.5, "mod_depth": 40, "trails": True},
    }
    return extras.get(model, {"trails": True})


def _get_reverb_note(model: str) -> str:
    """리버브 설명"""
    notes = {
        "Room": "작은 공간 리버브. 자연스럽고 짧은 테일. 타이트한 밴드에 적합",
        "Hall": "콘서트홀 리버브. 중간 크기 공간. 워십의 기본 선택",
        "Plate": "플레이트 리버브. 빈티지하고 밀도 높음. 보컬/기타 모두 잘 어울림",
        "Chamber": "챔버 리버브. 자연스러운 초기 반사음",
        "Glitz": "쉬머 리버브. 옥타브 업 쉬머 효과. 앰비언트 패드에 최적",
        "Ganymede": "큰 공간 + 모듈레이션. 우주적인 앰비언트",
        "Searchlights": "서치라이트 리버브. 독특한 캐릭터",
        "Plateaux": "플레이트 + 쉬머. Strymon BigSky Plate 느낌",
    }
    return notes.get(model, "리버브 효과")


def _get_reverb_extra_params(model: str) -> Dict[str, Any]:
    """리버브 모델별 추가 파라미터"""
    extras = {
        "Room": {"low_cut": 100, "high_cut": 6000},
        "Hall": {"low_cut": 80, "high_cut": 8000, "modulation": 20},
        "Plate": {"low_cut": 100, "high_cut": 7000, "modulation": 15},
        "Glitz": {"shimmer": 50, "pitch": "+1 Oct", "low_cut": 150},
        "Ganymede": {"shimmer": 30, "modulation": 40, "low_cut": 120},
        "Plateaux": {"shimmer": 40, "modulation": 25, "low_cut": 130},
    }
    return extras.get(model, {"low_cut": 100, "high_cut": 8000})


def _note_value_to_ms(note_value: str, bpm: float) -> float:
    """노트 값을 밀리초로 변환"""
    if bpm <= 0:
        bpm = 120

    quarter_ms = 60000 / bpm

    conversions = {
        "1/4": quarter_ms,
        "1/4 Dot": quarter_ms * 1.5,
        "1/8": quarter_ms / 2,
        "1/8 Dot": quarter_ms * 0.75,
        "1/16": quarter_ms / 4,
        "1/16 Dot": quarter_ms * 0.375,
    }

    return conversions.get(note_value, quarter_ms * 0.75)


def _generate_snapshots_for_chain(settings: AudioDrivenToneSettings) -> List[SnapshotConfig]:
    """체인용 스냅샷 생성"""
    return [
        SnapshotConfig(
            name="Clean",
            description="클린 톤 - 드라이브 Off, 앰프 게인 낮음",
            block_states={settings.drive_model: False, settings.comp_model: True},
            parameter_overrides={
                "Amp": {"drive": max(2.0, settings.amp_drive - 2.0)},
                settings.delay_model: {"mix": max(15, settings.delay_mix - 10)},
            },
        ),
        SnapshotConfig(
            name="Rhythm",
            description="리듬 크런치 - 메인 톤",
            block_states={settings.drive_model: settings.drive_on, settings.comp_model: True},
            parameter_overrides={},
        ),
        SnapshotConfig(
            name="Lead",
            description="리드/솔로 - 드라이브 부스트, 딜레이 더 많이",
            block_states={settings.drive_model: True, settings.comp_model: True},
            parameter_overrides={
                settings.drive_model: {"gain": min(8.0, settings.drive_gain + 1.5), "level": 7.0},
                settings.delay_model: {"mix": min(40, settings.delay_mix + 10)},
            },
        ),
        SnapshotConfig(
            name="Ambient",
            description="앰비언트 - 클린 + 공간감 최대",
            block_states={settings.drive_model: False, settings.comp_model: True},
            parameter_overrides={
                "Amp": {"drive": 2.5},
                settings.delay_model: {"mix": min(50, settings.delay_mix + 20), "feedback": min(55, settings.delay_feedback + 15)},
                settings.reverb_model: {"mix": min(60, settings.reverb_mix + 25)},
            },
        ),
    ]


# ============================================================
# 리포트 생성
# ============================================================

def format_pod_go_chain_report(
    chain: PodGoChain,
    settings: AudioDrivenToneSettings,
    title: str = "POD Go 이펙트 체인 설정",
) -> str:
    """POD Go 체인을 마크다운 리포트로 포맷"""

    lines = []
    lines.append(f"# 🎸 {title}\n")

    # 소스 정보
    if settings.artist_hint:
        lines.append(f"**레퍼런스 아티스트**: {settings.artist_hint}")
    if settings.style_hint:
        lines.append(f"**스타일**: {settings.style_hint.value}")
    lines.append(f"**신뢰도**: {settings.confidence.value}")
    lines.append("")

    # === 시그널 체인 개요 ===
    lines.append("## 📊 시그널 체인 개요")
    lines.append("")
    lines.append("```")
    chain_str = " → ".join([
        f"{b.model}" + (" (OFF)" if b.bypass else "")
        for b in chain.blocks
    ])
    lines.append(chain_str)
    lines.append("```")
    lines.append("")

    # === 글로벌 세팅 ===
    lines.append("## ⚙️ 글로벌 설정")
    lines.append(f"- **Tempo**: {chain.global_settings['tempo']} BPM")
    lines.append("")

    # === 입력 설정 ===
    lines.append("## 🔌 입력 설정")
    for key, value in chain.input_settings.items():
        lines.append(f"- **{key.replace('_', ' ').title()}**: {value}")
    lines.append("")

    # === 각 블록 상세 ===
    lines.append("---")
    lines.append("## 🎛️ 이펙트 체인 상세 설정\n")

    for i, block in enumerate(chain.blocks, 1):
        status = "🟢 ON" if not block.bypass else "⚫ OFF"
        lines.append(f"### {i}. {block.slot}: {block.block_type.upper()} {status}")
        lines.append(f"**모델**: `{block.model}`")
        lines.append("")

        if block.notes:
            lines.append(f"> 💡 {block.notes}")
            lines.append("")

        lines.append("| 파라미터 | 값 |")
        lines.append("|---------|-----|")

        for param, value in block.parameters.items():
            # 값 포맷팅
            if isinstance(value, bool):
                display_value = "On" if value else "Off"
            elif isinstance(value, float):
                display_value = f"{value:.1f}"
            else:
                display_value = str(value)

            lines.append(f"| {param.replace('_', ' ').title()} | {display_value} |")

        lines.append("")

    # === 스냅샷 설정 ===
    lines.append("---")
    lines.append("## 📸 스냅샷 설정\n")

    for i, snapshot in enumerate(chain.snapshots, 1):
        lines.append(f"### Snapshot {i}: {snapshot.name}")
        lines.append(f"*{snapshot.description}*")
        lines.append("")

        if snapshot.block_states:
            lines.append("**블록 상태:**")
            for block_name, state in snapshot.block_states.items():
                status = "🟢 ON" if state else "⚫ OFF"
                lines.append(f"- {block_name}: {status}")
            lines.append("")

        if snapshot.parameter_overrides:
            lines.append("**파라미터 변경:**")
            for block_name, params in snapshot.parameter_overrides.items():
                for param, value in params.items():
                    if isinstance(value, float):
                        lines.append(f"- {block_name} → {param}: {value:.1f}")
                    else:
                        lines.append(f"- {block_name} → {param}: {value}")
            lines.append("")

    # === 익스프레션 페달 ===
    lines.append("---")
    lines.append("## 🦶 익스프레션 페달 할당\n")

    for assignment in chain.expression_pedal_assignments:
        lines.append(f"- **{assignment['pedal']}**: {assignment['target']} ({assignment['min']}~{assignment['max']})")

    lines.append("")

    # === 출력 설정 ===
    lines.append("---")
    lines.append("## 🔊 출력 설정")
    for key, value in chain.output_settings.items():
        lines.append(f"- **{key.replace('_', ' ').title()}**: {value}")
    lines.append("")

    # === 팁 ===
    lines.append("---")
    lines.append("## 💡 설정 팁\n")
    lines.append("1. **블록 구성**: POD Go는 최대 4개 이펙트 + Amp + Cab (6블록). 이 세팅은 하드웨어 제한에 맞춤")
    lines.append("2. **볼륨 페달**: EXP1에 메인 볼륨 할당 (별도 블록 불필요)")
    lines.append("3. **모듈레이션**: 블록 여유가 있으면 코러스/트레몰로 추가 가능 (Comp 대체)")
    lines.append("4. **픽업 선택**: 싱글코일 기타는 2단 또는 4단 포지션 권장")
    lines.append("5. **기타 볼륨**: 7-8로 시작, 클린은 더 낮게")
    lines.append("6. **스냅샷 활용**: 곡 섹션별로 스냅샷 전환 연습")
    lines.append("7. **템포 탭**: 곡에 맞춰 TAP 버튼으로 템포 맞추기")
    lines.append("")

    return "\n".join(lines)


# ============================================================
# 편의 함수
# ============================================================

def generate_full_report(
    settings: AudioDrivenToneSettings,
    bpm: float = 120.0,
    title: str = "POD Go 이펙트 체인 설정",
    audio_analysis: Optional[ToneCharacteristics] = None,
) -> str:
    """
    AudioDrivenToneSettings에서 전체 POD Go 리포트 생성

    Args:
        settings: 오디오 분석 기반 세팅
        bpm: BPM
        title: 리포트 제목
        audio_analysis: 오디오 분석 결과 (EQ 파라미터 생성에 사용)

    Returns:
        마크다운 형식 리포트
    """
    chain = create_pod_go_chain(settings, bpm=bpm, audio_analysis=audio_analysis)
    return format_pod_go_chain_report(chain, settings, title)


# ============================================================
# 테스트
# ============================================================

if __name__ == "__main__":
    # 테스트용 샘플 세팅
    from .tone_templates import ConfidenceLevel, WorshipStyle

    test_settings = AudioDrivenToneSettings(
        amp_model="Litigator",
        amp_drive=4.5,
        amp_bass=5.0,
        amp_mid=6.5,
        amp_treble=5.5,
        amp_presence=5.0,
        amp_ch_vol=8.0,
        cab_model="1x12 US Deluxe",
        cab_mic="121 Ribbon",
        cab_distance=2.5,
        cab_high_cut=6.0,
        cab_low_cut=80,
        drive_model="Minotaur",
        drive_gain=3.5,
        drive_tone=5.0,
        drive_level=6.0,
        drive_on=True,
        delay_model="Simple Delay",
        delay_time="1/8 Dot",
        delay_feedback=35,
        delay_mix=25,
        delay_on=True,
        reverb_model="Hall",
        reverb_decay=2.5,
        reverb_mix=30,
        reverb_on=True,
        comp_model="Kinky Comp",
        comp_sensitivity=4.5,
        comp_level=5.0,
        comp_on=True,
        confidence=ConfidenceLevel.HIGH,
        source="테스트",
        artist_hint="Hillsong",
        style_hint=WorshipStyle.MODERN_WORSHIP,
    )

    report = generate_full_report(test_settings, bpm=125)
    print(report)
