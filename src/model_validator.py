"""
POD Go 모델 ID 검증 모듈

data/pod_go_models.json 레퍼런스 데이터베이스를 사용하여
HLX 내보내기 시 실존 모델 ID인지 검증합니다.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Set, Optional, Tuple

logger = logging.getLogger(__name__)

_MODEL_DB: Optional[Dict] = None
_VALID_IDS: Optional[Set[str]] = None


def _load_model_db() -> Dict:
    """pod_go_models.json 로드 (캐시)"""
    global _MODEL_DB
    if _MODEL_DB is not None:
        return _MODEL_DB

    db_path = Path(__file__).parent.parent / "data" / "pod_go_models.json"
    try:
        with open(db_path, "r", encoding="utf-8") as f:
            _MODEL_DB = json.load(f)
        logger.debug(f"Loaded POD Go model DB from {db_path}")
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.warning(f"Failed to load pod_go_models.json: {e}")
        _MODEL_DB = {}

    return _MODEL_DB


def _build_valid_id_set() -> Set[str]:
    """모든 유효한 내부 모델 ID 집합 생성"""
    global _VALID_IDS
    if _VALID_IDS is not None:
        return _VALID_IDS

    db = _load_model_db()
    ids = set()

    # 앰프: 카테고리별 리스트 (clean, vox, marshall, highGain, ...)
    for category, amp_list in db.get("amps", {}).items():
        if isinstance(amp_list, list):
            for amp in amp_list:
                amp_id = amp.get("id", "") if isinstance(amp, dict) else ""
                if amp_id:
                    ids.add(amp_id)

    # 캐비닛: 카테고리별 딕셔너리 (guitar1x12, guitar2x12, ...)
    cabinets = db.get("cabinets", {})
    if isinstance(cabinets, dict):
        for cab_category in cabinets.values():
            if isinstance(cab_category, list):
                for cab in cab_category:
                    cab_id = cab.get("id", "") if isinstance(cab, dict) else ""
                    if cab_id:
                        ids.add(cab_id)

    # 마이크: 카테고리별 딕셔너리 (dynamic, condenser, ribbon)
    microphones = db.get("microphones", {})
    if isinstance(microphones, dict):
        for mic_category in microphones.values():
            if isinstance(mic_category, list):
                for mic in mic_category:
                    mic_id = mic.get("id", "") if isinstance(mic, dict) else ""
                    if mic_id:
                        ids.add(mic_id)

    # 이펙트: 카테고리별 리스트
    for category_key, fx_list in db.get("effects", {}).items():
        if isinstance(fx_list, list):
            for fx in fx_list:
                fx_id = fx.get("id", "") if isinstance(fx, dict) else ""
                if fx_id:
                    ids.add(fx_id)

    _VALID_IDS = ids
    logger.debug(f"Built valid ID set: {len(ids)} models")
    return _VALID_IDS


def validate_model_id(internal_name: str) -> Tuple[bool, str]:
    """
    내부 모델명이 pod_go_models.json에 존재하는지 검증

    Args:
        internal_name: 내부 모델명 (예: "litigator", "us_deluxe_nrm")

    Returns:
        (유효 여부, 메시지)
    """
    valid_ids = _build_valid_id_set()
    normalized = internal_name.lower().replace(" ", "_").replace("-", "_")

    if normalized in valid_ids:
        return True, f"'{internal_name}' 확인됨"

    # fuzzy 매칭 시도: 부분 일치
    close = [vid for vid in valid_ids if normalized in vid or vid in normalized]
    if close:
        return False, f"'{internal_name}' 미확인. 유사 모델: {', '.join(close[:3])}"

    return False, f"'{internal_name}' — POD Go 모델 DB에 없음"


def get_amp_info(internal_name: str) -> Optional[Dict]:
    """앰프 정보 조회 (이름, 원본 앰프, 카테고리)"""
    db = _load_model_db()
    normalized = internal_name.lower().replace(" ", "_").replace("-", "_")

    for category, amp_list in db.get("amps", {}).items():
        if not isinstance(amp_list, list):
            continue
        for amp in amp_list:
            if amp.get("id", "").lower() == normalized:
                return {
                    "name": amp.get("name", ""),
                    "based_on": amp.get("basedOn", ""),
                    "category": category,
                    "worship_rating": amp.get("worshipRating", 0),
                }
    return None


def get_worship_rated_amps(min_rating: int = 2) -> list:
    """워십용 추천 앰프 목록 (worshipRating 기반)"""
    db = _load_model_db()
    results = []

    for category, amp_list in db.get("amps", {}).items():
        if not isinstance(amp_list, list):
            continue
        for amp in amp_list:
            rating = amp.get("worshipRating", 0)
            if rating >= min_rating:
                results.append({
                    "id": amp["id"],
                    "name": amp.get("name", ""),
                    "based_on": amp.get("basedOn", ""),
                    "category": category,
                    "worship_rating": rating,
                })

    results.sort(key=lambda x: x["worship_rating"], reverse=True)
    return results
