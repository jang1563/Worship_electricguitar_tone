# POD Go Worship Patch Library (17B, 17C, 17D)

## 1. 프로젝트 개요

- **사용 장비**: Line 6 POD Go
- **주요 악기**: 스트라토캐스터 (싱글 픽업)
- **대상 장르**: 한국 청년 CCM (마커스, 어노인팅, GIFTED 등)
- **설계 원칙**: 먹먹함 제거, 시원한 고음역 확보, 스냅샷 기반의 범용성

## 2. 패치별 상세 사양

| 패치 코드 | 컨셉 | 핵심 모델 (Amp/Cab) | 주요 드라이브 조합 |
|-----------|------|---------------------|-------------------|
| 17B | 모던 워십 (표준) | Matchstick Ch1 / 2x12 Match | Minotaur + Kinky Boost |
| 17C | 범용 워십 (단단함) | Cali IV Rhythm 1 / 4x12 Cali V30 | Scream 808 + Kinky Boost |
| 17D | 하이 게인 CCM (파워) | Placater Dirty / 4x12 Greenback25 | Minotaur + Scream 808 |

## 3. [핵심] 17D 하이 게인 패치 로직 (Claude Code 참조용)

### Signal Chain Order
```
Input (Gate On) -> Deluxe Comp -> Minotaur -> Scream 808 -> Placater Dirty (Amp) -> 4x12 Greenback25 (Cab) -> Volume Pedal -> Simple Delay -> Hall Reverb -> Cali Q Graphic (EQ)
```

### Amp: Placater Dirty Advanced Settings

| Parameter | Value | Note |
|-----------|-------|------|
| HBE | On | Snapshot 1에서만 Off |
| C45 / Saturation | On | 시원하고 찰진 질감 |
| Fat | Off | 먹먹함 제거를 위해 비활성 |
| Presence/Treble | 7.5 / 7.0 | 고전적 마샬보다 더 밝게 설정 |
| Sag | 4.0 | 빠른 반응성 확보 |

### Cab: 4x12 Greenback25

| Parameter | Value |
|-----------|-------|
| Mic | 121 Ribbon (Distance 2.0") |
| High Cut | 8.0 kHz (17C보다 개방감 확대) |
| Low Cut | 100 Hz |

## 4. Snapshot 전환 로직 (State Management)

### State 1 (Clean)
- Amp HBE: Off, Drive: 3.0, Presence: 8.0
- FX: All Drives Off, Reverb Mix 45%

### State 2 (Drive Backing)
- Amp HBE: On, Minotaur: On (Gain 7.5)
- FX: Reverb Mix 25% (명료도 확보)

### State 3 (Power Lead)
- Amp HBE: On, Minotaur: On, Scream 808: On
- FX: Delay On (Mix 30%), Reverb Mix 40%, Ch Vol 상승

### State 4 (Ambient/Swell)
- Amp HBE: On, Minotaur: On (or Off)
- FX: Delay On (Feedback 55%), Reverb Mix 70%, Decay 5.5s

## 5. 글로벌 설정 가이드

| Parameter | Value | Note |
|-----------|-------|------|
| Input Pad | Off | 싱글 픽업 출력 최적화 |
| Input Impedance | 1M Ohm | 가장 밝은 톤 |
| Noise Gate Threshold | -55dB | |
