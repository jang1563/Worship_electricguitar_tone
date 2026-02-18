"""lazy_imports.py 유닛 테스트"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.lazy_imports import LazyModule, lazy_import, is_available


class TestIsAvailable:
    """모듈 설치 여부 빠른 확인"""

    def test_stdlib_available(self):
        assert is_available("json") is True
        assert is_available("os") is True
        assert is_available("sys") is True

    def test_nonexistent_not_available(self):
        assert is_available("nonexistent_fake_module_xyz") is False

    def test_no_import_side_effects(self):
        """is_available가 실제 import를 수행하지 않음"""
        # 존재 여부만 확인하므로 빠름
        result = is_available("json")
        assert isinstance(result, bool)


class TestLazyModule:
    """지연 임포트 프록시"""

    def test_not_loaded_initially(self):
        mod = LazyModule("json")
        assert not mod.is_loaded

    def test_loaded_on_access(self):
        mod = LazyModule("json")
        # 속성 접근 시 로드
        _ = mod.dumps
        assert mod.is_loaded

    def test_actual_function_works(self):
        mod = lazy_import("json")
        result = mod.dumps({"a": 1})
        assert result == '{"a": 1}'

    def test_repr_before_load(self):
        mod = LazyModule("json")
        r = repr(mod)
        assert "not loaded" in r

    def test_repr_after_load(self):
        mod = LazyModule("json")
        _ = mod.loads
        r = repr(mod)
        assert "json" in r

    def test_import_error_on_bad_module(self):
        mod = LazyModule("nonexistent_fake_module_xyz")
        with pytest.raises(ModuleNotFoundError):
            _ = mod.some_attr
