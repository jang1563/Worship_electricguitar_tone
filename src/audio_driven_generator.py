"""
오디오 기반 동적 톤 생성기

오디오 분석 결과를 PRIMARY 소스로 사용하여 톤 세팅 생성
아티스트 스타일은 참고용 힌트로만 활용
"""

import copy
import logging
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any
from enum import Enum

from .audio_analyzer import (
    ToneCharacteristics,
    GainLevel,
    AmpCharacter,
    EffectType,
    TransientAnalysis,
)
from .tone_templates import (
    GuitarType,
    WorshipStyle,
    ToneTemplate,
    EffectBlock,
    SnapshotConfig,
    RecommendedSetting,
    ConfidenceLevel,
)

logger = logging.getLogger(__name__)


# === 오디오 특성 → POD Go 세팅 매핑 ===

# 앰프 캐릭터별 POD Go 앰프 모델
AMP_CHARACTER_TO_MODELS = {
    AmpCharacter.FENDER_LIKE: [
        "US Double Nrm",      # Fender Twin
        "US Deluxe Nrm",      # Fender Deluxe
        "US Princess",        # Fender Princeton
        "Litigator",          # Dumble 계열 (Fender 기반)
    ],
    AmpCharacter.VOX_LIKE: [
        "Matchstick Ch1",     # Matchless DC30
        "Matchstick Ch2",     # Matchless DC30 Ch2
        "A30 Fawn Nrm",       # Vox AC30
        "A30 Fawn Brt",       # Vox AC30 Bright
    ],
    AmpCharacter.MARSHALL_LIKE: [
        "Brit Plexi Nrm",     # Marshall Plexi
        "Brit Plexi Brt",     # Marshall Plexi Bright
        "Placater Clean",     # Friedman BE
        "Placater Dirty",     # Friedman BE Dirty
    ],
    AmpCharacter.MESA_LIKE: [
        "Cali Texas Ch1",     # Mesa Lone Star
        "Cali Texas Ch2",     # Mesa Lone Star Ch2
        "Cali Rectifire",     # Mesa Rectifier
    ],
    AmpCharacter.BOUTIQUE: [
        "Litigator",          # Dumble
        "Grammatico Nrm",     # Grammatico LaGrange
        "Derailed Ingrid",    # Trainwreck
    ],
}

# 앰프 캐릭터별 캐비닛 매핑
AMP_CHARACTER_TO_CABS = {
    AmpCharacter.FENDER_LIKE: [
        "1x12 US Deluxe",
        "2x12 Double C12N",
        "1x12 Field Coil",
    ],
    AmpCharacter.VOX_LIKE: [
        "2x12 Silver Bell",
        "2x12 Blue Bell",
        "1x12 Blue Bell",
    ],
    AmpCharacter.MARSHALL_LIKE: [
        "4x12 Greenback 25",
        "4x12 Blackback 30",
        "4x12 1960 T75",
    ],
    AmpCharacter.MESA_LIKE: [
        "4x12 Cali V30",
        "2x12 Interstate",
    ],
    AmpCharacter.BOUTIQUE: [
        "1x12 US Deluxe",
        "2x12 Mail C12Q",
        "1x12 Celest 12H",
    ],
}

# 게인 레벨별 드라이브 값
GAIN_LEVEL_TO_DRIVE = {
    GainLevel.CLEAN: 2.0,
    GainLevel.EDGE_OF_BREAKUP: 3.5,
    GainLevel.CRUNCH: 4.5,
    GainLevel.OVERDRIVE: 5.5,
    GainLevel.HIGH_GAIN: 7.0,
}

# 게인 레벨별 드라이브 페달 게인
GAIN_LEVEL_TO_PEDAL_GAIN = {
    GainLevel.CLEAN: 1.0,
    GainLevel.EDGE_OF_BREAKUP: 2.0,
    GainLevel.CRUNCH: 3.5,
    GainLevel.OVERDRIVE: 5.0,
    GainLevel.HIGH_GAIN: 7.0,
}


@dataclass
class AudioDrivenToneSettings:
    """오디오 분석 기반 동적 톤 세팅"""

    # 앰프 세팅
    amp_model: str
    amp_drive: float
    amp_bass: float
    amp_mid: float
    amp_treble: float
    amp_presence: float
    amp_ch_vol: float

    # 캐비닛 세팅
    cab_model: str
    cab_mic: str
    cab_distance: float
    cab_high_cut: float
    cab_low_cut: float

    # 드라이브 페달 세팅
    drive_model: str
    drive_gain: float
    drive_tone: float
    drive_level: float
    drive_on: bool

    # 딜레이 세팅
    delay_model: str
    delay_time: str
    delay_feedback: float
    delay_mix: float
    delay_on: bool

    # 리버브 세팅
    reverb_model: str
    reverb_decay: float
    reverb_mix: float
    reverb_on: bool

    # 컴프레서 세팅
    comp_model: str
    comp_sensitivity: float
    comp_level: float
    comp_attack: float  # NEW: 컴프레서 어택 (트랜지언트 기반)
    comp_on: bool

    # 앰프 어드밴스드 세팅 (트랜지언트 기반) - NEW
    amp_sag: float = 5.0
    amp_bias: float = 6.0
    amp_bias_x: float = 5.0

    # 트랜지언트 스타일 (NEW)
    transient_style: str = "normal"  # "ambient", "percussive", "normal"

    # 메타데이터
    confidence: ConfidenceLevel = ConfidenceLevel.HIGH
    source: str = "오디오 분석"

    # 참고 정보 (아티스트 힌트)
    artist_hint: Optional[str] = None
    style_hint: Optional[WorshipStyle] = None


def _compute_channel_volume(dynamics, gain_level: GainLevel) -> float:
    """
    채널 볼륨을 다이내믹스 분석에서 도출

    하이게인 세팅은 출력이 크므로 ch_vol을 낮추고,
    클린 세팅은 헤드룸이 필요하므로 올림.
    """
    # 기본: 게인 레벨 역비례 (클린=높음, 하이게인=낮음)
    base_vol = {
        GainLevel.CLEAN: 8.5,
        GainLevel.EDGE_OF_BREAKUP: 8.0,
        GainLevel.CRUNCH: 7.5,
        GainLevel.OVERDRIVE: 7.0,
        GainLevel.HIGH_GAIN: 6.5,
    }.get(gain_level, 7.5)

    # 다이내믹 레인지가 넓으면 볼륨 약간 올림 (헤드룸 확보)
    if dynamics.dynamic_range_db > 20:
        base_vol = min(9.0, base_vol + 0.5)
    elif dynamics.dynamic_range_db < 10:
        base_vol = max(6.0, base_vol - 0.5)

    return round(base_vol, 1)


def generate_settings_from_audio(
    audio_analysis: ToneCharacteristics,
    guitar_type: GuitarType = GuitarType.SSS,
    artist_hint: Optional[str] = None,
    style_hint: Optional[WorshipStyle] = None,
) -> AudioDrivenToneSettings:
    """
    오디오 분석 결과에서 POD Go 세팅 생성

    Args:
        audio_analysis: 오디오 분석 결과
        guitar_type: 기타 타입 (보정용)
        artist_hint: 아티스트 힌트 (참고용)
        style_hint: 스타일 힌트 (참고용)

    Returns:
        AudioDrivenToneSettings
    """

    spectral = audio_analysis.spectral
    dynamics = audio_analysis.dynamics
    temporal = audio_analysis.temporal
    amp_char = audio_analysis.amp_character
    gain_level = dynamics.estimated_gain_level

    # === 앰프 선택 ===
    amp_models = AMP_CHARACTER_TO_MODELS.get(amp_char, AMP_CHARACTER_TO_MODELS[AmpCharacter.FENDER_LIKE])
    amp_model = amp_models[0]  # 1순위

    # 캐비닛 선택
    cab_models = AMP_CHARACTER_TO_CABS.get(amp_char, AMP_CHARACTER_TO_CABS[AmpCharacter.FENDER_LIKE])
    cab_model = cab_models[0]

    # === 앰프 EQ 계산 (스펙트럼 분석 기반) ===

    # 베이스: 저음 비율 기반 (너무 많으면 줄이고, 적으면 올림)
    bass_ratio = spectral.bass_ratio
    if bass_ratio > 0.3:
        amp_bass = 4.0  # 저음 과다 → 줄임
    elif bass_ratio < 0.15:
        amp_bass = 6.5  # 저음 부족 → 올림
    else:
        amp_bass = 5.0

    # 미드: 미드 비율 기반
    mid_ratio = spectral.mid_ratio + spectral.low_mid_ratio
    if mid_ratio > 0.35:
        amp_mid = 5.5
    elif mid_ratio < 0.2:
        amp_mid = 7.5  # 미드 부스트 필요
    else:
        amp_mid = 6.5

    # 트레블: 스펙트럼 센트로이드 기반
    centroid = spectral.spectral_centroid
    if centroid > 2500:  # 밝은 톤
        amp_treble = 4.5
    elif centroid < 1500:  # 어두운 톤
        amp_treble = 6.5
    else:
        amp_treble = 5.5

    # 프레즌스: 하이미드 기반
    if spectral.high_mid_ratio > 0.2:
        amp_presence = 4.0
    else:
        amp_presence = 5.5

    # 드라이브: 게인 레벨 기반
    amp_drive = GAIN_LEVEL_TO_DRIVE[gain_level]

    # === 기타 타입 보정 ===
    if guitar_type == GuitarType.HH:
        # 험버커: 저음/미드 줄임, 고음 올림
        amp_bass = max(3.5, amp_bass - 1.0)
        amp_mid = max(5.0, amp_mid - 0.5)
        amp_treble = min(7.5, amp_treble + 0.5)
    elif guitar_type == GuitarType.P90:
        # P90: 미드 살짝 줄임
        amp_mid = max(5.5, amp_mid - 0.5)

    # === 캐비닛 세팅 (스펙트럼 + 기타 타입 기반) ===
    # 캐비닛 마이크: 밝은 톤이면 리본(고음 억제), 어두우면 다이내믹(어택 강조)
    if guitar_type == GuitarType.HH:
        cab_mic = "57 Dynamic"  # 험버커: 어택 보강
    elif centroid > 2200:
        cab_mic = "121 Ribbon"  # 밝은 톤: 고음 부드럽게
    elif centroid < 1500:
        cab_mic = "57 Dynamic"  # 어두운 톤: 프레즌스 보강
    else:
        cab_mic = "121 Ribbon"  # 중간: 자연스러운 톤

    # 마이크 거리: 밝으면 멀리, 어두우면 가까이
    cab_distance = 1.5 + (centroid - 1000) / 2000 * 3.0
    cab_distance = max(1.0, min(4.0, cab_distance))

    cab_high_cut = 5.0 + (3000 - centroid) / 1000 * 2.0  # 밝을수록 하이컷 낮춤
    cab_high_cut = max(4.0, min(10.0, cab_high_cut))

    cab_low_cut = 80 if spectral.bass_ratio < 0.25 else 100  # 저음 많으면 하이패스 올림

    # === 드라이브 페달 (게인 레벨 + 다이내믹 기반) ===
    drive_on = gain_level not in [GainLevel.CLEAN]
    drive_gain = GAIN_LEVEL_TO_PEDAL_GAIN[gain_level]

    # 드라이브 모델: 게인 레벨 + 스펙트럼 특성 기반
    if gain_level in [GainLevel.HIGH_GAIN, GainLevel.OVERDRIVE]:
        drive_model = "Minotaur"  # 클론 센타우르 (스무스 오버드라이브)
    elif spectral.mid_ratio > 0.30:
        drive_model = "Scream 808"  # 미드가 풍부하면 808 (미드 부스트)
    else:
        drive_model = "Teemah!"  # 트랜스페런트 오버드라이브

    # 드라이브 톤: 스펙트럼 밸런스 기반 (기존 하드코딩 5.0 대신)
    drive_tone = 5.0 + (centroid - 2000) / 1000 * 2.0  # 밝으면 톤 올림
    drive_tone = max(3.0, min(7.5, drive_tone))

    # 드라이브 레벨: 컴프레션 정도 기반 (기존 하드코딩 6.0 대신)
    drive_level = 5.0 + (1.0 - dynamics.estimated_compression) * 2.0
    drive_level = max(4.5, min(7.5, drive_level))

    # === 딜레이 세팅 (실제 감지 결과 기반) ===
    delay_on = temporal.delay_detected or temporal.reverb_level > 0.2

    if temporal.delay_detected and temporal.delay_time_ms:
        delay_time_ms = temporal.delay_time_ms
        # BPM 기반 딜레이 타임 추론
        if temporal.bpm > 0:
            quarter_note_ms = 60000 / temporal.bpm
            dotted_8th_ms = quarter_note_ms * 0.75

            if abs(delay_time_ms - dotted_8th_ms) < 50:
                delay_time = "1/8 Dot"
            elif abs(delay_time_ms - quarter_note_ms) < 50:
                delay_time = "1/4"
            elif abs(delay_time_ms - quarter_note_ms / 2) < 30:
                delay_time = "1/8"
            else:
                delay_time = "1/8 Dot"
        else:
            delay_time = "1/8 Dot"

        delay_feedback = min(50, (temporal.delay_feedback or 0.3) * 100)
    else:
        delay_time = "1/8 Dot"
        delay_feedback = 35

    # 딜레이 믹스: 감지되면 분석값 기반, 아니면 에너지 레벨 역비례
    if delay_on and temporal.delay_detected:
        delay_mix = min(40, max(15, (temporal.delay_feedback or 0.3) * 80))
    elif delay_on:
        delay_mix = 20
    else:
        delay_mix = 0

    # 딜레이 모델: 리버브 타임 기반 (긴 리버브 = 앰비언트 성향 = 테이프 딜레이)
    if temporal.reverb_time > 3.0:
        delay_model = "Transistor Tape"  # 앰비언트 성향
    else:
        delay_model = "Simple Delay"  # 깔끔한 디지털

    # === 리버브 세팅 (실제 감지 결과 기반) ===
    reverb_on = temporal.reverb_time > 0 or temporal.reverb_level > 0.1

    if temporal.reverb_time > 4.0:
        reverb_model = "Glitz"
        reverb_decay = min(8.0, temporal.reverb_time)
        reverb_mix = min(50, temporal.reverb_level * 100)
    elif temporal.reverb_time > 2.0:
        reverb_model = "Hall"
        reverb_decay = temporal.reverb_time
        reverb_mix = min(40, temporal.reverb_level * 80)
    elif temporal.reverb_time > 0:
        reverb_model = "Room"
        reverb_decay = max(1.5, temporal.reverb_time)
        reverb_mix = min(30, temporal.reverb_level * 60)
    else:
        # 리버브 분석 실패 — 최소 리버브 적용
        reverb_model = "Hall"
        reverb_decay = 2.5
        reverb_mix = 20

    # === 컴프레서 세팅 (다이내믹 분석 기반) ===
    comp_on = dynamics.estimated_compression > 0.3 or dynamics.dynamic_range_db < 15
    comp_sensitivity = 3.0 + (dynamics.estimated_compression * 4)  # 3-7
    comp_level = 5.0
    comp_attack = 5.0  # 기본값 (트랜지언트 분석에서 오버라이드됨)

    # 컴프레서 모델: 다이내믹 레인지 기반
    if dynamics.dynamic_range_db > 20:
        comp_model = "Kinky Comp"  # 넓은 다이내믹 → 부드러운 Ross 컴프
    elif dynamics.estimated_compression > 0.5:
        comp_model = "Deluxe Comp"  # 높은 컴프레션 → 정확한 스튜디오 컴프
    else:
        comp_model = "Kinky Comp"

    # === 트랜지언트 기반 세팅 (NEW) ===
    transient = audio_analysis.transient
    amp_sag = 5.0
    amp_bias = 6.0
    amp_bias_x = 5.0
    transient_style = "normal"

    if transient:
        # 트랜지언트 분석 결과 사용
        amp_sag = transient.suggested_sag
        amp_bias = transient.suggested_bias
        comp_attack = transient.suggested_comp_attack

        # 트랜지언트 스타일 결정
        if transient.ambient_score > 0.5:
            transient_style = "ambient"
            # 앰비언트: 더 따뜻하고 부드러운 세팅
            amp_bias_x = 6.0
            comp_sensitivity = max(2.0, comp_sensitivity - 1.0)  # 컴프 약하게
        elif transient.attack_sharpness > 0.7 and transient.percussiveness > 0.4:
            transient_style = "percussive"
            # 타악적: 타이트하고 반응 빠른 세팅
            amp_bias_x = 4.5
            comp_sensitivity = min(7.0, comp_sensitivity + 1.0)  # 컴프 강하게
        else:
            transient_style = "normal"
            amp_bias_x = 5.0

        logger.info(f"Transient style: {transient_style}, Sag: {amp_sag:.1f}, Bias: {amp_bias:.1f}")

    return AudioDrivenToneSettings(
        # 앰프
        amp_model=amp_model,
        amp_drive=amp_drive,
        amp_bass=amp_bass,
        amp_mid=amp_mid,
        amp_treble=amp_treble,
        amp_presence=amp_presence,
        amp_ch_vol=_compute_channel_volume(dynamics, gain_level),

        # 캐비닛
        cab_model=cab_model,
        cab_mic=cab_mic,
        cab_distance=cab_distance,
        cab_high_cut=cab_high_cut,
        cab_low_cut=cab_low_cut,

        # 드라이브
        drive_model=drive_model,
        drive_gain=drive_gain,
        drive_tone=drive_tone,
        drive_level=drive_level,
        drive_on=drive_on,

        # 딜레이
        delay_model=delay_model,
        delay_time=delay_time,
        delay_feedback=delay_feedback,
        delay_mix=delay_mix,
        delay_on=delay_on,

        # 리버브
        reverb_model=reverb_model,
        reverb_decay=reverb_decay,
        reverb_mix=reverb_mix,
        reverb_on=reverb_on,

        # 컴프레서
        comp_model=comp_model,
        comp_sensitivity=comp_sensitivity,
        comp_level=comp_level,
        comp_attack=comp_attack,  # NEW
        comp_on=comp_on,

        # 앰프 어드밴스드 (트랜지언트 기반) - NEW
        amp_sag=amp_sag,
        amp_bias=amp_bias,
        amp_bias_x=amp_bias_x,

        # 트랜지언트 스타일 - NEW
        transient_style=transient_style,

        # 메타
        confidence=ConfidenceLevel.HIGH,
        source="오디오 분석",
        artist_hint=artist_hint,
        style_hint=style_hint,
    )


def audio_settings_to_template(
    settings: AudioDrivenToneSettings,
    audio_analysis: ToneCharacteristics,
) -> ToneTemplate:
    """
    AudioDrivenToneSettings를 ToneTemplate으로 변환
    """

    signal_chain = [
        # 컴프레서
        EffectBlock(
            block_type="dynamics",
            model=RecommendedSetting(
                settings.comp_model,
                settings.confidence,
                settings.source,
            ),
            settings={
                "sensitivity": RecommendedSetting(settings.comp_sensitivity),
                "level": RecommendedSetting(settings.comp_level),
            },
            on_by_default=settings.comp_on,
        ),

        # 드라이브
        EffectBlock(
            block_type="distortion",
            model=RecommendedSetting(
                settings.drive_model,
                settings.confidence,
                settings.source,
            ),
            settings={
                "gain": RecommendedSetting(settings.drive_gain),
                "tone": RecommendedSetting(settings.drive_tone),
                "level": RecommendedSetting(settings.drive_level),
            },
            on_by_default=settings.drive_on,
        ),

        # 앰프
        EffectBlock(
            block_type="amp",
            model=RecommendedSetting(
                settings.amp_model,
                settings.confidence,
                settings.source,
                f"감지: {audio_analysis.amp_character.value}",
            ),
            settings={
                "drive": RecommendedSetting(settings.amp_drive),
                "bass": RecommendedSetting(settings.amp_bass),
                "mid": RecommendedSetting(settings.amp_mid),
                "treble": RecommendedSetting(settings.amp_treble),
                "presence": RecommendedSetting(settings.amp_presence),
                "ch_vol": RecommendedSetting(settings.amp_ch_vol),
            },
        ),

        # 캐비닛
        EffectBlock(
            block_type="cab",
            model=RecommendedSetting(
                settings.cab_model,
                settings.confidence,
                settings.source,
            ),
            settings={
                "mic": RecommendedSetting(settings.cab_mic),
                "distance": RecommendedSetting(settings.cab_distance, note="인치"),
                "high_cut": RecommendedSetting(settings.cab_high_cut, note="kHz"),
            },
            advanced_settings={
                "low_cut": RecommendedSetting(settings.cab_low_cut, note="Hz"),
            },
        ),

        # 딜레이
        EffectBlock(
            block_type="delay",
            model=RecommendedSetting(
                settings.delay_model,
                settings.confidence,
                settings.source,
            ),
            settings={
                "time": RecommendedSetting(settings.delay_time),
                "feedback": RecommendedSetting(settings.delay_feedback, note="%"),
                "mix": RecommendedSetting(settings.delay_mix, note="%"),
            },
            on_by_default=settings.delay_on,
        ),

        # 리버브
        EffectBlock(
            block_type="reverb",
            model=RecommendedSetting(
                settings.reverb_model,
                settings.confidence,
                settings.source,
            ),
            settings={
                "decay": RecommendedSetting(settings.reverb_decay, note="초"),
                "mix": RecommendedSetting(settings.reverb_mix, note="%"),
            },
            on_by_default=settings.reverb_on,
        ),
    ]

    # 게인 레벨 기반 스냅샷 생성
    gain_level = audio_analysis.dynamics.estimated_gain_level

    snapshots = _generate_dynamic_snapshots(settings, gain_level)

    # 스타일 이름 결정
    style_name = "오디오 분석 기반"
    if settings.style_hint:
        style_name = f"{settings.style_hint.value} (오디오 분석)"

    return ToneTemplate(
        name=style_name,
        style=settings.style_hint or WorshipStyle.MODERN_WORSHIP,
        description=f"오디오 분석 기반 동적 생성 ({audio_analysis.amp_character.value} 캐릭터)",
        signal_chain=signal_chain,
        snapshots=snapshots,
        recommended_pickup="2단 또는 4단",
        recommended_tone_knob="7",
        reference_songs=[],
        reference_artists=[settings.artist_hint] if settings.artist_hint else [],
    )


def _generate_dynamic_snapshots(
    settings: AudioDrivenToneSettings,
    gain_level: GainLevel,
) -> List[SnapshotConfig]:
    """게인 레벨에 맞는 동적 스냅샷 생성"""

    snapshots = []

    # Snapshot 1: Clean (항상)
    snapshots.append(SnapshotConfig(
        name="Clean",
        description="클린 톤",
        block_states={settings.drive_model: False},
        parameter_overrides={
            "Amp": {"drive": max(2.0, settings.amp_drive - 2.0)},
        },
    ))

    # Snapshot 2: Rhythm (메인 톤 - 게인 레벨에 따라 설명 변경)
    rhythm_desc = {
        GainLevel.CLEAN: "따뜻한 클린 리듬",
        GainLevel.EDGE_OF_BREAKUP: "브레이크업 직전 리듬",
    }.get(gain_level, "크런치 리듬")

    rhythm_gain = 1.5 if gain_level == GainLevel.CLEAN else settings.drive_gain

    snapshots.append(SnapshotConfig(
        name="Rhythm",
        description=rhythm_desc,
        block_states={settings.drive_model: True},
        parameter_overrides={
            settings.drive_model: {"gain": rhythm_gain},
        },
    ))

    # Snapshot 3: 부스트/솔로
    snapshots.append(SnapshotConfig(
        name="Lead",
        description="리드/솔로",
        block_states={settings.drive_model: True},
        parameter_overrides={
            settings.drive_model: {"gain": min(8.0, settings.drive_gain + 2.0), "level": 7.0},
            "Delay": {"mix": settings.delay_mix + 10},
        },
    ))

    # Snapshot 4: 앰비언트 (딜레이/리버브 강조)
    snapshots.append(SnapshotConfig(
        name="Ambient",
        description="공간감 강조",
        block_states={settings.drive_model: False},
        parameter_overrides={
            "Delay": {"mix": min(50, settings.delay_mix + 20), "feedback": min(60, settings.delay_feedback + 15)},
            "Reverb": {"mix": min(60, settings.reverb_mix + 20)},
        },
    ))

    return snapshots


# === 편의 함수 ===

def analyze_and_generate(
    audio_analysis: ToneCharacteristics,
    guitar_type: GuitarType = GuitarType.SSS,
    artist_hint: Optional[str] = None,
    style_hint: Optional[WorshipStyle] = None,
) -> ToneTemplate:
    """
    오디오 분석 결과에서 바로 ToneTemplate 생성
    """
    settings = generate_settings_from_audio(
        audio_analysis=audio_analysis,
        guitar_type=guitar_type,
        artist_hint=artist_hint,
        style_hint=style_hint,
    )

    return audio_settings_to_template(settings, audio_analysis)
