#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""검문: 고치기 전 글과 고친 글을 견주어 뜻이 바뀌지 않았는지 확인한다.

  python guard.py 원문.md 고친글.md
  python guard.py 원문.md 고친글.md --max-chars 1000 --count-spaces
  python guard.py 원문.md 고친글.md --strict

기계적으로 확인할 수 있는 것만 본다. 통과했다고 뜻이 같다는 보장은 없으니
고친 문장은 원문과 나란히 놓고 직접 읽는다.

  실패(종료 코드 1)   숫자가 사라지거나 생김, 영문 표기가 사라짐, 인용문이 달라짐,
                     완곡이나 당위 표현이 절반 넘게 사라짐, 말의 높낮이가 바뀜,
                     어절의 50% 넘게 바뀜, 분량 기준을 벗어남, 긴 줄표가 남음 (인용 안은 제외),
                     '하였'이 늘어남, 상투구 여덟 가지가 늘어남, '~요' 끝맺음이 절반 밑으로 줄어듦,
                     제목이 사라지거나 본문에 녹음, 각주 표시나 각주 내용이 바뀜,
                     말하기 원고에 한다체가 생김, --keep-words 로 준 말이 줄어듦
  확인               완곡, 당위, 부정 표현의 개수가 달라짐, 어절의 30% 넘게 바뀜,
                     영문 표기가 새로 생김, 고치면서 새로 생긴 패턴, 한 문단에서 문장을 넷 넘게 고침,
                     글자 수가 원문의 90~120% 밖, 번호 붙은 줄(1. , (1) )이 사라짐

많이 고쳐야 하는 글(diagnose.py 가 "많이"로 권한 글)은 글쓴이 동의를 받은 뒤
--max-change 80 처럼 상한을 올린다. 그때도 사실과 세기 검사는 그대로 실패로 남는다.
"""
import argparse
import difflib
import json
import re
import sys

from ko_text import HEDGE_MARKERS, NEGATION_MARKERS, OBLIGATION_MARKERS, read_blocks, speech_level_of
from measure import measure_blocks

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?%?")
LATIN = re.compile(r"[A-Za-z][A-Za-z0-9\-]*[A-Za-z0-9]|[A-Za-z]{2,}")
DASH = re.compile("—|–|―")   # 글쓴이 규칙 (2026-12-03): 긴 줄표는 하나도 남기지 않는다
QUOTED = re.compile(r"[\"“]([^\"”\n]{4,})[\"”]|[‘']([^’'\n]{4,})[’']|「([^」\n]{4,})」|『([^』\n]{4,})』")


def text_of(blocks):
    return "\n".join(b["text"] for b in blocks)


def multiset(items):
    d = {}
    for x in items:
        d[x] = d.get(x, 0) + 1
    return d


def diff_multiset(a, b):
    missing = {k: v - b.get(k, 0) for k, v in a.items() if v > b.get(k, 0)}
    added = {k: v - a.get(k, 0) for k, v in b.items() if v > a.get(k, 0)}
    return missing, added


def words(text):
    return [re.sub(r"[^\w가-힣]", "", w) for w in text.split() if re.sub(r"[^\w가-힣]", "", w)]


def marker_lines(text, pat):
    return [ln.strip()[:60] for ln in re.split(r"(?<=[.!?])\s+|\n", text) if pat.search(ln)]


# ---------------------------------------------------------------- 원본 도구에서 옮긴 검문 (2026-12-04 재대조)
# im-not-ai(MIT, epoko77-ai) scripts/checks.py 의 check_register, check_headings, check_footnotes 와
# dotoricode(MIT) scripts/eval-harness.py 의 M1~M5 를 옮겼다. 정규식과 문턱은 원본 그대로다.
HAYEOT = re.compile(r"하였")
HAESS = re.compile(r"했")
SENT_END = re.compile(r"[.?!…]+(?=\s|$)")
CLICHES = [("기록적인 성과", re.compile(r"기록적인\s*성과")), ("괄목할 만한", re.compile(r"괄목할\s*만한")),
           ("~로 평가된다", re.compile(r"로\s*평가(?:된다|받|되)")), ("주목받-", re.compile(r"주목받")),
           ("크게 기여", re.compile(r"크게\s*기여")), ("중요한 역할을 한다", re.compile(r"중요한\s*역할을\s*(?:한다|했다|할)")),
           ("시사하는 바가 크다", re.compile(r"시사하는\s*바가\s*크")), ("의미가 크다", re.compile(r"의미가\s*크다"))]
# '보완 필요요.'가 아니라 '필요.', '개요.' 같은 명사 끝을 해요체로 세지 않으려고 '요' 앞 음절 몇 개를 뺀다 (원본 그대로)
YO_END = re.compile(r"(?<![필중개수주소강동풍])요\s*(?:[.?!…]|$)", re.MULTILINE)
HEAD_PREFIX = re.compile(r"^(?:#{1,6}\s+|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩⅪⅫ]+\.\s*|\d{1,2}\.\s+|\(\d{1,2}\)\s*|제\d+[장절]\s*)")
HEAD_NUMBERED = re.compile(r"^(?:\d{1,2}\.\s+|\(\d{1,2}\)\s*)")
PROSE_END = re.compile(r"(?:다|요|음|함|까)\s*[.?!]$")
FN_DEF_LINE = re.compile(r"^\s*\d{1,3}\)\s")
FN_INLINE = re.compile(r"(?<=\S)(?<![(\d])(\d{1,3})\)")
FN_LABEL = re.compile(r"(?:^|(?<=\s))(\d{1,3})\)\s")
NUM_TOKEN = re.compile(r"\d+(?:[.,]\d+)*")
DACHE = re.compile(r"[가-힣A-Za-z0-9](?:다|한다|된다|있다|없다|였다|었다|겠다|이다|아니다|간다|온다|"
                   r"난다|진다|봤다|샀다|썼다|줬다|왔다|갔다|냈다|섰다)(?=[.!?\n]|$)")
SENT_SPLIT = re.compile(r"(?<=[.!?])(?<!\d\.)\s+")


def _ws(t):
    return re.sub(r"\s+", " ", t).strip()


def raw_text(path, blocks):
    """제목과 각주 줄을 보려면 줄 모양이 살아 있는 글이 필요하다. docx, hwpx 는 블록을 줄로 잇는다."""
    if path.lower().endswith((".docx", ".hwpx")):
        return "\n".join(("# " + b["text"]) if b["kind"] == "heading" else b["text"] for b in blocks)
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def headings_of(text):
    out = []
    for line in text.splitlines():
        t = line.strip()
        if not t or len(t) > 50 or FN_DEF_LINE.match(t) or not HEAD_PREFIX.match(t) or PROSE_END.search(t):
            continue
        core = HEAD_PREFIX.sub("", t).strip()
        if core:
            out.append((_ws(t), core, bool(HEAD_NUMBERED.match(t))))
    return out


def footnotes_of(text):
    marks, defs, off = [], {}, 0
    for line in text.splitlines(keepends=True):
        if FN_DEF_LINE.match(line):
            labels = [(m.start(), m.group(1)) for m in FN_LABEL.finditer(line)]
            for i, (pos, num) in enumerate(labels):
                end = labels[i + 1][0] if i + 1 < len(labels) else len(line)
                defs[num] = _ws(re.sub(r"^\s*\d{1,3}\)\s*", "", line[pos:end]))
        else:
            marks += [(m.group(1), off + m.start(1)) for m in FN_INLINE.finditer(line)]
        off += len(line)
    return marks, defs


def _num_before(text, pos, window=50):
    nums = NUM_TOKEN.findall(text[max(0, pos - window):pos])
    return nums[-1] if nums else None


def source_gates(rb, ra, genre, keep_words=()):
    """원본 도구의 검문. (실패 목록, 확인 목록, 수치 목록)"""
    fails, warns, info = [], [], []
    if not ra.strip():
        return ["고친 글이 비어 있음"], warns, info
    # 격식 올리기: '하였'이 늘면 실패. 원문이 '하였'만 쓰는 글이면 새로 생긴 문장 수만큼은 둔다
    a, b = len(HAYEOT.findall(rb)), len(HAYEOT.findall(ra))
    pure = a > 0 and not HAESS.search(rb)
    allowed = max(0, len(SENT_END.findall(ra)) - len(SENT_END.findall(rb))) if pure else 0
    if b - a > allowed:
        fails.append("'하였'이 %d → %d로 늘어남. 격식을 올리지 않는다" % (a, b))
    # 상투구 넣기
    for name, pat in CLICHES:
        x, y = len(pat.findall(rb)), len(pat.findall(ra))
        if y > x:
            fails.append("상투구 '%s'가 %d → %d로 늘어남. 고치면서 상투구를 넣지 않는다" % (name, x, y))
    # 구어 끝맺음 지우기: 원문에 '~요'가 세 번 이상인데 절반 밑으로 줄면 실패
    x, y = len(YO_END.findall(rb)), len(YO_END.findall(ra))
    if x >= 3 and y < x * 0.5:
        fails.append("'~요' 끝맺음이 %d → %d로 줄어듦. 편한 말투를 딱딱하게 바꾸지 않는다" % (x, y))
    # 제목
    out_lines = {_ws(l) for l in ra.splitlines() if l.strip()}
    joined = _ws(ra)
    for line, core, numbered in headings_of(rb):
        if line in out_lines:
            continue
        msg = ("제목 '%s'이 본문에 녹아 따로 선 줄이 없어짐" if core in joined else "제목 '%s'이 사라짐") % line
        # '1. ', '(1) '로 시작하는 줄은 목록일 수 있다. 목록을 줄글로 푸는 것은 C04, R16 이 권하는 일이라 확인으로 둔다
        (warns if numbered else fails).append(msg)
    # 각주
    mb, db = footnotes_of(rb)
    ma, da = footnotes_of(ra)
    if mb or db:
        if len(ma) < len(mb):
            fails.append("본문 각주 표시가 %d → %d개로 줄어듦" % (len(mb), len(ma)))
        nb, na = {n for n, _ in mb}, {n for n, _ in ma}
        if nb != na:
            fails.append("각주 번호가 달라짐: 사라진 것 %s, 새로 생긴 것 %s" % (sorted(nb - na, key=int), sorted(na - nb, key=int)))
        first = {}
        for n, pos in ma:
            first.setdefault(n, pos)
        for n, pos in mb:
            anchor = _num_before(rb, pos)
            if anchor is not None and n in first and _num_before(ra, first[n]) != anchor:
                fails.append("각주 %s)이 붙어 있던 문장을 벗어남 (앞의 숫자 '%s')" % (n, anchor))
        for n, c in db.items():
            if n not in da:
                fails.append("각주 %s)의 내용 줄이 사라짐" % n)
            elif da[n] != c:
                fails.append("각주 %s)의 내용이 달라짐. 서지 사항은 바꾸지 않는다" % n)
    # dotoricode M1, M2: 문장마다 가장 가까운 고친 문장과의 거리(0.20 넘으면 고친 문장으로 센다)
    paras_b = [p for p in re.split(r"\n\s*\n", rb) if p.strip()]
    sents_b = [(i, s.strip()) for i, p in enumerate(paras_b) for s in SENT_SPLIT.split(p.strip()) if s.strip()]
    sents_a = [s.strip() for p in re.split(r"\n\s*\n", ra) if p.strip() for s in SENT_SPLIT.split(p.strip()) if s.strip()]
    if sents_b and sents_a:
        mod, per = 0, {}
        for i, sb in sents_b:
            if sb in sents_a:
                continue
            best = 0.0
            for sa in sents_a:
                sm = difflib.SequenceMatcher(None, sb, sa, autojunk=False)
                if sm.real_quick_ratio() <= best or sm.quick_ratio() <= best:
                    continue
                best = max(best, sm.ratio())
            if 1 - best > 0.20:
                mod += 1
                per[i] = per.get(i, 0) + 1
        info.append("고친 문장 %d/%d (%.0f%%), 한 문단에서 가장 많이 고친 수 %d" % (mod, len(sents_b), 100.0 * mod / len(sents_b), max(per.values()) if per else 0))
        if per and max(per.values()) > 3:
            warns.append("한 문단에서 문장을 %d개 고침 (3개 초과). 그 문단을 통째로 다시 쓰지 않았는지 본다" % max(per.values()))
    # M3: 글자 수 비율. 원본은 0.90 밑이나 1.20 위를 실패로 보지만, 이 스킬은 군더더기를 지우므로 확인으로 둔다
    ratio = len(ra) / max(1, len(rb))
    info.append("글자 수 비율 %.2f" % ratio)
    if ratio < 0.90 or ratio > 1.20:
        warns.append("글자 수가 원문의 %.0f%%가 됨 (90~120%% 밖). 내용을 빼거나 보태지 않았는지 본다" % (100 * ratio))
    # M4: 말하기 원고에 한다체가 끼어들었는가
    if genre == "speech":
        x, y = len(DACHE.findall(rb)), len(DACHE.findall(ra))
        if x == 0 and y > 0:
            fails.append("말하기 원고에 한다체 끝맺음이 %d개 생김" % y)
        elif y > x + 1:
            warns.append("말하기 원고의 한다체 끝맺음이 %d → %d로 늘어남" % (x, y))
    # M5: 글쓴이가 지키라고 한 말
    for w in keep_words:
        x, y = rb.count(w), ra.count(w)
        if y < x:
            fails.append("지키라고 한 말 '%s'이 %d → %d번으로 줄어듦" % (w, x, y))
    return fails, warns, info


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--genre", default="essay")
    ap.add_argument("--max-chars", type=int, help="분량 상한 (글자 수)")
    ap.add_argument("--target-chars", type=int, help="목표 분량. --tolerance 퍼센트 안이어야 통과")
    ap.add_argument("--tolerance", type=float, default=5.0)
    ap.add_argument("--count-spaces", action="store_true", help="분량을 공백 포함으로 센다 (기본은 공백 제외)")
    ap.add_argument("--strict", action="store_true", help="'확인' 항목도 실패로 본다")
    ap.add_argument("--max-change", type=int, default=50,
                    help="바뀐 어절 비율의 상한(%%). 글쓴이가 많이 고치는 데 동의한 경우에만 올린다 (예: 80)")
    ap.add_argument("--json", help="결과를 JSON 으로 저장")
    ap.add_argument("--keep-dashes", action="store_true", help="글쓴이가 keep=긴 줄표 라고 했을 때만. 남은 긴 줄표를 실패로 보지 않는다")
    ap.add_argument("--keep-words", default="", help="글쓴이가 꼭 남기라고 한 말 (쉼표로 구분). 줄면 실패")
    a = ap.parse_args(argv)

    B, A = read_blocks(a.before), read_blocks(a.after)
    tb, ta = text_of(B), text_of(A)
    fails, warns, info = [], [], []

    # 1. 숫자
    miss, add = diff_multiset(multiset(n.replace(",", "") for n in NUM.findall(tb)),
                              multiset(n.replace(",", "") for n in NUM.findall(ta)))
    if miss:
        fails.append("숫자가 사라짐: " + ", ".join("%s×%d" % kv for kv in miss.items()))
    if add:
        fails.append("원문에 없던 숫자가 생김: " + ", ".join("%s×%d" % kv for kv in add.items()))

    # 2. 영문 표기 (약어, 제품명, 영어 이름)
    lb, la = set(LATIN.findall(tb)), set(LATIN.findall(ta))
    if lb - la:
        fails.append("영문 표기가 사라짐: " + ", ".join(sorted(lb - la)[:15]))
    if la - lb:
        warns.append("영문 표기가 새로 생김: " + ", ".join(sorted(la - lb)[:15]))

    # 3. 인용문
    qb = ["".join(m) for m in QUOTED.findall(tb)]
    lost = [q for q in qb if q not in ta]
    if lost:
        fails.append("인용문이 달라짐: " + " / ".join(x[:30] for x in lost[:5]))

    # 3-2. 긴 줄표 (글쓴이 규칙 2026-12-03: 하나도 남기지 않는다). 인용문 안의 것은 세지 않는다
    def dashes_outside(t):
        spans = [m.span() for m in QUOTED.finditer(t)]
        return [m.start() for m in DASH.finditer(t) if not any(s0 <= m.start() < e0 for s0, e0 in spans)]
    db, da = len(dashes_outside(tb)), len(dashes_outside(ta))
    if da and not a.keep_dashes:
        fails.append("긴 줄표가 남음: %d개. 그 문장을 쉼표나 마침표로 다시 쓴다" % da)
    info.append("긴 줄표 %d → %d" % (db, da))

    # 3-3. 원본 도구에서 옮긴 검문 (격식 올리기, 상투구 넣기, '~요' 지우기, 제목, 각주, 고친 문장 수, 글자 수 비율)
    kw = [w.strip() for w in a.keep_words.split(",") if w.strip()]
    f2, w2, i2 = source_gates(raw_text(a.before, B), raw_text(a.after, A), a.genre, kw)
    fails += f2
    warns += w2
    info += i2

    # 4. 주장 세기
    for name, pat in (("완곡 표현", HEDGE_MARKERS), ("당위 표현", OBLIGATION_MARKERS), ("부정 표현", NEGATION_MARKERS)):
        nb, na = len(pat.findall(tb)), len(pat.findall(ta))
        if nb != na:
            msg = "%s 개수가 달라짐: %d → %d. 주장 세기나 긍정과 부정이 바뀌지 않았는지 문장을 대조한다" % (name, nb, na)
            # 완곡이나 당위 표현이 절반 넘게 사라지면 주장이 세진 것으로 보고 실패로 둔다
            big_drop = name != "부정 표현" and nb >= 2 and na < nb / 2.0
            (fails if (a.strict or big_drop) else warns).append(msg + (" (절반 넘게 사라짐)" if big_drop else ""))
        info.append("%s %d → %d" % (name, nb, na))

    # 4-2. 말의 높낮이
    lb_, cnt_b = speech_level_of(B)
    la_, cnt_a = speech_level_of(A)
    if lb_ != la_ and "알 수 없음" not in (lb_, la_):
        fails.append("말의 높낮이가 바뀜: %s → %s. 글쓴이의 문체를 바꾸지 않는다" % (lb_, la_))
    info.append("말의 높낮이 %s → %s" % (lb_, la_))

    # 5. 바뀐 양
    wb, wa = words(tb), words(ta)
    sm = difflib.SequenceMatcher(None, wb, wa, autojunk=False)
    same = sum(blk.size for blk in sm.get_matching_blocks())
    rate = 100.0 * (1 - same / max(1, max(len(wb), len(wa))))
    if rate > a.max_change:
        msg = "어절의 %.0f%%가 바뀜 (%d%% 초과). 고치기가 아니고 새로 쓴 수준이다" % (rate, a.max_change)
        if a.max_change > 50:
            warns.append(msg + ". 글쓴이가 많이 고치는 데 동의했으니 뜻이 같은지 문단마다 대조한다")
        else:
            fails.append(msg + ". 멈추고 글쓴이에게 묻는다")
    elif rate > 30:
        warns.append("어절의 %.0f%%가 바뀜 (30%% 초과). 걸린 곳만 고쳤는지 다시 본다" % rate)
    info.append("바뀐 어절 비율 %.1f%%" % rate)

    # 6. 분량
    count = (lambda t: len(t.replace("\n", ""))) if a.count_spaces else (lambda t: len(re.sub(r"\s", "", t)))
    cb, ca = count(tb), count(ta)
    unit = "공백 포함" if a.count_spaces else "공백 제외"
    info.append("분량(%s) %s자 → %s자 (%+.1f%%)" % (unit, format(cb, ","), format(ca, ","), 100.0 * (ca - cb) / max(1, cb)))
    if a.max_chars and ca > a.max_chars:
        fails.append("분량 상한 %d자를 넘음: %d자" % (a.max_chars, ca))
    if a.target_chars and abs(ca - a.target_chars) > a.target_chars * a.tolerance / 100.0:
        fails.append("목표 분량 %d자 ±%.0f%% 를 벗어남: %d자" % (a.target_chars, a.tolerance, ca))

    # 7. 고치면서 새로 생긴 패턴
    injected = []
    try:
        from diagnose import count_patterns, load_catalog
        cat = load_catalog()
        cb_, ca_ = count_patterns(B, cat, a.genre), count_patterns(A, cat, a.genre)
        for p in cat:
            if p["id"] in cb_ and ca_[p["id"]]["count"] > cb_[p["id"]]["count"]:
                injected.append("%s %s: %d → %d" % (p["id"], p["name"], cb_[p["id"]]["count"], ca_[p["id"]]["count"]))
        info.append("목록에 걸린 표현 합계 %d → %d" % (sum(c["count"] for c in cb_.values()), sum(c["count"] for c in ca_.values())))
    except Exception as e:  # 목록이 없어도 나머지 검문은 한다
        info.append("패턴 비교 건너뜀: %s" % e)
    try:
        from diagnose import lexical_hits, load_lexicon
        lexi = load_lexicon()
        lb_hits, la_hits = lexical_hits(B, lexi, a.genre), lexical_hits(A, lexi, a.genre)
        for e in lexi:
            if e["tier"] == "change" and len(la_hits.get(e["id"], [])) > len(lb_hits.get(e["id"], [])):
                injected.append("어휘 '%s': %d → %d" % (e["headword"], len(lb_hits.get(e["id"], [])), len(la_hits.get(e["id"], []))))
    except Exception as e:
        info.append("어휘 비교 건너뜀: %s" % e)
    if injected:
        warns.append("고치면서 늘어난 표현: " + "; ".join(injected))

    # 8. 지표 전후
    Mb, Ma = measure_blocks(B), measure_blocks(A)

    # 9. 다듬는 방향으로 흘렀는가. AI가 글을 고치면 1인칭, 인과 설명, 담화 표지가 줄고
    #    명사화와 쉼표가 는다 (van Nuenen 2026, KatFish 자료). 두 가지 넘게 그쪽으로 가면 알린다.
    drift = []
    for key, d, name, floor in (("nominal_suffix_100", 1, "'-성, -화' 명사", 0.5), ("commas_per_100_eojeol", 1, "쉼표", 0.5),
                                ("causal_100", -1, "인과 연결 (그래서, 때문에)", 0.3), ("first_person_100", -1, "1인칭", 0.3),
                                ("disc_start_pct", -1, "담화 표지로 여는 문장", 2.0)):
        xb, xa = Mb.get(key, 0.0), Ma.get(key, 0.0)
        moved = (xa - xb) * d
        if moved > floor and moved > 0.2 * max(abs(xb), 1e-9):
            drift.append("%s %.2f → %.2f" % (name, xb, xa))
    if len(drift) >= 2:
        warns.append("다듬는 쪽으로 흘렀음 (AI 글 쪽 방향): " + "; ".join(drift) + ". 원문의 1인칭, 인과 설명, 말버릇을 되살린다")
    # 문장 길이가 더 고르게 됐는가. 시험에서 고친 글의 들쭉날쭉함이 0.41에서 0.36으로 떨어진 적이 있다.
    cvb, cva = Mb.get("sent_len_cv", 0.0), Ma.get("sent_len_cv", 0.0)
    if Mb.get("n_sentences", 0) >= 8 and cva < cvb - 0.03:
        warns.append("문장 길이가 더 고르게 됐음: 들쭉날쭉함 %.2f → %.2f. 문장을 고르게 끊거나 잇지 말고 짧은 문장과 긴 문장을 섞는다" % (cvb, cva))
    keys = (("comma_sentence_pct", "쉼표가 든 문장 비율"), ("sent_len_cv", "문장 길이의 들쭉날쭉함"),
            ("ending_max_run", "같은 끝맺음 연속"), ("starter_conj_pct", "접속 부사로 시작하는 문장 비율"))
    info.append("문장 수 %d → %d, 문단 수 %d → %d" % (Mb["n_sentences"], Ma["n_sentences"], Mb["n_paragraphs"], Ma["n_paragraphs"]))

    print("검문: %s  →  %s" % (a.before, a.after))
    print("결과: %s   (실패 %d, 확인 %d)" % ("실패" if fails else ("확인 필요" if warns else "통과"), len(fails), len(warns)))
    for f in fails:
        print("  [실패] " + f)
    for w in warns:
        print("  [확인] " + w)
    print("\n[수치]")
    for i in info:
        print("  " + i)
    for k, label in keys:
        print("  %s %.2f → %.2f" % (label, Mb[k], Ma[k]))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"fails": fails, "warns": warns, "info": info, "change_rate": rate}, f, ensure_ascii=False, indent=2)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
