"""
지연 임포트 유틸리티

PyTorch, Demucs, librosa 등 무거운 모듈을 실제 사용 시점까지 로딩을 지연시킵니다.
Streamlit 앱의 초기 로딩 속도를 개선합니다.
"""

import importlib
import logging

logger = logging.getLogger(__name__)


class LazyModule:
    """
    실제 사용 시점에 모듈을 로드하는 프록시 객체

    Usage:
        torch = LazyModule("torch")
        # torch는 실제로 접근할 때까지 로드되지 않음
        tensor = torch.tensor([1, 2, 3])  # 이 시점에 import torch 실행
    """

    def __init__(self, module_name: str):
        self._module_name = module_name
        self._module = None

    def _load(self):
        if self._module is None:
            logger.info(f"Lazy loading: {self._module_name}")
            self._module = importlib.import_module(self._module_name)
        return self._module

    def __getattr__(self, name):
        if name.startswith("_"):
            return object.__getattribute__(self, name)
        return getattr(self._load(), name)

    def __repr__(self):
        if self._module is not None:
            return repr(self._module)
        return f"<LazyModule '{self._module_name}' (not loaded)>"

    @property
    def is_loaded(self) -> bool:
        return self._module is not None


def lazy_import(module_name: str) -> LazyModule:
    """지연 임포트 헬퍼 함수"""
    return LazyModule(module_name)


def is_available(module_name: str) -> bool:
    """모듈 설치 여부 확인 (실제 임포트 없이 빠르게 확인)"""
    try:
        spec = importlib.util.find_spec(module_name)
        return spec is not None
    except (ModuleNotFoundError, ValueError):
        return False
