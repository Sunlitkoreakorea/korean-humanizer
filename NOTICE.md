# 출처와 라이선스

이 스킬의 패턴 목록(`scripts/catalog.py`, `references/pattern-catalog.md`)과 안전장치는 아래 공개 프로젝트의 목록과 설계를 읽고 대조해 새로 정리했다. 패턴의 이름과 기준과 고치는 방법은 한국어로 다시 썼다. 네 프로젝트 모두 MIT 라이선스다. 각 패턴이 어디서 왔는지는 목록의 "출처" 칸에 항목 번호(예: `N:A-3`, `T:dot-03-05`)로 적었다. 항목 335개가 어디로 갔는지는 `references/merge-map.md`, 원본 정규식 갈래 946개의 대조는 `references/branch-check.md`에 있다.

| 약자 | 프로젝트 | 저작권 표시 (LICENSE 원문) | 주소 |
|---|---|---|---|
| N | im-not-ai (Humanize KR) | Copyright (c) 2026 epoko77-ai | https://github.com/epoko77-ai/im-not-ai |
| K | k-skill korean-humanizer | Copyright (c) 2026 (이름 표기 없음, NomaDamas 저장소) | https://github.com/NomaDamas/k-skill |
| D | korean-skills humanizer | Copyright (c) 2026 Dale Seo | https://github.com/DaleSeo/korean-skills |
| T | korean-humanizer | Copyright (c) 2026 dotoridot | https://github.com/dotoricode/korean-humanizer |

k-skill은 자기 목록이 im-not-ai를 바탕으로 했다고 밝힌다. 그래서 N과 K가 같은 번호를 쓰는 패턴이 많다.

아래 파일에는 원본 도구의 자료를 그대로 옮겼다. 그래서 위 저작권 표시와 아래 허가 문구를 함께 둔다.

- `references/lexicon.json`: im-not-ai `skills/humanize-korean/references/lexicon.json` v1.3 (2026-11-16)의 115개 항목. 정규식과 '바꿀 때', '둘 때', '방법' 문구를 옮겼고, 이 사용자의 문체 규칙에 맞춰 문구의 가운뎃점만 쉼표로 바꿨다. 원본의 시험 문장으로 옮긴 정규식을 확인했다 (실패 0). 2026-12-04 다시 대조할 때 네 도구의 목록에서 빠져 있던 낱말 77개(W-01~W-77)를 더해 모두 192개가 되었다. W 항목은 이 스킬이 새로 쓴 것이고 `sources` 칸에 원래 항목 번호가 있다.
- `tests/source_items.json`, `tests/branch_items.json`, `references/judgment-rules.md`, `references/source-conditions.md`: 네 도구(N, K, D, T)의 항목 이름, 정규식 힌트, 예문, 조건 문구를 옮겼다. 시험과 판단 규칙에 쓴다. 시험 자료의 예문과 원본 인용은 그대로 두었고(가운뎃점과 줄표도 탐지 대상이다), 두 문서에서는 가운뎃점을 쉼표로 바꿨다.
- `scripts/ko_text.py`의 완곡 표지와 당위 표지 사전: im-not-ai `scripts/checks.py`의 HEDGE_RE, DEONTIC_RE를 옮기고 몇 개를 더했다.
- `scripts/guard.py`의 `source_gates`: im-not-ai `scripts/checks.py`의 check_register('하였' 늘어남, 상투구 여덟 가지, '~요' 지우기), check_headings, check_footnotes의 정규식과 문턱을 옮겼다. 번호 붙은 줄이 사라진 것만 실패가 아니라 확인으로 낮췄다 (목록을 줄글로 푸는 것을 이 스킬이 권하기 때문).
- 같은 함수의 고친 문장 수, 글자 수 비율, 말하기 원고의 한다체, 남길 말 검사: dotoricode(Copyright (c) 2026 dotoridot) `scripts/eval-harness.py`의 M1~M5 문턱을 옮겼다. 글자 수 비율은 원본에서 실패지만 이 스킬은 군더더기를 지우므로 확인으로 둔다.

MIT 라이선스 본문 (네 프로젝트 공통):

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.

그 밖의 근거 (라이선스 대상 아님, 인용):

| 약자 | 자료 |
|---|---|
| R | Park, Kim, Kim, Han. KatFishNet. ACL 2025 / Kim, Lee. Beyond Surface Cues. arXiv 2610.22940 (심사 전) |
| W | Wikipedia: Signs of AI writing (WikiProject AI Cleanup 안내서) |
| G | 국립국어원 《쉼표, 마침표.》 2022년 7월호 "번역 투 표현을 고쳐 써요!" |
| B | 개인 글 (브런치) |
| U | 이 스킬 사용자가 직접 정한 문체 규칙 |
| 연구(김윤정 2024) | 챗GPT 작성 자기소개서와 인간 작성 자기소개서 비교 연구. 문화교류와 다문화교육 13(6) |

받아 둔 원본은 작업용 임시 폴더에만 있고 이 스킬에는 들어 있지 않다.
