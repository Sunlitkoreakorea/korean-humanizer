# 출처와 라이선스

이 스킬의 패턴 목록(`scripts/catalog.py`, `references/pattern-catalog.md`)과 안전장치는 아래 공개 프로젝트의 목록과 설계를 읽고 대조해 새로 정리했다. 코드는 옮기지 않았고, 패턴의 이름과 기준과 고치는 방법을 한국어로 다시 썼다. 네 프로젝트 모두 MIT 라이선스다. 각 패턴이 어디서 왔는지는 목록의 "출처" 칸에 약자로 적었다.

| 약자 | 프로젝트 | 저작권 표시 (LICENSE 원문) | 주소 |
|---|---|---|---|
| N | im-not-ai (Humanize KR) | Copyright (c) 2026 epoko77-ai | https://github.com/epoko77-ai/im-not-ai |
| K | k-skill korean-humanizer | Copyright (c) 2026 (이름 표기 없음, NomaDamas 저장소) | https://github.com/NomaDamas/k-skill |
| D | korean-skills humanizer | Copyright (c) 2026 Dale Seo | https://github.com/DaleSeo/korean-skills |
| T | korean-humanizer | Copyright (c) 2026 dotoridot | https://github.com/dotoricode/korean-humanizer |

k-skill은 자기 목록이 im-not-ai를 바탕으로 했다고 밝힌다. 그래서 N과 K가 같은 번호를 쓰는 패턴이 많다.

다음 두 가지는 im-not-ai의 자료를 그대로 옮겼다. 그래서 위 저작권 표시와 아래 허가 문구를 함께 둔다.

- `references/lexicon.json`: im-not-ai `skills/humanize-korean/references/lexicon.json` v1.3 (2026-11-16)의 115개 항목. 정규식과 '바꿀 때', '둘 때', '방법' 문구를 옮겼고, 이 사용자의 문체 규칙에 맞춰 문구의 가운뎃점만 쉼표로 바꿨다. 원본의 시험 문장으로 옮긴 정규식을 확인했다 (실패 0).
- `scripts/ko_text.py`의 완곡 표지와 당위 표지 사전: im-not-ai `scripts/checks.py`의 HEDGE_RE, DEONTIC_RE를 옮기고 몇 개를 더했다.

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
