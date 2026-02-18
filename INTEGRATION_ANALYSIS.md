# 통합 분석: 재사용 가능한 자원

## 1. 기존 프로젝트 (guitar-worship-assistant)

### ✅ 즉시 재사용 가능 (Production-Ready)

| 컴포넌트 | 파일 | 기능 | 활용 방안 |
|----------|------|------|----------|
| **AudioExtractor** | `audio_extractor.py` | YouTube URL → WAV 다운로드 | 영상 오디오 추출 |
| **SourceSeparator** | `source_separator.py` | Demucs 기타 소스 분리 | 기타 트랙만 추출 |
| **ToneAnalyzer** | `tone_analyzer.py` | 오디오 → 톤 특성 분석 | 톤 프로필 생성 |
| **PresetMatcher** | `preset_matcher.py` | 톤 → POD Go 프리셋 매칭 | 세팅 추천 |
| **Exception System** | `exceptions.py` | 에러 핸들링 | 안정적인 에러 처리 |
| **RetryUtils** | `retry_utils.py` | 재시도 로직 | 네트워크 안정성 |

### 🔧 수정 후 활용 가능

| 컴포넌트 | 현재 상태 | 필요한 수정 |
|----------|----------|------------|
| **PitchTracker** | GAPS 모델 통합됨 | 워십 곡 특화 파라미터 |
| **ChordDetector** | BTC 모델 통합됨 | 한국 CCM 코드 패턴 |
| **CLI** | Click 기반 | 웹 API로 변환 |

### 📊 기존 ToneAnalyzer 출력 형식

```python
@dataclass
class ToneProfile:
    gain_category: str        # Clean, Edge, Crunch, High Gain
    eq_category: str          # Dark, Neutral, Bright, Presence
    has_reverb: bool
    reverb_intensity: float   # 0.0 - 1.0
    has_delay: bool
    reverb_type: str          # room, plate, hall, spring
    delay_time_ms: float
    bpm: float
    style_estimate: str       # hillsong, bethel, traditional, modern
    confidence: float
```

---

## 2. 새로 추가된 MD 데이터베이스

### GUITAR_DATABASE.md
| 데이터 | 상태 | 활용 |
|--------|------|------|
| 픽업 타입별 특성 (SSS, HSS, HH, P90, Filter'Tron) | ✅ 완성 | 기타별 보정 로직 |
| 기타 모델별 POD Go 보완 전략 | ✅ 완성 | 세팅 자동 조정 |
| 험 캔슬링 위치 정보 | ✅ 완성 | 픽업 추천 |
| 워십 스타일별 추천 기타 | ✅ 완성 | 매칭 알고리즘 |

### WORSHIP_GUITAR_TONE_DATABASE.md
| 데이터 | 상태 | 활용 |
|--------|------|------|
| 해외 워십팀 톤 특성 (Hillsong, Bethel, Elevation 등) | ✅ 완성 | 스타일 매칭 |
| 한국 워십팀 톤 특성 (마커스, GIFTED, 팀룩 등) | ✅ 기본 | 확장 필요 |
| 기타리스트 페달보드 정보 | ✅ 완성 | 레퍼런스 |
| POD Go 추천 세팅 | ✅ 완성 | 프리셋 템플릿 |
| 딜레이 타임 레퍼런스 (BPM별) | ✅ 완성 | 자동 계산 |

### POD_GO_DATABASE.md
| 데이터 | 상태 | 활용 |
|--------|------|------|
| 전체 앰프 모델 (80+) | ✅ 완성 | 앰프 추천 |
| 전체 캐비닛 모델 | ✅ 완성 | 캐비닛 추천 |
| 전체 마이크 모델 | ✅ 완성 | 마이크 추천 |
| 전체 이펙트 모델 (200+) | ✅ 완성 | 이펙트 추천 |
| 워십 추천 태그 | ✅ 완성 | 필터링 |

### MULTI_EFFECTS_DATABASE.md
| 데이터 | 상태 | 활용 |
|--------|------|------|
| POD Go 사양 | ✅ 완성 | 제약 조건 |
| 타 장비 비교 (Helix, Quad Cortex 등) | ✅ 완성 | 향후 확장 |
| 앰프 모델 매핑 (POD Go → 타 장비) | ✅ 완성 | 프리셋 변환 |

---

## 3. 통합 아키텍처 제안

### 데이터 흐름

```
┌─────────────────────────────────────────────────────────────┐
│                    사용자 입력                               │
├─────────────────────────────────────────────────────────────┤
│ 1. YouTube URL                                              │
│ 2. 기타 모델 (예: 멕시코 펜더 스트랫 SSS)                     │
│ 3. 멀티이펙터 (예: POD Go)                                   │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│              Phase 1: YouTube 메타데이터 추출                │
├─────────────────────────────────────────────────────────────┤
│ [audio_extractor.py] → yt-dlp                               │
│                                                             │
│ 추출 정보:                                                   │
│ - 제목: "GIFTED | 주를 바라보며"                              │
│ - 설명란 전체 (세션 정보 포함)                                │
│ - 채널명, 업로드 날짜, 길이                                   │
│                                                             │
│ 신뢰도: ✅ 100% (YouTube API 공식 데이터)                    │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│              Phase 2: 설명란 파싱 (신규 개발 필요)            │
├─────────────────────────────────────────────────────────────┤
│ 파싱 대상:                                                   │
│ "E. Guitar : 최종호"  →  { guitarist: "최종호" }             │
│ "Venue : 수원 시은소교회"  →  { venue: "..." }               │
│ "Mixed by 최종호"  →  { mixer: "..." }                       │
│                                                             │
│ 과제: 한국 워십 채널 설명란 포맷이 비일관적                    │
│ 해결: 여러 패턴 정규식 + 휴리스틱                             │
│                                                             │
│ 신뢰도: ⭐⭐⭐⭐ (설명란에서 직접 추출)                       │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│              Phase 3: 톤 분석 (선택적)                       │
├─────────────────────────────────────────────────────────────┤
│ [source_separator.py] → 기타 트랙 분리                       │
│ [tone_analyzer.py] → 스펙트럴 분석                           │
│                                                             │
│ 분석 결과:                                                   │
│ - gain_category: "Edge"                                     │
│ - eq_category: "Neutral"                                    │
│ - has_reverb: true, reverb_intensity: 0.6                   │
│ - style_estimate: "hillsong"                                │
│                                                             │
│ 신뢰도: ⭐⭐⭐ (AI 분석, 참고용)                             │
│ 주의: "이 분석은 참고용입니다" 명시 필요                      │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│              Phase 4: 기타 타입별 보정                       │
├─────────────────────────────────────────────────────────────┤
│ [GUITAR_DATABASE.md] 참조                                   │
│                                                             │
│ 입력: "멕시코 펜더 스트랫 SSS"                                │
│ 보정 규칙:                                                   │
│ - 121 Ribbon 마이크 강제 적용                                │
│ - High Cut: 4.5~6.5kHz                                      │
│ - Mid 부스팅 필수 (EQ 또는 Screamer 808)                     │
│ - Input Gate 필수                                           │
│ - 기타 톤 노브 7~8 권장                                      │
│                                                             │
│ 신뢰도: ⭐⭐⭐⭐⭐ (검증된 보정 규칙)                        │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│              Phase 5: 프리셋 생성                            │
├─────────────────────────────────────────────────────────────┤
│ [preset_matcher.py] + [POD_GO_DATABASE.md]                  │
│                                                             │
│ 톤 분석 결과 + 기타 보정 → POD Go 세팅                        │
│                                                             │
│ 출력:                                                        │
│ - Signal Chain (블록 순서)                                   │
│ - 각 블록별 파라미터 (모든 노브 값)                           │
│ - 스냅샷 설정 (Clean/Rhythm/Lead/Ambient)                    │
│ - 물리 세팅 (픽업 위치, 톤 노브)                              │
│                                                             │
│ 신뢰도: 각 항목별 표시 (출처 명시)                            │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                    최종 출력                                 │
├─────────────────────────────────────────────────────────────┤
│ 1. POD Go Edit 따라하기 가이드 (테이블 형식)                  │
│ 2. 각 설정의 근거/출처 명시                                   │
│ 3. 신뢰도 등급 표시                                          │
│ 4. "이건 추론입니다" 경고 (해당 시)                           │
│ 5. 트러블슈팅 가이드                                         │
└─────────────────────────────────────────────────────────────┘
```

---

## 4. 신규 개발 필요 항목

### 4.1 설명란 파서 (description_parser.py)

```python
# 목표: 비일관적인 한국 워십 채널 설명란에서 정보 추출

PATTERNS = {
    # 크레딧 패턴들
    "guitarist": [
        r"E\.?\s*Guitar\s*[:\-]?\s*(.+)",
        r"일렉(?:트릭)?\s*기타\s*[:\-]?\s*(.+)",
        r"Electric\s*Guitar\s*[:\-]?\s*(.+)",
    ],
    "worship_leader": [
        r"Worship\s*Leader\s*[:\-]?\s*(.+)",
        r"인도자\s*[:\-]?\s*(.+)",
    ],
    # ... 더 많은 패턴
}

def parse_description(description: str) -> dict:
    """설명란에서 정보 추출"""
    result = {}
    for field, patterns in PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, description, re.IGNORECASE)
            if match:
                result[field] = match.group(1).strip()
                break
    return result
```

### 4.2 톤 템플릿 매처 (tone_template_matcher.py)

```python
# 목표: 장르/스타일 → 기본 톤 템플릿 매칭

TEMPLATES = {
    "ambient_worship": {
        "amp": "Litigator",
        "amp_settings": {"drive": 3.5, "mid": 6.5},
        "delay": {"model": "Transistor Tape", "time": "1/4"},
        "reverb": {"model": "Glitz", "decay": 6.0, "mix": 45},
        "confidence": "medium",
        "source": "general_principle"
    },
    # ...
}

def match_template(style: str, guitar_type: str) -> dict:
    """스타일과 기타 타입으로 템플릿 매칭"""
    template = TEMPLATES.get(style, TEMPLATES["modern_worship"])
    # 기타 타입별 보정 적용
    template = apply_guitar_corrections(template, guitar_type)
    return template
```

### 4.3 신뢰도 시스템 (confidence.py)

```python
class ConfidenceLevel(Enum):
    VERIFIED = "✅ 확인됨"      # 공식 출처 검증
    HIGH = "⭐⭐⭐⭐⭐"          # 설명란에서 직접 추출
    MEDIUM = "⭐⭐⭐⭐"          # 장르/스타일 기반 추론
    LOW = "⭐⭐⭐"              # 일반 원칙 적용
    GUESS = "⚠️ 추측"          # 근거 불충분

@dataclass
class RecommendationItem:
    name: str           # "앰프: Litigator"
    value: Any          # {"drive": 4.0, ...}
    confidence: ConfidenceLevel
    source: str         # "장르(앰비언트 워십)에서 추론"
```

---

## 5. 구현 우선순위

### Phase 1: 핵심 파이프라인 (Week 1-2)
1. ✅ YouTube 메타데이터 추출 (기존 코드 활용)
2. 🔧 설명란 파서 개발
3. 🔧 톤 템플릿 매처 개발
4. 🔧 신뢰도 시스템 구현

### Phase 2: 보정 로직 (Week 3)
1. 기타 타입별 보정 로직 (MD 데이터 → 코드 변환)
2. POD Go 프리셋 생성기
3. 출력 포맷터 (테이블, JSON)

### Phase 3: 선택적 오디오 분석 (Week 4+)
1. 기타 트랙 분리 (기존 코드 활용)
2. 톤 분석 통합 (기존 코드 활용)
3. 분석 결과 → 템플릿 보정

---

## 6. 핵심 질문

### 결정 필요 사항
1. **오디오 분석 포함 여부**: 시간이 오래 걸림 (1곡당 1-2분). MVP에서 제외할까요?
2. **웹 UI vs CLI**: 어떤 형태로 먼저 만들까요?
3. **데이터 저장**: 검증된 세팅을 어디에 저장할까요? (JSON 파일 / DB)

### 현재 가능한 것
- ✅ YouTube URL → 메타데이터 추출
- ✅ 장르/스타일 기반 톤 템플릿 추천
- ✅ 기타 타입별 보정
- ⚠️ 오디오 분석 (시간 소요, 선택적)
