# Worship Electric Guitar Tone Assistant — Project Requirements

> **Version**: v0.7.0 | **Last Updated**: 2026-02-16 | **Status**: Beta

## 프로젝트 목표

유튜브 워십 영상 URL, 기타 모델, 멀티이펙터(POD Go)를 입력받아 **오디오 분석 기반의 일관된 톤 세팅 가이드**를 자동 생성하는 Streamlit 웹 앱.

---

## 시스템 아키텍처

```
YouTube URL ──→ yt-dlp 메타데이터 추출
                    │
                    ├─ [Basic] 템플릿 기반 매칭 (30초)
                    │   └─ 아티스트/장르 → 스타일 템플릿 → 톤 추천
                    │
                    └─ [Enhanced] 오디오 분석 파이프라인 (2-3분)
                        ├─ YouTube 오디오 다운로드 (yt-dlp)
                        ├─ Demucs AI 기타 트랙 분리 (htdemucs_6s, MPS/GPU)
                        ├─ librosa 스펙트럼/다이나믹스/BPM 분석
                        ├─ 자동 구간 검출 (Intro/Verse/Chorus/Bridge/Outro)
                        ├─ 구간별 톤 프로파일 생성
                        ├─ LLM 보강 추천 (Claude/OpenAI/Gemini, 선택적)
                        └─ 신뢰도 점수 계산 (0-100)
                            │
                            ↓
                    출력: 시그널 체인 + 파라미터 + 스냅샷
                        ├─ Markdown 보고서
                        ├─ PDF (한국어 폰트 지원)
                        └─ POD Go 프리셋 파일 (.pgp)
```

---

## 핵심 입력값

| 항목 | 설명 | 구현 상태 |
|------|------|----------|
| YouTube URL | 워십 찬양 영상 링크 | ✅ 완료 |
| 기타 모델 | 브랜드별 그룹 선택 또는 수동 입력 (Fender, Gibson, PRS 등) | ✅ 완료 |
| 기타 역할 | 리듬 / 리드 (이펙트 체인에 반영) | ✅ 완료 |
| 초보자 모드 | 간략화된 파라미터 표시 토글 | ✅ 완료 |
| 분석 모드 | Enhanced (오디오 분석) / Basic (템플릿) | ✅ 완료 |

---

## 출력 포맷

### 1. Signal Chain (구현 완료)

구간별 전체 시그널 체인 — Compressor → Drive → Amp → Cab → EQ → Delay → Reverb

| 블록 | 파라미터 | 비고 |
|------|---------|------|
| Compressor | sensitivity, level, attack, release | 모델 자동 선택 (다이나믹 레인지 기반) |
| Drive | gain, tone, level | 스펙트럼 분석 기반 게인 산출 |
| Amp | drive, bass, mid, treble, presence, ch_vol | 앰프 캐릭터 자동 매칭 |
| **Cab** | mic, distance, low_cut, high_cut | 앰프 캐릭터 → 캐비닛 모델 매핑 |
| **EQ** | low/mid/high freq & gain | 스펙트럼 분석 → -6~+6 dB 클램핑 |
| Delay | time, mix, feedback, low_cut, high_cut | BPM 동기화 타이밍 |
| Reverb | decay, mix, predelay, low_cut, high_cut | 공간감 분석 기반 |

### 2. 스냅샷 설정 (구현 완료)
- SNAPSHOT 1 (Clean/Verse): ON/OFF 블록 + 주요 파라미터
- SNAPSHOT 2 (Rhythm/Chorus): ON/OFF 블록 + 주요 파라미터
- SNAPSHOT 3 (Lead/Solo): ON/OFF 블록 + 주요 파라미터
- SNAPSHOT 4 (Ambient/Swell): ON/OFF 블록 + 주요 파라미터

### 3. 물리적 세팅 가이드 (구현 완료)
- 픽업 셀렉터 위치 (1~5단)
- 톤 노브 설정 (0~10)
- 볼륨 노브 설정

### 4. 내보내기 (구현 완료)
- **Markdown** (.md) — 텍스트 톤 가이드
- **PDF** — 한국어 폰트 자동 감지, 동적 컬럼 너비
- **POD Go 프리셋** (.pgp) — HLX JSON 포맷, POD Go Edit에서 직접 임포트 가능

---

## 구현 완료 기능

### Core Pipeline
- [x] YouTube URL → yt-dlp 메타데이터 추출 (제목, 채널, 설명, 길이)
- [x] 영상 설명란 파싱 → 세션 크레딧 (기타리스트, 보컬, 키보드 등)
- [x] 기타 모델 DB — 브랜드별 그룹 셀렉터 (Fender, Gibson, PRS, Ibanez 등)
- [x] 기타 타입 자동 판별 (SSS, HSS, HH, P90 등) → 픽업 보정 로직

### Audio Analysis (Enhanced Mode)
- [x] YouTube 오디오 다운로드 + WAV 변환
- [x] **Demucs htdemucs_6s** 기타 트랙 분리 (MPS/GPU 가속)
- [x] librosa 스펙트럼 분석 (bass/mid/treble 비율, spectral centroid)
- [x] 다이나믹스 분석 (estimated gain level: Clean/Crunch/HighGain)
- [x] BPM 검출 + 딜레이 싱크 타이밍 계산 (점8분, 4분, 16분, 3연)
- [x] 리버브 타임/공간감 분석
- [x] 앰프 캐릭터 추론 (fender_like, vox_like, marshall_like 등)
- [x] 자동 구간 검출 (Intro/Verse/Chorus/Bridge/Outro)
- [x] 구간별 개별 톤 프로파일 생성

### Tone Generation
- [x] 템플릿 기반 매칭 (아티스트 → 워십 스타일 → 톤 템플릿)
- [x] 오디오 분석 기반 동적 톤 생성 (spectral → amp/effects 파라미터)
- [x] LLM 보강 추천 (Claude/OpenAI/Gemini API)
- [x] 아티스트 스타일 맵 (한국 40+ / 해외 30+ 워십팀)

### Signal Chain (v0.7.0 신규)
- [x] 캐비닛 블록 — 앰프 캐릭터 기반 모델/마이크 자동 선택
- [x] EQ 블록 — 스펙트럼 분석 → parametric EQ (3밴드, -6~+6 dB)
- [x] 이펙트별 상세 파라미터 (attack/release, tone/level, low_cut/high_cut 등)
- [x] 시그널 체인 순서 정규화: Comp → Drive → Amp → Cab → EQ → Delay → Reverb

### HLX/PGP Export (v0.7.0 수정)
- [x] 3단계 파라미터 정규화:
  - `SCALE_0_10`: drive, bass, mid, treble, ch_vol, sensitivity 등 → /10
  - `SCALE_PERCENT`: mix, feedback → /100
  - `PASSTHROUGH`: Hz, ms, dB, 인치 값 → 그대로
- [x] numpy float32 JSON 직렬화 (_NumpyEncoder)
- [x] POD Go 모델 ID 검증 (pod_go_models.json 참조)
- [x] WIDE_RANGE_PARAMS 확장 (EQ freq/gain, time, decay 등)

### PDF Export (v0.7.0 수정)
- [x] 한국어 폰트 자동 감지 (NanumGothic, AppleGothic, Malgun 등)
- [x] 동적 컬럼 너비 (page_w * 0.35/0.65)
- [x] multi_cell 후 X 커서 리셋 (fpdf2 호환)
- [x] 이모지/블록 문자 제거 (Unicode U+2580-259F)
- [x] 최대 컬럼 6개 제한, 최소 너비 체크

### UI/UX
- [x] Streamlit 반응형 레이아웃 (모바일 지원)
- [x] 구간별 타임라인 시각화
- [x] 이펙트별 아이콘 (ON/OFF) + 세부 파라미터 dataframe
- [x] 주파수 밴드 에너지 시각화
- [x] 오디오 미리듣기 (원본 + 기타 분리 트랙)
- [x] A/B 스냅샷 비교 UI
- [x] BPM 딜레이 타이밍 계산기
- [x] 분석 캐시 관리 (SQLite)

### Community
- [x] 프리셋 공유/검색
- [x] 5점 평점 시스템
- [x] 카테고리별 탐색 (Ambient, Modern, Bluesy, Traditional, High Energy)
- [x] "원곡과 비슷하게 들리나요?" 검증 피드백

### Confidence Scoring
- [x] 0-100 점수 (⭐ 1~5 등급)
- [x] 세부 항목: 오디오 품질, Demucs 성공률, 구간 검출, 메타데이터 완성도
- [x] 추론 vs 사실 명확 구분

---

## 기술 스택

| 영역 | 기술 | 버전 |
|------|------|------|
| Web Framework | Streamlit | >=1.30.0 |
| Audio Analysis | librosa, scipy, soundfile | >=0.10.0 |
| AI Separation | Demucs (htdemucs_6s), PyTorch | >=4.0.0, >=2.0.0 |
| PDF Export | fpdf2 | >=2.7.0 |
| YouTube | yt-dlp | >=2024.1.0 |
| Validation | pydantic | >=2.0.0 |
| LLM (선택) | anthropic, openai, google-generativeai | 최신 |
| Test | pytest | >=7.0.0 |

---

## 프로젝트 구조

```
Worship_electricguitar_tone/
├── app.py                          # Streamlit 메인 (1225 lines)
├── requirements.txt                # 의존성
├── environment.yml                 # Conda 환경
├── docker-compose.yml              # Docker (GPU 추론)
│
├── src/                            # 핵심 비즈니스 로직 (23 모듈)
│   ├── config.py                   # 중앙 설정 상수
│   ├── tone_assistant.py           # 메인 통합 오케스트레이터
│   ├── enhanced_analyzer.py        # Enhanced 모드 분석 파이프라인
│   ├── audio_analyzer.py           # 오디오 스펙트럼/다이나믹스 분석
│   ├── section_detector.py         # 자동 구간 검출
│   ├── demucs_separator.py         # Demucs AI 기타 분리
│   ├── tone_templates.py           # 템플릿 기반 톤 매칭
│   ├── audio_driven_generator.py   # 오디오 분석 → 톤 세팅 생성
│   ├── llm_recommender.py          # LLM API 통합 (Claude/OpenAI/Gemini)
│   ├── hlx_exporter.py             # POD Go .pgp 프리셋 내보내기
│   ├── pdf_exporter.py             # PDF 보고서 (한국어 폰트)
│   ├── confidence_scorer.py        # 신뢰도 점수 (0-100)
│   ├── bpm_sync.py                 # BPM → 딜레이 타이밍
│   ├── youtube_metadata.py         # 메타데이터 추출
│   ├── description_parser.py       # 설명란 세션 파싱
│   ├── model_validator.py          # POD Go 모델 ID 검증
│   ├── analysis_cache.py           # SQLite 분석 캐시
│   └── ...
│
├── ui/                             # Streamlit UI 컴포넌트 (6 모듈)
│   ├── components.py               # 기타 셀렉터, 프리셋 카드, 타임라인
│   ├── audio_preview.py            # 오디오 플레이어 + 스펙트로그램
│   ├── comparison.py               # A/B 프리셋 비교
│   ├── sidebar.py                  # 사이드바 정보
│   └── styles.py                   # 커스텀 CSS
│
├── community/                      # 커뮤니티 프리셋 (4 모듈)
│   ├── preset_schema.py            # 데이터 모델
│   ├── preset_storage.py           # 저장/조회
│   └── preset_ratings.py           # 평점/검증
│
├── data/                           # 참조 데이터베이스
│   ├── pod_go_models.json          # POD Go 2.50 전체 모델 DB (972 lines)
│   ├── line6_model_ids.json        # 상세 모델 파라미터 (730 lines)
│   ├── multi_effects_models.json   # 크로스 디바이스 호환 (470 lines)
│   └── artist_style_map.json       # 아티스트 → 워십 스타일 (143 lines)
│
└── tests/                          # 테스트 (13 모듈)
    ├── test_audio_analyzer.py
    ├── test_hlx_exporter.py
    ├── test_pdf_exporter.py
    ├── test_integration.py
    └── ...
```

---

## POD Go 호환 데이터

### 앰프 모델 (워십 추천)
| 모델명 | 원본 앰프 | 추천 스타일 |
|--------|----------|------------|
| Litigator | Dumble | 앰비언트, 모던 워십 |
| WhoWatt 100 | Hiwatt DR103 | 모던 워십, 클린 |
| Matchstick Ch1 | Matchless DC30 | 모던 워십 |
| Essex A30 | Vox AC30 | 브리티쉬 록 |
| US Double Nrm | Fender Twin | 클린, 전통 |
| Cali IV Rhythm 1 | Mesa Boogie | 하이 게인 |
| Placater Dirty | Friedman | 락/하이 에너지 |

### 캐비닛 + 마이크 자동 매칭
| 앰프 캐릭터 | 캐비닛 | 마이크 (스펙트럼 기반) |
|------------|--------|---------------------|
| fender_like | 1x12 US Deluxe | 121 Ribbon (>2200Hz) / 57 Dynamic (<1500Hz) |
| vox_like | 2x12 Silver Bell | Centroid 기반 선택 |
| marshall_like | 4x12 Greenback25 | Centroid 기반 선택 |
| boutique | 1x12 Celest 12H | 121 Ribbon |

### 드라이브/컴프레서
| 모델명 | 원본 | 용도 |
|--------|------|------|
| Teemah! | Timmy | 투명 오버드라이브 |
| Minotaur | Klon Centaur | 미드 부스트/솔로 |
| Kinky Comp | Ross Comp | 쫀득한 서스테인 |
| Deluxe Comp | MXR Dyna Comp | 깔끔한 컴프레션 |
| LA Studio Comp | LA-2A | 스무스한 컴프 (다이나믹 레인지 넓을 때) |

---

## 아티스트 스타일 매핑

### 한국 워십팀
| 팀명 | 스타일 |
|------|--------|
| GIFTED (기프티드) | ambient |
| 마커스 워십 | modern_worship |
| 팀룩워십 | modern_worship |
| 어노인팅 | traditional_ccm |
| 예람워십 | modern_worship |
| 아이자야 식스티원 | modern_worship |
| 조셉스톤 | ambient |
| 제이어스 (JEUS) | ambient |

### 해외 워십팀
| 팀명 | 스타일 |
|------|--------|
| Hillsong United/Worship | modern_worship |
| Hillsong Y&F | high_energy |
| Elevation Worship | modern_worship |
| Bethel Music | ambient |
| Jesus Culture | ambient |
| Passion | modern_worship |
| Planetshakers | high_energy |
| Maverick City | modern_worship |
| UPPERROOM | ambient |
| Phil Wickham | ambient |
| Crowder | bluesy_rock |

---

## E2E 검증 결과 (2026-02-16)

테스트 곡: Hillsong — "What A Beautiful Name" | 기타: Fender Player Strat

| 항목 | 결과 |
|------|------|
| 오디오 다운로드 + Demucs 분리 | PASS (342.6초, 기타 트랙 분리) |
| 구간 검출 | PASS (15개 구간) |
| 캐비닛/EQ 블록 포함 | PASS |
| HLX 파라미터 검증 (0.0-1.0 범위) | PASS (0 errors) |
| PDF 생성 (한국어 텍스트) | PASS (38,655 bytes) |
| 오디오 파일 보존 | PASS (원본 64MB + 기타 29MB) |
| POD Go 프리셋 (.pgp) | PASS (5,155 bytes, 6 블록) |

---

## 향후 계획

### 단기 (v0.8.0)
- [ ] Selenium/Playwright 기반 UI E2E 테스트 자동화
- [ ] POD Go Edit 임포트 실기 검증
- [ ] 커뮤니티 백엔드 (Supabase 또는 Firebase)

### 중기 (v1.0.0)
- [ ] 실시간 오디오 입력 분석 (마이크/라인인)
- [ ] HX Stomp / Helix 지원
- [ ] 프리셋 버전 관리 (diff/merge)
- [ ] PWA 모바일 앱

### 장기
- [ ] 기타리스트 장비 크라우드소싱 DB
- [ ] 라이브 세팅 자동 전환 (MIDI 연동)
- [ ] 다중 악기 톤 가이드 (베이스, 키보드)
