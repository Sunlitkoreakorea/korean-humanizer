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
import collections  # noqa: E402
import json  # noqa: E402
REF = os.path.join(HERE, "..", "references")
lexcounts = json.load(open(os.path.join(REF, "lexicon.json"), encoding="utf-8"))["meta"]["counts"]
ok("어휘를 모두 읽음 (%d개)" % sum(lexcounts.values()), len(lexi) == sum(lexcounts.values()), "%d vs %s" % (len(lexi), lexcounts))
ok("등급별 낱말 수가 meta 와 같음", collections.Counter(e["tier"] for e in lexi) == collections.Counter(lexcounts),
   str(collections.Counter(e["tier"] for e in lexi)))
lexbad = []
for e in lexi:
    rx, ex = re.compile(e["regex"]), (re.compile(e["exclude"]) if e.get("exclude") else None)
    for want, tests in ((True, e.get("tests_pos") or []), (False, e.get("tests_neg") or [])):
        for t in tests:
            m = rx.search(t)
            got = bool(m) and not (ex and ex.search(t[max(0, m.start() - 12):m.end() + 12]))
            if got != want:
                lexbad.append((e["id"], t))
ok("낱말마다 적힌 걸림 예와 안 걸림 예가 맞음", not lexbad, str(lexbad[:8]))
ok("모든 낱말에 걸림 예가 있음", all(e.get("tests_pos") for e in lexi), str([e["id"] for e in lexi if not e.get("tests_pos")][:8]))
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

# ---------------------------------------------------------------- 2026-12-04 원본 네 개 다시 대조
SKILL_MD = open(os.path.join(HERE, "..", "SKILL.md"), encoding="utf-8").read()
CAT = diagnose.load_catalog()


def blk(t):
    return [{"kind": "prose", "text": t, "line": 1}]


def decision(pid, text, genre="essay"):
    p = next(x for x in CAT if x["id"] == pid)
    c = diagnose.count_patterns(blk(text), CAT, genre)
    return diagnose.decide(p, c[pid]) if pid in c else "없음"


print("== 패턴 예시 (before 는 걸리고 after 는 안 걸림)")
miss_b, hit_a = [], []
for p in catalog.compiled():
    b, a = p.get("before") or "", p.get("after") or ""
    if b and not p["_re"].search(b):
        miss_b.append(p["id"])
    if a and not a.startswith("(") and p["_re"].search(a):
        hit_a.append(p["id"])
ok("모든 패턴이 자기 before 예시를 잡음", not miss_b, str(miss_b))
ok("어떤 패턴도 자기 after 예시를 잡지 않음", not hit_a, str(hit_a))

print("== 재대조 때 넓히거나 더한 패턴")
for pid, text in [("B03", '그는 "Stay hungry, stay foolish"라는 말을 좋아했다'), ("D19", "기술이 우리에게 묻는다"),
                  ("A12", "그래프가 차이를 보여준다."), ("C02", "단순히 보면 쉽다"), ("K08", "아래는 요약입니다:"),
                  ("J12", "오늘도 좋은 하루 보내세요~"), ("J05", '"혁신"이라는 말이 붙었다'), ("A02", "기록이 쌓여진다."),
                  ("A27", "환경에 관심 가지고 있다."), ("D06", "지금이 바로 변화가 필요한 시점이다."), ("D08", "발전에 크게 기여했다."),
                  ("C14", "어른이 되기 이전에 배웠다."), ("I03", "다시 볼 필요가 있다."), ("A13", "그녀 덕분에 웃었다."),
                  ("D25", "생산에서 소비로 옮겨 갔다."), ("A29", "실험을 진행했다."), ("C04", "두 번째로, 비용이 든다.")]:
    ok("%s 걸림: %s" % (pid, text), hits_of(pid, text) >= 1)
for pid, text in [("B03", '그는 "Hello"라고 했다'), ("D19", "기술이 발전했다."), ("C02", "문제가 단순하다."),
                  ("J12", "10~20명이 왔다."), ("J05", '그는 "안녕"이라고 말했다.'), ("A27", "가방을 가지고 있다."),
                  ("A13", "그것들은 모두 낡았다."), ("K08", "아래층은 조용합니다.")]:
    ok("%s 안 걸림: %s" % (pid, text), hits_of(pid, text) == 0, str(hits_of(pid, text)))
d25 = "생산에서 소비로, 소유에서 경험으로, 경쟁에서 협력으로, 개인에서 공동체로 옮겨 가고 있다."
ok("D25: 네 번 몰리면 고칠 것", decision("D25", d25) == "몰림", decision("D25", d25))
ok("D25: 한 번은 참고만", decision("D25", "학교에서 집으로 걸어갔다.") == "참고")
ok("C02: '단순한', '단순히' 두 번이면 고칠 것", decision("C02", "단순한 문제였다. 단순히 보면 쉽다.") == "몰림")
ok("A13: 한 문단에 대명사 두 번은 참고만 (KatFish 오탐)", decision("A13", "그는 웃었다. 그는 울었다.") == "참고")
ok("A13: 세 번이면 고칠 것", decision("A13", "그는 웃었다. 그는 울었다. 그는 잤다.") == "몰림")
ok("G01: 한 문단에 '것 같다' 두 번은 참고만 (KatFish 오탐)", decision("G01", "비가 올 것 같다. 우산을 챙길 것 같다.") == "참고")
a10 = "갈 수 있다. 볼 수 있다. 할 수 있다. 쓸 수 있다. 살 수 있다."
ok("A10: 한 문단에 '수 있다' 다섯 번은 고치지 않음 (KatFish 오탐)", decision("A10", a10) != "몰림", decision("A10", a10))
ok("A10: 여섯 번이면 고칠 것", decision("A10", a10 + " 줄 수 있다.") == "몰림")

print("== 약한 낱말 (한 도구만 꼽은 낱말)")
weak_ids = [e["id"] for e in lexi if e["tier"] == "weak"]
ok("약한 등급 낱말이 70개 넘음", len(weak_ids) > 70, str(len(weak_ids)))
lh_hu = diagnose.lexical_hits(read_blocks(hu), lexi, "cover-letter")
ok("사람 글(human_sample.md)에서는 약한 낱말 알림이 안 나옴", not diagnose.weak_flags(lh_hu, lexi),
   str([e["headword"] for e in diagnose.weak_flags(lh_hu, lexi)]))
w_bon = next(e["id"] for e in lexi if e["headword"] == "본격적으로")
two = "본격적으로 연습했다. 그 뒤에 본격적으로 고쳤다."
three = two + " 마지막에 본격적으로 날렸다."
ok("같은 약한 낱말이 두 번이면 알리지 않음", w_bon not in [e["id"] for e in diagnose.weak_flags(diagnose.lexical_hits(blk(two), lexi), lexi)])
ok("세 번이면 알림", w_bon in [e["id"] for e in diagnose.weak_flags(diagnose.lexical_hits(blk(three), lexi), lexi)])
hu_w = os.path.join(tmp, "human_weak.md")
open(hu_w, "w", encoding="utf-8").write(re.sub(r"([.!?]) (?=[가-힣])", r"\1 본격적으로 ", open(hu, encoding="utf-8").read(), count=3))
j0, j1 = os.path.join(tmp, "hu0.json"), os.path.join(tmp, "hu1.json")
quiet(diagnose.main, [hu, "--genre", "cover-letter", "--json", j0])
quiet(diagnose.main, [hu_w, "--genre", "cover-letter", "--json", j1])
r0, r1 = (json.load(open(j, encoding="utf-8")) for j in (j0, j1))
ok("약한 낱말 세 번은 진단서에 나옴", w_bon in r1["weak_flagged"], str(r1["weak_flagged"]))
ok("약한 낱말은 권하는 작업량을 바꾸지 않음", r0["route"] == r1["route"], "%s → %s" % (r0["route"], r1["route"]))

print("== 판단 규칙 (judgment-rules.md)")
jr_path = os.path.join(REF, "judgment-rules.md")
ok("judgment-rules.md 가 있음", os.path.exists(jr_path))
jr = open(jr_path, encoding="utf-8").read() if os.path.exists(jr_path) else ""
jr_ids = re.findall(r"^### (R\d\d) ", jr, re.M)
SI = json.load(open(os.path.join(HERE, "source_items.json"), encoding="utf-8"))
items = SI["items"]
keys = {it["key"] for it in items}
ok("판단 규칙 번호가 겹치지 않음", len(jr_ids) == len(set(jr_ids)), str(len(jr_ids)))
ok("판단 규칙 목록이 source_items.json 과 같음", set(jr_ids) == set(SI["rules"]), str(set(jr_ids) ^ set(SI["rules"])))
used = {r for it in items for r in it["rules"] + it["common_rules"]}
ok("모든 판단 규칙이 원본 항목 하나 이상에 이어짐", set(jr_ids) <= used, str(sorted(set(jr_ids) - used)))
ok("원본 항목이 가리키는 판단 규칙이 모두 있음", used <= set(jr_ids), str(sorted(used - set(jr_ids))))
ok("판단 규칙의 출처 번호가 모두 원본 항목에 있음", all(s in keys for r in SI["rules"].values() for s in r["src"]),
   str([s for r in SI["rules"].values() for s in r["src"] if s not in keys][:5]))
ok("SKILL.md 가 판단 규칙을 처음부터 끝까지 읽으라고 함", "judgment-rules.md`를 처음부터 끝까지 읽는다" in SKILL_MD)
ok("SKILL.md 의 수가 실제와 같음 (패턴, 낱말, 판단 규칙)",
   "패턴 %d가지" % len(catalog.PATTERNS) in SKILL_MD and "낱말 %d개" % len(lexi) in SKILL_MD and "판단 규칙 %d개" % len(jr_ids) in SKILL_MD)

print("== 원본 항목 대조 (source_items.json, merge-map.md)")
ALLOWED = {"pattern", "pattern-partial", "pattern-noex", "word", "word-partial", "rule", "metric-guard", "excluded"}
ok("원본 항목 335개, 번호가 겹치지 않음", len(items) == 335 and len(keys) == 335, str(len(items)))
ok("모든 항목의 처리가 허용된 값 (UNMAPPED, pattern-miss 없음)", all(it["status"] in ALLOWED for it in items),
   str([(it["key"], it["status"]) for it in items if it["status"] not in ALLOWED][:8]))
ok("뺀 항목은 까닭이 적혀 있음", all(it["excluded"].strip() for it in items if it["status"] == "excluded"))
pids = {p["id"] for p in catalog.PATTERNS}
lids = {e["id"] for e in lexi}
ok("항목에 적힌 패턴 번호와 낱말 번호가 모두 있음", all(p in pids for it in items for p in it["patterns"]) and
   all(w in lids for it in items for w in it["words"]))
ok("'모두 잡음'인 항목은 예문을 모두 잡음", all(it["caught"] == it["n"] and it["n"] for it in items if it["status"] in ("pattern", "word")))
unexplained = [(it["key"], e["text"][:20]) for it in items for e in it["examples"]
               if not e["caught_by"] and e["kind"] not in ("guard", "description") and not it["rules"] and it["status"] != "excluded"]
ok("못 잡은 원본 예문은 모두 판단 규칙, 검문, 뺌 가운데 하나로 처리가 적혀 있음", not unexplained, str(unexplained[:5]))
mm = open(os.path.join(REF, "merge-map.md"), encoding="utf-8").read()
mm_rows = {mt.group(1): set(re.findall(r"^\| ([^|]+?) \|", mt.group(2), re.M))
           for mt in re.finditer(r"^## [^\n]+ \(([NKDT])\)\n(.*?)(?=^## |\Z)", mm, re.M | re.S)}
mm_missing = [k for k in sorted(keys) if k.split(":", 1)[1] not in mm_rows.get(k[0], set())]
ok("모든 항목이 merge-map.md 의 도구별 표에 한 줄씩 있음", not mm_missing and set(mm_rows) == set("NKDT"), str(mm_missing[:8]))
st = collections.Counter(it["status"] for it in items)
want = [len(items), st["pattern"], st["pattern-partial"], st["pattern-noex"], st["word"] + st["word-partial"], st["rule"], st["metric-guard"], st["excluded"]]
m = re.search(r"^\| 합계 \|" + r" (\d+) \|" * 8, mm, re.M)
ok("merge-map.md 합계 줄이 source_items.json 과 같음", m is not None and [int(x) for x in m.groups()] == want,
   "%s vs %s" % (m.groups() if m else None, want))
sys.path.insert(0, HERE)
import source_probe  # noqa: E402
PR = source_probe.Prober()
diffs, n_ex, n_caught = [], 0, 0
for it in items:
    catchers = set(it["patterns"]) | {"L:" + w for w in it["words"]} | {"M:" + x for x in it["metrics"]}
    if it["key"] == "K:J-2":  # 가운뎃점과 긴 줄표 항목은 3층 규칙이 잡는다 (build_items.py 와 같음)
        catchers |= {"U-dash", "U-middot"}
    for e in it["examples"]:
        mine = sorted(set(PR.probe_strict(e["probe"])) & catchers)
        n_ex += 1
        n_caught += bool(mine)
        if mine != e["caught_by"]:
            diffs.append((it["key"], e["text"][:25], e["caught_by"], mine))
ok("원본 예문을 다시 넣어 본 결과가 기록과 같음 (%d개)" % n_ex, not diffs, str(diffs[:6]))
ok("merge-map.md 의 예문 수가 다시 센 수와 같음 (%d개 중 %d개)" % (n_ex, n_caught),
   ("모두 %d개 가운데 연결된 번호가 잡은 것 %d개" % (n_ex, n_caught)) in mm)

print("== 갈래 대조 (branch_items.json, branch-check.md)")
BI = json.load(open(os.path.join(HERE, "branch_items.json"), encoding="utf-8"))
rows = BI["rows"]
VERDICTS = {"caught", "caught-context", "metric", "guard", "rule", "excluded", "excluded-item", "infra"}
ok("갈래가 900개 넘음", len(rows) > 900, str(len(rows)))
ok("모든 갈래 판정이 허용된 값 (MISS 없음)", all(r["verdict"] in VERDICTS for r in rows),
   str([(r["key"], r["branch"][:20], r["verdict"]) for r in rows if r["verdict"] not in VERDICTS][:6]))
ok("뺀 갈래, 부품 코드, 지표, 검문, 규칙 갈래는 까닭이 적혀 있음",
   all(r["why"].strip() for r in rows if r["verdict"] in ("excluded", "infra", "metric", "guard", "rule")))
excl_keys = {it["key"] for it in items if it["status"] == "excluded"}
ok("excluded-item 갈래는 뺀 항목의 갈래임", all(r["key"] in excl_keys for r in rows if r["verdict"] == "excluded-item"))
regress = []
for r in rows:
    if r["verdict"] in ("caught", "caught-context"):
        h = PR.probe_strict(r["sample"])
        if not h or not set(r["hits"]) <= set(h):
            regress.append((r["key"], r["sample"][:20], r["hits"], h))
ok("잡았다고 적힌 갈래 예문을 다시 넣어도 같은 번호가 잡음", not regress, str(regress[:6]))
ok("branch-check.md 와 SKILL.md 의 갈래 수가 같음",
   "갈래는 모두 %d개" % len(rows) in open(os.path.join(REF, "branch-check.md"), encoding="utf-8").read() and "%d개의 대조" % len(rows) in SKILL_MD)
ok("기록의 판정별 수가 행과 같음", collections.Counter(r["verdict"] for r in rows) == collections.Counter(BI["meta"]["counts"]))

print("== 검문: 원본 도구에서 옮긴 것 (im-not-ai checks.py, dotoricode eval-harness M1~M5)")
ok("guard.py 에 옮긴 정규식과 함수가 있음",
   all(hasattr(guard, n) for n in ("HAYEOT", "CLICHES", "YO_END", "HEAD_PREFIX", "FN_INLINE", "FN_DEF_LINE", "DACHE",
                                    "source_gates", "headings_of", "footnotes_of")) and len(guard.CLICHES) == 8)


def gate(before, after, *opts):
    fb, fa = os.path.join(tmp, "gb.md"), os.path.join(tmp, "ga.md")
    open(fb, "w", encoding="utf-8").write(before)
    open(fa, "w", encoding="utf-8").write(after)
    return quiet(guard.main, [fb, fa, "--max-change", "100"] + list(opts))


rc, out = gate("실험을 했다. 결과를 봤다. 표를 그렸다.\n", "실험을 하였다. 결과를 봤다. 표를 그렸다.\n")
ok("'하였'이 새로 생기면 실패", rc == 1 and "'하였'이 0 → 1로 늘어남" in out, out[:300])
rc, out = gate("이 방법은 성과가 컸다. 다른 학교도 따라 했다.\n", "이 방법은 괄목할 만한 성과를 냈다. 다른 학교도 따라 했다.\n")
ok("상투구 '괄목할 만한'을 넣으면 실패", rc == 1 and "상투구 '괄목할 만한'" in out, out[:300])
rc, out = gate("오늘 가게에 갔어요. 빵이 맛있어요. 또 갈래요. 친구도 좋대요.\n", "오늘 가게에 갔다. 빵이 맛있다. 또 가겠다. 친구도 좋다고 한다.\n")
ok("'~요' 끝맺음을 지우면 실패", rc == 1 and "'~요' 끝맺음이 4 → 0" in out, out[:300])
rc, out = gate("# 지원 동기\n\n드론을 세 번 떨어뜨렸다.\n", "드론을 세 번 떨어뜨렸다.\n")
ok("제목이 사라지면 실패", rc == 1 and "[실패] 제목 '# 지원 동기'이 사라짐" in out, out[:300])
rc, out = gate("# 지원 동기\n\n드론을 세 번 떨어뜨렸다.\n", "지원 동기는 드론을 세 번 떨어뜨린 일이다.\n")
ok("제목이 본문에 녹으면 실패", rc == 1 and "본문에 녹아" in out, out[:300])
rc, out = gate("1. 서론\n\n드론을 세 번 떨어뜨렸다.\n", "서론에서 드론을 세 번 떨어뜨렸다고 적었다.\n")
ok("번호 붙은 줄이 없어지면 확인으로만 냄", "[확인] 제목 '1. 서론'" in out and "[실패] 제목" not in out, out[:300])
rc, out = gate("이 방법은 2019년에 처음 나왔다1). 결과는 좋았다.\n\n1) 김철수, 2019, 드론 논문.\n",
               "이 방법은 2019년에 처음 나왔다. 결과는 좋았다.\n\n1) 김철수, 2019, 드론 논문.\n")
ok("각주 표시가 사라지면 실패", rc == 1 and "본문 각주 표시가 1 → 0개로 줄어듦" in out, out[:300])
rc, out = gate("우리 팀은 드론을 만들었다. 드론은 잘 날았다.\n", "우리 팀은 기체를 만들었다. 기체는 잘 날았다.\n", "--keep-words", "드론")
ok("--keep-words 로 지키라고 한 말이 줄면 실패", rc == 1 and "지키라고 한 말 '드론'" in out, out[:300])
# 원본 M4 정규식은 '~습니다'의 '다'도 센다. 그래서 다체가 0에서 생기는 실패는 해요체 원고에서 나온다
rc, out = gate("안녕하세요. 오늘은 드론 얘기를 해 볼게요. 같이 봐요.\n", "안녕하세요. 오늘은 드론 얘기를 한다. 같이 봐요.\n", "--genre", "speech")
ok("말하기 원고에 한다체가 생기면 실패", rc == 1 and "말하기 원고에 한다체 끝맺음이 1개 생김" in out, out[:300])
rc, out = gate("저는 드론을 만들었습니다. 세 번 떨어뜨렸습니다. 원인을 찾았습니다.\n", "나는 드론을 만들었다. 세 번 떨어뜨렸다. 원인을 찾았다.\n")
ok("합니다체 글을 한다체로 바꾸면 실패", rc == 1 and "말의 높낮이가 바뀜" in out, out[:300])
rc, out = gate("드론을 세 번 떨어뜨렸다. 원인은 모터였다.\n", "드론을 세 번 떨어뜨렸다. 원인은 모터 하나였다.\n")
ok("작은 고침은 원본 검문을 통과", rc == 0, out[:300])

print()
if FAILS:
    print("실패 %d개: %s" % (len(FAILS), ", ".join(FAILS)))
    sys.exit(1)
print("모두 통과")
