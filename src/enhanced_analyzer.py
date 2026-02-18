"""
Enhanced Tone Analyzer - 통합 분석 시스템

YouTube 전체 오디오 분석 + 구간별 톤 변화 감지 + LLM 추천 통합
"""

import os
import logging
import tempfile
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Tuple

logger = logging.getLogger(__name__)

# 모듈 임포트
try:
    from .section_detector import SectionDetector, SectionAnalysisResult, MusicSection, SectionType
    SECTION_DETECTOR_AVAILABLE = True
except ImportError:
    SECTION_DETECTOR_AVAILABLE = False
    SectionDetector = None

try:
    from .audio_analyzer import AudioAnalyzer, ToneCharacteristics
    AUDIO_ANALYZER_AVAILABLE = True
except ImportError:
    AUDIO_ANALYZER_AVAILABLE = False
    AudioAnalyzer = None

try:
    from .llm_recommender import (
        ToneRecommender, LLMConfig, LLMProvider,
        FullToneRecommendation, get_available_providers
    )
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    ToneRecommender = None

from .tone_templates import (
    ToneTemplate, WorshipStyle, GuitarType,
    get_template_for_style, apply_guitar_corrections,
    apply_audio_analysis_to_template, detect_style_from_artist,
    EffectBlock, RecommendedSetting, SnapshotConfig,
)
from .description_parser import ConfidenceLevel

try:
    from .confidence_scorer import calculate_confidence, ConfidenceBreakdown
    CONFIDENCE_SCORER_AVAILABLE = True
except ImportError:
    CONFIDENCE_SCORER_AVAILABLE = False
    ConfidenceBreakdown = None

try:
    from .demucs_separator import GuitarSeparator, SeparationResult
    DEMUCS_SEPARATOR_AVAILABLE = True
except ImportError:
    DEMUCS_SEPARATOR_AVAILABLE = False
    GuitarSeparator = None


@dataclass
class SectionToneProfile:
    """구간별 톤 프로파일"""
    section: MusicSection
    tone_analysis: Optional[ToneCharacteristics] = None

    # 추천 스냅샷 세팅
    snapshot_number: int = 1
    snapshot_name: str = ""

    # 앰프/이펙트 추천
    amp_model: str = ""
    amp_settings: Dict[str, float] = field(default_factory=dict)
    effects: List[Dict[str, Any]] = field(default_factory=list)

    # 기타 물리 세팅
    pickup_position: str = ""
    tone_knob: str = ""
    volume_knob: str = ""

    # 연주 팁
    playing_tips: List[str] = field(default_factory=list)


@dataclass
class EnhancedAnalysisResult:
    """전체 분석 결과"""
    # 기본 정보
    youtube_url: str
    video_title: str = ""
    channel_name: str = ""

    # 기타 정보
    guitar_model: str = ""
    guitar_type: GuitarType = GuitarType.SSS

    # 구간 분석
    section_analysis: Optional[SectionAnalysisResult] = None
    section_profiles: List[SectionToneProfile] = field(default_factory=list)

    # 전체 톤 분석
    overall_tone: Optional[ToneCharacteristics] = None
    detected_style: Optional[WorshipStyle] = None

    # 기본 템플릿 + 스냅샷 정의
    base_template: Optional[ToneTemplate] = None
    snapshot_templates: Dict[int, ToneTemplate] = field(default_factory=dict)

    # LLM 추천 (선택적)
    llm_recommendation: Optional[FullToneRecommendation] = None

    # 메시지
    info_messages: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    # 신뢰도 점수
    confidence_breakdown: Optional[ConfidenceBreakdown] = None

    # 오디오 파일 경로 (미리듣기용)
    audio_path: Optional[str] = None
    guitar_track_path: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "youtube_url": self.youtube_url,
            "video_title": self.video_title,
            "channel_name": self.channel_name,
            "guitar_model": self.guitar_model,
            "guitar_type": self.guitar_type.value,
            "section_analysis": self.section_analysis.to_dict() if self.section_analysis else None,
            "num_sections": len(self.section_profiles),
            "detected_style": self.detected_style.value if self.detected_style else None,
            "info": self.info_messages,
            "warnings": self.warnings,
            "confidence_breakdown": self.confidence_breakdown.to_dict() if self.confidence_breakdown else None,
        }


class EnhancedToneAnalyzer:
    """통합 톤 분석 시스템"""

    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        llm_api_key: Optional[str] = None,
        use_demucs: bool = True,
    ):
        """
        Args:
            llm_provider: LLM 프로바이더 (None이면 LLM 없이 분석)
            llm_api_key: LLM API 키 (None이면 환경변수에서 읽음)
            use_demucs: Demucs 기타 분리 사용 여부
        """
        self.section_detector = SectionDetector() if SECTION_DETECTOR_AVAILABLE else None
        self.audio_analyzer = AudioAnalyzer(use_essentia=False) if AUDIO_ANALYZER_AVAILABLE else None
        self.use_demucs = use_demucs
        self._demucs_actually_used = False  # 실제 Demucs 사용 여부 추적

        # Demucs 분리기
        self.guitar_separator = None
        if use_demucs and DEMUCS_SEPARATOR_AVAILABLE:
            self.guitar_separator = GuitarSeparator()

        self.llm_recommender = None
        if LLM_AVAILABLE and llm_provider:
            api_key = llm_api_key or self._get_api_key(llm_provider)
            if api_key:
                config = LLMConfig(provider=llm_provider, api_key=api_key)
                try:
                    self.llm_recommender = ToneRecommender(config)
                except Exception as e:
                    logger.warning(f"LLM 초기화 실패: {e}")

    def _get_api_key(self, provider: LLMProvider) -> Optional[str]:
        """환경변수에서 API 키 읽기"""
        key_map = {
            LLMProvider.CLAUDE: "ANTHROPIC_API_KEY",
            LLMProvider.OPENAI: "OPENAI_API_KEY",
            LLMProvider.GEMINI: "GOOGLE_API_KEY",
        }
        env_var = key_map.get(provider)
        return os.environ.get(env_var) if env_var else None

    def analyze(
        self,
        youtube_url: str,
        guitar_model: str,
        guitar_type: Optional[GuitarType] = None,
        video_title: str = "",
        channel_name: str = "",
        use_llm: bool = True,
        min_section_duration: float = 10.0,
    ) -> EnhancedAnalysisResult:
        """
        전체 분석 실행

        Args:
            youtube_url: YouTube URL
            guitar_model: 기타 모델명
            guitar_type: 기타 타입 (None이면 모델명에서 추론)
            video_title: 영상 제목 (메타데이터에서 가져온 경우)
            channel_name: 채널명
            use_llm: LLM 추천 사용 여부
            min_section_duration: 최소 구간 길이 (초)

        Returns:
            EnhancedAnalysisResult
        """
        # 기타 타입 추론
        if guitar_type is None:
            guitar_type = self._detect_guitar_type(guitar_model)

        result = EnhancedAnalysisResult(
            youtube_url=youtube_url,
            video_title=video_title,
            channel_name=channel_name,
            guitar_model=guitar_model,
            guitar_type=guitar_type,
        )

        # 오디오 다운로드
        audio_path = None
        output_dir = None

        try:
            output_dir = tempfile.mkdtemp(prefix="worship_tone_enhanced_")

            if self.audio_analyzer:
                logger.info("Downloading audio...")
                audio_path = self.audio_analyzer.download_audio(youtube_url, output_dir)
                result.info_messages.append("오디오 다운로드 완료")

                # Demucs 기타 분리 시도
                analysis_path = audio_path
                source_type = "full_mix"
                self._demucs_actually_used = False

                if self.guitar_separator and self.guitar_separator.is_available:
                    logger.info("Demucs 기타 분리 시도 중...")
                    sep_result = self.guitar_separator.separate(audio_path, output_dir)

                    if sep_result.is_separated:
                        analysis_path = sep_result.analysis_path
                        source_type = "guitar_isolated"
                        self._demucs_actually_used = True
                        result.info_messages.append(f"기타 트랙 분리 완료: {sep_result.message}")
                    else:
                        result.warnings.append(f"기타 분리 불가: {sep_result.message}. 풀 믹스로 분석합니다.")
                else:
                    result.info_messages.append("Demucs 미사용 — 풀 믹스 분석")

                # 1. 전체 오디오 분석
                logger.info("Analyzing overall tone...")
                result.overall_tone = self.audio_analyzer.analyze_full(
                    analysis_path, source_type=source_type
                )
                result.info_messages.append(
                    f"전체 톤 분석 완료: {result.overall_tone.amp_character.value} [{source_type}]"
                )

                # 2. 구간 감지
                if self.section_detector:
                    logger.info("Detecting sections...")
                    result.section_analysis = self.section_detector.detect_sections(
                        audio_path,
                        min_section_duration=min_section_duration
                    )
                    result.info_messages.append(
                        f"구간 감지 완료: {len(result.section_analysis.sections)}개 구간"
                    )

                    # 3. 각 구간 분석
                    logger.info("Analyzing each section...")
                    result.section_profiles = self._analyze_sections(
                        audio_path,
                        result.section_analysis,
                        result.overall_tone
                    )

            # 4. 스타일 감지 및 템플릿 생성
            style = detect_style_from_artist(channel_name)
            if not style:
                style = WorshipStyle.MODERN_WORSHIP
                result.warnings.append("아티스트를 인식할 수 없어 기본 스타일 적용")
            result.detected_style = style

            # 기본 템플릿 생성
            base_template = get_template_for_style(style)
            base_template = apply_guitar_corrections(base_template, guitar_type)

            # 오디오 분석 결과 적용
            if result.overall_tone and result.overall_tone.suggested_amp_models:
                base_template = apply_audio_analysis_to_template(
                    template=base_template,
                    suggested_amps=result.overall_tone.suggested_amp_models,
                    suggested_cabs=result.overall_tone.suggested_cab_models,
                    amp_character=result.overall_tone.amp_character.value,
                    gain_level=result.overall_tone.dynamics.estimated_gain_level.value,
                    eq_suggestions=result.overall_tone.spectral.eq_suggestion,
                )

            result.base_template = base_template

            # 5. 스냅샷별 템플릿 생성
            result.snapshot_templates = self._generate_snapshot_templates(
                base_template, result.section_profiles
            )

            # 6. LLM 추천 (선택적)
            if use_llm and self.llm_recommender and result.section_analysis:
                try:
                    logger.info("Generating LLM recommendation...")
                    result.llm_recommendation = self.llm_recommender.recommend(
                        video_title=video_title,
                        channel_name=channel_name,
                        guitar_model=guitar_model,
                        guitar_type=guitar_type.value,
                        section_analysis=result.section_analysis.to_dict(),
                        audio_analysis=result.overall_tone.to_dict() if result.overall_tone else None,
                    )
                    result.info_messages.append("LLM 추천 생성 완료")
                except Exception as e:
                    result.warnings.append(f"LLM 추천 생성 실패: {str(e)}")
                    logger.warning(f"LLM recommendation failed: {e}")

        except Exception as e:
            result.warnings.append(f"분석 오류: {str(e)}")
            logger.error(f"Analysis failed: {e}", exc_info=True)

        finally:
            # 오디오 파일을 영속 디렉토리로 복사 (미리듣기용)
            if output_dir and os.path.exists(output_dir):
                import shutil
                try:
                    persist_dir = tempfile.mkdtemp(prefix="worship_tone_audio_")
                    if audio_path and os.path.exists(audio_path):
                        persist_audio = os.path.join(persist_dir, os.path.basename(audio_path))
                        shutil.copy2(audio_path, persist_audio)
                        result.audio_path = persist_audio

                    # Demucs 기타 트랙 보존
                    guitar_wav = os.path.join(output_dir, "guitar.wav")
                    if os.path.exists(guitar_wav):
                        persist_guitar = os.path.join(persist_dir, "guitar.wav")
                        shutil.copy2(guitar_wav, persist_guitar)
                        result.guitar_track_path = persist_guitar
                except Exception as copy_err:
                    logger.warning(f"오디오 파일 보존 실패: {copy_err}")

                # 임시 파일 정리
                shutil.rmtree(output_dir, ignore_errors=True)

        # === 신뢰도 점수 계산 ===
        if CONFIDENCE_SCORER_AVAILABLE:
            try:
                # 스타일 매칭 여부 판단
                style_matched = (
                    result.detected_style is not None
                    and result.detected_style != WorshipStyle.MODERN_WORSHIP
                )

                confidence = calculate_confidence(
                    audio_analysis=result.overall_tone,
                    enhanced_analysis_used=self._demucs_actually_used,  # 실제 Demucs 사용 여부
                    video_title=video_title or None,
                    video_channel=channel_name or None,
                    parsed_credits=None,  # enhanced_analyzer에서는 크레딧 파싱 없음
                    style_matched=style_matched,
                    section_detection_result=result.section_analysis,
                )
                result.confidence_breakdown = confidence
                result.info_messages.append(
                    f"신뢰도 점수: {confidence.total_score}/100 ({confidence.confidence_level.value})"
                )
            except Exception as e:
                logger.warning(f"신뢰도 점수 계산 실패: {e}")

        return result

    def _detect_guitar_type(self, model_name: str) -> GuitarType:
        """기타 모델명에서 타입 추론 (tone_assistant 중앙 로직 사용)"""
        from .tone_assistant import detect_guitar_type
        return detect_guitar_type(model_name)

    def _analyze_sections(
        self,
        audio_path: str,
        section_analysis: SectionAnalysisResult,
        overall_tone: ToneCharacteristics,
    ) -> List[SectionToneProfile]:
        """각 구간 분석 및 프로파일 생성"""
        import librosa

        profiles = []
        y, sr = librosa.load(audio_path, sr=22050)

        for section in section_analysis.sections:
            profile = SectionToneProfile(section=section)

            # 구간 오디오 추출 및 분석
            start_sample = int(section.start_time * sr)
            end_sample = int(section.end_time * sr)
            section_audio = y[start_sample:end_sample]

            # 간략한 구간 분석 (전체 분석보다 빠르게)
            try:
                section_tone = self._quick_section_analysis(section_audio, sr)
                profile.tone_analysis = section_tone
            except Exception as e:
                logger.warning(f"Section analysis failed: {e}")

            # 스냅샷 매핑 (section_detector에서 이미 설정됨)
            profile.snapshot_number = section.suggested_snapshot
            profile.snapshot_name = section.snapshot_description

            # 앰프/이펙트 추천 (구간 분석 우선, 없으면 전체 톤 기반)
            profile.amp_model = overall_tone.suggested_amp_models[0] if overall_tone.suggested_amp_models else ""

            # 구간 타입별 세팅 조정 (구간별 실측 데이터 반영)
            profile.amp_settings = self._get_section_amp_settings(
                section, overall_tone, section_tone=profile.tone_analysis
            )
            profile.effects = self._get_section_effects(
                section, overall_tone, section_tone=profile.tone_analysis
            )

            # 기타 물리 세팅 (오디오 분석 반영)
            profile.pickup_position, profile.tone_knob, profile.volume_knob = \
                self._get_physical_settings(section, section_tone=profile.tone_analysis)

            # 연주 팁
            profile.playing_tips = self._get_playing_tips(section)

            profiles.append(profile)

        return profiles

    def _quick_section_analysis(
        self,
        section_audio,
        sr: int,
    ) -> Optional[ToneCharacteristics]:
        """구간에 대한 빠른 분석"""
        if not self.audio_analyzer:
            return None

        # 구간이 너무 짧으면 스킵
        if len(section_audio) < sr * 2:
            return None

        # 임시 파일로 저장 후 분석
        import tempfile
        import soundfile as sf

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            sf.write(f.name, section_audio, sr)
            try:
                result = self.audio_analyzer.analyze(f.name, duration_limit=30.0)
                return result
            except Exception as e:
                logger.warning(f"Quick section analysis failed: {e}")
                return None
            finally:
                os.unlink(f.name)

    def _get_section_amp_settings(
        self,
        section: MusicSection,
        overall_tone: ToneCharacteristics,
        section_tone: Optional[ToneCharacteristics] = None,
    ) -> Dict[str, float]:
        """
        구간별 앰프 설정 — 실제 오디오 분석 기반

        구간별 분석 결과(section_tone)가 있으면 그 데이터를 사용하고,
        없으면 전체 톤(overall_tone) + 구간 에너지를 사용합니다.
        """
        from .audio_analyzer import GainLevel

        # 게인 레벨별 드라이브 매핑
        GAIN_TO_DRIVE = {
            GainLevel.CLEAN: 2.5,
            GainLevel.EDGE_OF_BREAKUP: 3.5,
            GainLevel.CRUNCH: 4.5,
            GainLevel.OVERDRIVE: 5.5,
            GainLevel.HIGH_GAIN: 7.0,
        }

        # === 구간별 분석 결과가 있으면 우선 사용 ===
        if section_tone:
            s = section_tone.spectral
            d = section_tone.dynamics

            drive = GAIN_TO_DRIVE.get(d.estimated_gain_level, 4.5)

            # 스펙트럼에서 EQ 도출
            bass = 5.0 + (s.bass_ratio - 0.18) * 10  # 중심값 0.18에서 벗어난 만큼 조절
            mid = 5.0 + (s.mid_ratio - 0.25) * 12
            treble = 5.0 + (s.high_mid_ratio - 0.18) * 10

            # 범위 제한
            bass = max(3.0, min(7.5, bass))
            mid = max(4.5, min(8.0, mid))
            treble = max(3.5, min(7.5, treble))

            # 프레즌스는 전체 밝기 기반
            presence = 5.0 - (s.spectral_centroid - 2000) / 1000
            presence = max(3.0, min(7.0, presence))

            # 채널 볼륨은 에너지 레벨 기반
            ch_vol = 5.0 + section.energy_level * 4.0
            ch_vol = max(5.0, min(9.0, ch_vol))

            return {
                "drive": round(drive, 1),
                "bass": round(bass, 1),
                "mid": round(mid, 1),
                "treble": round(treble, 1),
                "presence": round(presence, 1),
                "ch_vol": round(ch_vol, 1),
            }

        # === 폴백: 전체 톤 + 구간 에너지 사용 ===
        o = overall_tone
        base_drive = GAIN_TO_DRIVE.get(o.dynamics.estimated_gain_level, 4.5)

        # 구간 에너지에 따른 드라이브 스케일링
        energy = section.energy_level
        drive_scale = 0.5 + energy  # 0.5 ~ 1.5

        # 구간 타입별 드라이브 오프셋
        type_offset = {
            SectionType.INTRO: -1.5,
            SectionType.VERSE: -1.0,
            SectionType.PRE_CHORUS: -0.5,
            SectionType.CHORUS: 0.5,
            SectionType.BRIDGE: 0.0 if not section.is_high_energy else 1.0,
            SectionType.INSTRUMENTAL: 1.0,
            SectionType.OUTRO: -1.0,
        }.get(section.section_type, 0.0)

        drive = max(2.0, min(8.0, base_drive * drive_scale + type_offset))

        # 전체 톤 스펙트럼에서 EQ 도출
        bass = 5.0 + o.spectral.eq_suggestion.get("low_gain", 0) * 0.5
        mid = 6.0 + o.spectral.eq_suggestion.get("mid_gain", 0) * 0.5
        treble = 5.5 + o.spectral.eq_suggestion.get("high_gain", 0) * 0.5
        presence = 5.0

        ch_vol = 5.5 + energy * 3.5
        ch_vol = max(5.0, min(9.0, ch_vol))

        return {
            "drive": round(max(2.0, min(8.0, drive)), 1),
            "bass": round(max(3.0, min(7.5, bass)), 1),
            "mid": round(max(4.5, min(8.0, mid)), 1),
            "treble": round(max(3.5, min(7.5, treble)), 1),
            "presence": round(max(3.0, min(7.0, presence)), 1),
            "ch_vol": round(ch_vol, 1),
        }

    def _get_section_effects(
        self,
        section: MusicSection,
        overall_tone: ToneCharacteristics,
        section_tone: Optional[ToneCharacteristics] = None,
    ) -> List[Dict[str, Any]]:
        """
        구간별 이펙트 설정 — 오디오 분석 기반

        section_tone이 있으면 구간별 실측 데이터 사용.
        없으면 overall_tone + 구간 에너지 사용.
        """
        from .audio_analyzer import EffectType, GainLevel

        effects = []
        tone = section_tone or overall_tone
        spectral = tone.spectral
        centroid = spectral.spectral_centroid

        # === 컴프레서 ===
        comp_sensitivity = 3.0 + tone.dynamics.estimated_compression * 4.0
        comp_attack = 5.0
        comp_release = 5.0
        if tone.dynamics.dynamic_range_db > 20:
            comp_model = "Kinky Comp"
            comp_attack = 3.0  # 느린 어택 (넓은 다이내믹 보존)
        elif tone.dynamics.estimated_compression > 0.5:
            comp_model = "Deluxe Comp"
            comp_attack = 7.0  # 빠른 어택 (강한 압축)
            comp_release = 6.0
        else:
            comp_model = "Kinky Comp"

        effects.append({
            "type": "Compressor",
            "model": comp_model,
            "settings": {
                "sensitivity": round(comp_sensitivity, 1),
                "level": 5.0,
                "attack": round(comp_attack, 1),
                "release": round(comp_release, 1),
            },
            "on": True
        })

        # === 드라이브 페달 ===
        gain_level = tone.dynamics.estimated_gain_level
        drive_on = gain_level not in [GainLevel.CLEAN]

        if section.is_high_energy and not drive_on:
            drive_on = True

        if drive_on:
            from .audio_driven_generator import GAIN_LEVEL_TO_PEDAL_GAIN
            drive_gain = GAIN_LEVEL_TO_PEDAL_GAIN.get(gain_level, 3.0)
            drive_gain = drive_gain * (0.7 + section.energy_level * 0.6)
            drive_gain = max(1.5, min(7.0, drive_gain))

            drive_model = "Minotaur" if gain_level in [GainLevel.HIGH_GAIN, GainLevel.OVERDRIVE] else "Teemah!"

            # 드라이브 톤: 스펙트럼 밸런스 기반
            drive_tone = 5.0 + (centroid - 2000) / 1000 * 2.0
            drive_tone = max(3.0, min(7.5, drive_tone))

            # 드라이브 레벨: 컴프레션 정도 반영
            drive_level = 5.0 + (1.0 - tone.dynamics.estimated_compression) * 2.0
            drive_level = max(4.5, min(7.5, drive_level))

            effects.append({
                "type": "Drive",
                "model": drive_model,
                "settings": {
                    "gain": round(drive_gain, 1),
                    "tone": round(drive_tone, 1),
                    "level": round(drive_level, 1),
                },
                "on": True
            })

        # === 캐비닛 ===
        from .audio_driven_generator import AMP_CHARACTER_TO_CABS
        cab_models = AMP_CHARACTER_TO_CABS.get(tone.amp_character, ["1x12 US Deluxe"])
        cab_model = cab_models[0] if isinstance(cab_models, list) else cab_models

        # 마이크 선택: 밝으면 리본(고음 부드럽게), 어두우면 다이내믹(어택)
        if centroid > 2200:
            cab_mic = "121 Ribbon"
        elif centroid < 1500:
            cab_mic = "57 Dynamic"
        else:
            cab_mic = "121 Ribbon"

        cab_distance = 1.5 + (centroid - 1000) / 2000 * 3.0
        cab_distance = max(1.0, min(4.0, round(cab_distance, 1)))
        cab_high_cut = 5000 + (3000 - centroid) / 1000 * 2000
        cab_high_cut = max(4000, min(10000, round(cab_high_cut)))
        cab_low_cut = 80 if spectral.bass_ratio < 0.25 else 100

        effects.append({
            "type": "Cab",
            "model": cab_model,
            "settings": {
                "mic": cab_mic,
                "distance": cab_distance,
                "low_cut": cab_low_cut,
                "high_cut": cab_high_cut,
            },
            "on": True
        })

        # === EQ (스펙트럼 분석 기반) ===
        eq_low = float(spectral.eq_suggestion.get("low_gain", 0))
        eq_mid = float(spectral.eq_suggestion.get("mid_gain", 0))
        eq_high = float(spectral.eq_suggestion.get("high_gain", 0))
        # dB 범위 제한 (-6 ~ +6)
        eq_low = max(-6.0, min(6.0, eq_low))
        eq_mid = max(-6.0, min(6.0, eq_mid))
        eq_high = max(-6.0, min(6.0, eq_high))

        effects.append({
            "type": "EQ",
            "model": "Parametric",
            "settings": {
                "low_freq": 100,
                "low_gain": round(eq_low, 1),
                "mid_freq": 1000,
                "mid_gain": round(eq_mid, 1),
                "high_freq": 5000,
                "high_gain": round(eq_high, 1),
            },
            "on": True
        })

        # === 딜레이 ===
        delay_detected = tone.temporal.delay_detected
        bpm = tone.temporal.bpm
        delay_time = "1/8 Dot"

        if bpm > 0 and bpm < 80:
            delay_time = "1/4"

        if delay_detected and tone.temporal.delay_time_ms and bpm > 0:
            beat_ms = 60000 / bpm
            detected_ms = tone.temporal.delay_time_ms
            if abs(detected_ms - beat_ms * 0.75) < 50:
                delay_time = "1/8 Dot"
            elif abs(detected_ms - beat_ms) < 50:
                delay_time = "1/4"
            elif abs(detected_ms - beat_ms * 0.5) < 30:
                delay_time = "1/8"

        delay_feedback = tone.temporal.delay_feedback * 100 if tone.temporal.delay_feedback else 35
        delay_feedback = max(20, min(55, delay_feedback))

        base_delay_mix = 25
        energy_factor = 1.0 + (1.0 - section.energy_level) * 0.6
        delay_mix = base_delay_mix * energy_factor

        # 딜레이 모델 (앰비언트 성향이면 테이프)
        if tone.temporal.reverb_time > 3.0:
            delay_model = "Transistor Tape"
        else:
            delay_model = "Simple Delay"

        effects.append({
            "type": "Delay",
            "model": delay_model,
            "settings": {
                "time": delay_time,
                "mix": round(min(50, delay_mix)),
                "feedback": round(delay_feedback),
                "low_cut": 100,
                "high_cut": 6000,
            },
            "on": True
        })

        # === 리버브 ===
        reverb_time = tone.temporal.reverb_time
        reverb_level = tone.temporal.reverb_level

        if reverb_time > 0:
            reverb_decay = max(1.5, min(8.0, reverb_time))
            reverb_mix = max(15, min(55, reverb_level * 70))
        else:
            reverb_decay = 3.0
            reverb_mix = 25 + (1.0 - section.energy_level) * 20

        if reverb_decay > 5.0:
            reverb_model = "Glitz"
        elif reverb_decay > 3.0:
            reverb_model = "Hall"
        else:
            reverb_model = "Room"

        # 프리딜레이 (밝기 기반)
        predelay = 20 + (centroid - 1000) / 200
        predelay = max(5, min(80, round(predelay)))

        effects.append({
            "type": "Reverb",
            "model": reverb_model,
            "settings": {
                "decay": round(reverb_decay, 1),
                "mix": round(reverb_mix),
                "predelay": predelay,
                "low_cut": 100,
                "high_cut": 8000,
            },
            "on": True
        })

        return effects

    def _get_physical_settings(
        self,
        section: MusicSection,
        section_tone: Optional[ToneCharacteristics] = None,
    ) -> Tuple[str, str, str]:
        """
        구간별 기타 물리 설정 — 오디오 분석 반영

        section_tone이 있으면 밝기(spectral centroid)와 게인 레벨로
        픽업/톤/볼륨 노브 값을 조정합니다.
        """
        from .audio_analyzer import GainLevel

        # 기본값 (구간 타입 기반)
        pickup = "Bridge+Mid (2단)"
        tone = "7-8"
        volume = "8-9"

        if section.section_type == SectionType.INTRO:
            pickup, tone, volume = "Neck 또는 Mid", "6-7", "7-8 (볼륨 스웰용)"
        elif section.section_type == SectionType.VERSE:
            if section.has_distortion:
                pickup, tone, volume = "Bridge+Mid (2단)", "7", "8-9"
            else:
                pickup, tone, volume = "Neck 또는 Mid", "7-8", "7-8"
        elif section.section_type == SectionType.PRE_CHORUS:
            pickup, tone, volume = "Bridge+Mid (2단)", "8", "9"
        elif section.section_type == SectionType.CHORUS:
            pickup, tone, volume = "Bridge 또는 2단", "8-9", "10 (풀)"
        elif section.section_type == SectionType.BRIDGE:
            if section.is_high_energy:
                pickup, tone, volume = "Bridge", "9", "10"
            else:
                pickup, tone, volume = "Neck", "6", "6-7 (다운)"
        elif section.section_type == SectionType.INSTRUMENTAL:
            pickup, tone, volume = "Bridge", "9", "10"
        elif section.section_type == SectionType.OUTRO:
            pickup, tone, volume = "Neck 또는 Mid", "6-7", "6-7"

        # 오디오 분석 기반 보정
        if section_tone:
            centroid = section_tone.spectral.spectral_centroid
            gain = section_tone.dynamics.estimated_gain_level

            # 밝기 기반 톤 노브 조정
            if centroid > 3000:
                # 밝은 톤 → 톤 노브 약간 내려서 부드럽게
                tone = str(max(5, int(tone.split("-")[0]) - 1))
            elif centroid < 1200:
                # 어두운 톤 → 톤 노브 올려서 명료하게
                tone = str(min(10, int(tone.split("-")[0]) + 1))

            # 게인 기반 볼륨 노브 조정
            if gain in [GainLevel.HIGH_GAIN, GainLevel.OVERDRIVE]:
                # 하이게인에서는 볼륨을 약간 낮추어 앰프 리스폰스 활용
                volume = "7-8"
            elif gain == GainLevel.CLEAN:
                volume = "8-9"

            # 게인 기반 픽업 선택 보정
            if gain in [GainLevel.HIGH_GAIN, GainLevel.OVERDRIVE]:
                pickup = "Bridge"
            elif gain == GainLevel.CLEAN and centroid < 1500:
                pickup = "Neck"

        return (pickup, tone, volume)

    def _get_playing_tips(self, section: MusicSection) -> List[str]:
        """구간별 연주 팁"""
        tips = []

        if section.section_type == SectionType.INTRO:
            tips.append("볼륨 스웰을 활용해 부드럽게 시작")
            tips.append("넓은 공간감을 위해 음을 길게 유지")

        elif section.section_type == SectionType.VERSE:
            tips.append("가사를 방해하지 않도록 얇게 깔아주기")
            tips.append("아르페지오 또는 부드러운 스트럼")

        elif section.section_type == SectionType.PRE_CHORUS:
            tips.append("코러스로 빌드업 시작")
            tips.append("다이나믹 점진적 증가")

        elif section.section_type == SectionType.CHORUS:
            tips.append("풀 볼륨으로 자신있게 연주")
            tips.append("밴드와 함께 터지는 느낌")

        elif section.section_type == SectionType.BRIDGE:
            if section.is_high_energy:
                tips.append("리드 라인 또는 솔로 가능")
                tips.append("감정적 클라이맥스 표현")
            else:
                tips.append("다운된 분위기로 공간 만들기")
                tips.append("미니멀하게 연주")

        elif section.section_type == SectionType.INSTRUMENTAL:
            tips.append("리드/솔로 연주")
            tips.append("멜로디 라인 강조")

        elif section.section_type == SectionType.OUTRO:
            tips.append("점점 페이드 아웃")
            tips.append("리버브/딜레이 레벨 증가")

        return tips

    def _generate_snapshot_templates(
        self,
        base_template: ToneTemplate,
        section_profiles: List[SectionToneProfile],
    ) -> Dict[int, ToneTemplate]:
        """스냅샷별 템플릿 생성"""
        import copy

        # 스냅샷 1-4 기본 정의
        snapshot_configs = {
            1: {"name": "Clean", "drive": 2.5, "drive_on": False},
            2: {"name": "Rhythm", "drive": 4.0, "drive_on": True},
            3: {"name": "Lead", "drive": 6.0, "drive_on": True},
            4: {"name": "Ambient", "drive": 2.5, "drive_on": False},
        }

        templates = {}

        for snap_num, config in snapshot_configs.items():
            template = copy.deepcopy(base_template)
            template.name = f"{base_template.name} - {config['name']}"

            # 앰프 드라이브 조정
            for block in template.signal_chain:
                if block.block_type == "amp":
                    block.settings["drive"] = RecommendedSetting(
                        config["drive"],
                        ConfidenceLevel.HIGH,
                        f"스냅샷 {snap_num} 설정"
                    )

                # 드라이브 페달 ON/OFF
                if block.block_type == "distortion":
                    block.on_by_default = config["drive_on"]

            templates[snap_num] = template

        return templates


def format_enhanced_analysis(result: EnhancedAnalysisResult) -> str:
    """분석 결과를 마크다운으로 포맷"""
    lines = []

    lines.append(f"# 🎸 {result.video_title or 'Unknown'} - 톤 분석 결과\n")

    # 기본 정보
    lines.append("## 📋 기본 정보")
    lines.append(f"- **채널**: {result.channel_name or 'Unknown'}")
    lines.append(f"- **기타**: {result.guitar_model} ({result.guitar_type.value})")
    lines.append(f"- **감지된 스타일**: {result.detected_style.value if result.detected_style else 'Unknown'}")
    lines.append("")

    # 전체 톤 분석
    if result.overall_tone:
        tone = result.overall_tone
        lines.append("## 🎚️ 전체 톤 분석")
        lines.append(f"- **앰프 캐릭터**: {tone.amp_character.value}")
        lines.append(f"- **게인 레벨**: {tone.dynamics.estimated_gain_level.value}")
        lines.append(f"- **BPM**: {tone.temporal.bpm:.0f}")
        if tone.suggested_amp_models:
            lines.append(f"- **추천 앰프**: {', '.join(tone.suggested_amp_models)}")
        lines.append("")

    # 구간 분석
    if result.section_analysis:
        lines.append("## 🎵 구간 분석")
        lines.append(f"**구조**: {result.section_analysis.detected_structure}")
        lines.append("")

        lines.append("| 구간 | 타입 | 시간 | 에너지 | 스냅샷 |")
        lines.append("|------|------|------|--------|--------|")

        for profile in result.section_profiles:
            sec = profile.section
            energy_bar = "█" * int(sec.energy_level * 5) + "░" * (5 - int(sec.energy_level * 5))
            time_str = f"{sec.start_time:.0f}s-{sec.end_time:.0f}s"
            lines.append(
                f"| {sec.section_type.value} | {time_str} | {energy_bar} | "
                f"Snap {profile.snapshot_number} |"
            )
        lines.append("")

    # 구간별 상세 세팅
    lines.append("## 🎛️ 구간별 상세 세팅")

    for profile in result.section_profiles:
        sec = profile.section
        lines.append(f"### {sec.section_type.value} ({sec.start_time:.0f}s - {sec.end_time:.0f}s)")
        lines.append(f"**Snapshot {profile.snapshot_number}**: {profile.snapshot_name}")
        lines.append("")

        # 앰프 세팅
        if profile.amp_model:
            lines.append(f"**앰프**: {profile.amp_model}")
        if profile.amp_settings:
            settings_str = ", ".join([f"{k}: {v}" for k, v in profile.amp_settings.items()])
            lines.append(f"  - {settings_str}")
        lines.append("")

        # 이펙트
        if profile.effects:
            lines.append("**이펙트**:")
            for eff in profile.effects:
                on_str = "ON" if eff.get("on", True) else "OFF"
                lines.append(f"  - {eff['type']}: {eff['model']} [{on_str}]")
        lines.append("")

        # 기타 세팅
        lines.append(f"**기타 세팅**: 픽업 {profile.pickup_position} / 톤 {profile.tone_knob} / 볼륨 {profile.volume_knob}")
        lines.append("")

        # 연주 팁
        if profile.playing_tips:
            lines.append("**💡 팁**:")
            for tip in profile.playing_tips:
                lines.append(f"  - {tip}")
        lines.append("")

        lines.append("---")

    # LLM 추천
    if result.llm_recommendation:
        lines.append("## 🤖 AI 추천 (LLM)")
        lines.append(result.llm_recommendation.raw_response[:2000])  # 처음 2000자만

    # 신뢰도 점수
    if result.confidence_breakdown:
        cb = result.confidence_breakdown
        lines.append(f"\n## 📊 신뢰도 점수: {cb.total_score}/100 ({cb.confidence_level.value})")
        lines.append(f"- 오디오 분석: {cb.audio_analysis_score}점")
        lines.append(f"- Enhanced 분석 (Demucs): {cb.enhanced_analysis_score}점")
        lines.append(f"- YouTube 메타데이터: {cb.youtube_metadata_score}점")
        lines.append(f"- 세션 크레딧: {cb.musician_credits_score}점")
        lines.append(f"- 스타일 매칭: {cb.style_match_score}점")
        lines.append(f"- 섹션 감지: {cb.section_detection_score}점")
        lines.append("")

    # 메시지
    if result.warnings:
        lines.append("\n## ⚠️ 주의사항")
        for w in result.warnings:
            lines.append(f"- {w}")

    return "\n".join(lines)


# 테스트
if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)

    print("Enhanced Tone Analyzer")
    print("=" * 60)
    print(f"Section Detection: {'✓' if SECTION_DETECTOR_AVAILABLE else '✗'}")
    print(f"Audio Analysis: {'✓' if AUDIO_ANALYZER_AVAILABLE else '✗'}")
    print(f"LLM Support: {'✓' if LLM_AVAILABLE else '✗'}")

    if LLM_AVAILABLE:
        providers = get_available_providers()
        print(f"Available LLM Providers: {[p.value for p in providers]}")
