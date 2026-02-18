"""
오디오 미리듣기 UI 컴포넌트

YouTube 원본 오디오와 Demucs 분리 기타 트랙을 재생합니다.
"""

import streamlit as st
from pathlib import Path
from typing import Optional


def render_audio_preview(
    audio_path: Optional[str] = None,
    guitar_track_path: Optional[str] = None,
    sections: Optional[list] = None,
) -> None:
    """
    오디오 미리듣기 섹션 렌더링

    Args:
        audio_path: 원본 오디오 파일 경로
        guitar_track_path: Demucs 분리 기타 트랙 경로
        sections: 구간 정보 리스트 [{"name": "Verse", "start": 0.0, "end": 30.0}, ...]
    """
    st.subheader("🎧 오디오 미리듣기")

    if not audio_path and not guitar_track_path:
        st.caption("오디오 파일이 없습니다. 분석을 먼저 실행해주세요.")
        return

    col1, col2 = st.columns(2)

    with col1:
        if audio_path and Path(audio_path).exists():
            st.markdown("**🎵 원본 오디오**")
            st.audio(audio_path)
        else:
            st.caption("원본 오디오 없음")

    with col2:
        if guitar_track_path and Path(guitar_track_path).exists():
            st.markdown("**🎸 기타 트랙 (Demucs)**")
            st.audio(guitar_track_path)
        else:
            st.caption("기타 트랙 분리 안 됨 (Demucs 필요)")

    # 구간 정보 표시
    if sections:
        st.markdown("**📍 감지된 구간**")
        section_cols = st.columns(min(len(sections), 5))
        for i, section in enumerate(sections):
            col_idx = i % len(section_cols)
            with section_cols[col_idx]:
                start = section.get("start", 0)
                end = section.get("end", 0)
                name = section.get("name", f"Section {i+1}")
                duration = end - start
                st.metric(
                    label=name,
                    value=f"{_format_time(start)} - {_format_time(end)}",
                    delta=f"{duration:.0f}초",
                )


def _format_time(seconds: float) -> str:
    """초를 MM:SS 포맷으로 변환"""
    m = int(seconds) // 60
    s = int(seconds) % 60
    return f"{m}:{s:02d}"
