"""
YouTube 설명란 파서

한국 워십 채널들의 비일관적인 설명란 포맷에서 정보 추출
- 세션 정보 (기타리스트, 보컬, 드러머 등)
- 곡 정보 (아티스트, 편곡자)
- 행사 정보 (장소, 이벤트명)
"""

import re
from dataclasses import dataclass, field
from typing import Optional, List, Dict
from enum import Enum


class ConfidenceLevel(Enum):
    """신뢰도 등급"""
    VERIFIED = "✅ 확인됨"       # 공식 출처 검증
    HIGH = "⭐⭐⭐⭐⭐"           # 설명란에서 직접 추출
    MEDIUM = "⭐⭐⭐⭐"           # 장르/스타일 기반 추론
    LOW = "⭐⭐⭐"               # 일반 원칙 적용
    GUESS = "⚠️ 추측"           # 근거 불충분


@dataclass
class ParsedField:
    """파싱된 필드 (값 + 신뢰도)"""
    value: str
    confidence: ConfidenceLevel = ConfidenceLevel.HIGH
    source: str = "설명란"

    def __str__(self):
        return self.value


@dataclass
class ParsedCredits:
    """설명란에서 추출한 크레딧 정보"""

    # 세션 정보
    electric_guitarist: Optional[ParsedField] = None
    acoustic_guitarist: Optional[ParsedField] = None
    worship_leader: Optional[ParsedField] = None
    vocalist: Optional[List[ParsedField]] = None
    keyboardist: Optional[ParsedField] = None
    bassist: Optional[ParsedField] = None
    drummer: Optional[ParsedField] = None

    # 곡 정보
    song_title: Optional[ParsedField] = None
    original_artist: Optional[ParsedField] = None
    arranger: Optional[ParsedField] = None

    # 프로덕션 정보
    mixer: Optional[ParsedField] = None
    recording_engineer: Optional[ParsedField] = None
    video_editor: Optional[ParsedField] = None

    # 행사 정보
    venue: Optional[ParsedField] = None
    event_name: Optional[ParsedField] = None

    # 원본 텍스트 (디버깅용)
    raw_description: str = ""

    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        result = {}
        for key, value in self.__dict__.items():
            if key == 'raw_description':
                continue
            if value is not None:
                if isinstance(value, list):
                    result[key] = [str(v) for v in value]
                elif isinstance(value, ParsedField):
                    result[key] = str(value)
        return result


# === 파싱 패턴 정의 ===

# 일렉 기타
ELECTRIC_GUITAR_PATTERNS = [
    r'E\.?\s*Guitar\s*(?:\d+)?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'E\.?\s*Gt\.?\s*(?:\d+)?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'Electric\s*Guitar\s*(?:\d+)?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'일렉(?:트릭)?\s*기타\s*(?:\d+)?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'일렉\s*[:\-]\s*(.+?)(?:\n|$)',
    r'(?<!어쿠스틱\s)(?<!통)기타\s*[:\-]\s*(.+?)(?:\n|$)',  # 폴백 (어쿠스틱/통기타 제외)
]

# 어쿠스틱 기타
ACOUSTIC_GUITAR_PATTERNS = [
    r'A\.?\s*Guitar\s*[:\-]\s*(.+?)(?:\n|$)',
    r'A\.?\s*Gt\.?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'Acoustic\s*Guitar\s*[:\-]\s*(.+?)(?:\n|$)',
    r'어쿠스틱\s*기타\s*[:\-]\s*(.+?)(?:\n|$)',
    r'통기타\s*[:\-]\s*(.+?)(?:\n|$)',
]

# 워십 리더
WORSHIP_LEADER_PATTERNS = [
    r'Worship\s*Leader\s*[:\-]\s*(.+?)(?:\n|$)',
    r'W\.?\s*L\.?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'인도(?:자)?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'워십\s*리더\s*[:\-]\s*(.+?)(?:\n|$)',
    r'찬양\s*인도\s*[:\-]\s*(.+?)(?:\n|$)',
]

# 보컬
VOCAL_PATTERNS = [
    r'Vocal\s*[:\-]\s*(.+?)(?:\n|$)',
    r'Voc\.?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'보컬\s*[:\-]\s*(.+?)(?:\n|$)',
    r'싱어\s*[:\-]\s*(.+?)(?:\n|$)',
]

# 키보드
KEYBOARD_PATTERNS = [
    r'Key(?:board)?\.?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'Piano\s*[:\-]\s*(.+?)(?:\n|$)',
    r'Synth(?:esizer)?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'건반\s*[:\-]\s*(.+?)(?:\n|$)',
    r'키보드\s*[:\-]\s*(.+?)(?:\n|$)',
    r'피아노\s*[:\-]\s*(.+?)(?:\n|$)',
]

# 베이스
BASS_PATTERNS = [
    r'Bass\s*[:\-]\s*(.+?)(?:\n|$)',
    r'베이스\s*[:\-]\s*(.+?)(?:\n|$)',
]

# 드럼
DRUM_PATTERNS = [
    r'Drum(?:s)?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'Dr\.?\s*[:\-]\s*(.+?)(?:\n|$)',
    r'드럼\s*[:\-]\s*(.+?)(?:\n|$)',
]

# 편곡자
ARRANGER_PATTERNS = [
    r'(?:Chord\s*)?Arrange[dr]?\s*(?:by)?\s*[:\-]?\s*(.+?)(?:\n|$)',
    r'편곡\s*[:\-]\s*(.+?)(?:\n|$)',
    r'코드\s*편곡\s*[:\-]\s*(.+?)(?:\n|$)',
]

# 믹싱
MIXER_PATTERNS = [
    r'Mix(?:ed)?\s*(?:by)?\s*[:\-]?\s*(.+?)(?:\n|$)',
    r'믹싱\s*[:\-]\s*(.+?)(?:\n|$)',
    r'믹스\s*[:\-]\s*(.+?)(?:\n|$)',
]

# 녹음
RECORDING_PATTERNS = [
    r'(?:Live\s*)?Record(?:ing|ed)?\s*(?:by)?\s*[:\-]?\s*(.+?)(?:\n|$)',
    r'녹음\s*[:\-]\s*(.+?)(?:\n|$)',
    r'레코딩\s*[:\-]\s*(.+?)(?:\n|$)',
]

# 영상 편집
VIDEO_EDITOR_PATTERNS = [
    r'Edit(?:ed)?\s*(?:by)?\s*[:\-]?\s*(.+?)(?:\n|$)',
    r'Video\s*[:\-]\s*(.+?)(?:\n|$)',
    r'Filmed?\s*(?:by)?\s*[:\-]?\s*(.+?)(?:\n|$)',
    r'영상\s*편집\s*[:\-]\s*(.+?)(?:\n|$)',
    r'편집\s*[:\-]\s*(.+?)(?:\n|$)',
]

# 장소
VENUE_PATTERNS = [
    r'Venue\s*[:\-]\s*(.+?)(?:\n|$)',
    r'장소\s*[:\-]\s*(.+?)(?:\n|$)',
    r'at\s+(.+?교회|.+?센터|.+?홀)(?:\n|$)',
    r'@\s*(.+?)(?:\n|$)',
]

# 이벤트
EVENT_PATTERNS = [
    r'\[(.+?)\]',  # 제목에서 대괄호 안의 텍스트
    r'(\d+차\s*집회)',
    r'(\w+\s*CAMP)',
    r'(\w+\s*Conference)',
    r'(\w+\s*Festival)',
]


def _clean_extracted_value(value: str) -> str:
    """추출된 값에서 불필요한 후행 텍스트 제거"""
    # 후행 쉼표/세미콜론 제거
    value = re.sub(r'[,;]$', '', value).strip()
    # Instagram 핸들 제거 (@username)
    value = re.sub(r'\s*@[\w.]+\s*$', '', value).strip()
    # 괄호 안의 보조 정보 추출 후 메인 이름만 반환
    # 예: "최종호 (Jong-ho Choi)" → "최종호"
    paren_match = re.match(r'^(.+?)\s*\(.*\)\s*$', value)
    if paren_match:
        value = paren_match.group(1).strip()
    return value


def _extract_first_match(text: str, patterns: List[str]) -> Optional[str]:
    """패턴 리스트에서 첫 번째 매칭 추출"""
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            value = _clean_extracted_value(match.group(1).strip())
            if value:
                return value
    return None


def _extract_all_matches(text: str, patterns: List[str]) -> List[str]:
    """패턴 리스트에서 모든 매칭 추출 (여러 일렉 기타리스트 등)"""
    results = []
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE):
            value = _clean_extracted_value(match.group(1).strip())
            if value and value not in results:
                results.append(value)
    return results


def _extract_multiple_names(text: str) -> List[str]:
    """여러 이름 추출 (쉼표/&/공백 구분)"""
    # Instagram 핸들 제거
    text = re.sub(r'@[\w.]+', '', text).strip()
    # 괄호 안의 영문 이름 제거
    text = re.sub(r'\([^)]*\)', '', text).strip()

    # 쉼표 또는 & 구분
    if ',' in text or '&' in text:
        names = re.split(r'[,&]', text)
        names = [n.strip() for n in names]
    # 공백으로 구분 (한국 이름 2-4글자 기준)
    else:
        names = re.findall(r'[\uac00-\ud7af]{2,4}', text)
        if not names:
            names = [text.strip()]
    return [n for n in names if n]


def parse_description(description: str, title: str = "") -> ParsedCredits:
    """
    YouTube 설명란에서 정보 추출

    Args:
        description: YouTube 영상 설명란 텍스트
        title: 영상 제목 (추가 정보 추출용)

    Returns:
        ParsedCredits 객체
    """
    result = ParsedCredits(raw_description=description)

    # 일렉 기타리스트 (여러 명 감지 지원)
    e_guitars = _extract_all_matches(description, ELECTRIC_GUITAR_PATTERNS)
    if e_guitars:
        # 첫 번째를 메인 기타리스트로 설정
        result.electric_guitarist = ParsedField(e_guitars[0])
        # 여러 명인 경우 쉼표 구분으로 합치기
        if len(e_guitars) > 1:
            result.electric_guitarist = ParsedField(", ".join(e_guitars))

    # 어쿠스틱 기타리스트
    a_guitar = _extract_first_match(description, ACOUSTIC_GUITAR_PATTERNS)
    if a_guitar:
        result.acoustic_guitarist = ParsedField(a_guitar)

    # 워십 리더
    leader = _extract_first_match(description, WORSHIP_LEADER_PATTERNS)
    if leader:
        result.worship_leader = ParsedField(leader)

    # 보컬 (여러 명 가능)
    vocal = _extract_first_match(description, VOCAL_PATTERNS)
    if vocal:
        names = _extract_multiple_names(vocal)
        result.vocalist = [ParsedField(name) for name in names]

    # 키보드
    keys = _extract_first_match(description, KEYBOARD_PATTERNS)
    if keys:
        result.keyboardist = ParsedField(keys)

    # 베이스
    bass = _extract_first_match(description, BASS_PATTERNS)
    if bass:
        result.bassist = ParsedField(bass)

    # 드럼
    drums = _extract_first_match(description, DRUM_PATTERNS)
    if drums:
        result.drummer = ParsedField(drums)

    # 편곡자
    arranger = _extract_first_match(description, ARRANGER_PATTERNS)
    if arranger:
        result.arranger = ParsedField(arranger)

    # 믹싱
    mixer = _extract_first_match(description, MIXER_PATTERNS)
    if mixer:
        result.mixer = ParsedField(mixer)

    # 녹음
    recording = _extract_first_match(description, RECORDING_PATTERNS)
    if recording:
        result.recording_engineer = ParsedField(recording)

    # 영상 편집
    editor = _extract_first_match(description, VIDEO_EDITOR_PATTERNS)
    if editor:
        result.video_editor = ParsedField(editor)

    # 장소
    venue = _extract_first_match(description, VENUE_PATTERNS)
    if venue:
        result.venue = ParsedField(venue)

    # 이벤트 (제목에서 추출)
    event = _extract_first_match(title, EVENT_PATTERNS)
    if event:
        result.event_name = ParsedField(event)

    return result


def parse_song_info_from_title(title: str) -> Dict[str, Optional[str]]:
    """
    영상 제목에서 곡 정보 추출

    예시:
    - "GIFTED | 주를 바라보며" → {"team": "GIFTED", "song": "주를 바라보며"}
    - "[마커스워십] 여호와의 집" → {"team": "마커스워십", "song": "여호와의 집"}
    - "주와 함께 걸어가네 - 팀룩워십" → {"song": "주와 함께 걸어가네", "team": "팀룩워십"}
    """
    result = {"team": None, "song": None}

    # 패턴 1: "팀명 | 곡명"
    match = re.match(r'(.+?)\s*[|\-]\s*(.+)', title)
    if match:
        part1, part2 = match.group(1).strip(), match.group(2).strip()
        # 한글이 많은 쪽이 곡명일 가능성 높음
        korean_count1 = len(re.findall(r'[\uac00-\ud7af]', part1))
        korean_count2 = len(re.findall(r'[\uac00-\ud7af]', part2))

        # 영문 대문자로 시작하면 팀명일 가능성 높음
        if re.match(r'^[A-Z]', part1):
            result["team"] = part1
            result["song"] = part2
        elif re.match(r'^[A-Z]', part2):
            result["song"] = part1
            result["team"] = part2
        elif korean_count1 < korean_count2:
            result["team"] = part1
            result["song"] = part2
        else:
            result["song"] = part1
            result["team"] = part2

    # 패턴 2: "[팀명] 곡명"
    match = re.match(r'\[(.+?)\]\s*(.+)', title)
    if match and not result["team"]:
        result["team"] = match.group(1).strip()
        result["song"] = match.group(2).strip()

    # 패턴 3: 팀명 없이 곡명만
    if not result["song"]:
        # 특수문자 제거 후 제목 전체를 곡명으로
        result["song"] = re.sub(r'[\[\]|]', '', title).strip()

    return result


# === 테스트 ===
if __name__ == "__main__":
    # GIFTED 영상 설명란 예시
    test_description = """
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

    test_title = "GIFTED | 주를 바라보며 / 내 마음을 가득 채운"

    print("=" * 50)
    print("설명란 파싱 테스트")
    print("=" * 50)

    credits = parse_description(test_description, test_title)
    for key, value in credits.to_dict().items():
        print(f"{key}: {value}")

    print("\n" + "=" * 50)
    print("제목 파싱 테스트")
    print("=" * 50)

    song_info = parse_song_info_from_title(test_title)
    print(f"팀: {song_info['team']}")
    print(f"곡: {song_info['song']}")

    # 추가 테스트
    print("\n" + "=" * 50)
    print("다양한 제목 테스트")
    print("=" * 50)

    test_titles = [
        "GIFTED | 주를 바라보며",
        "[마커스워십] 여호와의 집",
        "주와 함께 걸어가네 - 팀룩워십",
        "어노인팅 - 나의 가는 길",
        "Hillsong Worship | What A Beautiful Name",
    ]

    for t in test_titles:
        info = parse_song_info_from_title(t)
        print(f"'{t}' → 팀: {info['team']}, 곡: {info['song']}")
