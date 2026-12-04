#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""진단서: 글 한 편을 네 층으로 본다.

  python diagnose.py 글.md --genre cover-letter
  python diagnose.py 글.md --profile ../profiles/voice_default.json --json diag.json

1층 측정   문서 전체의 버릇 (쉼표, 문장 길이, 끝맺음). measure.py
2층 패턴   AI 글에 몰려 나오는 표현. references/patterns.json
3층 문체   글쓴이가 직접 정한 규칙. doc-review-cycle 의 style_check.py 에서 가져온다
4층 내용   구체적인 사실이 없는 문단. 고치지 않고 질문 후보로만 낸다

이 스크립트는 후보를 찾아 줄 뿐이다. 한 가지 신호로 "AI가 썼다"고 판단하지 않는다.
"""
import argparse
import importlib.util
import json
import os
import re
import sys

from ko_text import hangul_ratio, read_blocks, split_sentences, strip_md
from measure import GENRE_KIND, METRIC_INFO, human_side, judge, measure_blocks, print_report

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(HERE, "..", "references", "patterns.json")
# 3층 규칙: 같은 컴퓨터에 doc-review-cycle 스킬이 있으면 그 최신 규칙을, 없으면 함께 넣은 사본(scripts/style_check.py)을 쓴다
_SIBLING = os.path.join(HERE, "..", "..", "doc-review-cycle", "scripts", "style_check.py")
STYLE_CHECK = _SIBLING if os.path.exists(_SIBLING) else os.path.join(HERE, "style_check.py")
SEV_ORDER = {"S1": 0, "S2": 1, "S3": 2}

ABSTRACT = re.compile(r"중요성|의미 있|가치|성장|역량|노력|도전|열정|소통|협업|책임감|끈기|계기|밑거름|발판|원동력|"
                      r"깨달|배웠|배울 수|느꼈|느낄 수|자세|태도|마음가짐|경험을 통해|시간이었|되었습니다")
ANCHOR = re.compile(r"\d|[\"“‘「『]|[A-Za-z]{2,}|(대학교|고등학교|중학교|연구소|연구실|대회|학회|센터|교수|선생님|박사|"
                    r"동아리|학년|학기|[가-힣]{2,}(시|군|구|동)\s)")


def load_catalog(path=CATALOG):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        cat = json.load(f)
    for p in cat:
        p["_re"] = re.compile(p["regex"], re.M)
    return cat


LEXICON = os.path.join(HERE, "..", "references", "lexicon.json")
LEX_GENRE = {"report": "report", "paper": "paper"}          # 나머지 글 종류는 general


WEAK_SAME = 3        # 약한 낱말: 같은 낱말이 문서에 이만큼 나오면 알린다. 알리기만 하고 작업량은 바꾸지 않는다


def load_lexicon(path=LEXICON):
    """2층 어휘 목록. change = 바꿈 우선, conditional = 조건부(두 번 이상), weak = 약함(같은 낱말 세 번 이상일 때 알리기만).
    im-not-ai lexicon(MIT)에 2026-12-04 재대조에서 다른 세 도구와 im-not-ai 패턴 목록의 낱말을 더했다 (W- 번호)."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        entries = json.load(f)["entries"]
    for e in entries:
        e["_re"] = re.compile(e["regex"])
        e["_ex"] = re.compile(e["exclude"]) if e.get("exclude") else None
    return entries


def lexical_hits(blocks, lexicon, genre="essay"):
    """낱말마다 걸린 곳 목록. 제외 정규식이 앞뒤 12자 안에서 맞으면, 또는 큰따옴표 안이면 뺀다."""
    g = LEX_GENRE.get(genre, "general")
    res = {}
    for e in lexicon:
        if g in e.get("skip_genres", []):
            continue
        hits = []
        for b in prose_paragraphs(blocks):
            text = strip_md(b["text"])
            for m in e["_re"].finditer(text):
                if e["_ex"] and e["_ex"].search(text[max(0, m.start() - 12):m.end() + 12]):
                    continue
                if text[:m.start()].count('"') % 2 == 1 or text[:m.start()].count("“") > text[:m.start()].count("”"):
                    continue
                a0, z = max(0, m.start() - 18), min(len(text), m.end() + 18)
                hits.append({"line": b["line"], "text": text[a0:m.start()] + "【" + m.group(0) + "】" + text[m.end():z]})
        if hits:
            res[e["id"]] = hits
    return res


def weak_flags(lex, lexicon):
    """약한 낱말 가운데 알릴 것: 같은 낱말이 문서에 WEAK_SAME 번 이상 나온 것.
    약한 낱말은 원본 도구 하나만 꼽은 것이라 한두 번은 알리지 않고, 알려도 작업량(route)을 바꾸지 않는다."""
    weak = [e for e in lexicon if e["tier"] == "weak" and e["id"] in lex]
    return [e for e in weak if len(lex[e["id"]]) >= WEAK_SAME]


def load_user_rules():
    """3층: 글쓴이가 정한 문체 규칙. 높음 단계만 가져온다."""
    if not os.path.exists(STYLE_CHECK):
        return []
    spec = importlib.util.spec_from_file_location("style_check", STYLE_CHECK)
    mod = importlib.util.module_from_spec(spec)
    saved = sys.stdout
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.stdout = saved
    rules = []
    for rid, sev, pat, name, fix in mod.KO_RULES:
        if sev == mod.HIGH:
            rules.append({"id": "U-" + rid, "name": name, "fix": fix, "_re": re.compile(pat),
                          "_skip_after": getattr(mod, "MAKE_ADVERBS", ()) if rid == "mandeulda" else ()})
    return rules


def prose_paragraphs(blocks):
    out = []
    for b in blocks:
        if b["kind"] in ("prose", "bullet") and hangul_ratio(b["text"]) >= 0.2:
            out.append(b)
    return out


def count_patterns(blocks, catalog, genre="essay"):
    """패턴마다 문서 전체 횟수와 문단별 최대 횟수, 걸린 곳을 돌려준다."""
    paras = prose_paragraphs(blocks)
    raw_all = "\n".join(b["text"] for b in blocks)
    res = {}
    for p in catalog:
        if genre in p.get("exempt", []):
            continue
        hits, per_para = [], []
        if p.get("scope") == "raw":           # 서식처럼 원문 전체에서 세는 것
            for m in p["_re"].finditer(raw_all):
                hits.append({"line": 0, "text": raw_all[max(0, m.start() - 20):m.end() + 20].replace("\n", " ")})
            per_para = [len(hits)]
        else:
            for b in paras:
                text = strip_md(b["text"]) if p.get("scope") != "markup" else b["text"]
                n = 0
                for m in p["_re"].finditer(text):
                    if "~" in text[max(0, m.start() - 3):m.start() + 1]:   # '"~에 대해"'처럼 예로 든 표현
                        continue
                    n += 1
                    a, z = max(0, m.start() - 22), min(len(text), m.end() + 22)
                    hits.append({"line": b["line"], "text": text[a:m.start()] + "【" + m.group(0) + "】" + text[m.end():z]})
                per_para.append(n)
        res[p["id"]] = {"count": len(hits), "max_para": max(per_para) if per_para else 0, "hits": hits}
    return res


def decide(p, c):
    """패턴 하나의 처리: 고침 / 몰림 / 참고 / 서식 / 질문 / 없음."""
    n, mp = c["count"], c["max_para"]
    if n == 0:
        return "없음"
    act = p.get("action", "density")
    if act == "fix":
        return "고침"
    if act == "format":
        return "서식" if n >= p.get("min_doc", 1) else "참고"
    if act == "ask":
        return "질문"
    crowded = (p.get("min_doc") and n >= p["min_doc"]) or (p.get("min_para") and mp >= p["min_para"])
    if act == "keep":
        return "몰림" if crowded else "없음"
    return "몰림" if crowded else "참고"


def content_candidates(blocks, genre):
    """4층: 추상어만 있고 구체적인 사실이 없는 문단."""
    if GENRE_KIND.get(genre) != "essay":
        return []
    out = []
    for b in blocks:
        if b["kind"] != "prose" or hangul_ratio(b["text"]) < 0.2:
            continue
        sents = split_sentences(strip_md(b["text"]))
        if len(sents) < 2:
            continue
        abstract = len(ABSTRACT.findall(b["text"]))
        anchors = len(ANCHOR.findall(b["text"]))
        if abstract >= 2 and anchors == 0:
            out.append({"line": b["line"], "abstract": abstract, "text": b["text"][:70]})
    return out


def route(n_fix, n_crowded, n_flags, n_user):
    total = n_fix + n_crowded + n_user
    if total == 0 and n_flags == 0:
        return "고칠 것 없음"
    if total <= 3 and n_flags <= 1:
        return "가볍게 (걸린 문장만)"
    if total <= 12:
        return "보통 (문단 단위)"
    return "많이 (문단을 다시 쓰고 질문 먼저)"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--genre", default="essay", choices=sorted(GENRE_KIND))
    ap.add_argument("--profile", help="본인 글 기준 파일")
    ap.add_argument("--json", help="결과를 JSON 으로 저장")
    ap.add_argument("--max-hits", type=int, default=6, help="패턴마다 보여 줄 최대 건수 (0 이면 모두)")
    a = ap.parse_args(argv)

    blocks = read_blocks(a.file)
    catalog = load_catalog()
    M = measure_blocks(blocks)
    profile = json.load(open(a.profile, encoding="utf-8")) if a.profile else None
    flags, note = judge(M, profile, a.genre)

    print("파일: %s   글 종류: %s" % (a.file, a.genre))
    print("=" * 60)
    print("1층 측정")
    print_report(M, flags, note)

    hs = human_side(M, a.genre)
    if hs:
        label = {k: d for k, d, _ in METRIC_INFO}
        print("\n[사람 글에 흔한데 이 글에 거의 없는 것]  고칠 거리가 아니고, 사실이 있으면 더할 수 있는 것")
        for h in hs:
            print("  %s: %.2f (학생 글 중앙값 %.2f)" % (label.get(h["metric"], h["metric"]), h["value"], h["human_median"]))
        print("  → 원문에 이미 있는 이유는 '그래서', '때문에'로 드러내고, 글쓴이의 판단은 '저는'으로 세운다. 없는 사실은 묻는다.")

    over = [f["metric"] for f in flags if f["metric"] in ("eojeol_mattr", "ending_entropy") and f["side"] == "높음"]
    if over:
        print("\n[같은 말을 너무 피함]  " + ", ".join({"eojeol_mattr": "낱말 다양성", "ending_entropy": "끝맺음 다양성"}[m] for m in over)
              + "이 학생 글 범위보다 높다")
        print("  → 같은 대상을 매번 다른 말로 바꿔 부르지 말고 처음 쓴 낱말을 다시 쓴다. 끝맺음도 일부러 바꾸지 않는다.")
        print("    '같은 끝맺음 반복'을 고치라는 항목이 함께 나와도, 이 글에서는 세 번 넘게 연달아 나올 때만 고친다.")

    if M.get("speech_mix_paras"):
        print("\n[말의 높낮이가 섞인 문단]  " + ", ".join("%s행(%s)" % (d["line"], ", ".join(d["levels"])) for d in M["speech_mix_detail"]))
        print("  → 글 전체에서 가장 많이 쓴 말투 하나로 맞춘다. 따옴표 안의 말은 둔다. 일부러 섞지 않는다 (N:E-7, T:dot-09A-02).")

    counts = count_patterns(blocks, catalog, a.genre)
    by = {"고침": [], "몰림": [], "서식": [], "질문": [], "참고": []}
    for p in catalog:
        if p["id"] not in counts:
            continue
        d = decide(p, counts[p["id"]])
        if d != "없음":
            by[d].append(p)
    print("\n" + "=" * 60)
    print("2층 패턴  (목록 %d개 중 걸린 것)" % len(catalog))
    if not catalog:
        print("  references/patterns.json 이 없습니다.")
    for label, title in (("고침", "바로 고칠 것"), ("몰림", "몰려 있어서 고칠 것"), ("서식", "서식만 정리할 것"),
                         ("질문", "글쓴이에게 물을 것"), ("참고", "한두 번이라 그대로 둬도 되는 것")):
        ps = sorted(by[label], key=lambda p: (SEV_ORDER.get(p.get("sev"), 3), -counts[p["id"]]["count"]))
        if not ps:
            continue
        print("\n[%s] %d종" % (title, len(ps)))
        for p in ps:
            c = counts[p["id"]]
            if label == "참고":
                print("  %s %s: %d회" % (p["id"], p["name"], c["count"]))
                continue
            print("  %s (%s) %s: %d회, 한 문단 최대 %d회" % (p["id"], p.get("sev", ""), p["name"], c["count"], c["max_para"]))
            print("     고치는 방법: %s" % p.get("fix", ""))
            if p.get("inject"):
                print("     주의: %s" % p["inject"])
            shown = c["hits"] if a.max_hits <= 0 else c["hits"][:a.max_hits]
            for h in shown:
                print("     %s행: …%s…" % (h["line"] or "-", " ".join(h["text"].split())))
            if len(shown) < len(c["hits"]):
                print("     외 %d곳. 보여 준 곳만이 아니라 전부 같은 방향으로 고친다 (--max-hits 0 이면 모두 보임)" % (len(c["hits"]) - len(shown)))

    # Claude 버릇 묶음: 네 가지 중 몇 가지가 기준을 넘었는가 (학생 글 1%, Claude 글 67%가 2개 이상)
    fam = [p for p in catalog if p["group"].startswith("L ") and p["id"] in counts
           and counts[p["id"]]["count"] >= max(1, p.get("min_doc") or 1)]
    if fam:
        print("\n[Claude 버릇 묶음] %d/4 (%s)" % (len(fam), ", ".join(p["name"] for p in fam)))
        if len(fam) >= 2:
            print("  두 가지 이상이 함께 나왔다. 같은 과제의 학생 글은 1%, Claude 글은 67%가 이렇다. L 묶음부터 고친다.")

    lexicon = load_lexicon()
    lex = lexical_hits(blocks, lexicon, a.genre)
    g = LEX_GENRE.get(a.genre, "general")
    lex_change = [e for e in lexicon if e["id"] in lex and e["tier"] == "change"]
    lex_cond = [e for e in lexicon if e["id"] in lex and e["tier"] == "conditional" and len(lex[e["id"]]) >= 2]
    weak_same = weak_flags(lex, lexicon)
    print("\n" + "=" * 60)
    print("2층 어휘  (어휘 목록 %d개 중 걸린 것. 일괄로 바꾸지 말고 '둘 때'에 해당하면 둔다)" % len(lexicon))
    if not lex_change and not lex_cond and not weak_same:
        print("  걸린 것 없음")
    for e in lex_change:
        print("  [바꿈 우선] %s: %d회" % (e["headword"], len(lex[e["id"]])))
        print("     바꿀 때: %s" % e["change_when"].get(g, e["change_when"].get("general", "")))
        print("     둘 때: %s" % e["keep_when"].get(g, e["keep_when"].get("general", "")))
        if e["how"].get(g) or e["how"].get("general"):
            print("     방법: %s" % e["how"].get(g, e["how"].get("general", "")))
        for h in lex[e["id"]][:a.max_hits]:
            print("     %s행: …%s…" % (h["line"], " ".join(h["text"].split())))
    if lex_cond:
        print("  [조건부, 두 번 이상] " + ", ".join("%s %d회" % (e["headword"], len(lex[e["id"]])) for e in lex_cond))
    if weak_same:
        print("  [약함, 같은 낱말 %d번 이상] " % WEAK_SAME + ", ".join("%s %d회" % (e["headword"], len(lex[e["id"]])) for e in weak_same))
    if weak_same:
        print("     약한 낱말은 한 도구만 꼽은 것이라 하나씩은 고치지 않는다. 세 번 넘게 쓴 것만 '둘 때'에 해당하는지 보고 줄인다.")
        print("     약한 낱말은 작업량 판단에 넣지 않는다.")

    user = load_user_rules()
    user_hits = []
    for b in prose_paragraphs(blocks):
        if "style-ok" in b["text"]:
            continue
        text = strip_md(b["text"])
        for r in user:
            for m in r["_re"].finditer(text):
                if r["_skip_after"] and (text[:m.start()] + m.group(1)).endswith(r["_skip_after"]):
                    continue
                if "~" in text[max(0, m.start() - 3):m.start() + 1]:
                    continue
                a0, z = max(0, m.start() - 20), min(len(text), m.end() + 20)
                user_hits.append({"id": r["id"], "name": r["name"], "fix": r["fix"], "line": b["line"],
                                  "text": text[a0:m.start()] + "【" + m.group(0) + "】" + text[m.end():z]})
    print("\n" + "=" * 60)
    print("3층 문체 규칙  (글쓴이가 정한 것, 나오면 고침)")
    if not user:
        print("  doc-review-cycle 의 style_check.py 를 찾지 못해 건너뜁니다.")
    elif not user_hits:
        print("  걸린 것 없음")
    else:
        seen = {}
        for h in user_hits:
            seen.setdefault(h["name"], []).append(h)
        for name, hs in sorted(seen.items(), key=lambda kv: -len(kv[1])):
            print("  %s: %d회   %s" % (name, len(hs), hs[0]["fix"]))
            for h in hs[:a.max_hits]:
                print("     %s행: …%s…" % (h["line"], " ".join(h["text"].split())))

    cands = content_candidates(blocks, a.genre)
    print("\n" + "=" * 60)
    print("4층 내용  (고치지 않고 묻는다)")
    if GENRE_KIND.get(a.genre) != "essay":
        print("  이 글 종류에서는 보지 않습니다.")
    elif not cands:
        print("  추상어만 있는 문단은 찾지 못했습니다. 그래도 직접 읽어 확인하세요.")
    else:
        for c in cands:
            print("  %s행: 추상 표현 %d개, 숫자나 고유명사나 인용 없음: %s…" % (c["line"], c["abstract"], c["text"]))
        print("  → 이 문단에서 실제로 무슨 일이 있었는지 글쓴이에게 묻는다.")

    hint = route(len(by["고침"]), len(by["몰림"]) + len(lex_change), len(flags),
                 len({h["name"] for h in user_hits}))
    print("\n" + "=" * 60)
    print("권하는 작업량: " + hint)
    if a.json:
        out = {"file": a.file, "genre": a.genre, "metrics": M, "flags": flags, "note": note, "route": hint,
               "patterns": [{"id": p["id"], "name": p["name"], "sev": p.get("sev"), "decision": decide(p, counts[p["id"]]),
                             "count": counts[p["id"]]["count"], "max_para": counts[p["id"]]["max_para"]}
                            for p in catalog if p["id"] in counts and counts[p["id"]]["count"]],
               "user_rules": [{k: h[k] for k in ("id", "name", "line", "text")} for h in user_hits],
               "lexicon": [{"id": e["id"], "headword": e["headword"], "tier": e["tier"], "count": len(lex[e["id"]])}
                           for e in lexicon if e["id"] in lex],
               "weak_flagged": [e["id"] for e in weak_same],
               "content_candidates": cands}
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
