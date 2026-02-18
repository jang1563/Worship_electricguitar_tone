"""
커뮤니티 프리셋 스키마

프리셋 공유를 위한 데이터 모델을 정의합니다.
"""

import hashlib
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Dict, List, Optional, Any
from enum import Enum


class PresetCategory(Enum):
    """프리셋 카테고리"""
    AMBIENT = "ambient"
    MODERN_WORSHIP = "modern_worship"
    BLUESY_ROCK = "bluesy_rock"
    TRADITIONAL = "traditional"
    HIGH_ENERGY = "high_energy"
    CLEAN = "clean"
    CRUNCH = "crunch"
    LEAD = "lead"


class GuitarPickupType(Enum):
    """기타 픽업 타입"""
    SSS = "sss"
    HSS = "hss"
    HH = "hh"
    P90 = "p90"
    SINGLE = "single"


@dataclass
class PresetSource:
    """
    프리셋 출처 정보

    YouTube 영상이나 곡 정보를 저장합니다.
    """
    youtube_video_id: Optional[str] = None  # YouTube Video ID만 저장
    youtube_url: Optional[str] = None       # 전체 URL (편의용)
    song_title: Optional[str] = None
    artist: Optional[str] = None
    album: Optional[str] = None
    timestamp_start: Optional[float] = None  # 분석 시작 지점 (초)
    timestamp_end: Optional[float] = None    # 분석 종료 지점 (초)
    description: Optional[str] = None        # 사용자 설명

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        return {k: v for k, v in asdict(self).items() if v is not None}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PresetSource":
        """딕셔너리에서 생성"""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class PresetGuitar:
    """
    기타 정보

    분석에 사용된 기타의 특성을 저장합니다.
    """
    pickup_type: GuitarPickupType = GuitarPickupType.SSS
    guitar_model: Optional[str] = None       # "Fender Stratocaster"
    pickup_position: Optional[str] = None    # "neck", "middle", "bridge"
    capo: Optional[int] = None               # 카포 위치 (0 = 없음)
    tuning: str = "standard"                 # "standard", "drop_d", "half_step_down"

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        d = asdict(self)
        d["pickup_type"] = self.pickup_type.value
        return {k: v for k, v in d.items() if v is not None}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PresetGuitar":
        """딕셔너리에서 생성"""
        if "pickup_type" in data and isinstance(data["pickup_type"], str):
            data["pickup_type"] = GuitarPickupType(data["pickup_type"])
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class EffectBlockSettings:
    """개별 이펙트 블록 설정"""
    block_type: str              # "amp", "cab", "delay", etc.
    model: str                   # "litigator", "glitz", etc.
    enabled: bool = True
    parameters: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EffectBlockSettings":
        return cls(**data)


@dataclass
class PresetSettings:
    """
    POD Go 세팅

    실제 POD Go 파라미터들을 저장합니다.
    """
    # 앰프 설정
    amp_model: str = "litigator"
    amp_drive: float = 5.0
    amp_bass: float = 5.0
    amp_mid: float = 5.0
    amp_treble: float = 5.0
    amp_presence: float = 5.0
    amp_master: float = 5.0
    amp_sag: float = 5.0
    amp_bias: float = 6.0

    # 캐비닛 설정
    cab_model: str = "2x12_silver_bell"
    cab_mic: str = "57_dynamic"
    cab_distance: float = 2.0
    cab_low_cut: float = 80.0
    cab_high_cut: float = 8000.0

    # 이펙트 체인
    signal_chain: List[EffectBlockSettings] = field(default_factory=list)

    # 스냅샷
    snapshots: List[Dict[str, Any]] = field(default_factory=list)

    # 템포
    tempo: float = 120.0

    # 전체 HLX JSON (있는 경우)
    hlx_json: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        d = asdict(self)
        d["signal_chain"] = [b.to_dict() if hasattr(b, 'to_dict') else b for b in self.signal_chain]
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PresetSettings":
        """딕셔너리에서 생성"""
        if "signal_chain" in data:
            data["signal_chain"] = [
                EffectBlockSettings.from_dict(b) if isinstance(b, dict) else b
                for b in data["signal_chain"]
            ]
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    def generate_content_hash(self) -> str:
        """설정 내용 기반 해시 생성 (중복 방지용)"""
        # HLX JSON이 있으면 그것 기반, 아니면 핵심 설정 기반
        if self.hlx_json:
            content = self.hlx_json
        else:
            content = json.dumps({
                "amp": self.amp_model,
                "cab": self.cab_model,
                "drive": round(self.amp_drive, 1),
                "chain": [b.to_dict() for b in self.signal_chain],
            }, sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()[:16]


@dataclass
class PresetCommunity:
    """
    커뮤니티 메타데이터

    평가, 검증, 다운로드 수 등을 저장합니다.
    """
    # 평가
    ratings: List[int] = field(default_factory=list)  # 1-5점 목록
    average_rating: float = 0.0
    rating_count: int = 0

    # 검증 (실제로 비슷한 소리가 나는지)
    verified_count: int = 0           # "비슷하게 들린다" 투표
    not_verified_count: int = 0       # "비슷하지 않다" 투표
    verification_ratio: float = 0.0   # 검증 비율

    # 사용 통계
    download_count: int = 0
    view_count: int = 0

    # 태그
    tags: List[str] = field(default_factory=list)

    # 댓글 (간단한 구현)
    comments: List[Dict[str, str]] = field(default_factory=list)

    def add_rating(self, rating: int) -> None:
        """평가 추가"""
        if 1 <= rating <= 5:
            self.ratings.append(rating)
            self.rating_count = len(self.ratings)
            self.average_rating = sum(self.ratings) / self.rating_count

    def add_verification(self, verified: bool) -> None:
        """검증 추가"""
        if verified:
            self.verified_count += 1
        else:
            self.not_verified_count += 1
        total = self.verified_count + self.not_verified_count
        self.verification_ratio = self.verified_count / total if total > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PresetCommunity":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class PresetMetadata:
    """프리셋 메타데이터"""
    preset_id: str                      # 고유 ID
    created_at: str                     # ISO 8601 형식
    updated_at: str                     # ISO 8601 형식
    version: int = 1                    # 스키마 버전
    category: PresetCategory = PresetCategory.MODERN_WORSHIP
    creator_id: Optional[str] = None    # 익명 ID (선택)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["category"] = self.category.value
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PresetMetadata":
        if "category" in data and isinstance(data["category"], str):
            data["category"] = PresetCategory(data["category"])
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class CommunityPreset:
    """
    커뮤니티 프리셋

    모든 프리셋 정보를 통합하는 메인 데이터 클래스입니다.
    """
    metadata: PresetMetadata
    source: PresetSource
    guitar: PresetGuitar
    settings: PresetSettings
    community: PresetCommunity

    @staticmethod
    def generate_id(settings: PresetSettings) -> str:
        """설정 기반 고유 ID 생성"""
        return settings.generate_content_hash()

    @classmethod
    def create(
        cls,
        settings: PresetSettings,
        source: Optional[PresetSource] = None,
        guitar: Optional[PresetGuitar] = None,
        category: PresetCategory = PresetCategory.MODERN_WORSHIP,
        tags: Optional[List[str]] = None,
    ) -> "CommunityPreset":
        """새 프리셋 생성"""
        preset_id = cls.generate_id(settings)
        now = datetime.utcnow().isoformat() + "Z"

        metadata = PresetMetadata(
            preset_id=preset_id,
            created_at=now,
            updated_at=now,
            category=category,
        )

        community = PresetCommunity(tags=tags or [])

        return cls(
            metadata=metadata,
            source=source or PresetSource(),
            guitar=guitar or PresetGuitar(),
            settings=settings,
            community=community,
        )

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        return {
            "metadata": self.metadata.to_dict(),
            "source": self.source.to_dict(),
            "guitar": self.guitar.to_dict(),
            "settings": self.settings.to_dict(),
            "community": self.community.to_dict(),
        }

    def to_json(self, pretty: bool = True) -> str:
        """JSON 문자열로 변환"""
        if pretty:
            return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CommunityPreset":
        """딕셔너리에서 생성"""
        return cls(
            metadata=PresetMetadata.from_dict(data["metadata"]),
            source=PresetSource.from_dict(data["source"]),
            guitar=PresetGuitar.from_dict(data["guitar"]),
            settings=PresetSettings.from_dict(data["settings"]),
            community=PresetCommunity.from_dict(data["community"]),
        )

    @classmethod
    def from_json(cls, json_str: str) -> "CommunityPreset":
        """JSON 문자열에서 생성"""
        return cls.from_dict(json.loads(json_str))

    def get_display_name(self) -> str:
        """표시용 이름 생성"""
        if self.source.song_title:
            if self.source.artist:
                return f"{self.source.song_title} - {self.source.artist}"
            return self.source.song_title
        return f"Preset {self.metadata.preset_id[:8]}"

    def get_summary(self) -> Dict[str, Any]:
        """요약 정보 반환"""
        return {
            "id": self.metadata.preset_id,
            "name": self.get_display_name(),
            "category": self.metadata.category.value,
            "amp": self.settings.amp_model,
            "rating": self.community.average_rating,
            "rating_count": self.community.rating_count,
            "verified": self.community.verification_ratio,
            "downloads": self.community.download_count,
            "tags": self.community.tags,
            "created": self.metadata.created_at,
        }


# === 헬퍼 함수 ===

def create_preset_from_analysis(
    settings_dict: Dict[str, Any],
    youtube_url: Optional[str] = None,
    song_title: Optional[str] = None,
    artist: Optional[str] = None,
    guitar_type: str = "sss",
    category: str = "modern_worship",
    tags: Optional[List[str]] = None,
) -> CommunityPreset:
    """
    분석 결과에서 커뮤니티 프리셋 생성

    Args:
        settings_dict: POD Go 설정 딕셔너리
        youtube_url: YouTube URL
        song_title: 곡 제목
        artist: 아티스트
        guitar_type: 기타 픽업 타입
        category: 프리셋 카테고리
        tags: 태그 목록

    Returns:
        CommunityPreset 객체
    """
    # 설정 변환
    settings = PresetSettings(
        amp_model=settings_dict.get("amp_model", "litigator"),
        amp_drive=settings_dict.get("amp_drive", 5.0),
        amp_bass=settings_dict.get("amp_bass", 5.0),
        amp_mid=settings_dict.get("amp_mid", 5.0),
        amp_treble=settings_dict.get("amp_treble", 5.0),
        amp_presence=settings_dict.get("amp_presence", 5.0),
        amp_master=settings_dict.get("amp_master", 5.0),
        amp_sag=settings_dict.get("amp_sag", 5.0),
        amp_bias=settings_dict.get("amp_bias", 6.0),
        cab_model=settings_dict.get("cab_model", "2x12_silver_bell"),
        cab_mic=settings_dict.get("cab_mic", "57_dynamic"),
        tempo=settings_dict.get("tempo", 120.0),
        hlx_json=settings_dict.get("hlx_json"),
    )

    # 시그널 체인 변환
    if "signal_chain" in settings_dict:
        settings.signal_chain = [
            EffectBlockSettings(
                block_type=b.get("type", "effect"),
                model=b.get("model", ""),
                enabled=b.get("enabled", True),
                parameters=b.get("parameters", {}),
            )
            for b in settings_dict["signal_chain"]
        ]

    # 출처 정보
    source = PresetSource(
        youtube_url=youtube_url,
        song_title=song_title,
        artist=artist,
    )

    # YouTube URL에서 Video ID 추출
    if youtube_url:
        import re
        match = re.search(r'(?:v=|/)([a-zA-Z0-9_-]{11})', youtube_url)
        if match:
            source.youtube_video_id = match.group(1)

    # 기타 정보
    guitar = PresetGuitar(
        pickup_type=GuitarPickupType(guitar_type) if guitar_type else GuitarPickupType.SSS,
    )

    # 카테고리
    try:
        preset_category = PresetCategory(category)
    except ValueError:
        preset_category = PresetCategory.MODERN_WORSHIP

    return CommunityPreset.create(
        settings=settings,
        source=source,
        guitar=guitar,
        category=preset_category,
        tags=tags,
    )


# === 테스트 ===

if __name__ == "__main__":
    print("=" * 60)
    print("CommunityPreset 테스트")
    print("=" * 60)

    # 테스트 프리셋 생성
    preset = create_preset_from_analysis(
        settings_dict={
            "amp_model": "litigator",
            "amp_drive": 4.5,
            "cab_model": "2x12_silver_bell",
            "tempo": 72,
        },
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        song_title="Test Worship Song",
        artist="Test Artist",
        category="ambient",
        tags=["ambient", "swells", "pad"],
    )

    print(f"프리셋 ID: {preset.metadata.preset_id}")
    print(f"표시 이름: {preset.get_display_name()}")
    print(f"\n요약:")
    for key, value in preset.get_summary().items():
        print(f"  {key}: {value}")

    print(f"\nJSON (일부):")
    print(preset.to_json()[:500] + "...")
