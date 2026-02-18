"""
PDF 내보내기 모듈

POD Go 이펙트 체인 리포트를 PDF로 내보냅니다.
한글 폰트를 자동으로 감지하여 한/영 혼용 텍스트를 지원합니다.

Dependencies:
    pip install fpdf2
"""

import logging
import re
from pathlib import Path
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)

try:
    from fpdf import FPDF
    PDF_AVAILABLE = True
except ImportError:
    FPDF = None  # type: ignore[misc,assignment]
    PDF_AVAILABLE = False
    logger.warning("fpdf2 패키지가 설치되지 않았습니다: pip install fpdf2")


# fpdf2 미설치 시 클래스 정의를 위한 기본 부모 클래스
_PDFBase = FPDF if PDF_AVAILABLE else object


# ============================================================
# 한글 폰트 탐색
# ============================================================

def _find_korean_font() -> Optional[str]:
    """시스템에서 한글 지원 폰트 경로를 탐색"""
    import platform

    candidates = []

    system = platform.system()
    if system == "Darwin":  # macOS
        candidates = [
            "/System/Library/Fonts/AppleSDGothicNeo.ttc",
            "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
            "/Library/Fonts/AppleSDGothicNeo.ttc",
            "/System/Library/Fonts/Supplemental/NanumGothic.ttf",
        ]
    elif system == "Windows":
        candidates = [
            "C:/Windows/Fonts/malgun.ttf",       # 맑은 고딕
            "C:/Windows/Fonts/gulim.ttc",          # 굴림
            "C:/Windows/Fonts/NanumGothic.ttf",
        ]
    elif system == "Linux":
        candidates = [
            "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
            "/usr/share/fonts/nanum-fonts/NanumGothic.ttf",
            "/usr/share/fonts/truetype/unfonts-core/UnDotum.ttf",
        ]

    for font_path in candidates:
        if Path(font_path).exists():
            return font_path

    return None


# ============================================================
# PDF 생성기
# ============================================================

class ToneReportPDF(_PDFBase):  # type: ignore[misc]
    """POD Go 톤 리포트 PDF 생성기"""

    def __init__(self, title: str = "POD Go Tone Setting"):
        super().__init__()
        self.title_text = title
        self._korean_font_name = None
        self._setup_fonts()

    def _setup_fonts(self):
        """폰트 설정"""
        korean_font = _find_korean_font()
        if korean_font:
            self._korean_font_name = "Korean"
            self.add_font("Korean", "", korean_font)
            self.add_font("Korean", "B", korean_font)
        else:
            logger.warning("한글 폰트를 찾을 수 없습니다. 영문으로 대체됩니다.")

    def _set_font_safe(self, style: str = "", size: int = 10):
        """한글 폰트가 있으면 사용, 없으면 Helvetica 폴백"""
        if self._korean_font_name:
            self.set_font(self._korean_font_name, style=style, size=size)
        else:
            self.set_font("Helvetica", style=style, size=size)

    def header(self):
        self._set_font_safe("B", 14)
        self.set_fill_color(30, 30, 30)
        self.set_text_color(255, 255, 255)
        self.cell(0, 12, self.title_text, border=0, align="C", fill=True, new_x="LMARGIN", new_y="NEXT")
        self.ln(4)
        self.set_text_color(0, 0, 0)

    def footer(self):
        self.set_y(-15)
        self._set_font_safe("", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")

    def section_title(self, text: str):
        self.ln(4)
        self._set_font_safe("B", 12)
        self.set_fill_color(50, 50, 60)
        self.set_text_color(255, 255, 255)
        self.cell(0, 9, f"  {text}", fill=True, new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(0, 0, 0)
        self.ln(2)

    def subsection_title(self, text: str):
        self.ln(2)
        self._set_font_safe("B", 10)
        self.set_text_color(40, 40, 120)
        self.cell(0, 7, text, new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(0, 0, 0)

    def key_value(self, key: str, value: str):
        page_w = self.w - self.l_margin - self.r_margin
        key_w = page_w * 0.35
        val_w = page_w * 0.65
        self._set_font_safe("B", 8)
        self.cell(key_w, 6, f"  {key}:", new_x="RIGHT")
        self._set_font_safe("", 8)
        self.cell(val_w, 6, str(value), new_x="LMARGIN", new_y="NEXT")

    def note_box(self, text: str):
        self._set_font_safe("", 8)
        self.set_fill_color(245, 245, 220)
        self.set_text_color(80, 80, 0)
        self.multi_cell(0, 5, f"  TIP: {text}", fill=True)
        self.set_text_color(0, 0, 0)
        self.ln(1)

    def param_table(self, params: Dict[str, Any]):
        """파라미터 테이블 렌더링 (동적 너비)"""
        if not params:
            return

        page_w = self.w - self.l_margin - self.r_margin
        col_w = page_w * 0.6
        val_w = page_w * 0.4
        self._set_font_safe("B", 7)
        self.set_fill_color(220, 220, 230)
        self.cell(col_w, 6, "Parameter", border=1, fill=True)
        self.cell(val_w, 6, "Value", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

        self._set_font_safe("", 7)
        fill = False
        for param, value in params.items():
            if fill:
                self.set_fill_color(245, 245, 250)

            if isinstance(value, bool):
                display = "On" if value else "Off"
            elif isinstance(value, float):
                display = f"{value:.1f}"
            else:
                display = str(value)

            param_display = param.replace("_", " ").title()
            self.cell(col_w, 5, f"  {param_display}", border="LR", fill=fill)
            self.cell(val_w, 5, display, border="LR", fill=fill, new_x="LMARGIN", new_y="NEXT")
            fill = not fill

        # 테이블 하단 선
        self.cell(col_w + val_w, 0, "", border="T", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)


# ============================================================
# 메인 내보내기 함수
# ============================================================

def export_pdf(
    chain_report_md: str,
    title: str = "POD Go Tone Setting Guide",
    output_path: Optional[str] = None,
) -> bytes:
    """
    마크다운 체인 리포트를 PDF로 변환

    Args:
        chain_report_md: format_pod_go_chain_report()의 출력 마크다운
        title: PDF 제목
        output_path: 파일 저장 경로 (None이면 bytes만 반환)

    Returns:
        PDF 바이트 데이터
    """
    if not PDF_AVAILABLE:
        raise ImportError("fpdf2 패키지가 필요합니다: pip install fpdf2")

    pdf = ToneReportPDF(title=title)
    pdf.alias_nb_pages()
    pdf.add_page()

    # 마크다운 파싱 및 렌더링
    _render_markdown_to_pdf(pdf, chain_report_md)

    pdf_bytes = bytes(pdf.output())

    if output_path:
        Path(output_path).write_bytes(pdf_bytes)
        logger.info(f"PDF saved to: {output_path}")

    return pdf_bytes


def _render_markdown_to_pdf(pdf: ToneReportPDF, md: str):
    """마크다운 텍스트를 PDF 요소로 변환"""
    lines = md.split("\n")
    in_table = False
    table_rows = []

    i = 0
    while i < len(lines):
        # 커서를 항상 왼쪽 마진으로 리셋 (multi_cell 후 커서가 오른쪽 끝으로 이동하는 문제 방지)
        pdf.set_x(pdf.l_margin)
        line = lines[i].rstrip()

        # 빈 줄
        if not line:
            if in_table and table_rows:
                _render_table(pdf, table_rows)
                table_rows = []
                in_table = False
            i += 1
            continue

        # H1: 건너뜀 (header에서 이미 처리)
        if line.startswith("# ") and not line.startswith("## "):
            i += 1
            continue

        # H2: 섹션 제목
        if line.startswith("## "):
            if in_table and table_rows:
                _render_table(pdf, table_rows)
                table_rows = []
                in_table = False
            text = _strip_emoji(line[3:].strip())
            pdf.section_title(text)
            i += 1
            continue

        # H3: 서브섹션
        if line.startswith("### "):
            if in_table and table_rows:
                _render_table(pdf, table_rows)
                table_rows = []
                in_table = False
            text = _strip_emoji(line[4:].strip())
            pdf.subsection_title(text)
            i += 1
            continue

        # 테이블
        if "|" in line and line.strip().startswith("|"):
            # 구분선(|---|---|)은 건너뜀
            if re.match(r'^\|[\s\-:|]+\|$', line.strip()):
                i += 1
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            table_rows.append(cells)
            in_table = True
            i += 1
            continue

        # 블록 인용 (> 팁)
        if line.startswith("> "):
            if in_table and table_rows:
                _render_table(pdf, table_rows)
                table_rows = []
                in_table = False
            text = _strip_emoji(line[2:].strip())
            pdf.note_box(text)
            i += 1
            continue

        # 구분선
        if line.strip() == "---":
            if in_table and table_rows:
                _render_table(pdf, table_rows)
                table_rows = []
                in_table = False
            pdf.ln(3)
            pdf.set_draw_color(200, 200, 200)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(3)
            i += 1
            continue

        # 리스트 아이템 (- **key**: value)
        kv_match = re.match(r'^-\s+\*\*(.+?)\*\*:\s*(.+)', line)
        if kv_match:
            if in_table and table_rows:
                _render_table(pdf, table_rows)
                table_rows = []
                in_table = False
            key = _strip_emoji(kv_match.group(1))
            value = _strip_md(kv_match.group(2))
            pdf.key_value(key, value)
            i += 1
            continue

        # 리스트 아이템 (- text)
        list_match = re.match(r'^-\s+(.+)', line)
        if list_match:
            if in_table and table_rows:
                _render_table(pdf, table_rows)
                table_rows = []
                in_table = False
            text = _strip_md(list_match.group(1))
            pdf._set_font_safe("", 9)
            pdf.cell(0, 5, f"  * {text}", new_x="LMARGIN", new_y="NEXT")
            i += 1
            continue

        # 번호 리스트 (1. text)
        num_match = re.match(r'^(\d+)\.\s+(.+)', line)
        if num_match:
            if in_table and table_rows:
                _render_table(pdf, table_rows)
                table_rows = []
                in_table = False
            num = num_match.group(1)
            text = _strip_md(num_match.group(2))
            pdf._set_font_safe("", 9)
            pdf.cell(0, 5, f"  {num}. {text}", new_x="LMARGIN", new_y="NEXT")
            i += 1
            continue

        # **bold text** (단독 라인)
        bold_match = re.match(r'^\*\*(.+?)\*\*\s*$', line)
        if bold_match:
            if in_table and table_rows:
                _render_table(pdf, table_rows)
                table_rows = []
                in_table = False
            text = _strip_emoji(bold_match.group(1))
            pdf._set_font_safe("B", 9)
            pdf.cell(0, 6, text, new_x="LMARGIN", new_y="NEXT")
            i += 1
            continue

        # **모델**: `ModelName` 형식
        model_match = re.match(r'^\*\*(.+?)\*\*:\s*`(.+?)`', line)
        if model_match:
            if in_table and table_rows:
                _render_table(pdf, table_rows)
                table_rows = []
                in_table = False
            key = _strip_emoji(model_match.group(1))
            value = model_match.group(2)
            pdf.key_value(key, value)
            i += 1
            continue

        # 이탤릭 (*text*)
        italic_match = re.match(r'^\*(.+?)\*\s*$', line)
        if italic_match:
            text = _strip_md(italic_match.group(1))
            pdf._set_font_safe("", 8)
            pdf.set_text_color(100, 100, 100)
            pdf.cell(0, 5, text, new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0, 0, 0)
            i += 1
            continue

        # 일반 텍스트
        if in_table and table_rows:
            _render_table(pdf, table_rows)
            table_rows = []
            in_table = False
        text = _strip_md(line)
        pdf._set_font_safe("", 9)
        pdf.multi_cell(0, 5, text)
        i += 1

    # 남은 테이블 렌더링
    if in_table and table_rows:
        _render_table(pdf, table_rows)


def _render_table(pdf: ToneReportPDF, rows: List[List[str]]):
    """테이블 렌더링 (동적 너비, 한국어 대응)"""
    if not rows:
        return

    num_cols = len(rows[0])
    page_w = pdf.w - pdf.l_margin - pdf.r_margin

    # 최대 컬럼 수 제한 (너무 많으면 처음 4열만)
    if num_cols > 6:
        rows = [row[:6] for row in rows]
        num_cols = 6

    col_w = page_w / num_cols

    # 최소 컬럼 너비 보장 (한국어 1글자 이상)
    min_col_w = 15  # mm
    if col_w < min_col_w:
        font_size = 6
    elif col_w < 25:
        font_size = 7
    else:
        font_size = 8

    # 헤더
    pdf._set_font_safe("B", font_size)
    pdf.set_fill_color(220, 220, 230)
    for cell_text in rows[0]:
        text = _strip_md(cell_text)
        # 텍스트가 너무 길면 잘라내기
        max_chars = max(3, int(col_w / (font_size * 0.5)))
        if len(text) > max_chars:
            text = text[:max_chars - 1] + "."
        pdf.cell(col_w, 6, text, border=1, fill=True)
    pdf.ln()

    # 데이터 행
    pdf._set_font_safe("", font_size)
    fill = False
    for row in rows[1:]:
        if fill:
            pdf.set_fill_color(248, 248, 252)
        for j in range(num_cols):
            cell_text = row[j] if j < len(row) else ""
            text = _strip_md(cell_text)
            max_chars = max(3, int(col_w / (font_size * 0.5)))
            if len(text) > max_chars:
                text = text[:max_chars - 1] + "."
            pdf.cell(col_w, 5, text, border="LR", fill=fill)
        pdf.ln()
        fill = not fill

    # 하단 선
    pdf.cell(page_w, 0, "", border="T", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)


# ============================================================
# 유틸리티
# ============================================================

def _strip_emoji(text: str) -> str:
    """이모지 제거 (PDF 폰트 호환성)"""
    emoji_pattern = re.compile(
        "["
        "\U0001F300-\U0001F9FF"
        "\U00002702-\U000027B0"
        "\U0001F600-\U0001F64F"
        "\U0001F680-\U0001F6FF"
        "\U00002600-\U000026FF"
        "\U0000FE00-\U0000FE0F"
        "\U0001FA00-\U0001FA6F"
        "\U0001FA70-\U0001FAFF"
        "\U00002B50"
        "⭐⚠️✅🎸🎵🎛️🔌⚙️🔊🦶📸💡🤖📊📝📥🟢⚫⛓️📺🎧🎹🎤🥁🪕⚡"
        "\u2580-\u259F"
        "\U0001F170-\U0001F19A"
        "🅰️🅱️"
        "]+",
        flags=re.UNICODE,
    )
    return emoji_pattern.sub("", text).strip()


def _strip_md(text: str) -> str:
    """마크다운 서식 제거"""
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)  # bold
    text = re.sub(r'\*(.+?)\*', r'\1', text)        # italic
    text = re.sub(r'`(.+?)`', r'\1', text)          # code
    text = _strip_emoji(text)
    return text.strip()
