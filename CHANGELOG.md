# Changelog

## v0.7.0 — 2026-02-16

### Signal Chain 완성
- Cab 블록 추가: 앰프 캐릭터 기반 캐비닛/마이크 자동 선택
- EQ 블록 추가: 스펙트럼 분석 → 3밴드 Parametric EQ (-6~+6 dB)
- 이펙트별 상세 파라미터 강화 (attack/release, tone/level, low_cut/high_cut)
- 시그널 체인 정규화: Comp → Drive → Amp → Cab → EQ → Delay → Reverb

### HLX/PGP Export 수정
- 3단계 파라미터 정규화 (SCALE_0_10, SCALE_PERCENT, PASSTHROUGH)
- numpy float32 JSON 직렬화 (_NumpyEncoder)
- WIDE_RANGE_PARAMS 확장 (EQ freq/gain, time, decay 등)

### PDF Export 수정
- multi_cell 후 X 커서 리셋 (fpdf2 호환성)
- 동적 컬럼 너비 (page_w 비율 기반)
- 최대 컬럼 6개 제한, 최소 너비 체크
- 이모지/블록 문자 제거 확장 (U+2580-259F)

### UI 개선
- 이펙트 체인 아이콘 (ON/OFF) + 세부 파라미터 dataframe 표시
- Enhanced 모드 .pgp 다운로드 추가
- A/B 스냅샷 비교 UI 연결
- 오디오 미리듣기 (원본 + 기타 분리 트랙) 경로 보존

### 데이터 수정
- 팀룩워십 스타일: bluesy → modern (artist_style_map.json)

### E2E 검증
- Hillsong "What A Beautiful Name" 풀 파이프라인 통과
- 15개 구간 / 6블록 .pgp / 38KB PDF / 오디오 보존 ALL PASS
