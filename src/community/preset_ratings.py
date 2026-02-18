"""
프리셋 평가 및 검증

프리셋에 대한 평점 및 검증 기능을 제공합니다.
"""

from typing import Optional, Dict, Any, List
from datetime import datetime

from .preset_schema import CommunityPreset
from .preset_storage import get_storage, load_preset, save_preset


def add_rating(preset_id: str, rating: int) -> bool:
    """
    프리셋에 평점 추가

    Args:
        preset_id: 프리셋 ID
        rating: 평점 (1-5)

    Returns:
        성공 여부
    """
    if not 1 <= rating <= 5:
        return False

    preset = load_preset(preset_id)
    if not preset:
        return False

    # 평점 추가
    preset.community.add_rating(rating)

    # 저장
    save_preset(preset)

    # 인덱스 업데이트
    storage = get_storage()
    if preset_id in storage.index.entries:
        storage.index.entries[preset_id]["rating"] = preset.community.average_rating
        storage.index.entries[preset_id]["rating_count"] = preset.community.rating_count
        storage.index.save()

    return True


def get_average_rating(preset_id: str) -> Optional[float]:
    """
    프리셋 평균 평점 반환

    Args:
        preset_id: 프리셋 ID

    Returns:
        평균 평점 (없으면 None)
    """
    storage = get_storage()
    entry = storage.index.entries.get(preset_id)
    if entry:
        return entry.get("rating")
    return None


def verify_preset(preset_id: str, sounds_similar: bool) -> bool:
    """
    프리셋 검증 추가

    사용자가 "원본과 비슷하게 들리는지" 투표합니다.

    Args:
        preset_id: 프리셋 ID
        sounds_similar: 비슷하게 들리면 True

    Returns:
        성공 여부
    """
    preset = load_preset(preset_id)
    if not preset:
        return False

    # 검증 추가
    preset.community.add_verification(sounds_similar)

    # 저장
    save_preset(preset)

    # 인덱스 업데이트
    storage = get_storage()
    if preset_id in storage.index.entries:
        storage.index.entries[preset_id]["verified"] = preset.community.verification_ratio
        storage.index.save()

    return True


def add_comment(preset_id: str, comment: str, anonymous_id: Optional[str] = None) -> bool:
    """
    프리셋에 댓글 추가

    Args:
        preset_id: 프리셋 ID
        comment: 댓글 내용
        anonymous_id: 익명 사용자 ID (선택)

    Returns:
        성공 여부
    """
    if not comment or len(comment) > 500:
        return False

    preset = load_preset(preset_id)
    if not preset:
        return False

    # 댓글 추가
    preset.community.comments.append({
        "text": comment,
        "user_id": anonymous_id or "anonymous",
        "created_at": datetime.utcnow().isoformat() + "Z",
    })

    # 저장
    save_preset(preset)
    return True


def add_tag(preset_id: str, tag: str) -> bool:
    """
    프리셋에 태그 추가

    Args:
        preset_id: 프리셋 ID
        tag: 태그

    Returns:
        성공 여부
    """
    if not tag or len(tag) > 30:
        return False

    preset = load_preset(preset_id)
    if not preset:
        return False

    # 태그 정규화
    tag = tag.lower().strip()

    # 중복 확인
    if tag in preset.community.tags:
        return True

    # 태그 추가
    preset.community.tags.append(tag)

    # 저장
    save_preset(preset)

    # 인덱스 업데이트
    storage = get_storage()
    if preset_id in storage.index.entries:
        storage.index.entries[preset_id]["tags"] = preset.community.tags

        # 태그 인덱스 업데이트
        if tag not in storage.index.by_tag:
            storage.index.by_tag[tag] = []
        if preset_id not in storage.index.by_tag[tag]:
            storage.index.by_tag[tag].append(preset_id)

        storage.index.save()

    return True


def get_preset_stats(preset_id: str) -> Optional[Dict[str, Any]]:
    """
    프리셋 통계 반환

    Args:
        preset_id: 프리셋 ID

    Returns:
        통계 정보 딕셔너리
    """
    preset = load_preset(preset_id)
    if not preset:
        return None

    return {
        "average_rating": preset.community.average_rating,
        "rating_count": preset.community.rating_count,
        "ratings_distribution": _get_ratings_distribution(preset.community.ratings),
        "verification_ratio": preset.community.verification_ratio,
        "verified_count": preset.community.verified_count,
        "not_verified_count": preset.community.not_verified_count,
        "download_count": preset.community.download_count,
        "view_count": preset.community.view_count,
        "comment_count": len(preset.community.comments),
        "tag_count": len(preset.community.tags),
    }


def _get_ratings_distribution(ratings: List[int]) -> Dict[int, int]:
    """평점 분포 계산"""
    distribution = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for rating in ratings:
        if 1 <= rating <= 5:
            distribution[rating] += 1
    return distribution


def get_similar_presets(preset_id: str, limit: int = 5) -> List[Dict[str, Any]]:
    """
    유사한 프리셋 반환

    같은 카테고리, 태그, 앰프 모델 기반으로 유사 프리셋을 찾습니다.

    Args:
        preset_id: 기준 프리셋 ID
        limit: 최대 결과 수

    Returns:
        유사 프리셋 목록
    """
    preset = load_preset(preset_id)
    if not preset:
        return []

    storage = get_storage()

    # 같은 카테고리
    category = preset.metadata.category.value
    same_category = set(storage.index.by_category.get(category, []))
    same_category.discard(preset_id)

    # 같은 태그
    same_tags = set()
    for tag in preset.community.tags:
        tag_presets = storage.index.by_tag.get(tag.lower(), [])
        same_tags.update(tag_presets)
    same_tags.discard(preset_id)

    # 점수 계산
    scores: Dict[str, float] = {}
    amp_model = preset.settings.amp_model

    for pid in same_category | same_tags:
        other = storage.index.entries.get(pid, {})
        score = 0.0

        # 카테고리 일치
        if pid in same_category:
            score += 2.0

        # 태그 일치 수
        other_tags = set(other.get("tags", []))
        common_tags = len(set(preset.community.tags) & other_tags)
        score += common_tags * 1.0

        # 앰프 모델 일치
        if other.get("amp") == amp_model:
            score += 3.0

        # 평점 보정
        score += other.get("rating", 0) * 0.1

        scores[pid] = score

    # 정렬
    sorted_ids = sorted(scores.keys(), key=lambda x: -scores[x])

    # 결과 반환
    results = []
    for pid in sorted_ids[:limit]:
        entry = storage.index.entries.get(pid)
        if entry:
            results.append(entry)

    return results


def compare_presets(preset_id_1: str, preset_id_2: str) -> Optional[Dict[str, Any]]:
    """
    두 프리셋 비교

    두 프리셋의 파라미터 차이, 유사도 점수, 공통 이펙트 블록을 반환합니다.

    Args:
        preset_id_1: 첫 번째 프리셋 ID
        preset_id_2: 두 번째 프리셋 ID

    Returns:
        비교 결과 딕셔너리:
        - differences: 파라미터별 차이 목록
        - similarity_score: 0-100 유사도 점수
        - common_blocks: 공통 이펙트 블록 목록
    """
    preset1 = load_preset(preset_id_1)
    preset2 = load_preset(preset_id_2)

    if not preset1 or not preset2:
        return None

    # === 파라미터 차이 계산 ===
    differences: List[Dict[str, Any]] = []

    # 비교할 수치 파라미터 정의 (파라미터명, 최대값 - 유사도 계산용)
    numeric_params = [
        ("amp_drive", 10.0),
        ("amp_bass", 10.0),
        ("amp_mid", 10.0),
        ("amp_treble", 10.0),
        ("amp_presence", 10.0),
        ("amp_master", 10.0),
        ("amp_sag", 10.0),
        ("amp_bias", 10.0),
        ("cab_distance", 10.0),
        ("cab_low_cut", 500.0),
        ("cab_high_cut", 20000.0),
        ("tempo", 300.0),
    ]

    # 비교할 문자열 파라미터 정의
    string_params = ["amp_model", "cab_model", "cab_mic"]

    similarity_points = 0.0
    total_weight = 0.0

    # 문자열 파라미터 비교
    for param in string_params:
        val1 = getattr(preset1.settings, param, None)
        val2 = getattr(preset2.settings, param, None)
        is_same = val1 == val2

        # 앰프 모델은 가장 큰 영향을 미치므로 높은 가중치 부여
        weight = 15.0 if param == "amp_model" else 8.0
        total_weight += weight
        if is_same:
            similarity_points += weight

        if not is_same:
            differences.append({
                "parameter": param,
                "preset1_value": val1,
                "preset2_value": val2,
                "type": "categorical",
            })

    # 수치 파라미터 비교
    for param, max_val in numeric_params:
        val1 = getattr(preset1.settings, param, 0.0)
        val2 = getattr(preset2.settings, param, 0.0)
        diff = abs(val1 - val2)

        # 드라이브, EQ는 핵심 파라미터이므로 높은 가중치
        if param in ("amp_drive", "amp_bass", "amp_mid", "amp_treble"):
            weight = 5.0
        else:
            weight = 2.0

        total_weight += weight
        # 최대값 대비 차이 비율로 유사도 기여분 계산
        normalized_diff = min(diff / max_val, 1.0) if max_val > 0 else 0.0
        similarity_points += weight * (1.0 - normalized_diff)

        if diff > 0.01:  # 의미 있는 차이만 포함
            differences.append({
                "parameter": param,
                "preset1_value": round(val1, 2),
                "preset2_value": round(val2, 2),
                "difference": round(diff, 2),
                "type": "numeric",
            })

    # === 이펙트 블록 비교 ===
    chain1_blocks = {
        (b.block_type, b.model) for b in preset1.settings.signal_chain
    }
    chain2_blocks = {
        (b.block_type, b.model) for b in preset2.settings.signal_chain
    }

    common_blocks: List[Dict[str, str]] = [
        {"block_type": bt, "model": m}
        for bt, m in sorted(chain1_blocks & chain2_blocks)
    ]

    # 시그널 체인 유사도
    all_blocks = chain1_blocks | chain2_blocks
    if all_blocks:
        chain_weight = 10.0
        total_weight += chain_weight
        chain_similarity = len(chain1_blocks & chain2_blocks) / len(all_blocks)
        similarity_points += chain_weight * chain_similarity
    else:
        # 둘 다 빈 시그널 체인이면 동일 (가중치 없이)
        chain_weight = 10.0
        total_weight += chain_weight
        similarity_points += chain_weight

    # 시그널 체인 차이 추가
    only_in_1 = chain1_blocks - chain2_blocks
    only_in_2 = chain2_blocks - chain1_blocks
    if only_in_1 or only_in_2:
        differences.append({
            "parameter": "signal_chain",
            "only_in_preset1": [
                {"block_type": bt, "model": m} for bt, m in sorted(only_in_1)
            ],
            "only_in_preset2": [
                {"block_type": bt, "model": m} for bt, m in sorted(only_in_2)
            ],
            "type": "signal_chain",
        })

    # === 기타 정보 비교 ===
    guitar_weight = 5.0
    total_weight += guitar_weight
    if preset1.guitar.pickup_type == preset2.guitar.pickup_type:
        similarity_points += guitar_weight
    else:
        differences.append({
            "parameter": "guitar_pickup_type",
            "preset1_value": preset1.guitar.pickup_type.value,
            "preset2_value": preset2.guitar.pickup_type.value,
            "type": "categorical",
        })

    # === 유사도 점수 계산 (0-100) ===
    similarity_score = round(
        (similarity_points / total_weight * 100) if total_weight > 0 else 0, 1
    )

    return {
        "differences": differences,
        "similarity_score": similarity_score,
        "common_blocks": common_blocks,
        "preset1": preset1.get_summary(),
        "preset2": preset2.get_summary(),
    }


# === 테스트 ===

if __name__ == "__main__":
    print("=" * 60)
    print("Preset Ratings 테스트")
    print("=" * 60)

    # 테스트용 프리셋 ID (실제 저장된 프리셋이 있어야 함)
    from .preset_schema import create_preset_from_analysis
    from .preset_storage import save_preset as storage_save

    # 테스트 프리셋 생성
    preset = create_preset_from_analysis(
        settings_dict={
            "amp_model": "essex_a30",
            "amp_drive": 5.5,
            "cab_model": "2x12_silver_bell",
            "tempo": 120,
        },
        song_title="Test Song",
        artist="Test Artist",
        category="modern_worship",
        tags=["test", "modern"],
    )

    preset_id = storage_save(preset)
    print(f"테스트 프리셋 ID: {preset_id}")

    # 평점 추가
    for rating in [4, 5, 4, 5, 3]:
        add_rating(preset_id, rating)

    # 검증 추가
    for _ in range(7):
        verify_preset(preset_id, True)
    for _ in range(3):
        verify_preset(preset_id, False)

    # 태그 추가
    add_tag(preset_id, "hillsong")
    add_tag(preset_id, "anthem")

    # 댓글 추가
    add_comment(preset_id, "Great tone for modern worship!")

    # 통계 확인
    stats = get_preset_stats(preset_id)
    if stats:
        print(f"\n프리셋 통계:")
        for key, value in stats.items():
            print(f"  {key}: {value}")
