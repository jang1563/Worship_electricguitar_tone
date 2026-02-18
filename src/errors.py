"""
사용자 친화적 한국어 에러 메시지 모듈

모든 에러 메시지를 한 곳에서 관리하여 일관성 유지
"""


class ErrorMessages:
    """한국어 에러 메시지 상수"""

    # === YouTube 관련 ===
    YOUTUBE_URL_EMPTY = "YouTube URL을 입력해주세요."
    YOUTUBE_URL_INVALID = "올바른 YouTube URL이 아닙니다. 'https://www.youtube.com/watch?v=...' 형식을 확인해주세요."
    YOUTUBE_DOWNLOAD_FAILED = "영상 정보를 가져올 수 없습니다. URL이 맞는지 확인해주세요."
    YOUTUBE_PRIVATE_VIDEO = "비공개 영상이거나 삭제된 영상입니다."
    YOUTUBE_DOWNLOAD_TIMEOUT = "영상 다운로드 시간이 초과되었습니다. 네트워크 연결을 확인해주세요."
    YOUTUBE_AGE_RESTRICTED = "연령 제한이 있는 영상입니다."

    # === 기타 모델 관련 ===
    GUITAR_MODEL_EMPTY = "기타 모델을 선택하거나 직접 입력해주세요."
    GUITAR_TYPE_UNKNOWN = "기타 픽업 타입을 감지할 수 없습니다. SSS(싱글코일)로 기본 설정합니다."

    # === 오디오 분석 관련 ===
    AUDIO_LIBROSA_MISSING = "오디오 분석 라이브러리가 설치되지 않았습니다. (pip install librosa)"
    AUDIO_DOWNLOAD_FAILED = "오디오 다운로드에 실패했습니다. 잠시 후 다시 시도해주세요."
    AUDIO_ANALYSIS_FAILED = "오디오 분석 중 오류가 발생했습니다. 스타일 기반으로 폴백합니다."
    AUDIO_TOO_SHORT = "오디오가 너무 짧아 정확한 분석이 어렵습니다. (최소 10초 권장)"
    AUDIO_DEMUCS_MISSING = "Demucs AI 분리 모듈이 설치되지 않았습니다. (pip install demucs)"
    AUDIO_GPU_NOT_AVAILABLE = "GPU가 감지되지 않았습니다. CPU 모드로 실행하면 느릴 수 있습니다."

    # === LLM 관련 ===
    LLM_API_KEY_MISSING = "LLM API 키가 설정되지 않았습니다. 환경변수를 확인해주세요."
    LLM_REQUEST_FAILED = "AI 추천 생성 중 오류가 발생했습니다."
    LLM_RESPONSE_PARSE_FAILED = "AI 응답을 파싱할 수 없습니다."

    # === HLX 내보내기 관련 ===
    HLX_VALIDATION_FAILED = "HLX 프리셋 검증에 실패했습니다."
    HLX_BLOCK_LIMIT_EXCEEDED = "POD Go 블록 수 제한(최대 9개)을 초과했습니다."
    HLX_INVALID_MODEL_ID = "잘못된 모델 ID가 포함되어 있습니다."
    HLX_EXPORT_FAILED = "프리셋 내보내기에 실패했습니다."

    # === PDF 관련 ===
    PDF_FPDF2_MISSING = "PDF 내보내기 라이브러리가 설치되지 않았습니다. (pip install fpdf2)"
    PDF_GENERATION_FAILED = "PDF 생성에 실패했습니다."
    PDF_KOREAN_FONT_MISSING = "한국어 폰트를 찾을 수 없어 영문으로 대체합니다."

    # === 일반 ===
    ANALYSIS_IN_PROGRESS = "분석 중입니다... 잠시만 기다려주세요."
    ANALYSIS_COMPLETE = "분석이 완료되었습니다!"
    FALLBACK_TO_STYLE = "오디오 분석을 사용할 수 없어 스타일 기반 추천으로 전환합니다."
    INPUT_CHANGED = "입력이 변경되었습니다. 다시 분석해주세요."
    UNKNOWN_ERROR = "알 수 없는 오류가 발생했습니다. 잠시 후 다시 시도해주세요."


def format_error(template: str, **kwargs) -> str:
    """에러 메시지 템플릿에 변수 주입"""
    try:
        return template.format(**kwargs)
    except KeyError:
        return template
