# korean-humanizer

AI가 쓴 티가 나는 한국어 글을 뜻은 그대로 두고 글쓴이 말투로 고치는 Claude Code 스킬입니다.

공개 한국어 humanizer 네 개(im-not-ai, k-skill, korean-skills, dotoricode korean-humanizer)의 패턴 335개를 서로 대조해 합쳤습니다. 여기에 중고등학생 논설문과 Claude 글을 같은 과제로 비교해 찾은 Claude 버릇을 더했습니다.

## 하는 일

네 층으로 봅니다.

| 층 | 보는 것 |
|---|---|
| 1 측정 | 쉼표, 문장 길이, 같은 끝맺음 반복, 명사화, 인과 연결, 1인칭을 숫자로 재고 학생 글 범위(KatFish 통계)와 비교합니다 |
| 2 패턴 | 패턴 100가지(합친 패턴 95가지, Claude 버릇 4가지, 강조 부사)와 낱말 115개 |
| 3 문체 규칙 | 가운뎃점, 긴 줄표, "~에 대한", "~을 통해", 강조형 맺음("~뿐입니다") |
| 4 내용 | 구체적인 사실이 없는 문단은 고치지 않고 글쓴이에게 묻습니다 |

고친 뒤에는 `scripts/guard.py`가 원문과 고친 글을 견줍니다. 숫자나 인용이 바뀌거나, 완곡과 당위 표현이 절반 넘게 사라지거나, 말의 높낮이가 바뀌거나, 긴 줄표가 남으면 실패로 냅니다.

## 설치

Claude Code 플러그인으로 설치:

```
/plugin marketplace add Sunlitkoreakorea/korean-humanizer
/plugin install korean-humanizer@korean-humanizer
```

스킬 폴더에 직접 넣기:

```
git clone https://github.com/Sunlitkoreakorea/korean-humanizer ~/.claude/skills/korean-humanizer
```

Python 3 표준 라이브러리만 씁니다 (3.12에서 시험함). `kiwipiepy`가 설치돼 있으면 품사 지표를 더 잽니다.

## 쓰는 법

Claude Code에서 "이 글 AI 티 빼줘", "자소서가 AI 같아", "사람이 쓴 것처럼 다듬어줘"라고 하면 스킬이 불립니다. 스크립트만 따로 돌릴 수도 있습니다.

```
python scripts/diagnose.py 글.md --genre cover-letter
python scripts/guard.py 원문.md 고친글.md --genre cover-letter
python tests/run_tests.py
```

장르는 `essay`, `cover-letter`, `speech`, `report`, `paper` 중에서 고릅니다.

본인이 AI 없이 쓴 글이 세 편 이상 있으면 `scripts/build_profile.py`로 말투 기록을 만들어 `--profile`로 넘길 수 있습니다. 그러면 학생 글 범위 대신 본인 글 범위로 판단합니다.

## 지키는 것

- 경험, 감정, 출처, 숫자를 지어내지 않습니다. 사실이 있어야 고칠 수 있는 문장은 글쓴이에게 묻습니다.
- AI가 썼는지 판정하지 않습니다. 탐지기 점수를 낮추려는 도구가 아닙니다. 이 스킬로 고쳐도 AI 사용을 알려야 하는 의무는 그대로입니다.
- 긴 줄표(`—`, `–`, `―`)는 하나라도 있으면 지웁니다. 인용문 안의 줄표는 둡니다.

## 한계

- 1층 기준은 중고등학생 논설문 통계입니다. 자소서나 보고서에서는 참고로만 보세요.
- KatFish 자료는 라이선스 표기가 없어서 원문은 넣지 않았습니다. 백분위 통계만 `references/baseline.json`에 있습니다.
- 3층 규칙은 `scripts/style_check.py`에 들어 있습니다. 같은 컴퓨터에 `doc-review-cycle` 스킬이 있으면 그쪽 규칙을 먼저 씁니다.

## 출처와 라이선스

MIT 라이선스입니다. 합친 프로젝트와 각 저작권 표시, 그대로 옮긴 자료는 [NOTICE.md](NOTICE.md)에 적었습니다. 각 패턴이 어디서 왔는지는 [references/merge-map.md](references/merge-map.md)에 있습니다.
