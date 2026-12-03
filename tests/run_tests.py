#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""회귀 시험. 패턴 목록이나 스크립트를 고친 뒤에 돌린다.\n\n  python tests/run_tests.py\n"""
import contextlib
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

import catalog  # noqa: E402
import diagnose  # noqa: E402
import guard  # noqa: E402
from ko_text import NEGATION_MARKERS, OBLIGATION_MARKERS, classify_ending, read_blocks  # noqa: E402
from measure import measure_blocks  # noqa: E402

FAILS = []


def ok(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else "   " + detail))
    if not cond:
        FAILS.append(name)


def quiet(fn, *args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn(*args)
    return rc, buf.getvalue()


def hits_of(pid, text):
    p = next(x for x in catalog.compiled() if x["id"] == pid)
    return len(p["_re"].findall(text))


print("== 목록")
dup, bad = catalog.check()
ok("패턴 번호가 겹치지 않음", not dup, str(dup))
ok("모든 정규식이 컴파일됨", not bad, str(bad))
ok("패턴이 70개 넘음", len(catalog.PATTERNS) > 70, str(len(catalog.PATTERNS)))

print("== 걸려야 하는 것")
for pid, text in [("A01", "교육에 있어서 중요한 점"), ("A02", "해결되어진 문제"), ("C01", "기술이 아니라 방식이다"),
                  ("D01", "결론적으로, 우리는"), ("C09", "실험을 설계하고, 결과를"), ("C10", "또한, 저는"),
                  ("D16", "성장할 수 있는 계기가 되었습니다"), ("K01", "도움이 되셨길 바랍니다"), ("J03", "결과는 — 없었다"),
                  ("D09", "많은 전문가들은 경고한다"), ("G02", "될 수 있을 것으로 보인다")]:
    ok("%s 걸림: %s" % (pid, text), hits_of(pid, text) >= 1)

print("== 걸리면 안 되는 것 (지난 오탐)")
for pid, text in [("A01", "집에 있어서 전화를 못 받았다"), ("K02", "저는 AI와 환경을 합쳐 연구합니다"),
                  ("C01", "그뿐만 아니라 비용도 줄었다"), ("A03", "그는 가방을 들고 있었다")]:
    ok("%s 안 걸림: %s" % (pid, text), hits_of(pid, text) == 0, str(hits_of(pid, text)))
ok("'A가 아니라 B'는 부정으로 세지 않음", len(NEGATION_MARKERS.findall("취미가 아니라 진로였다")) == 0)
ok("'힘써야 합니다'를 당위로 셈", len(OBLIGATION_MARKERS.findall("미래를 위해 힘써야 합니다")) == 1)
ok("끝맺음: '해야 합니다'", classify_ending("우리는 노력해야 합니다.")[0] == "~해야 한다")
ok("끝맺음: '것입니다'", classify_ending("밑거름이 될 것입니다.")[0] == "~것이다")
ok("높낮이: 합니다체", classify_ending("최선을 다하겠습니다.")[2] == "합니다체")

print("== 진단: AI 투 글과 사람 글이 갈리는가")
ai, hu = os.path.join(HERE, "ai_sample.md"), os.path.join(HERE, "human_sample.md")
Ma, Mh = measure_blocks(read_blocks(ai)), measure_blocks(read_blocks(hu))
ok("쉼표 문장 비율: AI 투 > 사람", Ma["comma_sentence_pct"] > Mh["comma_sentence_pct"],
   "%.1f vs %.1f" % (Ma["comma_sentence_pct"], Mh["comma_sentence_pct"]))
cat = diagnose.load_catalog()
ca, ch = diagnose.count_patterns(read_blocks(ai), cat, "cover-letter"), diagnose.count_patterns(read_blocks(hu), cat, "cover-letter")
na = sum(1 for p in cat if p["id"] in ca and diagnose.decide(p, ca[p["id"]]) in ("고침", "몰림", "질문"))
nh = sum(1 for p in cat if p["id"] in ch and diagnose.decide(p, ch[p["id"]]) in ("고침", "몰림", "질문"))
ok("고칠 패턴: AI 투 글 5종 이상", na >= 5, str(na))
ok("고칠 패턴: 사람 글 1종 이하", nh <= 1, str(nh))
ok("4층: AI 투 글에서 내용 질문 후보가 나옴", len(diagnose.content_candidates(read_blocks(ai), "cover-letter")) >= 1)
ok("4층: 사람 글에서는 안 나옴", len(diagnose.content_candidates(read_blocks(hu), "cover-letter")) == 0)

print("== 어휘 목록 (im-not-ai lexicon)")
lexi = diagnose.load_lexicon()
ok("어휘 115개를 읽음", len(lexi) == 115, str(len(lexi)))
col = os.path.join(HERE, "ai_column.md")
lh = diagnose.lexical_hits(read_blocks(col), lexi, "essay")
heads = {e["headword"] for e in lexi if e["id"] in lh and e["tier"] == "change"}
ok("칼럼에서 바꿈 우선 낱말 4개 이상 (렌즈, 짚다, 기둥, 결 등)", len(heads) >= 4, ", ".join(sorted(heads)))
lh2 = diagnose.lexical_hits(read_blocks(hu), lexi, "cover-letter")
ok("사람 글에서는 바꿈 우선 낱말이 안 나옴", not [e for e in lexi if e["id"] in lh2 and e["tier"] == "change"],
   str([e["headword"] for e in lexi if e["id"] in lh2]))
ok("카메라 렌즈는 안 걸림", not diagnose.lexical_hits([{"kind": "prose", "text": "새 카메라 렌즈로 보면 사진이 선명하게 찍힌다.", "line": 1}], lexi))
ok("당위: '있어야 한다'", len(OBLIGATION_MARKERS.findall("근거가 있어야 한다")) == 1)
ok("당위 아님: '분야 해설서'", len(OBLIGATION_MARKERS.findall("이 분야 해설서를 읽었다")) == 0)

print("== 검문")
good, badf = os.path.join(HERE, "ai_sample_fixed.md"), os.path.join(HERE, "ai_sample_badfix.md")
rc, out = quiet(guard.main, [ai, good, "--max-change", "80"])
ok("좋은 고침은 통과 (많이 고치기 동의)", rc == 0, out[:300])
rc, out = quiet(guard.main, [ai, good])
ok("동의 없이 50% 넘게 바꾸면 실패", rc == 1 and "멈추고" in out)
rc, out = quiet(guard.main, [ai, badf, "--max-change", "80"])
ok("나쁜 고침은 실패", rc == 1)
ok("숫자가 바뀐 것을 잡음", "숫자가 사라짐" in out)
import tempfile  # noqa: E402
tmp = tempfile.mkdtemp()
hb, ha = os.path.join(tmp, "b.md"), os.path.join(tmp, "a.md")
open(hb, "w", encoding="utf-8").write("이 방법은 효과가 있을 것으로 보인다. 결과가 달라질 수도 있다. 표본이 작아 단정하기 어렵다.\n")
open(ha, "w", encoding="utf-8").write("이 방법은 효과가 있다. 결과가 달라진다. 표본이 작다.\n")
rc, out = quiet(guard.main, [hb, ha])
ok("완곡 표현이 절반 넘게 사라지면 실패", rc == 1 and re.search(r"\[실패\] 완곡 표현", out) is not None, out[:200])
ok("'배울 수 있었다'는 완곡으로 세지 않음", len(guard.HEDGE_MARKERS.findall("협업을 배울 수 있었습니다")) == 0)
rc, out = quiet(guard.main, [ai, good, "--max-chars", "300", "--max-change", "80"])
ok("분량 상한을 넘으면 실패", rc == 1 and "분량 상한" in out)
EMD = chr(0x2014)
d0, d1, d2 = (os.path.join(tmp, n) for n in ("d0.md", "d1.md", "d2.md"))
open(d0, "w", encoding="utf-8").write("실험은 두 번 했다" + EMD + "5월과 6월에. 결과는 같았다.\n")
open(d1, "w", encoding="utf-8").write("실험은 5월과 6월에 두 번 했다. 결과는 같았다.\n")
open(d2, "w", encoding="utf-8").write("그는 \"잠깐" + EMD + "아직은 아니야\"라고 말했다.\n")
rc, out = quiet(guard.main, [d0, d0])
ok("긴 줄표가 남으면 실패", rc == 1 and "긴 줄표가 남음" in out, out[:300])
rc, out = quiet(guard.main, [d0, d0, "--keep-dashes"])
ok("--keep-dashes 면 통과", rc == 0, out[:300])
rc, out = quiet(guard.main, [d0, d1])
ok("줄표를 빼고 다시 쓰면 통과", rc == 0 and "긴 줄표 1 → 0" in out, out[:300])
rc, out = quiet(guard.main, [d2, d2])
ok("인용문 안의 줄표는 세지 않음", rc == 0, out[:300])
ok("J03 은 하나만 있어도 고침", diagnose.decide(next(p for p in diagnose.load_catalog() if p["id"] == "J03"),
                                       {"count": 1, "max_para": 1, "hits": []}) == "고침")

print("== Claude 버릇 (L 묶음)")
for pid, text in [("L01", "그렇다고 게임이 나쁜 것은 아니다."), ("L01", "규칙이 문제인 게 아니라 습관이 문제다."),
                  ("L02", "공부도 중요하다. 오히려 쉬는 시간이 더 필요하다."), ("L02", "다만, 시간을 정해야 한다."),
                  ("L03", "규제가 필요하다고 본다."), ("L03", "제가 이렇게 생각하는 이유는 두 가지입니다."),
                  ("L04", "어릴 때 게임을 하다가 혼난 적이 있다.")]:
    ok("%s 걸림: %s" % (pid, text), hits_of(pid, text) >= 1)
for pid, text in [("L02", "그는 오히려 웃었다."), ("L03", "주말마다 영화를 본다."), ("L01", "그뿐만 아니라 비용도 줄었다.")]:
    ok("%s 안 걸림: %s" % (pid, text), hits_of(pid, text) == 0, str(hits_of(pid, text)))
claude_like = ("요즘 청소년의 게임 시간을 두고 말이 많다. 그렇다고 게임 자체가 나쁜 것은 아니다. 오히려 게임에서 배울 점도 있다. "
               "문제는 시간을 스스로 정하지 못하는 데 있다. 실제로 많은 학생이 계획 없이 게임을 켠다. 결국 중요한 것은 조절하는 힘이다. "
               "부모가 무조건 막는 것이 아니라 함께 규칙을 정해야 한다. 나는 학교도 이런 교육을 맡아야 한다고 본다. "
               "물론 쉬운 일은 아니다. 다만 작은 약속부터 시작하면 된다.\n")
cl = os.path.join(tmp, "claude_like.md")
open(cl, "w", encoding="utf-8").write(claude_like)
rc, out = quiet(diagnose.main, [cl, "--genre", "essay"])
m = re.search(r"\[Claude 버릇 묶음\] (\d)/4", out)
ok("Claude 투 글: 버릇 묶음 2개 이상", m is not None and int(m.group(1)) >= 2, out[-400:])
rc, out = quiet(diagnose.main, [hu, "--genre", "cover-letter"])
m = re.search(r"\[Claude 버릇 묶음\] (\d)/4", out)
ok("사람 글: 버릇 묶음 2개 미만", m is None or int(m.group(1)) < 2, m.group(0) if m else "")

print("== 학생 글 기준선과 사람 쪽 신호")
from measure import human_side, judge, load_baseline  # noqa: E402
ok("기준선 파일을 읽음", (load_baseline() or {}).get("essay") is not None)
Mc = measure_blocks(read_blocks(cl))
flags, note = judge(Mc, None, "essay")
ok("말투 기록이 없으면 학생 글 범위로 판단", "KatFish" in note, note)
names = {h["metric"] for h in human_side(Mc, "essay")}
ok("인과 연결이 없는 글에서 '인과 연결'이 사람 쪽 신호로 나옴", "causal_100" in names, str(names))

print("== 2차 시험에서 나온 오탐")
from measure import FIRST_PERSON  # noqa: E402
ok("높낮이: '~것은 아니다'는 한다체", classify_ending("게임이 나쁜 것은 아니다.")[2] == "한다체", str(classify_ending("게임이 나쁜 것은 아니다.")))
ok("높낮이: '아닙니다'는 합니다체", classify_ending("그런 뜻은 아닙니다.")[2] == "합니다체")
ok("'그동안'을 부정으로 세지 않음", len(NEGATION_MARKERS.findall("그동안 아빠와 놀았다")) == 0)
ok("'안 갔다'는 부정으로 셈", len(NEGATION_MARKERS.findall("나는 안 갔다")) == 1)
ok("'제도'를 1인칭으로 세지 않음", FIRST_PERSON.match("제도") is None and FIRST_PERSON.match("제가") is not None)
ol = os.path.join(tmp, "one_line.md")
open(ol, "w", encoding="utf-8").write("첫 문단이다. 두 문장이다.\n둘째 문단이다. 역시 두 문장이다.\n셋째 문단이다.\n")
ok("빈 줄 없이 한 줄에 한 문단인 글은 줄마다 문단", len(read_blocks(ol)) == 3, str(len(read_blocks(ol))))
wr = os.path.join(tmp, "wrapped.md")
open(wr, "w", encoding="utf-8").write("줄을 중간에 끊어 쓴 문단이라 여기서\n끊기고 다음 줄로 이어진다.\n")
ok("문장 중간에 끊긴 줄은 한 문단으로 이음", len(read_blocks(wr)) == 1, str(len(read_blocks(wr))))

print("== 검문: 문장 길이가 고르게 됨")
rb, ra = os.path.join(tmp, "rhythm_b.md"), os.path.join(tmp, "rhythm_a.md")
open(rb, "w", encoding="utf-8").write("비가 왔다. 우리는 우산도 없이 학교 앞 정류장에서 버스를 한참 기다렸다. 춥다. "
    "버스는 오지 않았고 친구는 집에 전화를 걸어 데리러 와 달라고 했다. 결국 걸었다. 신발이 다 젖었다. "
    "집에 도착했을 때는 이미 저녁 여덟 시가 넘어 있었고 엄마는 걱정하고 있었다. 나는 바로 씻었다. 그날은 숙제도 못 하고 일찍 잠들었다.\n")
open(ra, "w", encoding="utf-8").write("비가 많이 와서 길이 젖었다. 우리는 정류장에서 버스를 기다렸다. 날씨가 꽤 추웠던 날이다. "
    "버스는 끝내 오지 않았다. 친구는 집에 전화를 걸었다. 결국 우리는 집까지 걸었다. 신발이 모두 젖어 버렸다. "
    "집에는 여덟 시가 넘어 도착했다. 엄마는 많이 걱정하셨다. 나는 집에 와서 씻었다.\n")
rc, out = quiet(guard.main, [rb, ra, "--max-change", "100"])
ok("들쭉날쭉함이 크게 떨어지면 경고", "문장 길이가 더 고르게 됐음" in out, out[:300])

print("== 강조체 (사용자 지적 2026-12-02)")
urules = {r["id"]: r for r in diagnose.load_user_rules()} if hasattr(diagnose, "load_user_rules") else {}
ur = urules.get("U-emphasis_end")
ok("3층에 강조형 맺음 규칙이 들어옴", ur is not None, str(sorted(urules)))
if ur:
    ok("'한 줄뿐입니다' 걸림", ur["_re"].search("설명 없이 한 줄뿐입니다(붙임 7).") is not None)
    ok("'적혀 있습니다' 안 걸림", ur["_re"].search("설명 없이 적혀있습니다(붙임 7).") is None)
    ok("'3%에 불과합니다' 걸림", ur["_re"].search("증가율은 3%에 불과합니다.") is not None)
    ok("'그뿐만 아니라' 안 걸림", ur["_re"].search("그뿐만 아니라 비용도 줄었다.") is None)
ok("D22 걸림: 설명조차", hits_of("D22", "설명조차 없습니다.") >= 1)
ok("D22 걸림: 무려", hits_of("D22", "무려 1억 원이 들었다.") >= 1)
for text in ("배추를 버무려 김치를 담갔다.", "그의 최고작으로 꼽힌다.", "단지 동양인처럼 생겼다는 이유로"):
    ok("D22 안 걸림: " + text, hits_of("D22", text) == 0)

print("== 검문: 다듬는 쪽으로 흐름")
db, da = os.path.join(tmp, "drift_b.md"), os.path.join(tmp, "drift_a.md")
open(db, "w", encoding="utf-8").write(
    "나는 매일 아침 일찍 일어났다. 그래서 수업 전에 시간이 남았다. 내가 그 시간에 한 일은 단어 외우기였다. "
    "처음에는 힘들었다. 왜냐하면 잠이 모자랐기 때문이다. 그래도 나는 한 달을 버텼다. 그러니까 습관이 생겼다. "
    "지금도 나는 그때처럼 일어난다.\n")
open(da, "w", encoding="utf-8").write(
    "매일 아침의 조기 기상은, 수업 전 시간 확보의 계기였다. 해당 시간의 활용은, 단어 암기 중심이었다. "
    "초기에는 수면 부족으로 인한 어려움이 컸다. 이후 한 달의 지속성을 통해, 습관의 내재화가 이루어졌다. "
    "현재도 동일한 기상 시간의 유지가, 일상화되었다. 이는 자기 관리 역량의 강화로 이어졌다. "
    "또한 시간 관리의 효율성이 높아졌다. 결과적으로 학습의 안정성이 확보되었다.\n")
rc, out = quiet(guard.main, [db, da, "--max-change", "100"])
ok("1인칭과 인과가 줄고 명사화와 쉼표가 늘면 경고", "다듬는 쪽으로 흘렀음" in out, out[:400])

print()
if FAILS:
    print("실패 %d개: %s" % (len(FAILS), ", ".join(FAILS)))
    sys.exit(1)
print("모두 통과")
