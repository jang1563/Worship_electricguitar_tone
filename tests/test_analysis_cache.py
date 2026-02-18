"""분석 캐시 모듈 테스트"""

import pytest
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.analysis_cache import AnalysisCache


@pytest.fixture
def cache(tmp_path):
    """테스트용 캐시 인스턴스 (임시 디렉토리)"""
    db_path = tmp_path / "test_cache.db"
    return AnalysisCache(db_path=db_path, ttl=3600)


class TestCacheBasicOps:
    """기본 CRUD 테스트"""

    def test_put_and_get(self, cache):
        """저장 후 조회"""
        data = {"title": "테스트 곡", "bpm": 120}
        cache.put("youtube_meta", "https://youtube.com/watch?v=test", data)

        result = cache.get("youtube_meta", "https://youtube.com/watch?v=test")
        assert result is not None
        assert result["title"] == "테스트 곡"
        assert result["bpm"] == 120

    def test_get_nonexistent_returns_none(self, cache):
        """존재하지 않는 항목 → None"""
        result = cache.get("youtube_meta", "nonexistent_url")
        assert result is None

    def test_overwrite_existing(self, cache):
        """기존 항목 덮어쓰기"""
        cache.put("test", "key1", {"v": 1})
        cache.put("test", "key1", {"v": 2})

        result = cache.get("test", "key1")
        assert result["v"] == 2

    def test_different_categories_independent(self, cache):
        """카테고리별 독립"""
        cache.put("meta", "url1", {"type": "meta"})
        cache.put("audio", "url1", {"type": "audio"})

        meta = cache.get("meta", "url1")
        audio = cache.get("audio", "url1")
        assert meta["type"] == "meta"
        assert audio["type"] == "audio"


class TestCacheTTL:
    """TTL 만료 테스트"""

    def test_expired_entry_returns_none(self, tmp_path):
        """만료된 항목 → None"""
        cache = AnalysisCache(db_path=tmp_path / "ttl.db", ttl=1)
        cache.put("test", "key1", {"v": 1}, ttl=1)

        # 바로 조회 → 존재
        assert cache.get("test", "key1") is not None

        # 2초 후 → 만료
        time.sleep(2)
        assert cache.get("test", "key1") is None

    def test_clear_expired(self, tmp_path):
        """만료된 항목 정리"""
        cache = AnalysisCache(db_path=tmp_path / "expire.db", ttl=1)
        cache.put("test", "key1", {"v": 1}, ttl=1)
        cache.put("test", "key2", {"v": 2}, ttl=3600)

        time.sleep(2)
        cleared = cache.clear_expired()
        assert cleared >= 1

        # key2는 여전히 존재
        assert cache.get("test", "key2") is not None


class TestCacheManagement:
    """캐시 관리 테스트"""

    def test_invalidate(self, cache):
        """특정 항목 삭제"""
        cache.put("test", "key1", {"v": 1})
        assert cache.invalidate("test", "key1") is True
        assert cache.get("test", "key1") is None

    def test_invalidate_nonexistent(self, cache):
        """존재하지 않는 항목 삭제 → False"""
        assert cache.invalidate("test", "nonexistent") is False

    def test_clear_category(self, cache):
        """카테고리 전체 삭제"""
        cache.put("cat1", "a", {"v": 1})
        cache.put("cat1", "b", {"v": 2})
        cache.put("cat2", "c", {"v": 3})

        cleared = cache.clear_category("cat1")
        assert cleared == 2

        # cat2는 그대로
        assert cache.get("cat2", "c") is not None

    def test_clear_all(self, cache):
        """전체 캐시 삭제"""
        cache.put("a", "1", {"v": 1})
        cache.put("b", "2", {"v": 2})

        cleared = cache.clear_all()
        assert cleared == 2

    def test_stats(self, cache):
        """통계 반환"""
        cache.put("meta", "url1", {"v": 1})
        cache.put("audio", "url2", {"v": 2})

        stats = cache.stats()
        assert stats["total_entries"] == 2
        assert stats["valid_entries"] == 2
        assert "meta" in stats["categories"]
        assert "audio" in stats["categories"]
