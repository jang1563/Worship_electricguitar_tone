"""
사이드바 UI 렌더링
"""

import streamlit as st


def render_sidebar(
    audio_available: bool = False,
    demucs_available: bool = False,
    enhanced_audio_available: bool = False,
    section_detector_available: bool = False,
    llm_available: bool = False,
    hlx_export_available: bool = False,
    community_available: bool = False,
    pdf_export_available: bool = False,
    llm_providers: list = None,
):
    """사이드바 렌더링"""

    with st.sidebar:
        st.header("ℹ️ 정보")

        st.markdown("""
        ### 사용 방법
        1. YouTube URL 입력
        2. 기타 모델 선택
        3. 분석 모드 선택
        4. "톤 분석하기" 클릭

        ### 분석 모드
        - **🚀 고급**: 전체 오디오 분석 + 구간 감지 + LLM 추천
        - **📋 기본**: 메타데이터 + 부분 오디오 분석

        ### 구간 분석
        고급 모드에서는 음악 구조를 자동 감지합니다:
        - Intro → Verse → Chorus → Bridge → Outro

        각 구간에 맞는 스냅샷 세팅을 제공합니다.

        ### 지원 스타일
        - 🌌 앰비언트 (GIFTED, Bethel)
        - ⚡ 모던 워십 (Hillsong, Elevation)
        - 🎸 블루지 락 (팀룩워십)
        - 📻 전통 CCM (어노인팅)
        - 🔥 하이 에너지 (Planetshakers)

        ---
        ⚠️ **주의**: 이 세팅은 참고용입니다.
        실제 연주하면서 조정해주세요.
        """)

        st.divider()

        st.markdown("### 🆕 v0.7.0 새 기능")
        st.markdown("""
        - 🎧 오디오 미리듣기 (원본 + 기타 트랙)
        - 🔄 A/B 프리셋 비교
        - ⏱️ BPM 동기화 딜레이 타임
        - 🔍 POD Go 모델 ID 검증
        - 💾 분석 결과 오프라인 캐시
        - 🐳 Docker 배포 지원
        """)

        st.divider()

        # 상태 표시
        statuses = [
            f"오디오 분석: {'✅' if audio_available else '❌'}",
            f"Demucs (GPU): {'✅' if demucs_available else '❌'}",
            f"향상된 분석: {'✅' if enhanced_audio_available else '❌'}",
            f"구간 감지: {'✅' if section_detector_available else '❌'}",
            f"LLM 지원: {'✅' if llm_available else '❌'}",
            f"HLX 내보내기: {'✅' if hlx_export_available else '❌'}",
            f"PDF 내보내기: {'✅' if pdf_export_available else '❌'}",
            f"커뮤니티: {'✅' if community_available else '❌'}",
        ]

        if llm_providers:
            statuses.append(f"LLM: {', '.join(llm_providers)}")

        st.caption("v0.7.0 | POD Go 전용")
        for s in statuses:
            st.caption(s)
