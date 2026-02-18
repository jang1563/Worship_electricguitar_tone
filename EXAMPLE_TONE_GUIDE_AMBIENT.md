# POD Go 톤 세팅 예시: 주를 바라보며 (앰비언트)

## 기본 정보
- **기타**: 멕시코 펜더 스트라토캐스터 (SSS)
- **멀티이펙터**: Line 6 POD Go
- **참조곡**: GIFTED - 주를 바라보며
- **스타일**: 앰비언트 / 발라드

---

## Signal Chain 순서

| 순서 | 블록 종류 | 선택할 모델 | 핵심 설정 |
|------|----------|------------|----------|
| 1 | WAH | (Bypass) | - |
| 2 | DYNAMICS | Deluxe Comp | Thresh: -18dB / Ratio: 2:1 / Knee: 21dB |
| 3 | DISTORTION | Teemah! | Gain: 1.5 / Treble: 3.0 / Level: 6.5 |
| 4 | AMP | Litigator | Drive: 3.5 / Mid: 6.5 / Master: 8.0 |
| 5 | CABINET | 1x12 US Deluxe | Mic: 121 Ribbon / High Cut: 5.5kHz |
| 6 | EQ | Parametric | Low: +1dB / Mid: +2dB / High: -2dB |
| 7 | VOLUME | (기본 페달) | - |
| 8 | DELAY | Transistor Tape | Time: 1/4 / Feedback: 45% / Mix: 35% |
| 9 | REVERB | Glitz | Decay: 6.0s / Mix: 45% |

---

## 블록별 상세 설정

### 1. Input Gate
- **Gate**: On
- **Threshold**: -45dB
- **Decay**: 500ms

### 2. Dynamics: Deluxe Comp

| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Threshold | -18dB | 부드럽게 작동 시작 |
| Ratio | 2.0:1 | 약한 압축 (다이내믹 유지) |
| Knee | 21.0dB | 매우 부드러운 압축 곡선 |
| Attack | 15ms | 피킹감 살리기 |
| Release | 200ms | 길게 (서스테인 확보) |
| Mix | 100% | |
| Level | +2.0dB | 싱글 픽업 출력 보강 |

### 3. Distortion: Teemah!

| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Gain | 1.5~2.0 | 클린~미세 크런치 |
| Bass Cut | 5.0 | 밸런스 |
| Treble Cut | 3.0 | 고음 확실히 깎기 |
| Clipping | Center | 부드러운 질감 |
| Level | 6.5 | |

### 4. Amp: Litigator

| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Drive | 3.5 | 깨끗하고 부드럽게 |
| Bass | 4.5 | 리버브와 섞여도 깔끔하게 |
| Mid | 6.5~7.0 | 따뜻한 중음 |
| Treble | 4.0 | 날카로움 억제 |
| Presence | 3.0 | 차분함 유지 |
| Ch Vol | 7.5 | |
| Master | 8.0 | 파워 앰프 활성화 |
| Sag | 6.5 | 쫀득한 손맛 |
| Hum | 0.0 | |
| Ripple | 0.0 | |
| Bias | 6.0 | 따뜻한 배음 |

### 5. Cabinet: 1x12 US Deluxe

| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Mic | 121 Ribbon | 필수! |
| Distance | 2.0~3.5" | 공기감 확보 |
| Low Cut | 100Hz | |
| High Cut | 4.5~5.5kHz | 앰비언트는 더 과감하게 |
| Early Reflections | 15~25% | 입체감 |

### 6. EQ: Parametric

| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Low Freq | 110Hz | |
| Low Gain | +1.0dB | 바디감 살짝 |
| Mid Freq | 650Hz | |
| Mid Gain | +2.0dB | 따뜻함 보강 |
| High Freq | 3.5kHz | |
| High Gain | -2.0dB | 쏘는 대역 컷 |
| Low Cut | 100Hz | |
| High Cut | Off | |

### 7. Delay: Transistor Tape

| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Time | 1/4 | 4분음표 (느긋하게) |
| Feedback | 45% | 길게 울림 |
| Wow/Flutter | 3.0 | 테이프 특유의 흔들림 |
| Mix | 35% | 충분한 메아리 |
| Scale | 100% | |
| Spread | 10.0 | 최대 (스테레오 넓게) |
| Headroom | 0.0dB | 깨끗한 딜레이 |
| Trails | On | |

### 8. Reverb: Glitz

| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Decay | 6.0s | 매우 길게 (우주 공간) |
| Predelay | 20ms | 원음 선명도 |
| Low Cut | 100Hz | 저음 정리 |
| High Cut | 4.0kHz | 부드러운 잔향 |
| Mix | 45% | 풍성하게 |
| Trails | On | |

---

## Snapshot 설정

### SNAPSHOT 1: Intro/Verse (고요한 시작)
- **Teemah Gain**: 1.5
- **Delay Mix**: 30%
- **Reverb Mix**: 45%
- **추천 픽업**: 5단 (넥)

### SNAPSHOT 2: Chorus (감정 고조)
- **Teemah Gain**: 2.5
- **Delay Mix**: 35%
- **Reverb Mix**: 40%

### SNAPSHOT 3: Bridge/Solo (터지는 구간)
- **Teemah Gain**: 4.0
- **EQ Level**: +2.0dB
- **Delay Mix**: 40%
- **Reverb Mix**: 35%
- **추천 픽업**: 2단 또는 4단

---

## 기타 물리 세팅

### 픽업 셀렉터
- **기본**: 5단 (넥 픽업) - 두툼하고 따뜻한 소리
- **빌드업**: 4단 또는 2단 - 더 선명하게

### 톤 노브
- **추천값**: 6~7 (평소보다 더 낮게)
- 매우 부드러운 고역대 목표

### 볼륨 노브
- **추천값**: 10 (풀 볼륨)

---

## 연주 팁

### 볼륨 스웰 주법
1. 볼륨 페달을 완전히 내린 상태로 코드를 침
2. 천천히 볼륨 페달을 올림
3. 딜레이+리버브와 함께 환상적인 Pad 사운드 생성

### 아르페지오 연주
- 코드를 한 번에 치지 말고 줄을 하나씩 천천히
- 딜레이가 음들을 자연스럽게 연결

---

## 톤 차이점: 주와 함께 걸어가네 vs 주를 바라보며

| 항목 | 주와 함께 걸어가네 | 주를 바라보며 |
|------|-------------------|---------------|
| 스타일 | 블루지한 락 | 앰비언트 발라드 |
| Teemah Gain | 3.0~6.5 | 1.5~4.0 |
| 딜레이 | 1/8 Dot (리듬감) | 1/4 (느긋하게) |
| 리버브 Mix | 25~35% | 35~45% |
| High Cut | 6.5kHz | 4.5~5.5kHz |
| 기타 톤 노브 | 7~8 | 6~7 |
| 픽업 | 2단 기본 | 5단 기본 |
