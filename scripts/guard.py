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
                     어절의 50% 넘게 바뀜, 분량 기준을 벗어남, 긴 줄표가 남음 (인용 안은 제외)
  확인               완곡, 당위, 부정 표현의 개수가 달라짐, 어절의 30% 넘게 바뀜,
                     영문 표기가 새로 생김, 고치면서 새로 생긴 패턴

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
