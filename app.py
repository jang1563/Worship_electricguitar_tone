"""
Worship Electric Guitar Tone Assistant - Streamlit Web App
v0.7.0 - UI/UX 전면 개선

=== UI/UX 개선 사항 ===
- 탭 기반 결과 표시 (요약/상세/POD Go/내보내기)
- 브랜드별 기타 셀렉터
- Progressive disclosure (고급 옵션 접힘)
- 모바일 반응형 주파수 디스플레이
- 사용자 친화적 에러 처리
- 커뮤니티 카드 레이아웃
- 곡 구조 타임라인 시각화
- 한국어 UI 통일
"""

import streamlit as st
import logging
import sys
from pathlib import Path

# 모듈 경로 추가
sys.path.insert(0, str(Path(__file__).parent))

from src.tone_assistant import (
    generate_tone_recommendation,
    format_recommendation_as_markdown,
    ToneRecommendation,
    AUDIO_ANALYSIS_AVAILABLE,
)

from src.errors import ErrorMessages
from ui.styles import inject_styles
from ui.sidebar import render_sidebar
from ui.components import (
    GUITAR_OPTIONS_SELECTABLE,
    parse_guitar_model,
    STYLE_NAMES_KR,
    CATEGORY_OPTIONS,
    render_frequency_display,
    render_error,
    render_timeline,
    render_export_buttons,
    render_preset_card,
    render_confidence,
)

# 향상된 분석 모듈
try:
    from src.enhanced_analyzer import (
        EnhancedToneAnalyzer,
        EnhancedAnalysisResult,
        format_enhanced_analysis,
        SECTION_DETECTOR_AVAILABLE,
        LLM_AVAILABLE,
    )
    if LLM_AVAILABLE:
        from src.llm_recommender import LLMProvider, get_available_providers
    ENHANCED_AVAILABLE = True
except ImportError:
    ENHANCED_AVAILABLE = False
    SECTION_DETECTOR_AVAILABLE = False
    LLM_AVAILABLE = False

# 오디오 분석 관련
if AUDIO_ANALYSIS_AVAILABLE:
    from src.audio_analyzer import format_analysis_report

# 향상된 오디오 분석 모듈
ENHANCED_AUDIO_AVAILABLE = False
try:
    from src.enhanced_audio_analyzer import (
        EnhancedAudioAnalyzer,
        EnhancedToneAnalysis,
        format_enhanced_report,
        DEMUCS_AVAILABLE,
    )
    from src.pod_go_chain_report import (
        create_pod_go_chain,
        format_pod_go_chain_report,
        generate_full_report,
    )
    from src.audio_driven_generator import (
        generate_settings_from_audio,
        AudioDrivenToneSettings,
    )
    from src.hlx_exporter import (
        export_hlx_json,
        convert_chain_to_hlx,
        create_worship_preset,
        validate_hlx_structure,
    )
    HLX_EXPORT_AVAILABLE = True
    ENHANCED_AUDIO_AVAILABLE = True
except ImportError as e:
    logging.warning(f"Enhanced audio modules not available: {e}")
    DEMUCS_AVAILABLE = False
    HLX_EXPORT_AVAILABLE = False

# PDF 내보내기
PDF_EXPORT_AVAILABLE = False
try:
    from src.pdf_exporter import export_pdf
    PDF_EXPORT_AVAILABLE = True
except ImportError:
    pass

# 커뮤니티 모듈
COMMUNITY_AVAILABLE = False
try:
    from src.community import (
        CommunityPreset,
        create_preset_from_analysis,
        save_preset,
        load_preset,
        search_presets,
        PresetStorage,
        add_rating,
        verify_preset,
    )
    from src.community.preset_schema import PresetCategory
    COMMUNITY_AVAILABLE = True
except ImportError as e:
    logging.warning(f"Community modules not available: {e}")

# 새 모듈
from src.bpm_sync import calculate_synced_times
from src.analysis_cache import get_cache
from ui.audio_preview import render_audio_preview
from ui.comparison import render_preset_comparison

logging.basicConfig(level=logging.INFO)

# === 페이지 설정 ===
st.set_page_config(
    page_title="워십 기타 톤 어시스턴트",
    page_icon="🎸",
    layout="wide",
)

# === 스타일 ===
inject_styles()

# === 세션 상태 초기화 ===
_SESSION_DEFAULTS = {
    "show_result": False,
    "result": None,
    "enhanced_result": None,
    "enhanced_audio_result": None,
    "pod_go_chain_report": None,
    "audio_settings": None,
    "view_mode": "summary",
    "analysis_mode": "enhanced",
    "last_analyzed_url": None,
    "last_analyzed_guitar": None,
    "selected_preset": None,
}
for key, default in _SESSION_DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = default


# ============================================================
# 헤더
# ============================================================
st.markdown('<div class="main-header">워십 기타 톤 어시스턴트</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">YouTube 워십 영상의 기타 톤을 분석하고 POD Go 세팅을 추천합니다</div>', unsafe_allow_html=True)


# ============================================================
# 입력 섹션 (브랜드별 기타 그룹 + URL)
# ============================================================
col_url, col_guitar = st.columns([2, 1])

with col_url:
    youtube_url = st.text_input(
        "YouTube URL",
        placeholder="https://www.youtube.com/watch?v=...",
        help="분석할 워십 영상의 YouTube URL을 입력하세요",
    )

with col_guitar:
    guitar_selection = st.selectbox(
        "기타 모델",
        options=GUITAR_OPTIONS_SELECTABLE,
        index=0,
        help="사용하시는 기타를 선택하세요. 픽업 타입에 맞는 보정이 적용됩니다.",
    )

# 직접 입력 처리
if guitar_selection == "직접 입력":
    guitar_model = st.text_input(
        "기타 모델 직접 입력",
        placeholder="예: Fender Player Strat SSS, Gibson Les Paul",
    )
else:
    guitar_model = parse_guitar_model(guitar_selection)


# ============================================================
# 기타 역할 + 보기 모드 선택
# ============================================================
col_role, col_view = st.columns(2)

with col_role:
    guitar_role = st.radio(
        "기타 역할",
        options=["rhythm", "lead"],
        format_func=lambda x: "리듬 기타" if x == "rhythm" else "리드 기타",
        horizontal=True,
        index=0,
        help="리듬: 코드 중심, 밴드 서포트 | 리드: 멜로디/솔로 중심",
    )

with col_view:
    beginner_mode = st.checkbox(
        "초보자 모드",
        value=False,
        help="간략한 핵심 세팅만 표시 (세부 파라미터 숨김)",
    )

if "guitar_role" not in st.session_state:
    st.session_state["guitar_role"] = "rhythm"
if "beginner_mode" not in st.session_state:
    st.session_state["beginner_mode"] = False
st.session_state["guitar_role"] = guitar_role
st.session_state["beginner_mode"] = beginner_mode


# ============================================================
# 분석 옵션 (Progressive Disclosure - 기본 접힘)
# ============================================================
with st.expander("고급 분석 옵션", expanded=False):

    # 분석 모드
    analysis_mode = st.radio(
        "분석 모드",
        options=["enhanced", "basic"],
        format_func=lambda x: "오디오 기반 동적 분석 (권장)" if x == "enhanced" else "스타일 기반 (빠름)",
        horizontal=True,
        index=0,
        help="오디오 기반: 실제 오디오 분석 (2-3분) | 스타일 기반: 템플릿 사용 (30초)",
        disabled=not ENHANCED_AVAILABLE,
    )
    st.session_state["analysis_mode"] = analysis_mode

    col1, col2 = st.columns(2)

    with col1:
        enable_audio = st.checkbox(
            "오디오 분석 활성화",
            value=True,
            help="실제 오디오를 분석하여 동적 세팅 생성 (권장)",
            disabled=not AUDIO_ANALYSIS_AVAILABLE,
        )
        if not AUDIO_ANALYSIS_AVAILABLE:
            st.caption("librosa 미설치 - 오디오 분석 불가")

    with col2:
        use_demucs = st.checkbox(
            "기타 트랙 분리 (Demucs AI)",
            value=DEMUCS_AVAILABLE if 'DEMUCS_AVAILABLE' in dir() else False,
            help="AI로 기타 트랙만 분리하여 더 정확한 분석 (GPU 권장)",
            disabled=not (ENHANCED_AUDIO_AVAILABLE and DEMUCS_AVAILABLE),
        )

    # LLM + 구간 길이 (Enhanced 모드일 때만)
    llm_provider = "none"
    min_section_duration = 10

    if analysis_mode == "enhanced":
        col1, col2 = st.columns(2)
        with col1:
            if LLM_AVAILABLE:
                available_providers = get_available_providers()
                if available_providers:
                    llm_provider = st.selectbox(
                        "AI 추천 엔진",
                        options=["none"] + [p.value for p in available_providers],
                        format_func=lambda x: "사용 안 함" if x == "none" else x.upper(),
                    )
        with col2:
            min_section_duration = st.slider(
                "최소 구간 길이 (초)", min_value=5, max_value=30, value=10,
                help="이 길이보다 짧은 구간은 병합됩니다",
            )


# ============================================================
# 입력 변경 감지
# ============================================================
_inputs_changed = (
    st.session_state.get("last_analyzed_url") != youtube_url or
    st.session_state.get("last_analyzed_guitar") != guitar_model
)
if _inputs_changed and st.session_state.get("show_result"):
    st.info(ErrorMessages.INPUT_CHANGED)


# ============================================================
# 분석 버튼
# ============================================================
if st.button("톤 분석하기", type="primary", use_container_width=True):
    if not youtube_url:
        st.error(ErrorMessages.YOUTUBE_URL_EMPTY)
    elif not guitar_model:
        st.error(ErrorMessages.GUITAR_MODEL_EMPTY)
    else:
        # Enhanced 모드
        if analysis_mode == "enhanced" and ENHANCED_AVAILABLE:
            with st.spinner("전체 오디오를 분석하고 있습니다..."):
                try:
                    provider = None
                    if llm_provider != "none" and LLM_AVAILABLE:
                        provider = LLMProvider(llm_provider)

                    analyzer = EnhancedToneAnalyzer(llm_provider=provider)
                    enhanced_result = analyzer.analyze(
                        youtube_url=youtube_url,
                        guitar_model=guitar_model,
                        use_llm=(llm_provider != "none"),
                        min_section_duration=float(min_section_duration),
                    )

                    st.session_state["enhanced_result"] = enhanced_result
                    st.session_state["result"] = None
                    st.session_state["show_result"] = True
                    st.session_state["last_analyzed_url"] = youtube_url
                    st.session_state["last_analyzed_guitar"] = guitar_model

                except Exception as e:
                    render_error(e, context="고급 분석")

        # Basic 모드
        else:
            progress_text = "오디오를 분석하고 있습니다..." if enable_audio else "영상 정보를 분석하고 있습니다..."

            with st.spinner(progress_text):
                try:
                    result = generate_tone_recommendation(
                        youtube_url, guitar_model,
                        enable_audio_analysis=enable_audio,
                        audio_first=enable_audio,
                    )
                    st.session_state["result"] = result
                    st.session_state["enhanced_result"] = None
                    st.session_state["show_result"] = True
                    st.session_state["last_analyzed_url"] = youtube_url
                    st.session_state["last_analyzed_guitar"] = guitar_model

                except Exception as e:
                    render_error(e, context="기본 분석")


# ============================================================
# 결과 표시
# ============================================================
if st.session_state.get("show_result"):
    st.divider()

    # ----------------------------------------------------------
    # Enhanced 분석 결과
    # ----------------------------------------------------------
    if st.session_state.get("enhanced_result"):
        enhanced_result: EnhancedAnalysisResult = st.session_state["enhanced_result"]

        # 요약 메트릭
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("채널", enhanced_result.channel_name or "알 수 없음")
        with col2:
            st.metric("기타", enhanced_result.guitar_type.value.upper())
        with col3:
            style_kr = STYLE_NAMES_KR.get(
                enhanced_result.detected_style.value if enhanced_result.detected_style else "",
                "알 수 없음"
            )
            st.metric("스타일", style_kr)
        with col4:
            if enhanced_result.overall_tone:
                st.metric("BPM", f"{enhanced_result.overall_tone.temporal.bpm:.0f}")

        # BPM 동기화 딜레이 타임 (Enhanced 모드)
        if enhanced_result.overall_tone and enhanced_result.overall_tone.temporal.bpm > 0:
            with st.expander("BPM 동기화 딜레이 타임"):
                synced = calculate_synced_times(enhanced_result.overall_tone.temporal.bpm)
                dc1, dc2, dc3 = st.columns(3)
                with dc1:
                    st.metric("1/8d (워십 표준)", f"{synced.eighth_dotted:.0f}ms")
                    st.metric("1/4 (쿼터)", f"{synced.quarter:.0f}ms")
                with dc2:
                    st.metric("1/8 (8분)", f"{synced.eighth:.0f}ms")
                    st.metric("1/4d (점쿼터)", f"{synced.quarter_dotted:.0f}ms")
                with dc3:
                    st.metric("1/16 (16분)", f"{synced.sixteenth:.0f}ms")
                    st.metric("1/4t (트리플렛)", f"{synced.quarter_triplet:.0f}ms")

        # 오디오 미리듣기
        audio_path = getattr(enhanced_result, "audio_path", None)
        guitar_track = getattr(enhanced_result, "guitar_track_path", None)
        sections = None
        if enhanced_result.section_analysis:
            sections = [
                {"name": s.section_type.value, "start": s.start_time, "end": s.end_time}
                for s in getattr(enhanced_result.section_analysis, "sections", [])
            ]
        if audio_path or guitar_track:
            render_audio_preview(audio_path, guitar_track, sections)

        # 탭 기반 결과
        result_tabs = st.tabs(["요약", "구간 분석", "내보내기"])

        # --- 탭 1: 요약 ---
        with result_tabs[0]:
            if enhanced_result.overall_tone:
                tone = enhanced_result.overall_tone
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("앰프 캐릭터", tone.amp_character.value)
                with col2:
                    st.metric("게인 레벨", tone.dynamics.estimated_gain_level.value)
                with col3:
                    st.metric("리버브", f"{tone.temporal.reverb_time:.1f}초")
                with col4:
                    if tone.suggested_amp_models:
                        st.metric("추천 앰프", tone.suggested_amp_models[0])

                # 주파수 디스플레이 (모바일 대응)
                st.markdown("**주파수 대역별 에너지**")
                render_frequency_display(tone.spectral)

            # 스냅샷 요약 (구간 분석 결과 기반)
            st.markdown("### 스냅샷 구성")
            snap_cols = st.columns(4)

            # 분석 결과에서 스냅샷 정보 추출
            snapshot_info = {}
            if enhanced_result.section_profiles:
                for p in enhanced_result.section_profiles:
                    sn = p.snapshot_number
                    if sn not in snapshot_info:
                        sec_name = p.section.section_type.value
                        energy_pct = int(p.section.energy_level * 100)
                        snapshot_info[sn] = (p.snapshot_name, f"{sec_name} ({energy_pct}% 에너지)")

            # 폴백 기본값
            default_snapshots = {
                1: ("Clean", "클린 아르페지오, 볼륨 스웰"),
                2: ("Rhythm", "크런치 리듬, 메인 톤"),
                3: ("Lead", "리드/솔로, 드라이브 부스트"),
                4: ("Ambient", "공간감 강조, 딜레이/리버브"),
            }

            for i, col in enumerate(snap_cols, 1):
                with col:
                    if i in snapshot_info:
                        name, desc = snapshot_info[i]
                    else:
                        name, desc = default_snapshots.get(i, ("Unknown", ""))
                    st.markdown(f"""
                    <div class="snapshot-card">
                        <h4>Snapshot {i}</h4>
                        <p><strong>{name}</strong></p>
                        <small>{desc}</small>
                    </div>
                    """, unsafe_allow_html=True)

            # LLM 추천
            if enhanced_result.llm_recommendation:
                st.markdown("### AI 추천")
                with st.expander("AI 상세 분석 보기"):
                    st.markdown(enhanced_result.llm_recommendation.raw_response)

            # 경고/정보
            if enhanced_result.warnings:
                st.warning("**주의사항**\n" + "\n".join(f"- {w}" for w in enhanced_result.warnings))

            if enhanced_result.info_messages:
                with st.expander("분석 정보"):
                    for msg in enhanced_result.info_messages:
                        st.caption(f"- {msg}")

        # --- 탭 2: 구간 분석 ---
        with result_tabs[1]:
            if enhanced_result.section_analysis and enhanced_result.section_profiles:
                st.caption(f"감지된 구조: {enhanced_result.section_analysis.detected_structure}")

                # 타임라인 시각화
                render_timeline(enhanced_result.section_profiles)

                # 구간별 탭 (최대 6개 + 나머지 통합)
                profiles = enhanced_result.section_profiles
                max_tabs = 6
                if len(profiles) > max_tabs:
                    display_profiles = profiles[:max_tabs]
                    st.caption(f"(처음 {max_tabs}개 구간 표시, 총 {len(profiles)}개)")
                else:
                    display_profiles = profiles

                section_tabs = st.tabs([
                    f"{p.section.section_type.value} ({p.section.start_time:.0f}-{p.section.end_time:.0f}s)"
                    for p in display_profiles
                ])

                for tab, profile in zip(section_tabs, display_profiles):
                    with tab:
                        sec = profile.section
                        col1, col2, col3 = st.columns([2, 1, 1])
                        with col1:
                            st.markdown(f"### {sec.section_type.value}")
                            st.caption(f"{sec.start_time:.0f}s - {sec.end_time:.0f}s ({sec.duration:.0f}초)")
                        with col2:
                            st.metric("에너지", f"{int(sec.energy_level * 100)}%")
                        with col3:
                            st.markdown(f"**Snapshot {profile.snapshot_number}**")
                            st.caption(profile.snapshot_name)

                        st.divider()

                        col1, col2 = st.columns(2)
                        with col1:
                            st.markdown("**앰프 세팅**")
                            if profile.amp_model:
                                st.info(f"**모델**: {profile.amp_model}")
                            if profile.amp_settings:
                                st.dataframe(
                                    [{"파라미터": k.title(), "값": v} for k, v in profile.amp_settings.items()],
                                    hide_index=True, use_container_width=True,
                                )

                        with col2:
                            st.markdown("**이펙트 체인**")
                            for eff in profile.effects:
                                on_icon = "🟢" if eff.get("on", True) else "🔴"
                                st.markdown(f"{on_icon} **{eff['type']}**: {eff['model']}")
                                if eff.get("settings"):
                                    st.dataframe(
                                        [{"파라미터": k, "값": v} for k, v in eff["settings"].items()],
                                        hide_index=True, use_container_width=True,
                                    )

                        st.markdown("**기타 세팅**")
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.caption(f"픽업: {profile.pickup_position}")
                        with col2:
                            st.caption(f"톤 노브: {profile.tone_knob}")
                        with col3:
                            st.caption(f"볼륨: {profile.volume_knob}")

                        if profile.playing_tips:
                            st.markdown("**연주 팁**")
                            for tip in profile.playing_tips:
                                st.markdown(f"- {tip}")
            else:
                st.info("구간 분석 데이터가 없습니다. 고급 분석 모드에서 사용 가능합니다.")

        # --- 탭 3: 내보내기 ---
        with result_tabs[2]:
            md_content = format_enhanced_analysis(enhanced_result)
            st.markdown("### 내보내기")
            render_export_buttons(
                md_content=md_content,
                md_filename="tone_analysis.md",
                pdf_available=PDF_EXPORT_AVAILABLE,
                pdf_func=export_pdf if PDF_EXPORT_AVAILABLE else None,
                pdf_title="Worship Tone Analysis",
                pdf_filename="tone_analysis.pdf",
            )

            # POD Go 프리셋 파일 (.pgp) — Enhanced 모드
            if HLX_EXPORT_AVAILABLE and enhanced_result.section_profiles:
                st.divider()
                st.markdown("### POD Go 프리셋 파일 (.pgp)")
                st.caption("POD Go Edit에서 직접 Import 가능한 프리셋 파일")

                col_name, col_tempo = st.columns([2, 1])
                with col_name:
                    preset_name = st.text_input(
                        "프리셋 이름",
                        value=f"Worship_{enhanced_result.video_title[:20]}" if enhanced_result.video_title else "Worship_Tone",
                        max_chars=32,
                        key="enhanced_preset_name",
                    )
                with col_tempo:
                    bpm_val = int(enhanced_result.overall_tone.temporal.bpm) if enhanced_result.overall_tone and enhanced_result.overall_tone.temporal.bpm > 0 else 120
                    preset_tempo = st.number_input(
                        "템포 (BPM)", min_value=20, max_value=250,
                        value=bpm_val,
                        key="enhanced_preset_tempo",
                    )

                try:
                    # 첫 번째 구간 프로파일에서 체인 생성 (POD Go 시그널 순서)
                    first_profile = enhanced_result.section_profiles[0]
                    chain_blocks = []

                    # 시그널 체인 순서: Comp → Drive → Amp → Cab → EQ → Delay → Reverb
                    effect_order = ["compressor", "drive", "amp", "cab", "eq", "delay", "reverb"]

                    # 앰프 블록 (amp_settings에서)
                    amp_block = None
                    if first_profile.amp_model:
                        amp_block = {
                            "type": "amp",
                            "model": first_profile.amp_model,
                            "settings": first_profile.amp_settings,
                            "on": True,
                        }

                    # 이펙트 블록을 타입별로 정리
                    effects_by_type = {}
                    for eff in first_profile.effects:
                        eff_type = eff["type"].lower()
                        effects_by_type[eff_type] = {
                            "type": eff_type,
                            "model": eff["model"],
                            "settings": eff.get("settings", {}),
                            "on": eff.get("on", True),
                        }

                    # 올바른 시그널 순서로 조립
                    for block_type in effect_order:
                        if block_type == "amp" and amp_block:
                            chain_blocks.append(amp_block)
                        elif block_type in effects_by_type:
                            chain_blocks.append(effects_by_type[block_type])

                    chain_dict = {"signal_chain": chain_blocks}
                    hlx_json = export_hlx_json(chain_dict, preset_name=preset_name, tempo=float(preset_tempo), pretty=True)

                    import json
                    hlx_data = json.loads(hlx_json)
                    errors = validate_hlx_structure(hlx_data)
                    if errors:
                        st.warning(f"검증 경고: {', '.join(errors)}")

                    st.download_button(
                        label="POD Go 프리셋 다운로드 (.pgp)",
                        data=hlx_json,
                        file_name=f"{preset_name.replace(' ', '_')}.pgp",
                        mime="application/octet-stream",
                        use_container_width=True,
                        key="enhanced_pgp_download",
                    )
                except Exception as hlx_error:
                    st.error(f"HLX 변환 실패: {hlx_error}")

            # A/B 스냅샷 비교
            if enhanced_result.section_profiles and len(enhanced_result.section_profiles) >= 2:
                st.divider()
                st.markdown("### 스냅샷 비교")
                profile_names = [
                    f"{p.section.section_type.value} ({p.section.start_time:.0f}-{p.section.end_time:.0f}s)"
                    for p in enhanced_result.section_profiles
                ]
                col_a, col_b = st.columns(2)
                with col_a:
                    idx_a = st.selectbox("Preset A", options=range(len(profile_names)), format_func=lambda i: profile_names[i], key="compare_a")
                with col_b:
                    idx_b = st.selectbox("Preset B", options=range(len(profile_names)), format_func=lambda i: profile_names[i], index=min(1, len(profile_names)-1), key="compare_b")

                if idx_a != idx_b:
                    prof_a = enhanced_result.section_profiles[idx_a]
                    prof_b = enhanced_result.section_profiles[idx_b]

                    def _profile_to_chain(prof):
                        chain = []
                        if prof.amp_model:
                            chain.append({"type": "amp", "model": prof.amp_model, "settings": prof.amp_settings, "on": True})
                        for eff in prof.effects:
                            chain.append({"type": eff["type"].lower(), "model": eff["model"], "settings": eff.get("settings", {}), "on": eff.get("on", True)})
                        return {"signal_chain": chain}

                    render_preset_comparison(
                        preset_a=_profile_to_chain(prof_a),
                        preset_b=_profile_to_chain(prof_b),
                        name_a=profile_names[idx_a],
                        name_b=profile_names[idx_b],
                    )
                else:
                    st.caption("서로 다른 구간을 선택하세요.")

    # ----------------------------------------------------------
    # Basic 분석 결과
    # ----------------------------------------------------------
    elif st.session_state.get("result"):
        result: ToneRecommendation = st.session_state["result"]

        # 요약 메트릭
        col1, col2, col3 = st.columns(3)
        with col1:
            style_kr = STYLE_NAMES_KR.get(
                result.detected_style.value if result.detected_style else "",
                "알 수 없음"
            )
            st.metric("스타일", style_kr)
        with col2:
            st.metric("기타 타입", result.guitar_type.value.upper())
        with col3:
            render_confidence(
                result.overall_confidence,
                getattr(result, 'confidence_breakdown', None),
            )

        # 탭 기반 결과
        tab_names = ["요약", "상세 세팅"]
        if result.audio_analysis and ENHANCED_AUDIO_AVAILABLE:
            tab_names.append("POD Go 체인")
        tab_names.append("내보내기")

        result_tabs = st.tabs(tab_names)
        tab_idx = 0

        # --- 탭: 요약 ---
        with result_tabs[tab_idx]:
            tab_idx += 1

            # 영상 정보
            if result.video_metadata:
                col1, col2, col3 = st.columns(3)
                with col1:
                    title = result.video_metadata.title
                    st.metric("제목", title[:30] + "..." if len(title) > 30 else title)
                with col2:
                    st.metric("채널", result.video_metadata.channel)
                with col3:
                    dur = result.video_metadata.duration
                    st.metric("길이", f"{dur // 60}:{dur % 60:02d}")

            # 크레딧
            if result.parsed_credits:
                credits = result.parsed_credits.to_dict()
                if credits:
                    st.markdown("### 세션 정보")
                    key_names = {
                        "electric_guitarist": "일렉 기타",
                        "acoustic_guitarist": "어쿠스틱",
                        "worship_leader": "워십 리더",
                        "keyboardist": "키보드",
                        "bassist": "베이스",
                        "drummer": "드럼",
                    }
                    cols = st.columns(min(len(credits), 4))
                    for i, (key, value) in enumerate(credits.items()):
                        with cols[i % len(cols)]:
                            st.info(f"**{key_names.get(key, key)}**\n{value}")

            # 오디오 분석
            if result.audio_analysis:
                audio = result.audio_analysis
                st.markdown("### 오디오 분석")
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("게인 레벨", audio.dynamics.estimated_gain_level.value)
                with col2:
                    st.metric("앰프 캐릭터", audio.amp_character.value)
                with col3:
                    st.metric("BPM", f"{audio.temporal.bpm:.0f}")
                with col4:
                    st.metric("리버브", f"{audio.temporal.reverb_time:.1f}초")

                # BPM 동기화 딜레이 타임
                if audio.temporal.bpm > 0:
                    with st.expander("BPM 동기화 딜레이 타임"):
                        synced = calculate_synced_times(audio.temporal.bpm)
                        delay_col1, delay_col2, delay_col3 = st.columns(3)
                        with delay_col1:
                            st.metric("1/8d (워십 표준)", f"{synced.eighth_dotted:.0f}ms")
                            st.metric("1/4 (쿼터)", f"{synced.quarter:.0f}ms")
                        with delay_col2:
                            st.metric("1/8 (8분)", f"{synced.eighth:.0f}ms")
                            st.metric("1/4d (점쿼터)", f"{synced.quarter_dotted:.0f}ms")
                        with delay_col3:
                            st.metric("1/16 (16분)", f"{synced.sixteenth:.0f}ms")
                            st.metric("1/4t (트리플렛)", f"{synced.quarter_triplet:.0f}ms")

                with st.expander("스펙트럼 상세"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown("**주파수 대역별 에너지**")
                        render_frequency_display(audio.spectral)
                    with col2:
                        st.markdown("**EQ 추천 (밸런스 보정)**")
                        for band, gain in audio.spectral.eq_suggestion.items():
                            direction = "+" if gain > 0 else "" if gain < 0 else "="
                            st.caption(f"{band}: {direction}{gain:.1f} dB")
                        st.markdown("**추천 앰프**")
                        for amp in audio.suggested_amp_models[:3]:
                            st.markdown(f"- {amp}")

            # 경고
            if result.warnings:
                st.warning("**주의사항**\n" + "\n".join(f"- {w}" for w in result.warnings))

        # --- 탭: 상세 세팅 ---
        with result_tabs[tab_idx]:
            tab_idx += 1

            if result.tone_template:
                template = result.tone_template
                st.markdown(f"### POD Go 추천 세팅: {template.name}")
                st.caption(template.description)

                # 시그널 체인 테이블
                chain_data = []
                for i, block in enumerate(template.signal_chain, 1):
                    all_settings = {**block.settings, **block.advanced_settings}
                    settings_str = ", ".join(f"{k}: {v.value}" for k, v in list(all_settings.items())[:4])
                    chain_data.append({
                        "순서": i,
                        "블록": block.block_type.upper(),
                        "모델": block.model.value,
                        "주요 설정": settings_str,
                    })
                st.dataframe(chain_data, use_container_width=True, hide_index=True)

                # 블록별 상세
                for block in template.signal_chain:
                    with st.expander(f"{block.block_type.upper()}: {block.model.value}"):
                        col1, col2 = st.columns(2)
                        with col1:
                            st.markdown("**주요 설정**")
                            for key, setting in block.settings.items():
                                note = f" _{setting.note}_" if hasattr(setting, 'note') and setting.note else ""
                                st.markdown(f"- `{key}`: **{setting.value}**{note}")
                        with col2:
                            if block.advanced_settings:
                                st.markdown("**고급 설정**")
                                for key, setting in block.advanced_settings.items():
                                    note = f" _{setting.note}_" if hasattr(setting, 'note') and setting.note else ""
                                    st.markdown(f"- `{key}`: **{setting.value}**{note}")

                # 기타 물리 세팅
                st.markdown("### 기타 물리 세팅")
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.info(f"**픽업 위치**\n{template.recommended_pickup}")
                with col2:
                    st.info(f"**톤 노브**\n{template.recommended_tone_knob}")
                with col3:
                    st.info(f"**볼륨**\n{template.recommended_volume}")

                # 스냅샷
                st.markdown("### 스냅샷 설정")
                snap_cols = st.columns(len(template.snapshots))
                for i, snap in enumerate(template.snapshots):
                    with snap_cols[i]:
                        st.markdown(f"**{snap.name}**")
                        st.caption(snap.description)

                # 참고 곡
                if template.reference_songs:
                    st.markdown("### 참고 곡")
                    st.markdown(", ".join(template.reference_songs))

            else:
                st.info("세팅 데이터가 없습니다.")

        # --- 탭: POD Go 체인 (조건부) ---
        if result.audio_analysis and ENHANCED_AUDIO_AVAILABLE:
            with result_tabs[tab_idx]:
                tab_idx += 1

                try:
                    guitar_type = result.guitar_type
                    audio = result.audio_analysis

                    audio_settings = generate_settings_from_audio(
                        audio_analysis=audio,
                        guitar_type=guitar_type,
                        artist_hint=result.video_metadata.channel if result.video_metadata else None,
                        style_hint=result.detected_style,
                    )

                    # 기타 역할별 보정 (리드: 드라이브↑, 딜레이↑ / 리듬: 컴프↑, 리버브 믹스↓)
                    role = st.session_state.get("guitar_role", "rhythm")
                    if role == "lead":
                        audio_settings.drive_gain = min(8.0, audio_settings.drive_gain + 1.5)
                        audio_settings.drive_on = True
                        audio_settings.delay_mix = min(45, audio_settings.delay_mix + 10)
                    else:  # rhythm
                        audio_settings.comp_on = True
                        audio_settings.reverb_mix = max(15, audio_settings.reverb_mix - 5)

                    bpm = audio.temporal.bpm if audio.temporal.bpm > 0 else 120.0
                    pod_go_chain = create_pod_go_chain(audio_settings, bpm=bpm, audio_analysis=audio)

                    role_label = "리드 기타" if role == "lead" else "리듬 기타"
                    st.markdown(f"### POD Go 전체 이펙트 체인 ({role_label})")
                    st.caption("각 블록을 순서대로 설정하세요. POD Go 4블록 제한에 맞춤")

                    # 시그널 체인 플로우
                    chain_flow = " > ".join([
                        f"**{b.model}**" + (" (OFF)" if b.bypass else "")
                        for b in pod_go_chain.blocks
                    ])
                    st.markdown(chain_flow)

                    is_beginner = st.session_state.get("beginner_mode", False)

                    if is_beginner:
                        # 초보자 모드: 핵심 파라미터만 표시
                        _BEGINNER_PARAMS = {
                            "compressor": ["sensitivity", "level"],
                            "drive": ["gain", "tone", "level"],
                            "amp": ["drive", "bass", "mid", "treble", "presence", "ch_vol"],
                            "cab": ["mic"],
                            "delay": ["time", "mix", "feedback"],
                            "reverb": ["decay", "mix"],
                        }

                        for i, block in enumerate(pod_go_chain.blocks, 1):
                            status = "ON" if not block.bypass else "OFF"
                            st.markdown(f"**{i}. {block.model}** ({status})")
                            key_params = _BEGINNER_PARAMS.get(block.block_type, [])
                            parts = []
                            for p in key_params:
                                if p in block.parameters:
                                    v = block.parameters[p]
                                    parts.append(f"{p}: **{v:.1f}**" if isinstance(v, float) else f"{p}: **{v}**")
                            if parts:
                                st.caption(" | ".join(parts))
                    else:
                        # 상세 모드: 블록별 탭
                        block_tabs = st.tabs([
                            f"{i+1}. {b.block_type.upper()}"
                            for i, b in enumerate(pod_go_chain.blocks)
                        ])

                        for tab, block in zip(block_tabs, pod_go_chain.blocks):
                            with tab:
                                status = "ON" if not block.bypass else "OFF (기본)"
                                st.markdown(f"### {block.model} - {status}")
                                if block.notes:
                                    st.info(block.notes)

                                param_data = []
                                for param, value in block.parameters.items():
                                    if isinstance(value, bool):
                                        dv = "On" if value else "Off"
                                    elif isinstance(value, float):
                                        dv = f"{value:.1f}"
                                    else:
                                        dv = str(value)
                                    param_data.append({"파라미터": param.replace("_", " ").title(), "값": dv})

                                if param_data:
                                    st.dataframe(param_data, hide_index=True, use_container_width=True)

                    # 스냅샷
                    st.markdown("### 스냅샷 설정")
                    snap_cols = st.columns(len(pod_go_chain.snapshots))
                    for i, (col, snap) in enumerate(zip(snap_cols, pod_go_chain.snapshots), 1):
                        with col:
                            st.markdown(f"**Snapshot {i}: {snap.name}**")
                            st.caption(snap.description)
                            if snap.block_states:
                                for block_name, state in snap.block_states.items():
                                    st.caption(f"- {block_name}: {'ON' if state else 'OFF'}")

                    # 익스프레션 페달
                    st.markdown("### 익스프레션 페달")
                    for a in pod_go_chain.expression_pedal_assignments:
                        st.markdown(f"- **{a['pedal']}**: {a['target']} ({a['min']}~{a['max']})")

                    # POD Go 리포트 다운로드 + HLX 프리셋
                    st.divider()
                    full_report = format_pod_go_chain_report(pod_go_chain, audio_settings)

                    render_export_buttons(
                        md_content=full_report,
                        md_filename="pod_go_settings.md",
                        pdf_available=PDF_EXPORT_AVAILABLE,
                        pdf_func=export_pdf if PDF_EXPORT_AVAILABLE else None,
                        pdf_title="POD Go Tone Setting Guide",
                        pdf_filename="pod_go_settings.pdf",
                    )

                    # HLX 프리셋
                    if HLX_EXPORT_AVAILABLE:
                        st.divider()
                        st.markdown("### POD Go 프리셋 파일 (.pgp)")
                        st.caption("POD Go Edit에서 직접 Import 가능한 프리셋 파일")

                        col_name, col_tempo = st.columns([2, 1])
                        with col_name:
                            preset_name = st.text_input(
                                "프리셋 이름",
                                value=f"Worship_{result.video_metadata.title[:20]}" if result.video_metadata and result.video_metadata.title else "Worship_Tone",
                                max_chars=32,
                            )
                        with col_tempo:
                            preset_tempo = st.number_input(
                                "템포 (BPM)", min_value=20, max_value=250,
                                value=int(bpm),
                            )

                        try:
                            chain_dict = {
                                "signal_chain": [
                                    {"type": block.block_type, "model": block.model, "settings": block.parameters, "on": not block.bypass}
                                    for block in pod_go_chain.blocks
                                ]
                            }
                            hlx_json = export_hlx_json(chain_dict, preset_name=preset_name, tempo=float(preset_tempo), pretty=True)

                            import json
                            hlx_data = json.loads(hlx_json)
                            errors = validate_hlx_structure(hlx_data)
                            if errors:
                                st.warning(f"검증 경고: {', '.join(errors)}")

                            st.download_button(
                                label="POD Go 프리셋 다운로드 (.pgp)",
                                data=hlx_json,
                                file_name=f"{preset_name.replace(' ', '_')}.pgp",
                                mime="application/octet-stream",
                                use_container_width=True,
                            )
                        except Exception as hlx_error:
                            st.error(f"HLX 변환 실패: {hlx_error}")

                except Exception as e:
                    st.warning(f"POD Go 체인 생성 실패: {e}")

        # --- 탭: 내보내기 ---
        with result_tabs[tab_idx]:
            md_content = format_recommendation_as_markdown(result)
            if result.audio_analysis and AUDIO_ANALYSIS_AVAILABLE:
                md_content += "\n\n" + format_analysis_report(result.audio_analysis)

            st.markdown("### 내보내기")
            render_export_buttons(
                md_content=md_content,
                md_filename="tone_recommendation.md",
                pdf_available=PDF_EXPORT_AVAILABLE,
                pdf_func=export_pdf if PDF_EXPORT_AVAILABLE else None,
                pdf_title="Worship Tone Recommendation",
                pdf_filename="tone_recommendation.pdf",
            )

            # 커뮤니티 공유
            if COMMUNITY_AVAILABLE:
                st.divider()
                st.markdown("### 커뮤니티에 공유")

                col1, col2 = st.columns(2)
                with col1:
                    share_song_title = st.text_input(
                        "곡 제목",
                        value=result.video_metadata.title if result.video_metadata and result.video_metadata.title else "",
                        key="share_song_title",
                    )
                with col2:
                    share_artist = st.text_input("아티스트", value="", key="share_artist")

                share_tags = st.text_input("태그 (쉼표로 구분)", value="worship", help="예: ambient, hillsong, modern")

                share_category = st.selectbox(
                    "카테고리",
                    options=list(CATEGORY_OPTIONS.keys()),
                    format_func=lambda x: CATEGORY_OPTIONS.get(x, x),
                )

                if st.button("커뮤니티에 공유", type="primary"):
                    try:
                        settings_dict = {}
                        if result.tone_template:
                            for block in result.tone_template.signal_chain:
                                if block.block_type == "amp":
                                    settings_dict["amp_model"] = block.model.value
                                    for k, v in block.settings.items():
                                        settings_dict[f"amp_{k}"] = v.value
                                elif block.block_type == "cab":
                                    settings_dict["cab_model"] = block.model.value

                        preset = create_preset_from_analysis(
                            settings_dict=settings_dict,
                            youtube_url=youtube_url,
                            song_title=share_song_title,
                            artist=share_artist,
                            guitar_type=result.guitar_type.value if result.guitar_type else "sss",
                            category=share_category,
                            tags=[t.strip() for t in share_tags.split(",") if t.strip()],
                        )
                        preset_id = save_preset(preset)
                        st.success(f"프리셋이 공유되었습니다! (ID: {preset_id[:8]}...)")
                    except Exception as e:
                        st.error(f"공유 실패: {e}")


# ============================================================
# 커뮤니티 브라우저 (카드 레이아웃)
# ============================================================
if COMMUNITY_AVAILABLE:
    st.divider()
    st.header("커뮤니티 프리셋")

    # 프리셋 상세 보기 (선택된 경우)
    if st.session_state.get("selected_preset"):
        preset = st.session_state["selected_preset"]

        # 뒤로가기 버튼
        if st.button("목록으로 돌아가기"):
            st.session_state["selected_preset"] = None
            st.rerun()

        st.subheader(preset.get_display_name())

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**앰프 설정**")
            st.markdown(f"- 모델: `{preset.settings.amp_model}`")
            st.markdown(f"- 드라이브: `{preset.settings.amp_drive}`")
            st.markdown(f"- Sag: `{preset.settings.amp_sag}`")
            st.markdown(f"- Bias: `{preset.settings.amp_bias}`")
        with col2:
            st.markdown("**캐비닛**")
            st.markdown(f"- 모델: `{preset.settings.cab_model}`")
            st.markdown(f"- 마이크: `{preset.settings.cab_mic}`")

        st.divider()
        rating_col1, rating_col2 = st.columns(2)
        with rating_col1:
            user_rating = st.select_slider(
                "이 프리셋 평가하기",
                options=[1, 2, 3, 4, 5],
                value=4,
                format_func=lambda x: "+" * x,
            )
            if st.button("평가 제출"):
                add_rating(preset.metadata.preset_id, user_rating)
                st.success("평가가 저장되었습니다!")

        with rating_col2:
            st.markdown("**원본과 비슷하게 들리나요?**")
            col_yes, col_no = st.columns(2)
            with col_yes:
                if st.button("비슷함"):
                    verify_preset(preset.metadata.preset_id, True)
                    st.success("검증되었습니다!")
            with col_no:
                if st.button("다름"):
                    verify_preset(preset.metadata.preset_id, False)
                    st.info("피드백 감사합니다.")

    else:
        # 검색 필터
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            search_query = st.text_input("검색", placeholder="곡 제목, 아티스트, 태그...")
        with col2:
            search_category = st.selectbox(
                "카테고리 필터",
                options=["all"] + list(CATEGORY_OPTIONS.keys()),
                format_func=lambda x: "전체" if x == "all" else CATEGORY_OPTIONS.get(x, x),
            )
        with col3:
            min_rating = st.slider("최소 평점", 0.0, 5.0, 0.0, 0.5)

        try:
            storage = PresetStorage()
            results = storage.search_presets(
                query=search_query if search_query else None,
                category=search_category if search_category != "all" else None,
                min_rating=min_rating,
                limit=20,
            )

            if results:
                st.caption(f"{len(results)}개 프리셋")

                # 카드 기반 2열 레이아웃
                cols = st.columns(2)
                for i, preset_summary in enumerate(results):
                    with cols[i % 2]:
                        clicked = render_preset_card(preset_summary, key_suffix=f"_{i}")
                        if clicked:
                            full_preset = load_preset(preset_summary.get('id', ''))
                            if full_preset:
                                st.session_state["selected_preset"] = full_preset
                                st.rerun()
            else:
                st.info("검색 결과가 없습니다. 다른 조건으로 검색해보세요.")

        except Exception as e:
            st.warning(f"커뮤니티 검색 오류: {e}")


# ============================================================
# 캐시 관리
# ============================================================
with st.sidebar:
    with st.expander("캐시 관리"):
        cache = get_cache()
        stats = cache.stats()
        st.caption(f"캐시 항목: {stats['valid_entries']}개 ({stats.get('db_size_kb', 0):.0f}KB)")
        if st.button("만료 캐시 정리"):
            cleared = cache.clear_expired()
            st.caption(f"{cleared}개 정리됨")
        if st.button("전체 캐시 삭제"):
            cleared = cache.clear_all()
            st.caption(f"{cleared}개 삭제됨")


# ============================================================
# 사이드바
# ============================================================
_llm_provider_list = []
if LLM_AVAILABLE:
    _providers = get_available_providers()
    _llm_provider_list = [p.value for p in _providers]

render_sidebar(
    audio_available=AUDIO_ANALYSIS_AVAILABLE,
    demucs_available=DEMUCS_AVAILABLE if 'DEMUCS_AVAILABLE' in dir() else False,
    enhanced_audio_available=ENHANCED_AUDIO_AVAILABLE,
    section_detector_available=SECTION_DETECTOR_AVAILABLE,
    llm_available=LLM_AVAILABLE,
    hlx_export_available=HLX_EXPORT_AVAILABLE,
    community_available=COMMUNITY_AVAILABLE,
    pdf_export_available=PDF_EXPORT_AVAILABLE,
    llm_providers=_llm_provider_list,
)
