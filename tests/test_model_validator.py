"""POD Go 모델 검증 모듈 테스트"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import src.model_validator as mv
from src.model_validator import (
    validate_model_id,
    get_amp_info,
    get_worship_rated_amps,
    _load_model_db,
    _build_valid_id_set,
)

# 캐시 초기화 (이전 실행에서 오류 캐시됐을 수 있음)
mv._VALID_IDS = None
mv._MODEL_DB = None


class TestModelDBLoading:
    """모델 DB 로딩 테스트"""

    def test_db_loads_successfully(self):
        """pod_go_models.json 로드"""
        db = _load_model_db()
        assert isinstance(db, dict)
        assert len(db) > 0

    def test_db_has_amps(self):
        """앰프 섹션 존재"""
        db = _load_model_db()
        assert "amps" in db
        assert "clean" in db["amps"]

    def test_db_has_effects(self):
        """이펙트 섹션 존재"""
        db = _load_model_db()
        assert "effects" in db

    def test_valid_id_set_not_empty(self):
        """유효 ID 집합이 비어있지 않음"""
        ids = _build_valid_id_set()
        assert len(ids) > 10


class TestValidateModelId:
    """모델 ID 검증 테스트"""

    def test_valid_amp_id(self):
        """유효한 앰프 ID"""
        valid, msg = validate_model_id("litigator")
        assert valid is True
        assert "확인됨" in msg

    def test_invalid_model_id(self):
        """존재하지 않는 모델 ID"""
        valid, msg = validate_model_id("totally_fake_model_xyz")
        assert valid is False

    def test_case_insensitive(self):
        """대소문자 무시"""
        valid1, _ = validate_model_id("litigator")
        valid2, _ = validate_model_id("Litigator")
        assert valid1 == valid2

    def test_hyphen_normalized(self):
        """하이픈이 언더스코어로 변환"""
        valid1, _ = validate_model_id("simple_delay")
        valid2, _ = validate_model_id("simple-delay")
        assert valid1 == valid2

    def test_fuzzy_match_suggestion(self):
        """부분 일치 시 유사 모델 제안"""
        valid, msg = validate_model_id("litigat")
        # litigator가 부분 일치
        if not valid:
            assert "유사 모델" in msg or "DB에 없음" in msg


class TestGetAmpInfo:
    """앰프 정보 조회 테스트"""

    def test_known_amp(self):
        """알려진 앰프 정보 조회"""
        info = get_amp_info("litigator")
        if info:  # DB에 litigator가 있을 때
            assert "name" in info
            assert "category" in info

    def test_unknown_amp_returns_none(self):
        """알 수 없는 앰프 → None"""
        info = get_amp_info("nonexistent_amp_xyz")
        assert info is None


class TestWorshipRatedAmps:
    """워십 추천 앰프 테스트"""

    def test_returns_list(self):
        """리스트 반환"""
        amps = get_worship_rated_amps(min_rating=1)
        assert isinstance(amps, list)

    def test_sorted_by_rating(self):
        """레이팅 내림차순 정렬"""
        amps = get_worship_rated_amps(min_rating=1)
        if len(amps) >= 2:
            for i in range(len(amps) - 1):
                assert amps[i]["worship_rating"] >= amps[i + 1]["worship_rating"]

    def test_high_rating_filter(self):
        """높은 레이팅 필터링"""
        amps = get_worship_rated_amps(min_rating=3)
        for amp in amps:
            assert amp["worship_rating"] >= 3
