"""
Demucs 기타 트랙 분리 모듈

YouTube 풀 믹스에서 기타 트랙만 분리하여
정확한 오디오 분석을 가능하게 합니다.

Demucs/torch가 설치되지 않은 경우 graceful fallback.
"""

import os
import logging
import tempfile
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

# Demucs 가용성 확인
try:
    import torch
    import torchaudio
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

try:
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    DEMUCS_AVAILABLE = TORCH_AVAILABLE  # torch 없으면 demucs도 못 씀
except ImportError:
    DEMUCS_AVAILABLE = False


@dataclass
class SeparationResult:
    """음원 분리 결과"""
    guitar_path: Optional[str]       # 분리된 기타 트랙 경로 (None이면 실패)
    original_path: str               # 원본 오디오 경로
    is_separated: bool               # 분리 성공 여부
    separation_method: str           # "demucs_htdemucs" | "none"
    confidence: float                # 분리 품질 신뢰도 (0-1)
    message: str                     # 상태 메시지

    @property
    def analysis_path(self) -> str:
        """분석에 사용할 오디오 경로 (분리됐으면 기타, 아니면 원본)"""
        return self.guitar_path if self.is_separated and self.guitar_path else self.original_path

    @property
    def source_type(self) -> str:
        """분석 소스 타입"""
        return "guitar_isolated" if self.is_separated else "full_mix"


class GuitarSeparator:
    """Demucs 기반 기타 트랙 분리기"""

    def __init__(self, model_name: str = "htdemucs_6s"):
        """
        Args:
            model_name: Demucs 모델 이름
                - htdemucs_6s: 6스템 (drums/bass/vocals/guitar/piano/other) — 기타 직접 분리
                - htdemucs: 4스템 (drums/bass/vocals/other) — 기타가 other에 포함
        """
        self.model_name = model_name
        self.model = None
        self.device = None
        self._initialized = False

    def _initialize(self) -> bool:
        """모델 초기화 (지연 로딩)"""
        if self._initialized:
            return self.model is not None

        self._initialized = True

        if not DEMUCS_AVAILABLE:
            logger.warning("Demucs/torch가 설치되지 않았습니다. 기타 분리를 사용할 수 없습니다.")
            return False

        try:
            if torch.cuda.is_available():
                self.device = torch.device("cuda")
            elif torch.backends.mps.is_available():
                self.device = torch.device("mps")
            else:
                self.device = torch.device("cpu")
            logger.info(f"Demucs 디바이스: {self.device}")

            self.model = get_model(self.model_name)
            self.model.to(self.device)
            self.model.eval()

            logger.info(f"Demucs 모델 로드 완료: {self.model_name}")
            logger.info(f"분리 소스: {self.model.sources}")
            return True

        except Exception as e:
            logger.error(f"Demucs 모델 초기화 실패: {e}")
            self.model = None
            return False

    @property
    def is_available(self) -> bool:
        """Demucs 사용 가능 여부"""
        return DEMUCS_AVAILABLE

    def separate(
        self,
        audio_path: str,
        output_dir: Optional[str] = None,
    ) -> SeparationResult:
        """
        오디오에서 기타 트랙 분리

        Args:
            audio_path: 입력 오디오 파일 경로
            output_dir: 출력 디렉토리 (None이면 임시 디렉토리)

        Returns:
            SeparationResult
        """
        if not self._initialize():
            return SeparationResult(
                guitar_path=None,
                original_path=audio_path,
                is_separated=False,
                separation_method="none",
                confidence=0.0,
                message="Demucs를 사용할 수 없습니다 (pip install demucs torch torchaudio)",
            )

        if output_dir is None:
            output_dir = tempfile.mkdtemp(prefix="demucs_sep_")

        try:
            # 오디오 로드 (soundfile backend 사용 — torchcodec 불필요)
            import soundfile as sf
            audio_data, sr = sf.read(audio_path, dtype='float32')
            waveform = torch.from_numpy(audio_data.T if audio_data.ndim > 1 else audio_data[None, :])
            if waveform.dim() == 1:
                waveform = waveform.unsqueeze(0)

            # 모델 샘플레이트로 리샘플링
            if sr != self.model.samplerate:
                resampler = torchaudio.transforms.Resample(sr, self.model.samplerate)
                waveform = resampler(waveform)

            # 모노→스테레오 변환 (Demucs는 스테레오 입력 필요)
            if waveform.shape[0] == 1:
                waveform = waveform.repeat(2, 1)

            # 배치 차원 추가
            waveform = waveform.unsqueeze(0).to(self.device)

            # 분리 실행
            with torch.no_grad():
                sources = apply_model(self.model, waveform, device=self.device)

            # 기타 트랙 추출
            # htdemucs 소스 순서: drums, bass, other, vocals
            # "other"가 기타를 포함하는 트랙
            source_names = self.model.sources
            guitar_idx = None

            # 'guitar' 소스가 있으면 직접 사용 (htdemucs_6s 등)
            if "guitar" in source_names:
                guitar_idx = source_names.index("guitar")
            # 없으면 'other' 사용 (htdemucs 기본)
            elif "other" in source_names:
                guitar_idx = source_names.index("other")

            if guitar_idx is None:
                return SeparationResult(
                    guitar_path=None,
                    original_path=audio_path,
                    is_separated=False,
                    separation_method=f"demucs_{self.model_name}",
                    confidence=0.0,
                    message=f"기타 트랙을 찾을 수 없습니다. 소스: {source_names}",
                )

            guitar_audio = sources[0, guitar_idx]  # [channels, samples]

            # 모노로 변환
            if guitar_audio.shape[0] > 1:
                guitar_audio = guitar_audio.mean(dim=0, keepdim=True)

            # 파일로 저장 (soundfile 사용 — torchcodec 불필요)
            guitar_path = os.path.join(output_dir, "guitar.wav")
            import soundfile as sf
            audio_np = guitar_audio.cpu().numpy()
            # [channels, samples] -> [samples, channels] for soundfile
            if audio_np.ndim == 2:
                audio_np = audio_np.T
            sf.write(guitar_path, audio_np, self.model.samplerate)

            # 분리 품질 추정 (기타 트랙의 에너지 비율)
            guitar_energy = float(torch.sum(guitar_audio ** 2))
            total_energy = float(torch.sum(waveform ** 2))
            energy_ratio = guitar_energy / (total_energy + 1e-10)

            # 기타 에너지가 너무 낮으면 분리 실패로 간주
            if energy_ratio < 0.01:
                return SeparationResult(
                    guitar_path=None,
                    original_path=audio_path,
                    is_separated=False,
                    separation_method=f"demucs_{self.model_name}",
                    confidence=0.0,
                    message="분리된 기타 트랙의 에너지가 너무 낮습니다 (기타가 없는 영상일 수 있음)",
                )

            # 기타 트랙이 원본의 5-50% 에너지면 정상 분리
            confidence = min(1.0, energy_ratio / 0.3) if energy_ratio < 0.3 else 1.0

            source_label = source_names[guitar_idx]
            logger.info(
                f"기타 분리 완료: {source_label} 트랙, "
                f"에너지 비율: {energy_ratio:.3f}, 신뢰도: {confidence:.2f}"
            )

            return SeparationResult(
                guitar_path=guitar_path,
                original_path=audio_path,
                is_separated=True,
                separation_method=f"demucs_{self.model_name}",
                confidence=confidence,
                message=f"기타 분리 완료 ({source_label} 트랙, 에너지 비율: {energy_ratio:.1%})",
            )

        except Exception as e:
            logger.error(f"기타 분리 실패: {e}", exc_info=True)
            return SeparationResult(
                guitar_path=None,
                original_path=audio_path,
                is_separated=False,
                separation_method=f"demucs_{self.model_name}",
                confidence=0.0,
                message=f"분리 실패: {str(e)}",
            )


# 싱글톤 인스턴스 (지연 초기화)
_default_separator: Optional[GuitarSeparator] = None


def get_separator() -> GuitarSeparator:
    """기본 분리기 인스턴스 반환"""
    global _default_separator
    if _default_separator is None:
        _default_separator = GuitarSeparator()
    return _default_separator
