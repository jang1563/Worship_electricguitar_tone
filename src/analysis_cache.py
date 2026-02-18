"""
오프라인 분석 캐시

YouTube 메타데이터 및 오디오 분석 결과를 SQLite에 캐시하여
반복 분석 시 시간을 절약합니다.
"""

import json
import sqlite3
import hashlib
import logging
import time
from pathlib import Path
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = Path(__file__).parent.parent / ".cache" / "analysis_cache.db"
DEFAULT_TTL = 7 * 24 * 3600  # 7일


class AnalysisCache:
    """SQLite 기반 분석 결과 캐시"""

    def __init__(self, db_path: Optional[Path] = None, ttl: int = DEFAULT_TTL):
        self.db_path = db_path or DEFAULT_DB_PATH
        self.ttl = ttl
        self._ensure_db()

    def _ensure_db(self) -> None:
        """DB 파일 및 테이블 생성"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS cache (
                    key TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    data TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_cache_category
                ON cache(category)
            """)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    @staticmethod
    def _make_key(category: str, identifier: str) -> str:
        """캐시 키 생성"""
        raw = f"{category}:{identifier}"
        return hashlib.sha256(raw.encode()).hexdigest()

    def get(self, category: str, identifier: str) -> Optional[Dict[str, Any]]:
        """
        캐시 조회

        Args:
            category: "youtube_meta", "audio_analysis", "tone_recommendation"
            identifier: YouTube URL, 파일 해시 등

        Returns:
            캐시된 데이터 또는 None
        """
        key = self._make_key(category, identifier)
        now = time.time()

        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM cache WHERE key = ? AND expires_at > ?",
                (key, now),
            ).fetchone()

        if row:
            logger.debug(f"Cache hit: {category}/{identifier[:30]}")
            return json.loads(row[0])

        return None

    def put(
        self,
        category: str,
        identifier: str,
        data: Dict[str, Any],
        ttl: Optional[int] = None,
    ) -> None:
        """
        캐시 저장

        Args:
            category: 카테고리
            identifier: 식별자
            data: 저장할 데이터 (JSON 직렬화 가능)
            ttl: TTL 초 (None이면 기본값)
        """
        key = self._make_key(category, identifier)
        now = time.time()
        expires = now + (ttl or self.ttl)

        with self._connect() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO cache (key, category, data, created_at, expires_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (key, category, json.dumps(data, ensure_ascii=False), now, expires),
            )
        logger.debug(f"Cache put: {category}/{identifier[:30]}")

    def invalidate(self, category: str, identifier: str) -> bool:
        """특정 캐시 항목 삭제"""
        key = self._make_key(category, identifier)
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM cache WHERE key = ?", (key,))
            return cursor.rowcount > 0

    def clear_category(self, category: str) -> int:
        """카테고리 전체 캐시 삭제"""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM cache WHERE category = ?", (category,))
            return cursor.rowcount

    def clear_expired(self) -> int:
        """만료된 캐시 정리"""
        now = time.time()
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM cache WHERE expires_at <= ?", (now,))
            count = cursor.rowcount
        if count:
            logger.info(f"Cleared {count} expired cache entries")
        return count

    def clear_all(self) -> int:
        """전체 캐시 삭제"""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM cache")
            return cursor.rowcount

    def stats(self) -> Dict[str, Any]:
        """캐시 통계"""
        now = time.time()
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
            valid = conn.execute(
                "SELECT COUNT(*) FROM cache WHERE expires_at > ?", (now,)
            ).fetchone()[0]
            categories = conn.execute(
                "SELECT category, COUNT(*) FROM cache GROUP BY category"
            ).fetchall()

        return {
            "total_entries": total,
            "valid_entries": valid,
            "expired_entries": total - valid,
            "categories": {cat: cnt for cat, cnt in categories},
            "db_size_kb": round(self.db_path.stat().st_size / 1024, 1)
            if self.db_path.exists()
            else 0,
        }


# 싱글톤 인스턴스
_cache_instance: Optional[AnalysisCache] = None


def get_cache() -> AnalysisCache:
    """싱글톤 캐시 인스턴스 반환"""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = AnalysisCache()
    return _cache_instance
