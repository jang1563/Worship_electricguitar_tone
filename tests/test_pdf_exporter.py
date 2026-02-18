"""pdf_exporter.py 유닛 테스트"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from src.pdf_exporter import (
        export_pdf,
        _strip_emoji,
        _strip_md,
        _find_korean_font,
        PDF_AVAILABLE,
    )
    SKIP_PDF = not PDF_AVAILABLE
except ImportError:
    SKIP_PDF = True


@pytest.mark.skipif(SKIP_PDF, reason="fpdf2 not installed")
class TestPdfExporter:
    """PDF 내보내기 테스트"""

    SAMPLE_MD = """# POD Go 이펙트 체인 설정

## 시그널 체인 개요

- **앰프**: Litigator
- **캐비닛**: 1x12 US Deluxe
- **마이크**: 121 Ribbon

---

## 이펙트 체인 상세 설정

### 1. Block 2: DYNAMICS

**모델**: `Kinky Comp`

> 쫀득한 컴프레서로 서스테인을 살립니다

| 파라미터 | 값 |
|---------|-----|
| Sensitivity | 4.5 |
| Level | 5.0 |

### 2. Block 4: AMP

**모델**: `Litigator`

| 파라미터 | 값 |
|---------|-----|
| Drive | 4.5 |
| Bass | 5.0 |
| Mid | 6.5 |

## 스냅샷 설정

1. **Clean**: 클린 아르페지오
2. **Crunch**: 리듬 크런치
3. **Drive**: 코러스 드라이브
4. **Lead**: 솔로 리드

## 설정 팁

- 픽업 선택: 2단 또는 4단 포지션 권장
- 볼륨 노브: 7-8로 시작

*이 세팅은 참고용입니다.*
"""

    def test_export_returns_bytes(self):
        result = export_pdf(self.SAMPLE_MD, title="Test")
        assert isinstance(result, bytes)
        assert len(result) > 0

    def test_pdf_starts_with_header(self):
        result = export_pdf(self.SAMPLE_MD, title="Test")
        assert result[:5] == b"%PDF-"

    def test_export_with_korean_title(self):
        result = export_pdf(self.SAMPLE_MD, title="POD Go 톤 세팅 가이드")
        assert isinstance(result, bytes)
        assert len(result) > 0

    def test_export_saves_to_file(self, tmp_path):
        output_file = str(tmp_path / "test.pdf")
        result = export_pdf(self.SAMPLE_MD, output_path=output_file)
        assert Path(output_file).exists()
        assert Path(output_file).read_bytes() == result

    def test_empty_markdown(self):
        result = export_pdf("", title="Empty")
        assert isinstance(result, bytes)


class TestStripEmoji:
    """이모지 제거 테스트"""

    @pytest.mark.skipif(SKIP_PDF, reason="fpdf2 not installed")
    def test_removes_emoji(self):
        assert _strip_emoji("🎸 기타") == "기타"
        assert _strip_emoji("⚙️ 설정") == "설정"

    @pytest.mark.skipif(SKIP_PDF, reason="fpdf2 not installed")
    def test_preserves_text(self):
        assert _strip_emoji("Hello World") == "Hello World"
        assert _strip_emoji("한글 텍스트") == "한글 텍스트"


class TestStripMd:
    """마크다운 서식 제거 테스트"""

    @pytest.mark.skipif(SKIP_PDF, reason="fpdf2 not installed")
    def test_removes_bold(self):
        assert _strip_md("**bold text**") == "bold text"

    @pytest.mark.skipif(SKIP_PDF, reason="fpdf2 not installed")
    def test_removes_italic(self):
        assert _strip_md("*italic text*") == "italic text"

    @pytest.mark.skipif(SKIP_PDF, reason="fpdf2 not installed")
    def test_removes_code(self):
        assert _strip_md("`code`") == "code"

    @pytest.mark.skipif(SKIP_PDF, reason="fpdf2 not installed")
    def test_mixed_formatting(self):
        result = _strip_md("**bold** and *italic* with `code`")
        assert "bold" in result
        assert "italic" in result
        assert "code" in result
        assert "**" not in result
        assert "*" not in result or result.count("*") == 0
