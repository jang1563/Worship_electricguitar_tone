# POD Go 톤 세팅 예시: 주와 함께 걸어가네

## 기본 정보
- **기타**: 멕시코 펜더 스트라토캐스터 (SSS)
- **멀티이펙터**: Line 6 POD Go
- **참조곡**: 팀룩워십 - 주와 함께 걸어가네

---

## Signal Chain 순서

| 순서 | 블록 종류 | 선택할 모델 | 핵심 설정 |
|------|----------|------------|----------|
| 1 | WAH | (취향껏/꺼둠) | - |
| 2 | DYNAMICS | Kinky Comp | Sens: 3.5 / Mix: 100% / Attack: 2 |
| 3 | DISTORTION | Teemah! | Gain: 3.0 / Treble: 4.0 / Bass: 5.0 |
| 4 | DISTORTION | Screamer 808 | Gain: 1.0 / Level: 8.5 (핵심!) |
| 5 | AMP | Litigator | Drv: 4.5 / Bass: 6.5 / Mid: 7.5 / Treble: 5.0 |
| 6 | CABINET | 1x12 US Deluxe | Mic: 121 Ribbon (필수) / Dist: 2.0" |
| 7 | EQ | Parametric | Low: 110Hz(+1.5dB) / High: 3.5kHz(-1.5dB) |
| 8 | VOLUME | (기본 페달) | - |
| 9 | DELAY | Simple Delay | Time: 1/8 Dot / Mix: 25% |
| 10 | REVERB | Plate | Decay: 4.0 / Mix: 30% |

---

## 블록별 상세 설정

### 1. Input Gate (잡음 제거 - 필수!)
- **Gate**: On
- **Threshold**: -45dB ~ -30dB
- **Decay**: 500ms

### 2. Dynamics: Kinky Comp
| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Sensitivity | 3.5 | 적절한 압축 |
| Mix | 100% | 완전히 압축된 소리 |
| Attack | 2 | 피킹감 살리기 |
| Release | 4.0 | 자연스러운 서스테인 |
| Level | +2.0dB | 싱글 픽업 출력 보강 |

### 3. Distortion: Teemah!
| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Gain | 3.0 | 기본 크런치 |
| Bass | 5.0 | 밸런스 |
| Treble | 4.0 | 멕펜 고음 깎기 |
| Clipping | Center | 부드러운 질감 |
| Level | 6.5 | 볼륨 확보 |

### 4. Amp: Litigator
| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Drive | 4.5 | 살짝 찌그러짐 |
| Bass | 6.5 | 스트랫 저음 보강 |
| Mid | 7.5 | 핵심! 밴드 뚫고 나옴 |
| Treble | 5.0 | 밸런스 |
| Presence | 4.5 | 차분함 |
| Ch Vol | 8.0 | 출력 볼륨 |
| Master | 8.0 | 파워 앰프 활성화 |
| Sag | 5.0 | 쫀득한 손맛 |
| Hum | 0.0 | 잡음 제거 |
| Ripple | 0.0 | 잡음 제거 |
| Bias | 6.0 | 따뜻한 톤 |

### 5. Cabinet: 1x12 US Deluxe
| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Mic | 121 Ribbon | 필수! 고음 부드럽게 |
| Distance | 2.0" | 공기감 확보 |
| Low Cut | 100Hz | 불필요한 저음 제거 |
| High Cut | 6.5kHz | 쏘는 고음 차단 |

### 6. EQ: Parametric
| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Low Freq | 110Hz | |
| Low Gain | +1.5dB | 바디감 추가 |
| Mid Freq | 700Hz | |
| Mid Gain | 0.0dB | 앰프에서 이미 처리 |
| High Freq | 3.5kHz | |
| High Gain | -1.5dB | 귀 아픈 대역 컷 |
| Low Cut | 100Hz | |
| High Cut | Off | 캐비닛에서 처리 |

### 7. Delay: Simple Delay
| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Time | 1/8 Dot | 점8분음표 (모던 워십 국룰) |
| Feedback | 35% | 3-4번 메아리 |
| Mix | 25% | 원음 방해 안 함 |
| Scale | 100% | 좌우 동일 |
| Trails | On | 자연스러운 잔향 |

### 8. Reverb: Plate
| 파라미터 | 값 | 이유 |
|---------|-----|------|
| Decay | 4.0s | 풍성한 잔향 |
| Predelay | 15ms | 선명도 확보 |
| Mix | 30% | 적절한 공간감 |
| High Cut | 4.5kHz | 고음 정리 |
| Trails | On | |

---

## Snapshot 설정

### SNAPSHOT 1: Intro/Verse (옥타브 리프)
- **ON**: Comp, Teemah, Amp, Cab, EQ, Delay, Reverb
- **OFF**: Screamer 808
- **Teemah Gain**: 3.0
- **Delay Mix**: 20%
- **Reverb Mix**: 25%

### SNAPSHOT 2: Chorus (후렴 배킹)
- **ON**: Comp, Teemah, Amp, Cab, EQ, Delay, Reverb
- **OFF**: Screamer 808
- **Teemah Gain**: 4.5
- **Delay Mix**: 25%
- **Reverb Mix**: 30%

### SNAPSHOT 3: Solo (간주 솔로)
- **ON**: 모두 켜기 (All ON)
- **Teemah Gain**: 6.5
- **Teemah Level**: 7.5
- **EQ Level**: +2.0dB
- **Delay Mix**: 35%
- **Reverb Mix**: 35%

---

## 기타 물리 세팅

### 픽업 셀렉터
- **기본 (리프/배킹)**: 2단 (브릿지+미들) - 잡음 적음, 찰랑거림
- **솔로**: 1단 (브릿지) 또는 5단 (넥) - 취향에 따라

### 톤 노브
- **추천값**: 7~8 (10 아님!)
- 고음이 쏘는 걸 방지

### 볼륨 노브
- **추천값**: 10 (풀 볼륨)
- 드라이브 맛이 살아남

---

## TAP TEMPO 설정
- **원곡 BPM**: 74
- **방법**: POD Go 왼쪽 아래 TAP/TUNER 스위치를 드럼 박자에 맞춰 3-4번 밟기

---

## 트러블슈팅

### 잡음이 심할 때
1. Input Gate 켜기 (Threshold -40dB)
2. Comp Level 0.0dB로 낮추기
3. 픽업 2단 또는 4단 사용 (험 캔슬링)

### 딜레이가 지저분할 때
1. Mix 15~18%로 줄이기
2. 리듬 연주 시 딜레이 OFF 또는 10%
3. Feedback 25~30%로 줄이기

### 소리가 쏠 때
1. High Cut 더 낮추기 (4.5kHz)
2. 기타 톤 노브 6~7로 줄이기
3. Treble 파라미터 낮추기
