"""
재사용 가능한 UI 컴포넌트

기타 셀렉터, 주파수 디스플레이, 에러 표시, 프리셋 카드 등
"""

import streamlit as st
from typing import Dict, List, Optional, Any
import traceback


# === 기타 모델 옵션 (브랜드별 그룹) ===

GUITAR_OPTIONS = [
    "--- Fender ---",
    "펜더 스트랫 SSS (멕시코/Player)",
    "펜더 스트랫 HSS",
    "펜더 텔레캐스터",
    "펜더 재즈마스터",
    "--- Gibson ---",
    "깁슨 레스폴 (HH)",
    "깁슨 SG (HH)",
    "깁슨 ES-335 (HH)",
    "--- PRS ---",
    "PRS Custom 24 (HH)",
    "PRS Silver Sky (SSS)",
    "--- Ibanez ---",
    "Ibanez AZ (HSS)",
    "Ibanez RG (HH)",
    "--- Music Man ---",
    "Music Man Cutlass (SSS)",
    "Music Man JP (HH)",
    "--- Suhr ---",
    "Suhr Classic S (SSS)",
    "Suhr Modern (HSH)",
    "--- ESP ---",
    "ESP E-II Eclipse (HH)",
    "--- Gretsch ---",
    "Gretsch Electromatic (Filtertron)",
    "--- 기타 ---",
    "P90 기타 (Casino 등)",
    "직접 입력",
]

# 셀렉터에서 구분선 제외
GUITAR_OPTIONS_SELECTABLE = [g for g in GUITAR_OPTIONS if not g.startswith("---")]


def parse_guitar_model(selection: str) -> str:
    """셀렉트 박스 선택값 → 내부 기타 모델 문자열"""
    mapping = {
        "펜더 스트랫 SSS (멕시코/Player)": "멕시코 펜더 스트랫 SSS",
        "펜더 스트랫 HSS": "펜더 스트랫 HSS",
        "펜더 텔레캐스터": "펜더 텔레캐스터",
        "펜더 재즈마스터": "펜더 재즈마스터",
        "깁슨 레스폴 (HH)": "깁슨 레스폴",
        "깁슨 SG (HH)": "깁슨 SG",
        "깁슨 ES-335 (HH)": "깁슨 ES-335",
        "PRS Custom 24 (HH)": "PRS Custom 24",
        "PRS Silver Sky (SSS)": "PRS Silver Sky",
        "Ibanez AZ (HSS)": "Ibanez AZ",
        "Ibanez RG (HH)": "Ibanez RG",
        "Music Man Cutlass (SSS)": "Music Man Cutlass",
        "Music Man JP (HH)": "Music Man JP",
        "Suhr Classic S (SSS)": "Suhr Classic S",
        "Suhr Modern (HSH)": "Suhr Modern",
        "ESP E-II Eclipse (HH)": "ESP E-II Eclipse",
        "Gretsch Electromatic (Filtertron)": "Gretsch Electromatic",
        "P90 기타 (Casino 등)": "Casino P90",
    }
    return mapping.get(selection, selection)


# === 스타일 이름 한국어 매핑 ===

STYLE_NAMES_KR = {
    "ambient": "앰비언트",
    "modern_worship": "모던 워십",
    "bluesy_rock": "블루지 락",
    "traditional": "전통 CCM",
    "high_energy": "하이 에너지",
}

CATEGORY_OPTIONS = {
    "ambient": "앰비언트",
    "modern_worship": "모던 워십",
    "bluesy_rock": "블루지 락",
    "traditional": "전통 CCM",
    "high_energy": "하이 에너지",
}


# === 주파수 디스플레이 (모바일 대응) ===

def render_frequency_display(spectral):
    """반응형 주파수 대역 표시 (세로 스택)"""
    bands = [
        ("저음 (Bass)", spectral.bass_ratio, "#4a90d9"),
        ("중저음 (Low-Mid)", spectral.low_mid_ratio, "#50b783"),
        ("중음 (Mid)", spectral.mid_ratio, "#f5a623"),
        ("중고음 (Hi-Mid)", spectral.high_mid_ratio, "#e85d75"),
        ("고음 (Treble)", spectral.treble_ratio, "#9b59b6"),
    ]

    for label, ratio, color in bands:
        pct = ratio * 100
        width = min(max(pct * 3, 4), 100)  # 시각적 스케일링
        st.markdown(f"""
        <div class="freq-bar-item">
            <span class="freq-bar-label">{label}</span>
            <div style="flex:1; background:#eee; border-radius:4px; height:20px;">
                <div class="freq-bar-fill" style="width:{width}%; background:{color};"></div>
            </div>
            <span class="freq-bar-value">{pct:.0f}%</span>
        </div>
        """, unsafe_allow_html=True)


# === 에러 표시 (사용자 친화적) ===

def render_error(error: Exception, context: str = "분석"):
    """사용자 친화적 에러 표시 (기술 상세는 접힘)"""
    error_type = type(error).__name__

    # 사용자 친화적 메시지 매핑
    friendly_messages = {
        "TimeoutError": "시간이 초과되었습니다. 네트워크 연결을 확인해주세요.",
        "ConnectionError": "서버에 연결할 수 없습니다. 네트워크를 확인해주세요.",
        "FileNotFoundError": "필요한 파일을 찾을 수 없습니다.",
        "ValueError": "입력값에 문제가 있습니다. 다시 확인해주세요.",
        "RuntimeError": str(error),
        "ImportError": "필요한 라이브러리가 설치되지 않았습니다.",
    }

    friendly_msg = friendly_messages.get(error_type, f"{context} 중 오류가 발생했습니다.")

    st.error(f"{friendly_msg}")

    with st.expander("문제 해결 방법"):
        troubleshoot = {
            "TimeoutError": "- 인터넷 연결 확인\n- VPN 사용 시 해제 후 재시도\n- 잠시 후 다시 시도",
            "ConnectionError": "- 인터넷 연결 확인\n- 방화벽 설정 확인",
            "ImportError": "- `pip install -r requirements.txt` 실행\n- 가상환경 활성화 확인",
        }
        st.markdown(troubleshoot.get(error_type, "- 잠시 후 다시 시도해주세요\n- 문제가 지속되면 관리자에게 문의하세요"))

    with st.expander("기술 상세 (개발자용)"):
        st.code(traceback.format_exc())


# === 타임라인 시각화 ===

SECTION_COLORS = {
    "Intro": "#3498db",
    "Verse": "#2ecc71",
    "Chorus": "#e74c3c",
    "Bridge": "#9b59b6",
    "Outro": "#95a5a6",
    "Pre-Chorus": "#f39c12",
    "Interlude": "#1abc9c",
}


def render_timeline(section_profiles, total_duration: float = None):
    """곡 구조 타임라인 바"""
    if not section_profiles:
        return

    if total_duration is None:
        total_duration = max(p.section.end_time for p in section_profiles)
    if total_duration <= 0:
        return

    segments_html = ""
    for p in section_profiles:
        sec = p.section
        width_pct = (sec.duration / total_duration) * 100
        color = SECTION_COLORS.get(sec.section_type.value, "#7f8c8d")
        label = sec.section_type.value
        if width_pct > 8:  # 충분히 넓으면 라벨 표시
            segments_html += f'<div class="timeline-segment" style="width:{width_pct}%; background:{color};">{label}</div>'
        else:
            segments_html += f'<div class="timeline-segment" style="width:{width_pct}%; background:{color};" title="{label}"></div>'

    st.markdown(f'<div class="timeline-bar">{segments_html}</div>', unsafe_allow_html=True)


# === 내보내기 버튼 (가시적) ===

def render_export_buttons(
    md_content: str,
    md_filename: str = "tone_analysis.md",
    pdf_available: bool = False,
    pdf_func=None,
    pdf_title: str = "",
    pdf_filename: str = "tone_analysis.pdf",
):
    """내보내기 버튼 그룹 (항상 표시)"""
    cols = st.columns(3 if pdf_available else 2)

    with cols[0]:
        st.download_button(
            label="마크다운 (.md)",
            data=md_content,
            file_name=md_filename,
            mime="text/markdown",
            use_container_width=True,
        )

    if pdf_available and pdf_func:
        with cols[1]:
            try:
                pdf_bytes = pdf_func(md_content, title=pdf_title)
                st.download_button(
                    label="PDF (.pdf)",
                    data=pdf_bytes,
                    file_name=pdf_filename,
                    mime="application/pdf",
                    use_container_width=True,
                )
            except Exception as e:
                st.caption(f"PDF 생성 실패: {e}")

    with cols[-1]:
        with st.expander("미리보기"):
            st.code(md_content, language="markdown")


# === 프리셋 카드 렌더링 ===

def render_preset_card(preset_summary: Dict[str, Any], key_suffix: str = "") -> bool:
    """커뮤니티 프리셋 카드. 클릭 시 True 반환"""
    clicked = False

    with st.container(border=True):
        col1, col2 = st.columns([4, 1])

        with col1:
            name = preset_summary.get('name', '이름 없음')
            st.markdown(f"**{name}**")

            info_parts = []
            tags = preset_summary.get('tags', [])
            if tags:
                info_parts.append(" ".join(f"`#{t}`" for t in tags[:3]))

            rating = preset_summary.get('rating', 0)
            rating_count = preset_summary.get('rating_count', 0)
            if rating_count > 0:
                stars = "+" * int(rating)
                info_parts.append(f"{rating:.1f} ({rating_count})")

            verified = preset_summary.get('verified', 0)
            if verified > 0.5:
                info_parts.append(f"검증 {verified:.0%}")

            if info_parts:
                st.caption(" | ".join(info_parts))

        with col2:
            preset_id = preset_summary.get('id', '')
            if st.button("상세 보기", key=f"view_{preset_id}{key_suffix}", use_container_width=True):
                clicked = True

    return clicked


# === 신뢰도 표시 ===

def render_confidence(confidence_level, breakdown=None):
    """신뢰도 등급 + 점수 breakdown 표시"""
    color_map = {
        "HIGH": ("confidence-high", "높음"),
        "MEDIUM": ("confidence-medium", "보통"),
        "LOW": ("confidence-low", "낮음"),
        "GUESS": ("confidence-guess", "추측"),
    }

    level_name = confidence_level.name if hasattr(confidence_level, 'name') else str(confidence_level)
    css_class, label = color_map.get(level_name, ("", level_name))

    st.markdown(f'<span class="{css_class}">{confidence_level.value} ({label})</span>', unsafe_allow_html=True)

    if breakdown:
        with st.expander("신뢰도 상세"):
            st.caption(f"총점: {breakdown.total_score}/100")
            items = [
                ("오디오 분석", breakdown.audio_analysis_score, 35),
                ("Enhanced 분석", breakdown.enhanced_analysis_score, 15),
                ("YouTube 메타데이터", breakdown.youtube_metadata_score, 15),
                ("세션 크레딧", breakdown.musician_credits_score, 15),
                ("스타일 매칭", breakdown.style_match_score, 10),
                ("섹션 감지", breakdown.section_detection_score, 10),
            ]
            for name, score, max_score in items:
                st.caption(f"  {name}: {score}/{max_score}")
