"""
A/B 프리셋 비교 UI 컴포넌트

두 프리셋(또는 스냅샷)을 나란히 비교하여 차이점을 시각적으로 보여줍니다.
"""

import streamlit as st
from typing import Dict, List, Any, Optional


def render_preset_comparison(
    preset_a: Optional[Dict[str, Any]] = None,
    preset_b: Optional[Dict[str, Any]] = None,
    name_a: str = "Preset A",
    name_b: str = "Preset B",
) -> None:
    """
    두 프리셋을 나란히 비교

    Args:
        preset_a: 첫 번째 프리셋 (signal_chain 포함)
        preset_b: 두 번째 프리셋
        name_a: A 이름
        name_b: B 이름
    """
    st.subheader("🔄 A/B 프리셋 비교")

    if not preset_a or not preset_b:
        st.caption("비교할 프리셋 2개를 선택해주세요.")
        return

    chain_a = preset_a.get("signal_chain", [])
    chain_b = preset_b.get("signal_chain", [])

    # 헤더
    col1, col2, col3 = st.columns([2, 1, 2])
    with col1:
        st.markdown(f"### 🅰️ {name_a}")
    with col2:
        st.markdown("### vs")
    with col3:
        st.markdown(f"### 🅱️ {name_b}")

    # 블록 타입 통합
    all_types = _get_all_block_types(chain_a, chain_b)

    for block_type in all_types:
        block_a = _find_block(chain_a, block_type)
        block_b = _find_block(chain_b, block_type)

        type_label = _block_type_label(block_type)
        st.markdown(f"**{type_label}**")

        col1, col2, col3 = st.columns([2, 1, 2])

        with col1:
            if block_a:
                _render_block_card(block_a)
            else:
                st.caption("—")

        with col2:
            # 차이 표시
            if block_a and block_b:
                diffs = _compare_blocks(block_a, block_b)
                if diffs:
                    for diff in diffs:
                        st.caption(f"↔ {diff}")
                else:
                    st.caption("✅ 동일")
            else:
                st.caption("➕/➖")

        with col3:
            if block_b:
                _render_block_card(block_b)
            else:
                st.caption("—")

        st.divider()


def _get_all_block_types(chain_a: list, chain_b: list) -> List[str]:
    """두 체인의 모든 블록 타입을 순서대로 반환"""
    seen = set()
    result = []
    for block in chain_a + chain_b:
        t = block.get("type", "unknown")
        if t not in seen:
            seen.add(t)
            result.append(t)
    return result


def _find_block(chain: list, block_type: str) -> Optional[Dict]:
    """체인에서 해당 타입의 블록 찾기"""
    for block in chain:
        if block.get("type", "") == block_type:
            return block
    return None


def _block_type_label(block_type: str) -> str:
    """블록 타입 한국어 레이블"""
    labels = {
        "dynamics": "🎚️ 다이나믹스",
        "distortion": "🔥 디스토션",
        "amp": "🔊 앰프",
        "cab": "📦 캐비닛",
        "eq": "📊 EQ",
        "modulation": "🌀 모듈레이션",
        "delay": "⏱️ 딜레이",
        "reverb": "🌊 리버브",
        "volume": "🔈 볼륨",
        "wah": "🎤 와",
    }
    return labels.get(block_type, f"🔧 {block_type}")


def _render_block_card(block: Dict) -> None:
    """블록 정보 카드 렌더링"""
    model = block.get("model", "unknown")
    on = block.get("on", True)
    settings = block.get("settings", {})

    status = "🟢" if on else "🔴"
    st.markdown(f"{status} **{model}**")

    if settings:
        params = ", ".join(f"{k}: {v}" for k, v in list(settings.items())[:4])
        st.caption(params)


def _compare_blocks(block_a: Dict, block_b: Dict) -> List[str]:
    """두 블록의 차이점 반환"""
    diffs = []

    if block_a.get("model") != block_b.get("model"):
        diffs.append("모델 다름")

    if block_a.get("on") != block_b.get("on"):
        diffs.append("ON/OFF 다름")

    settings_a = block_a.get("settings", {})
    settings_b = block_b.get("settings", {})
    all_keys = set(list(settings_a.keys()) + list(settings_b.keys()))

    for key in all_keys:
        val_a = settings_a.get(key)
        val_b = settings_b.get(key)
        if val_a != val_b:
            diffs.append(f"{key}")

    return diffs[:5]  # 최대 5개
