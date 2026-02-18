"""
기능 플래그 모듈

앱 시작 시 모든 선택적 의존성을 한 번에 검사하고
FeatureFlags 데이터클래스로 제공합니다.

heavy 모듈(PyTorch, Demucs, librosa)은 is_available()로 빠르게 검사하고
실제 import는 사용 시점까지 지연됩니다.
"""

import logging
from dataclasses import dataclass

from .lazy_imports import is_available

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FeatureFlags:
    """앱에서 사용 가능한 기능 플래그"""

    # 코어 오디오 분석 (librosa)
    audio_analysis: bool = False

    # 오디오 기반 동적 생성기
    audio_driven: bool = False

    # 향상된 분석 (구간 감지 + 프로파일링)
    enhanced_analysis: bool = False

    # 구간 감지 (librosa 기반)
    section_detector: bool = False

    # LLM 추천 시스템
    llm: bool = False

    # 향상된 오디오 분석 (Demucs, 하모닉, 레퍼런스 매칭)
    enhanced_audio: bool = False

    # Demucs 기타 트랙 분리
    demucs: bool = False

    # HLX/PGP 프리셋 내보내기
    hlx_export: bool = False

    # POD Go 체인 리포트
    pod_go_chain_report: bool = False

    # 커뮤니티 프리셋
    community: bool = False

    # PDF 내보내기
    pdf_export: bool = False


def detect_features() -> FeatureFlags:
    """모든 선택적 의존성을 검사하여 FeatureFlags 반환

    heavy 모듈은 importlib.util.find_spec()으로 빠르게 확인하고
    프로젝트 내부 모듈만 실제 import 시도합니다.
    """

    flags = {}

    # === heavy 외부 라이브러리 사전 검사 (빠른 spec 확인) ===
    _librosa_ok = is_available("librosa")
    _torch_ok = is_available("torch")
    _demucs_ok = is_available("demucs") and _torch_ok
    _fpdf2_ok = is_available("fpdf2")

    if not _librosa_ok:
        logger.info("librosa not installed — audio features disabled")
    if not _torch_ok:
        logger.info("torch not installed — Demucs features disabled")

    # 코어 오디오 분석
    if _librosa_ok:
        try:
            from .audio_analyzer import AudioAnalyzer
            flags["audio_analysis"] = True
        except ImportError as e:
            logger.info(f"Audio analysis unavailable: {e}")

    # 오디오 기반 동적 생성기
    if _librosa_ok:
        try:
            from .audio_driven_generator import generate_settings_from_audio
            flags["audio_driven"] = True
        except ImportError as e:
            logger.info(f"Audio-driven generator unavailable: {e}")

    # 향상된 분석
    try:
        from .enhanced_analyzer import EnhancedToneAnalyzer, SECTION_DETECTOR_AVAILABLE
        flags["enhanced_analysis"] = True
        flags["section_detector"] = SECTION_DETECTOR_AVAILABLE
    except ImportError as e:
        logger.info(f"Enhanced analysis unavailable: {e}")

    # LLM
    try:
        from .llm_recommender import LLMProvider
        flags["llm"] = True
    except ImportError as e:
        logger.info(f"LLM recommender unavailable: {e}")

    # 향상된 오디오 분석 (Demucs 등)
    if _librosa_ok:
        try:
            from .enhanced_audio_analyzer import EnhancedAudioAnalyzer, DEMUCS_AVAILABLE
            flags["enhanced_audio"] = True
            flags["demucs"] = DEMUCS_AVAILABLE
        except ImportError as e:
            logger.info(f"Enhanced audio analysis unavailable: {e}")

    # POD Go 체인 리포트
    try:
        from .pod_go_chain_report import create_pod_go_chain
        flags["pod_go_chain_report"] = True
    except ImportError as e:
        logger.info(f"POD Go chain report unavailable: {e}")

    # HLX 내보내기
    try:
        from .hlx_exporter import export_hlx_json
        flags["hlx_export"] = True
    except ImportError as e:
        logger.info(f"HLX export unavailable: {e}")

    # 커뮤니티
    try:
        from .community import CommunityPreset
        flags["community"] = True
    except ImportError as e:
        logger.info(f"Community module unavailable: {e}")

    # PDF 내보내기
    if _fpdf2_ok:
        try:
            from .pdf_exporter import export_pdf
            flags["pdf_export"] = True
        except ImportError as e:
            logger.info(f"PDF export unavailable: {e}")

    result = FeatureFlags(**flags)
    logger.info(f"Feature flags: {result}")
    return result
