"""
프리셋 로컬 저장소

프리셋을 로컬 파일 시스템에 저장하고 검색하는 기능을 제공합니다.
"""

import json
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

_PRESET_ID_PATTERN = re.compile(r"^[a-f0-9]{1,64}$")

from .preset_schema import CommunityPreset, PresetCategory


# === 저장소 경로 ===

def get_storage_root() -> Path:
    """저장소 루트 경로 반환"""
    # 홈 디렉토리 아래 .worship_tone_assistant/presets
    root = Path.home() / ".worship_tone_assistant" / "presets"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _validate_preset_id(preset_id: str) -> None:
    """preset_id가 안전한 hex 문자열인지 검증 (path traversal 방지)"""
    if not preset_id or not _PRESET_ID_PATTERN.match(preset_id):
        raise ValueError(f"Invalid preset_id format: {preset_id!r}")


def get_preset_path(preset_id: str) -> Path:
    """프리셋 파일 경로 반환 (샤딩)"""
    _validate_preset_id(preset_id)
    root = get_storage_root()
    # 첫 2자로 샤딩
    shard = preset_id[:2]
    shard_dir = root / "data" / shard
    shard_dir.mkdir(parents=True, exist_ok=True)
    return shard_dir / f"{preset_id}.json"


def get_index_path() -> Path:
    """인덱스 파일 경로 반환"""
    return get_storage_root() / "index.json"


# === 인덱스 관리 ===

class PresetIndex:
    """프리셋 검색 인덱스"""

    def __init__(self):
        self.entries: Dict[str, Dict[str, Any]] = {}
        self.by_category: Dict[str, List[str]] = {}
        self.by_artist: Dict[str, List[str]] = {}
        self.by_tag: Dict[str, List[str]] = {}
        self.last_updated: str = ""

    def load(self) -> None:
        """인덱스 로드"""
        index_path = get_index_path()
        if index_path.exists():
            with open(index_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.entries = data.get("entries", {})
                self.by_category = data.get("by_category", {})
                self.by_artist = data.get("by_artist", {})
                self.by_tag = data.get("by_tag", {})
                self.last_updated = data.get("last_updated", "")

    def save(self) -> None:
        """인덱스 저장"""
        self.last_updated = datetime.utcnow().isoformat() + "Z"
        index_path = get_index_path()
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump({
                "entries": self.entries,
                "by_category": self.by_category,
                "by_artist": self.by_artist,
                "by_tag": self.by_tag,
                "last_updated": self.last_updated,
            }, f, indent=2, ensure_ascii=False)

    def add_preset(self, preset: CommunityPreset) -> None:
        """프리셋 인덱스에 추가"""
        preset_id = preset.metadata.preset_id
        summary = preset.get_summary()

        # 메인 엔트리 추가
        self.entries[preset_id] = summary

        # 카테고리 인덱스
        category = preset.metadata.category.value
        if category not in self.by_category:
            self.by_category[category] = []
        if preset_id not in self.by_category[category]:
            self.by_category[category].append(preset_id)

        # 아티스트 인덱스
        artist = preset.source.artist
        if artist:
            artist_key = artist.lower()
            if artist_key not in self.by_artist:
                self.by_artist[artist_key] = []
            if preset_id not in self.by_artist[artist_key]:
                self.by_artist[artist_key].append(preset_id)

        # 태그 인덱스
        for tag in preset.community.tags:
            tag_key = tag.lower()
            if tag_key not in self.by_tag:
                self.by_tag[tag_key] = []
            if preset_id not in self.by_tag[tag_key]:
                self.by_tag[tag_key].append(preset_id)

    def remove_preset(self, preset_id: str) -> None:
        """프리셋 인덱스에서 제거"""
        if preset_id in self.entries:
            del self.entries[preset_id]

        # 모든 인덱스에서 제거
        for category_list in self.by_category.values():
            if preset_id in category_list:
                category_list.remove(preset_id)

        for artist_list in self.by_artist.values():
            if preset_id in artist_list:
                artist_list.remove(preset_id)

        for tag_list in self.by_tag.values():
            if preset_id in tag_list:
                tag_list.remove(preset_id)

    def search(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        artist: Optional[str] = None,
        tags: Optional[List[str]] = None,
        min_rating: float = 0.0,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """프리셋 검색"""
        # 후보 ID 수집
        candidate_ids = set(self.entries.keys())

        # 카테고리 필터
        if category:
            category_ids = set(self.by_category.get(category, []))
            candidate_ids &= category_ids

        # 아티스트 필터
        if artist:
            artist_ids = set(self.by_artist.get(artist.lower(), []))
            candidate_ids &= artist_ids

        # 태그 필터
        if tags:
            for tag in tags:
                tag_ids = set(self.by_tag.get(tag.lower(), []))
                candidate_ids &= tag_ids

        # 텍스트 검색 (이름, 아티스트, 태그)
        if query:
            query_lower = query.lower()
            text_matches = set()
            for preset_id, summary in self.entries.items():
                name = summary.get("name", "").lower()
                tags_str = " ".join(summary.get("tags", []))
                if query_lower in name or query_lower in tags_str:
                    text_matches.add(preset_id)
            candidate_ids &= text_matches

        # 평점 필터
        results = []
        for preset_id in candidate_ids:
            summary = self.entries.get(preset_id, {})
            if summary.get("rating", 0) >= min_rating:
                results.append(summary)

        # 정렬 (평점 → 다운로드 → 최신순)
        results.sort(
            key=lambda x: (
                -x.get("rating", 0),
                -x.get("downloads", 0),
                x.get("created", ""),
            )
        )

        return results[:limit]


# === 저장소 클래스 ===

class PresetStorage:
    """프리셋 저장소"""

    def __init__(self):
        self.index = PresetIndex()
        self.index.load()

    def save_preset(self, preset: CommunityPreset) -> str:
        """
        프리셋 저장

        Returns:
            저장된 프리셋 ID
        """
        preset_id = preset.metadata.preset_id
        preset_path = get_preset_path(preset_id)

        # 업데이트 시간 갱신
        preset.metadata.updated_at = datetime.utcnow().isoformat() + "Z"

        # 파일 저장
        with open(preset_path, "w", encoding="utf-8") as f:
            f.write(preset.to_json())

        # 인덱스 업데이트
        self.index.add_preset(preset)
        self.index.save()

        return preset_id

    def load_preset(self, preset_id: str) -> Optional[CommunityPreset]:
        """프리셋 로드"""
        preset_path = get_preset_path(preset_id)

        if not preset_path.exists():
            return None

        with open(preset_path, "r", encoding="utf-8") as f:
            return CommunityPreset.from_json(f.read())

    def delete_preset(self, preset_id: str) -> bool:
        """프리셋 삭제"""
        preset_path = get_preset_path(preset_id)

        if preset_path.exists():
            preset_path.unlink()
            self.index.remove_preset(preset_id)
            self.index.save()
            return True
        return False

    def search_presets(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        artist: Optional[str] = None,
        tags: Optional[List[str]] = None,
        min_rating: float = 0.0,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """프리셋 검색"""
        return self.index.search(
            query=query,
            category=category,
            artist=artist,
            tags=tags,
            min_rating=min_rating,
            limit=limit,
        )

    def get_all_categories(self) -> List[str]:
        """모든 카테고리 반환"""
        return list(self.index.by_category.keys())

    def get_all_artists(self) -> List[str]:
        """모든 아티스트 반환"""
        return list(self.index.by_artist.keys())

    def get_all_tags(self) -> List[str]:
        """모든 태그 반환"""
        return list(self.index.by_tag.keys())

    def get_preset_count(self) -> int:
        """저장된 프리셋 수 반환"""
        return len(self.index.entries)

    def get_recent_presets(self, limit: int = 10) -> List[Dict[str, Any]]:
        """최근 프리셋 반환"""
        entries = list(self.index.entries.values())
        entries.sort(key=lambda x: x.get("created", ""), reverse=True)
        return entries[:limit]

    def get_top_rated_presets(self, limit: int = 10) -> List[Dict[str, Any]]:
        """최고 평점 프리셋 반환"""
        entries = [
            e for e in self.index.entries.values()
            if e.get("rating_count", 0) >= 3  # 최소 3개 평가
        ]
        entries.sort(key=lambda x: -x.get("rating", 0))
        return entries[:limit]

    def get_top_rated(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        평균 평점 기준 상위 프리셋 반환 (트렌딩/인기 정렬)

        평가 수와 관계없이 average_rating 내림차순으로 정렬합니다.
        동일 평점인 경우 rating_count가 높은 순서로 정렬합니다.

        Args:
            limit: 최대 반환 수

        Returns:
            평점순 프리셋 요약 목록
        """
        entries = list(self.index.entries.values())
        entries.sort(
            key=lambda x: (-x.get("rating", 0), -x.get("rating_count", 0))
        )
        return entries[:limit]

    def get_most_downloaded(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        다운로드 수 기준 상위 프리셋 반환

        download_count 내림차순으로 정렬합니다.
        동일 다운로드 수인 경우 평점이 높은 순서로 정렬합니다.

        Args:
            limit: 최대 반환 수

        Returns:
            다운로드순 프리셋 요약 목록
        """
        entries = list(self.index.entries.values())
        entries.sort(
            key=lambda x: (-x.get("downloads", 0), -x.get("rating", 0))
        )
        return entries[:limit]

    def get_recently_added(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        최근 추가된 프리셋 반환

        created_at 내림차순으로 정렬합니다.

        Args:
            limit: 최대 반환 수

        Returns:
            최신순 프리셋 요약 목록
        """
        entries = list(self.index.entries.values())
        entries.sort(key=lambda x: x.get("created", ""), reverse=True)
        return entries[:limit]

    def find_duplicates(self, preset: CommunityPreset) -> List[str]:
        """
        중복 프리셋 탐지

        다음 기준으로 잠재적 중복을 찾습니다:
        1. 콘텐츠 해시 일치 (설정 기반 해시가 동일)
        2. 같은 youtube_url + 유사한 guitar_type 조합

        Args:
            preset: 중복 검사 대상 프리셋

        Returns:
            잠재적 중복 프리셋 ID 목록
        """
        duplicate_ids: List[str] = []
        target_id = preset.metadata.preset_id  # 해시 기반 ID

        # 1. 해시 기반 매칭: preset_id는 settings의 content_hash이므로
        #    동일 ID가 이미 인덱스에 존재하면 완전 중복 (설정이 동일함)
        if target_id in self.index.entries:
            duplicate_ids.append(target_id)

        # 2. YouTube URL + 유사 기타 타입 매칭
        for existing_id, entry in self.index.entries.items():
            # 이미 해시 매칭으로 추가된 경우 제외
            if existing_id == target_id:
                continue

            existing_preset = self.load_preset(existing_id)
            if not existing_preset:
                continue

            same_youtube = (
                preset.source.youtube_url
                and existing_preset.source.youtube_url
                and preset.source.youtube_url == existing_preset.source.youtube_url
            )

            similar_guitar = (
                preset.guitar.pickup_type == existing_preset.guitar.pickup_type
            )

            if same_youtube and similar_guitar:
                duplicate_ids.append(existing_id)

        return duplicate_ids

    def increment_download_count(self, preset_id: str) -> None:
        """다운로드 카운트 증가"""
        if preset_id in self.index.entries:
            self.index.entries[preset_id]["downloads"] = \
                self.index.entries[preset_id].get("downloads", 0) + 1
            self.index.save()

    def rebuild_index(self) -> int:
        """인덱스 재구축"""
        data_dir = get_storage_root() / "data"
        if not data_dir.exists():
            return 0

        # 인덱스 초기화
        self.index = PresetIndex()
        count = 0

        # 모든 프리셋 파일 스캔
        for shard_dir in data_dir.iterdir():
            if shard_dir.is_dir():
                for preset_file in shard_dir.glob("*.json"):
                    try:
                        with open(preset_file, "r", encoding="utf-8") as f:
                            preset = CommunityPreset.from_json(f.read())
                            self.index.add_preset(preset)
                            count += 1
                    except Exception as e:
                        print(f"Error loading {preset_file}: {e}")

        self.index.save()
        return count


# === 헬퍼 함수 ===

# 전역 저장소 인스턴스
_storage: Optional[PresetStorage] = None


def get_storage() -> PresetStorage:
    """저장소 인스턴스 반환"""
    global _storage
    if _storage is None:
        _storage = PresetStorage()
    return _storage


def save_preset(preset: CommunityPreset) -> str:
    """프리셋 저장"""
    return get_storage().save_preset(preset)


def load_preset(preset_id: str) -> Optional[CommunityPreset]:
    """프리셋 로드"""
    return get_storage().load_preset(preset_id)


def search_presets(
    query: Optional[str] = None,
    category: Optional[str] = None,
    artist: Optional[str] = None,
    tags: Optional[List[str]] = None,
    min_rating: float = 0.0,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """프리셋 검색"""
    return get_storage().search_presets(
        query=query,
        category=category,
        artist=artist,
        tags=tags,
        min_rating=min_rating,
        limit=limit,
    )


def get_top_rated(limit: int = 10) -> List[Dict[str, Any]]:
    """평균 평점 기준 상위 프리셋 반환"""
    return get_storage().get_top_rated(limit=limit)


def get_most_downloaded(limit: int = 10) -> List[Dict[str, Any]]:
    """다운로드 수 기준 상위 프리셋 반환"""
    return get_storage().get_most_downloaded(limit=limit)


def get_recently_added(limit: int = 10) -> List[Dict[str, Any]]:
    """최근 추가된 프리셋 반환"""
    return get_storage().get_recently_added(limit=limit)


def find_duplicates(preset: CommunityPreset) -> List[str]:
    """중복 프리셋 탐지"""
    return get_storage().find_duplicates(preset)


# === 테스트 ===

if __name__ == "__main__":
    from .preset_schema import create_preset_from_analysis

    print("=" * 60)
    print("PresetStorage 테스트")
    print("=" * 60)

    # 저장소 초기화
    storage = PresetStorage()
    print(f"저장소 위치: {get_storage_root()}")
    print(f"현재 프리셋 수: {storage.get_preset_count()}")

    # 테스트 프리셋 생성 및 저장
    preset = create_preset_from_analysis(
        settings_dict={
            "amp_model": "litigator",
            "amp_drive": 4.5,
            "cab_model": "2x12_silver_bell",
            "tempo": 72,
        },
        youtube_url="https://www.youtube.com/watch?v=test123",
        song_title="Amazing Grace",
        artist="Hillsong",
        category="ambient",
        tags=["ambient", "swells", "pad"],
    )

    preset_id = storage.save_preset(preset)
    print(f"\n저장된 프리셋 ID: {preset_id}")

    # 프리셋 로드
    loaded = storage.load_preset(preset_id)
    if loaded:
        print(f"로드된 프리셋: {loaded.get_display_name()}")

    # 검색 테스트
    results = storage.search_presets(category="ambient")
    print(f"\n앰비언트 카테고리 검색 결과: {len(results)}개")

    results = storage.search_presets(tags=["pad"])
    print(f"'pad' 태그 검색 결과: {len(results)}개")

    print(f"\n최종 프리셋 수: {storage.get_preset_count()}")
