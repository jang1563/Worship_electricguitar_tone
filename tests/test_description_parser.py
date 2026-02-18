"""description_parser.py 유닛 테스트"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.description_parser import (
    parse_description,
    parse_song_info_from_title,
    ParsedCredits,
    ParsedField,
    ConfidenceLevel,
    _extract_first_match,
    _extract_multiple_names,
    ELECTRIC_GUITAR_PATTERNS,
)


class TestParseDescription:
    """설명란 파서 테스트"""

    GIFTED_DESCRIPTION = """
NUMBERS SUMMER CAMP 1st Day [GIFTED Live]

Worship Leader : 이오늘
Vocal : 서동현, 이하영, 예온, 이신영
A. Guitar : 이하영
E. Guitar : 최종호
Key : 이신영
Bass : 이정민
Drum : 김우찬

Chord Arranged by 박찬영
Live recording by 김성원
Mixed by 최종호
Filmed by 백준혁 이철민 최하민 박평강 신승리 강성범 변준영
Edited by 최종호

Venue : 수원 시은소교회
"""

    def test_basic_credits_extraction(self):
        result = parse_description(self.GIFTED_DESCRIPTION)
        assert result.electric_guitarist is not None
        assert result.electric_guitarist.value == "최종호"
        assert result.acoustic_guitarist.value == "이하영"
        assert result.worship_leader.value == "이오늘"
        assert result.bassist.value == "이정민"
        assert result.drummer.value == "김우찬"

    def test_vocalist_multiple_names(self):
        result = parse_description(self.GIFTED_DESCRIPTION)
        assert result.vocalist is not None
        assert len(result.vocalist) >= 2

    def test_production_credits(self):
        result = parse_description(self.GIFTED_DESCRIPTION)
        assert result.mixer is not None
        assert "최종호" in result.mixer.value

    def test_venue_extraction(self):
        result = parse_description(self.GIFTED_DESCRIPTION)
        assert result.venue is not None
        assert "시은소교회" in result.venue.value

    def test_event_from_title(self):
        result = parse_description(self.GIFTED_DESCRIPTION, "NUMBERS SUMMER CAMP")
        assert result.event_name is not None

    def test_english_format(self):
        desc = """
Electric Guitar : John Park
Worship Leader : Sarah Kim
Bass : Mike Lee
Drums : David Cho
"""
        result = parse_description(desc)
        assert result.electric_guitarist.value == "John Park"
        assert result.worship_leader.value == "Sarah Kim"

    def test_abbreviated_format(self):
        desc = """
E.Gt : 최종호
A.Gt : 이하영
Dr : 김우찬
"""
        result = parse_description(desc)
        assert result.electric_guitarist is not None
        assert result.drummer is not None

    def test_korean_format(self):
        desc = """
일렉기타 : 홍길동
어쿠스틱 기타 : 이순신
키보드 : 세종대왕
베이스 : 장영실
드럼 : 이황
"""
        result = parse_description(desc)
        assert result.electric_guitarist.value == "홍길동"
        assert result.keyboardist.value == "세종대왕"

    def test_empty_description(self):
        result = parse_description("")
        assert result.electric_guitarist is None
        assert result.worship_leader is None
        assert result.to_dict() == {}

    def test_to_dict_excludes_raw(self):
        result = parse_description(self.GIFTED_DESCRIPTION)
        d = result.to_dict()
        assert "raw_description" not in d
        assert "electric_guitarist" in d

    def test_confidence_levels(self):
        result = parse_description(self.GIFTED_DESCRIPTION)
        assert result.electric_guitarist.confidence == ConfidenceLevel.HIGH


class TestParseSongInfoFromTitle:
    """제목 파서 테스트"""

    def test_pipe_separator(self):
        info = parse_song_info_from_title("GIFTED | 주를 바라보며")
        assert info["team"] == "GIFTED"
        assert info["song"] == "주를 바라보며"

    def test_bracket_format(self):
        info = parse_song_info_from_title("[마커스워십] 여호와의 집")
        assert info["team"] == "마커스워십"
        assert info["song"] == "여호와의 집"

    def test_dash_separator(self):
        info = parse_song_info_from_title("주와 함께 걸어가네 - 팀룩워십")
        # 팀룩워십 starts with non-ASCII but has more Korean chars
        assert info["song"] is not None
        assert info["team"] is not None

    def test_english_title(self):
        info = parse_song_info_from_title("Hillsong Worship | What A Beautiful Name")
        assert info["team"] == "Hillsong Worship"
        assert info["song"] == "What A Beautiful Name"

    def test_no_separator(self):
        info = parse_song_info_from_title("여호와의 집에 올라가자")
        assert info["song"] == "여호와의 집에 올라가자"

    def test_complex_title(self):
        info = parse_song_info_from_title("GIFTED | 주를 바라보며 / 내 마음을 가득 채운")
        assert info["team"] == "GIFTED"
        assert "주를 바라보며" in info["song"]


class TestExtractMultipleNames:
    """이름 추출 테스트"""

    def test_comma_separated(self):
        names = _extract_multiple_names("서동현, 이하영, 예온")
        assert len(names) == 3
        assert "서동현" in names

    def test_single_name(self):
        names = _extract_multiple_names("최종호")
        assert len(names) == 1
        assert names[0] == "최종호"

    def test_english_names(self):
        names = _extract_multiple_names("John, Sarah, Mike")
        assert len(names) == 3


class TestExtractFirstMatch:
    """패턴 매칭 테스트"""

    def test_match_found(self):
        text = "E. Guitar : 최종호\nBass : 이정민"
        result = _extract_first_match(text, ELECTRIC_GUITAR_PATTERNS)
        assert result == "최종호"

    def test_no_match(self):
        text = "This is unrelated text"
        result = _extract_first_match(text, ELECTRIC_GUITAR_PATTERNS)
        assert result is None

    def test_trailing_comma_cleanup(self):
        text = "E. Guitar : 최종호,"
        result = _extract_first_match(text, ELECTRIC_GUITAR_PATTERNS)
        assert result == "최종호"
