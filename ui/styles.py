"""
앱 CSS 스타일 상수

모바일 반응형, 접근성, 카드 레이아웃 포함
"""

import streamlit as st

APP_CSS = """
<style>
    /* === 기본 타이포그래피 === */
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        margin-bottom: 0.5rem;
        line-height: 1.3;
    }
    .sub-header {
        color: #666;
        font-size: 1.1rem;
        margin-bottom: 2rem;
        line-height: 1.5;
    }

    /* === 신뢰도 색상 (접근성 개선) === */
    .confidence-high { color: #28a745; font-weight: bold; }
    .confidence-medium { color: #e6a200; font-weight: bold; }  /* 노란색 대비 개선 */
    .confidence-low { color: #dc3545; font-weight: bold; }
    .confidence-guess { color: #6c757d; font-weight: bold; }

    /* === 정보/경고 박스 === */
    .info-box {
        background-color: #e7f3ff;
        border-left: 4px solid #2196F3;
        padding: 1rem;
        margin: 1rem 0;
        border-radius: 0 8px 8px 0;
        line-height: 1.6;
    }
    .warning-box {
        background-color: #fff3cd;
        border-left: 4px solid #e6a200;
        padding: 1rem;
        margin: 1rem 0;
        border-radius: 0 8px 8px 0;
        line-height: 1.6;
    }

    /* === 카드 스타일 === */
    .section-card {
        background-color: #f8f9fa;
        border-radius: 10px;
        padding: 1rem;
        margin: 0.5rem 0;
        border-left: 4px solid #007bff;
    }
    .snapshot-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border-radius: 8px;
        padding: 1rem;
        margin: 0.5rem 0;
    }
    .snapshot-card h4, .snapshot-card p, .snapshot-card small {
        color: white !important;
    }
    .preset-card {
        border: 1px solid #e0e0e0;
        border-radius: 10px;
        padding: 1rem;
        margin: 0.5rem 0;
        transition: box-shadow 0.2s;
    }
    .preset-card:hover {
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
    }

    /* === 주파수 바 (모바일 대응) === */
    .freq-bar {
        display: flex;
        flex-direction: column;
        gap: 4px;
        margin: 0.5rem 0;
    }
    .freq-bar-item {
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .freq-bar-label {
        min-width: 70px;
        font-size: 0.85rem;
        color: #555;
    }
    .freq-bar-fill {
        height: 20px;
        border-radius: 4px;
        min-width: 4px;
    }
    .freq-bar-value {
        font-size: 0.85rem;
        color: #333;
        min-width: 40px;
    }

    /* === 타임라인 === */
    .timeline-bar {
        display: flex;
        width: 100%;
        height: 32px;
        border-radius: 6px;
        overflow: hidden;
        margin: 0.5rem 0 1rem 0;
    }
    .timeline-segment {
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 0.7rem;
        color: white;
        padding: 0 4px;
        white-space: nowrap;
        overflow: hidden;
    }

    /* === 내보내기 버튼 그룹 === */
    .export-group {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        margin: 0.5rem 0;
    }

    /* === 모바일 반응형 === */
    @media (max-width: 768px) {
        .main-header {
            font-size: 1.8rem;
        }
        .sub-header {
            font-size: 0.95rem;
        }
        /* 탭 스크롤 허용 */
        [data-testid="stTabs"] [role="tablist"] {
            overflow-x: auto;
            flex-wrap: nowrap;
        }
        /* 메트릭 카드 축소 */
        [data-testid="stMetricValue"] {
            font-size: 1.2rem !important;
        }
    }

    /* === line-height 전역 === */
    .stMarkdown, .stText, .stCaption {
        line-height: 1.5;
    }
</style>
"""


def inject_styles():
    """앱 시작 시 CSS 스타일 주입 (한 번만 호출)"""
    st.markdown(APP_CSS, unsafe_allow_html=True)
