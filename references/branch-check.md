# 정규식 갈래 대조

원본 네 도구의 정규식을 맨 바깥 `|`마다 나눠 갈래마다 예문을 만들고, 이 스킬이 그 예문을 잡는지 확인한 기록이다 (2026-12-04).
대상은 두 가지다. 하나는 항목마다 적힌 정규식 힌트(regex_hint) 291개이고, 다른 하나는 im-not-ai 와 dotoricode 의 코드에서 읽은 정규식 46개다.
예문은 정규식에서 가장 짧게 맞는 글을 만들어 쓰고, 설명으로 적힌 힌트는 그 설명대로 쓴 문장을 쓴다.
토막 예문은 앞뒤에 흔한 말을 붙여 문장으로 만들되, 붙인 말과 이어져 새 낱말이 생기는 틀은 쓰지 않는다 (tests/source_probe.py 의 probe_strict).
시험(tests/run_tests.py)은 tests/branch_items.json 의 예문을 다시 넣어 판정이 그대로인지 본다.

## 합계

| 판정 | 힌트 갈래 | 코드 갈래 | 뜻 |
|---|---|---|---|
| caught | 793 | 53 | 패턴, 어휘, 3층 규칙이 예문을 잡음 |
| caught-context | 22 | 0 | 토막만으로는 뜻이 없어 그 항목의 조건이나 예문이 말하는 앞뒤를 붙여 잡음 |
| metric | 27 | 0 | 1층 지표가 잰다 |
| guard | 10 | 18 | 검문(guard.py)이 본다 |
| rule | 0 | 1 | 판단 규칙으로 읽는다 |
| excluded | 6 | 0 | 일부러 뺀 갈래 (까닭은 아래) |
| excluded-item | 3 | 0 | 항목 전체를 뺀 것 (D:24, merge-map.md) |
| infra | 0 | 13 | 탐지가 아니라 원본 도구의 부품 (까닭은 아래) |
| 합계 | 861 | 85 | |

갈래는 모두 946개다 (힌트 갈래 861개, 코드 갈래 85개).

힌트 갈래 가운데 그 항목에 이어 둔 패턴이나 낱말이 직접 잡은 것은 769개다. 나머지 caught 갈래는 같은 뜻을 맡은 다른 패턴이 잡는다 (예: N:D-1 '따라서'는 접속 부사 패턴 H01 이 잡는다).

## 앞뒤를 붙여 본 갈래

- N:C-3 `도입` → "## 도입" (J08)
- N:C-3 `서론` → "## 서론" (J08)
- N:C-3 `본론` → "## 본론" (J08)
- N:C-3 `결론` → "## 결론" (J08)
- N:C-9 `1)` → "1) 계획을 세운다 2) 실행한다 3) 평가한다" (C04)
- N:C-9 `2)` → "1) 계획을 세운다 2) 실행한다 3) 평가한다" (C04)
- N:C-9 `3)` → "1) 계획을 세운다 2) 실행한다 3) 평가한다" (C04)
- N:J-1 `**` → "**핵심**은 속도다." (J01)
- N:J-2 `'` → "'혁신'이라는 말을 또 썼다." (J05)
- N:J-2 `"` → ""혁신"이라는 말을 또 썼다." (J05)
- N:J-2 `‘` → "‘혁신’이라는 말을 또 썼다." (J05)
- N:J-2 `“` → "“혁신”이라는 말을 또 썼다." (J05)
- K:J-1 `**` → "**핵심**은 속도다." (J01)
- K:J-2 `~` → "오늘도 즐거운 하루 보내세요~" (J12)
- K:J-2 `“` → "“혁신”이라는 말을 또 썼다." (J05)
- K:J-2 `”` → "“혁신”이라는 말을 또 썼다." (J05)
- K:J-2 `‘` → "‘혁신’이라는 말을 또 썼다." (J05)
- K:J-2 `’` → "‘혁신’이라는 말을 또 썼다." (J05)
- T:dot-00-03 `수 있` → "할 수 있는 일이 많다." (A10)
- T:dot-00-03 `수도 있` → "그럴 수도 있는 일이다." (A10)
- T:dot-00-03 `지도 모` → "비가 올지도 모른다." (G01)
- T:dot-01-08 `보다 ` → "보다 효율적인 방법을 찾았다." (A25, F02)

## 일부러 뺀 갈래

- K:C-8 `인가`: '인가요', '인가(認可)'처럼 다른 낱말 안에 든 글자다. 'A인가?'와 'A인가, '는 C06 이 잡는다
- T:dot-05-14 `이상으로`: '기대 이상으로'처럼 비교에 쓰는 말과 겉모양이 같다. '이상으로 ~을 마치겠습니다'는 D21 이, '마치겠습니다'는 W-75 가 잡는다
- T:dot-05-15 `반갑습니다`: 인사말 '반갑습니다' 자체다. 원본 조건이 '상대가 만든 결과물, 도움, 제안에 반갑다고 할 때'로 좁히고, 그 꼴은 K06 이 잡는다
- T:dot-05-16 `반갑습니다`: 위와 같다
- T:dot-05-17 `반갑습니다`: 위와 같다
- T:dot-05-18 `반갑습니다`: 위와 같다

## 1층 지표나 검문이 보는 갈래

- N:C-2 `줄머리 - `: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (bullet_share_pct)
- N:C-2 `줄머리 * `: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (bullet_share_pct)
- N:C-2 `줄머리 •`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (bullet_share_pct)
- N:C-12 `, (문장별 쉼표 유무를 집계)`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (comma_sentence_pct)
- N:E-2 `한다.`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (ending_max_run)
- N:E-2 `이다.`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (ending_max_run)
- N:E-2 `된다.`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (ending_max_run)
- N:E-7 `습니다.`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (speech_mix_paras)
- N:E-7 `니다.`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (speech_mix_paras)
- N:E-7 `해요.`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (speech_mix_paras)
- N:E-7 `한다.`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (speech_mix_paras)
- N:E-7 `하네.`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (speech_mix_paras)
- N:E-7 `하오.`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (speech_mix_paras)
- N:F-4 `어절 끝 성`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (nominal_suffix_100)
- N:F-4 `어절 끝 화`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (nominal_suffix_100)
- D:1 `,`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (comma_sentence_pct, commas_per_100_eojeol)
- K:F-4 `성 `: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (nominal_suffix_100)
- K:F-4 `화 `: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (nominal_suffix_100)
- K:J-3 `- `: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (bullet_share_pct)
- K:J-3 `* `: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (bullet_share_pct)
- K:J-3 `1. `: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (bullet_share_pct)
- T:dot-09A-01 `다.`: 고친 뒤 검문(guard.py)이 원문과 견줘 본다
- T:dot-09A-01 `한다.`: 고친 뒤 검문(guard.py)이 원문과 견줘 본다
- T:dot-09A-01 `된다.`: 고친 뒤 검문(guard.py)이 원문과 견줘 본다
- T:dot-09A-01 `있다.`: 고친 뒤 검문(guard.py)이 원문과 견줘 본다
- T:dot-09A-01 `이다.`: 고친 뒤 검문(guard.py)이 원문과 견줘 본다
- T:dot-B-01 `,`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (comma_sentence_pct)
- T:dot-B-09 `ㅋㅋ`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (informal_100)
- T:dot-B-09 `ㅎㅎ`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (informal_100)
- T:dot-B-09 `ㅠㅠ`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (informal_100)
- T:dot-B-09 `?!`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (informal_100)
- T:dot-B-09 `...`: 낱말 하나가 아니라 비율이나 반복을 재는 항목이라 1층 지표가 잰다 (informal_100)
- T:dot-B-10 `다.`: 고친 뒤 검문(guard.py)이 원문과 견줘 본다
- T:dot-B-10 `한다.`: 고친 뒤 검문(guard.py)이 원문과 견줘 본다
- T:dot-B-10 `된다.`: 고친 뒤 검문(guard.py)이 원문과 견줘 본다
- T:dot-B-10 `있다.`: 고친 뒤 검문(guard.py)이 원문과 견줘 본다
- T:dot-B-10 `이다.`: 고친 뒤 검문(guard.py)이 원문과 견줘 본다

## 코드에서 읽은 정규식

| 정규식 | 갈래 수 | 판정 | 비고 |
|---|---|---|---|
| N:checks.py:HAYEOT_RE#66 | 1 | guard | '하였'이 늘었는지 보는 검문. guard.py source_gates 로 옮겼다 |
| N:checks.py:HAESS_RE#67 | 1 | guard | 같은 검문에서 원문이 '했'을 쓰는지 보는 것. guard.py source_gates 로 옮겼다 |
| N:checks.py:_HEADING_PREFIX#155 | 1 | guard | 제목 줄을 찾는 것. guard.py headings_of 로 옮겼다 |
| N:checks.py:_PROSE_ENDING#163 | 1 | guard | 짧은 본문 문장을 제목에서 빼는 것. guard.py headings_of 로 옮겼다 |
| N:checks.py:_SPEECH_MARK_RE#409 | 1 | infra | 인용 뒤 발화 동사를 찾아 인용문 경계를 정하는 부품. 이 스킬 guard 는 따옴표 안 글을 그대로 견준다 |
| N:checks.py:_ATTRIB_AFTER_RE#418 | 1 | infra | 인용 뒤 '라고 말했다' 꼴을 찾는 부품. 위와 같다 |
| N:checks.py:CLICHE_PATTERNS#85 | 1 | caught | 잡는 것: F07 |
| N:checks.py:CLICHE_PATTERNS#86 | 1 | caught | 잡는 것: D02 |
| N:checks.py:CLICHE_PATTERNS#87 | 1 | caught | 잡는 것: A23 |
| N:checks.py:CLICHE_PATTERNS#88 | 1 | caught | 잡는 것: D08 |
| N:checks.py:CLICHE_PATTERNS#89 | 1 | caught | 잡는 것: D08 |
| N:checks.py:CLICHE_PATTERNS#90 | 1 | caught | 잡는 것: D08, L:W-30 |
| N:checks.py:CLICHE_PATTERNS#91 | 1 | caught | 잡는 것: D02, F08, I07 |
| N:checks.py:CLICHE_PATTERNS#92 | 1 | caught | 잡는 것: D08 |
| N:build_diagnosis_rules.py:_NON_DEF_BULLET#54 | 1 | infra | 원본 도구가 자기 규칙 파일(markdown)을 읽는 파서 |
| N:build_diagnosis_rules.py:_DEF_LINE#55 | 1 | infra | 원본 도구의 규칙 파일 파서 |
| N:build_diagnosis_rules.py:_EXAMPLE_LINE#56 | 1 | infra | 원본 도구의 규칙 파일 파서 |
| N:build_diagnosis_rules.py:def build#222 | 1 | infra | 원본 도구의 규칙 파일 파서 |
| N:build_diagnosis_rules.py:title#173 | 1 | infra | 원본 도구의 규칙 파일 파서 |
| N:build_quick_rules.py:_BUDGET_POLICY_RE#76 | 1 | infra | 원본 도구의 작업량 정책 문장을 읽는 파서 |
| N:restore_modality.py:CLICHE_STRIP#143 | 1 | caught | 잡는 것: C10, H01 |
| N:restore_modality.py:CLICHE_STRIP#144 | 1 | caught | 잡는 것: D06 |
| N:restore_modality.py:CLICHE_STRIP#145 | 1 | caught | 잡는 것: D06 |
| N:strip_injected_commas.py:_CONN_COMMA_RE#31 | 1 | caught | 잡는 것: C09 |
| N:verify_gates.py:HEDGE_RE#196 | 23 | caught, guard | 완곡 표현 개수 검문. guard 의 HEDGE_MARKERS |
| N:build_calibration.py:?#51 | 3 | caught | 잡는 것: A23, I03 |
| N:build_calibration.py:?#52 | 3 | caught | 잡는 것: C01, C02, C06 |
| N:build_calibration.py:?#54 | 1 | caught | 잡는 것: H01 |
| N:build_calibration.py:?#55 | 1 | caught | 잡는 것: A05, U-tonghae |
| N:build_calibration.py:?#56 | 1 | caught | 잡는 것: A13 |
| N:build_calibration.py:?#57 | 6 | caught | 잡는 것: D04, F07 |
| N:build_calibration.py:?#58 | 5 | caught | 잡는 것: G03, L:W-52, L:W-53, L:W-54 |
| N:build_calibration.py:?#60 | 1 | caught | 잡는 것: H02 |
| N:build_calibration.py:?#62 | 2 | caught | 잡는 것: I04 |
| N:metrics.py:_ENDING_COMMA_RE#39 | 1 | caught | 잡는 것: C09 |
| N:metrics.py:all_endings#141 | 1 | infra | 쉼표 비율의 분모(쉼표 없는 연결어미까지 모두)를 세는 부품. 탐지 정규식이 아니다. 이 스킬은 measure.py 가 쉼표 비율을 잰다 |
| N:metrics.py:boundary_endings#146 | 1 | infra | 위와 같다 (분모) |
| N:metrics_v2.py:_PROGRESSIVE_RE#87 | 1 | caught | 잡는 것: E01 |
| N:metrics_v2.py:_PRONOUN_RE#168 | 1 | caught | 잡는 것: A13 |
| N:metrics_v2.py:_DOUBLE_PARTICLE_RE#244 | 1 | caught | 잡는 것: A15 |
| N:metrics_v2.py:_ENDING_FINAL_RE#254 | 1 | infra | 문장 끝 두 음절을 떼어 반복을 세는 부품. 이 스킬은 measure.py 의 끝맺음 분류로 센다 (ending_max_run) |
| N:metrics_v2.py:_ENDING_FINAL_FALLBACK_RE#256 | 1 | infra | 위와 같다 |
| N:metrics_v2.py:_ANTITHESIS_RE#664 | 4 | caught | 잡는 것: C01, C14 |
| N:metrics_v2.py:adnominal_re#560 | 1 | rule | 관형절이 세 겹 넘게 겹친 문장을 세는 부품. 갈래 하나는 거의 모든 한국어 문장에 맞아 패턴으로 둘 수 없다. 판단 규칙 R02(명사 앞 긴 꾸밈말)로 읽는다 |
| N:metrics_v2.py:def relative_clause_nesting#547 | 1 | infra | 함수 설명문이 잘못 뽑힌 것. 정규식이 아니다 |
| T:eval-harness.py:DACHE_ENDINGS#30 | 1 | guard | 말하기 글에 한다체가 끼어드는지 보는 것. guard 의 말의 높낮이 검문이 같은 일을 한다 |
