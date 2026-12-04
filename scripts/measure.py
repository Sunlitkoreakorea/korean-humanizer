#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""1층 측정: 글 한 편의 쉼표, 문장 길이, 끝맺음, 서식을 숫자로 잰다.

  python measure.py 글.md
  python measure.py 글.md --profile ../profiles/voice_default.json --json out.json

단어가 아니고 문서 전체의 버릇을 본다. 연구에서 사람 글과 AI 글이 갈린 지표
(쉼표가 든 문장 비율, 연결어미 뒤 쉼표, 문장 길이의 고른 정도, 같은 끝맺음 반복)를
형태소 분석기 없이 어절 기준으로 근사한다. 논문 수치와 단위가 달라서 논문 값과
바로 견주면 안 된다. 기준은 --profile 로 준 본인 글의 범위다.

kiwipiepy 가 설치돼 있으면 명사 비율과 조사 다양성도 잰다. 없으면 건너뛴다.
"""
import argparse
import json
import math
import os
import re
import statistics
import sys

from ko_text import (CONJ_ADVERBS, CONNECTIVE_BEFORE_COMMA, HEDGE_MARKERS, NEGATION_MARKERS, OBLIGATION_MARKERS,
                     classify_ending, eojeols, hangul_ratio, read_blocks, split_sentences, strip_md)

EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⭕✅❌]")
NOMSUF = re.compile(r"^[가-힣]{2,}(성|화|적|력|감|심)(이|가|을|를|은|는|의|에|으로|로|과|와|이다|입니다|인|도)?[.,]?$")
CAUSAL = re.compile(r"그래서|왜냐하면|때문에|때문이|니까|라서|해서")
CONCESSIVE = re.compile(r"긴\s?하|기는\s?하|더라도|라도\s|지만")
FIRST_PERSON = re.compile(r"^(?!제도)(나|저|내|제|우리|저희)(는|가|의|를|도|에게|한테|만|와|랑|로서|로|부터|에겐|에게는)?$")
DISCOURSE_STARTERS = ("근데", "그런데", "사실", "솔직히", "그냥", "아무튼", "뭐", "하긴", "그러니까", "아니", "글쎄",
                      "진짜", "정말", "어쩌면", "아마")
BASELINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "baseline.json")
# 사람 글 범위를 벗어나면 AI 쪽으로 본 방향. +1 이면 사람 p90 위, -1 이면 사람 p10 아래가 AI 쪽.
# KatFish 자료에서 학생 글과 AI 글(GPT-4o, Claude)이 같은 방향으로 갈린 지표만 넣는다.
AI_DIRECTION = {
    "essay": {"comma_sentence_pct": 1, "commas_per_100_eojeol": 1, "sent_len_cv": -1, "ending_top_share_pct": 1,
              "ending_max_run": 1, "nominal_suffix_100": 1, "hedge_100": 1, "oblig_100": 1, "pattern_hits_100": 1,
              # Claude 글은 같은 말을 피해서 낱말과 끝맺음이 학생 글보다 다양하다 (학생 p90 초과: 낱말 58~67%, 끝맺음 25~33%)
              "eojeol_mattr": 1, "ending_entropy": 1},
    "formal": {"pattern_hits_100": 1, "nominal_suffix_100": 1},
}
# 사람 글에 더 많은 신호. 글에 없으면 "더할 수 있는 것"으로 알린다 (사실이 있을 때만).
HUMAN_SIDE = {"essay": ["causal_100", "first_person_100", "digits_100", "disc_start_pct"],
              "formal": ["digits_100"]}

# 이름, 설명, 소수 자릿수
METRIC_INFO = [
    ("comma_sentence_pct", "쉼표가 든 문장 비율 (%)", 1),
    ("commas_per_100_eojeol", "어절 100개당 쉼표 수", 2),
    ("comma_after_connective_pct", "쉼표 중 연결어미 뒤에 찍힌 비율 (%)", 1),
    ("comma_after_conj_adverb", "접속 부사 뒤 쉼표 (개)", 0),
    ("sent_len_mean", "문장 길이 평균 (어절)", 1),
    ("sent_len_cv", "문장 길이의 들쭉날쭉함 (표준편차/평균)", 2),
    ("short_sentence_pct", "5어절 이하 문장 비율 (%)", 1),
    ("long_sentence_pct", "25어절 이상 문장 비율 (%)", 1),
    ("ending_top_share_pct", "가장 흔한 구체적 끝맺음의 비율 (%)", 1),
    ("ending_max_run", "같은 구체적 끝맺음이 연속한 최대 횟수", 0),
    ("ending_entropy", "끝맺음 다양성 (엔트로피)", 2),
    ("starter_conj_pct", "접속 부사로 시작하는 문장 비율 (%)", 1),
    ("para_len_mean", "문단 길이 평균 (문장)", 1),
    ("para_len_cv", "문단 길이의 들쭉날쭉함", 2),
    ("jeok_per_100_eojeol", "어절 100개당 '~적' 표현", 2),
    ("eojeol_mattr", "어휘 다양성 (어절 MATTR, 창 50)", 3),
    ("nominal_suffix_100", "어절 100개당 '-성, -화, -적, -력, -감' 명사", 2),
    ("causal_100", "어절 100개당 인과 연결 (그래서, 때문에, 니까)", 2),
    ("first_person_100", "어절 100개당 1인칭 (나, 저, 우리)", 2),
    ("disc_start_pct", "담화 표지로 여는 문장 (근데, 사실, 솔직히) (%)", 1),
    ("concessive_100", "어절 100개당 양보 (지만, 더라도, 긴 하지만)", 2),
    ("digits_100", "어절 100개당 숫자", 2),
    ("hedge_100", "어절 100개당 완곡 표현", 2),
    ("oblig_100", "어절 100개당 당위 표현", 2),
    ("pattern_hits_100", "어절 100개당 2층 패턴 적중", 2),
    ("bold_count", "굵은 글씨 (개)", 0),
    ("emoji_count", "이모지 (개)", 0),
    ("dash_count", "긴 줄표 (개)", 0),
    ("middot_count", "가운뎃점 (개)", 0),
    ("bullet_share_pct", "글머리표 줄 비율 (%)", 1),
    ("heading_per_1000_chars", "1,000자당 소제목 수", 2),
    ("paren_english_count", "한글 뒤 괄호 영어 (개)", 0),
    ("noun_share_pct", "명사 비율 (%)", 1),
    ("predicate_share_pct", "용언 비율 (%)", 1),
    ("josa_entropy", "조사 다양성 (엔트로피)", 2),
    # 2026-12-04 재대조에서 더한 것. 원본 도구가 진단용으로만 둔 지표라 판정하지 않고 보여 주기만 한다.
    ("comma_rel_pos", "쉼표의 문장 안 평균 위치 (0 처음, 1 끝)", 2),
    ("comma_seg_eojeol", "쉼표로 나뉜 토막의 평균 길이 (어절)", 1),
    ("long100_pct", "100자 넘는 문장 비율 (%)", 1),
    ("para_34_pct", "3~4문장짜리 문단 비율 (%)", 1),
    ("connective_100", "어절 100개당 연결어 (또한, 따라서, 즉, 한편, 뿐만 아니라)", 2),
    ("informal_100", "어절 100개당 비격식 표지 (ㅋㅋ, ㅎㅎ, ㅠㅠ, ?!, ...)", 2),
    ("self_voice_100", "어절 100개당 글쓴이 개입 표지 (솔직히, 모르겠지만, 내가 보기에)", 2),
    ("speech_mix_paras", "말의 높낮이가 섞인 문단 수", 0),
    ("pos_bigram_div", "품사 두 개 연쇄의 다양성", 3),
]
# 새 지표의 출처와 원본이 적은 참고값. 계산 방식이 원본과 같다는 보장이 없어 판정에 쓰지 않는다.
METRIC_REF = {
    "comma_rel_pos": "D:2, T:dot-B-02. 원본이 인용한 KatFishNet 값: 사람 0.09, LLM 0.18",
    "comma_seg_eojeol": "N:E-5, T:dot-B-03. 원본 값: 사람 4.35, AI 8.56어절. 8어절 넘으면 긴 절",
    "long100_pct": "N:E-1. AI 글은 긴 문장이 드물고 길이가 고르다",
    "para_34_pct": "N:E-3. 모든 문단이 3~4문장이면 공식처럼 보인다",
    "connective_100": "T:dot-B-08",
    "informal_100": "T:dot-B-09. 사람 쪽 신호. 없는 표지를 새로 넣지 않는다",
    "self_voice_100": "N:DS-4. 사람 쪽 신호. 없는 생각을 지어 넣지 않는다",
    "speech_mix_paras": "N:E-7, K:E-7, T:dot-09A-02. 한 문단 안에서 합니다체, 해요체, 한다체, 해체가 섞임",
    "pos_bigram_div": "D:13. 형태소 분석기가 있을 때만",
}
CONNECTIVES = re.compile(r"(?<![가-힣])(또한|따라서|즉|한편)(?![가-힣])|뿐만\s?아니라")
INFORMAL = re.compile(r"ㅋㅋ|ㅎㅎ|ㅠㅠ|ㅜㅜ|\?!|!\?|\.\.\.|…")
SELF_VOICE = re.compile(r"솔직히|모르겠(지만|는데|다)|(내|제)가\s?보기에|개인적으로|내\s?생각엔")
LEVELS = ("합니다체", "해요체", "한다체", "해체", "하오체")

# 본인 글 기준이 없을 때 쓰는 임시 기준. (지표, 비교, 값, 근거)
PROVISIONAL = {
    "essay": [
        ("comma_sentence_pct", ">", 45.0, "KatFishNet 논설문: 사람 26%, AI 61%. 그 사이 값을 임시 경계로 둠"),
        ("comma_after_conj_adverb", ">", 2, "KatFishNet: AI는 접속 부사 뒤에 쉼표를 넣는 경향"),
        ("ending_max_run", ">=", 3, "공개 도구의 경험 기준: 같은 끝맺음 구문 연속"),
        ("ending_top_share_pct", ">", 30.0, "임시 기준"),
        ("sent_len_cv", "<", 0.20, "Beyond Surface Cues: AI는 문장 길이가 고름. 짧은 글에서는 약한 신호라 경계를 낮게 둠"),
        ("starter_conj_pct", ">", 20.0, "임시 기준"),
    ],
    "formal": [
        ("comma_sentence_pct", ">", 60.0, "KatFishNet 논문 초록: 사람 47%, AI 65%"),
        ("comma_after_conj_adverb", ">", 3, "KatFishNet"),
        ("ending_max_run", ">=", 4, "공개 도구의 경험 기준"),
        ("ending_top_share_pct", ">", 35.0, "임시 기준"),
        ("sent_len_cv", "<", 0.18, "임시 기준. 짧은 글에서는 약한 신호"),
        ("starter_conj_pct", ">", 25.0, "임시 기준"),
    ],
}
GENRE_KIND = {"essay": "essay", "cover-letter": "essay", "speech": "essay", "report": "formal", "paper": "formal"}


def entropy(counts):
    n = sum(counts)
    if n == 0:
        return 0.0
    return -sum(c / n * math.log2(c / n) for c in counts if c)


def cv(xs):
    if len(xs) < 2 or statistics.mean(xs) == 0:
        return 0.0
    return statistics.pstdev(xs) / statistics.mean(xs)


def measure_blocks(blocks):
    prose = [b for b in blocks if b["kind"] == "prose" and hangul_ratio(b["text"]) >= 0.2]
    all_text = "\n".join(b["text"] for b in blocks)
    sents, para_lens = [], []
    for b in prose:
        ss = split_sentences(strip_md(b["text"]))
        ss = [s for s in ss if len(eojeols(s)) >= 2]
        if ss:
            para_lens.append(len(ss))
        sents.extend(ss)
    M = {"n_chars": len(re.sub(r"\s", "", all_text)), "n_chars_with_spaces": len(all_text),
         "n_sentences": len(sents), "n_paragraphs": len(para_lens)}
    words = [w for s in sents for w in eojeols(s)]
    M["n_eojeol"] = len(words)
    n_s = max(1, len(sents))
    n_w = max(1, len(words))

    # 쉼표
    commas = sum(s.count(",") for s in sents)
    M["comma_sentence_pct"] = 100.0 * sum(1 for s in sents if "," in s) / n_s
    M["commas_per_100_eojeol"] = 100.0 * commas / n_w
    after_conn = 0
    for s in sents:
        for m in re.finditer(r"([가-힣]+),", s):
            if CONNECTIVE_BEFORE_COMMA.search(m.group(1)) and m.group(1) not in CONJ_ADVERBS:
                after_conn += 1
    M["comma_after_connective_pct"] = 100.0 * after_conn / commas if commas else 0.0
    M["comma_after_conj_adverb"] = sum(1 for s in sents if re.match(r"^(%s)\s?," % "|".join(CONJ_ADVERBS), s))

    # 문장 길이
    lens = [len(eojeols(s)) for s in sents]
    M["sent_len_mean"] = statistics.mean(lens) if lens else 0.0
    M["sent_len_cv"] = cv(lens)
    M["short_sentence_pct"] = 100.0 * sum(1 for x in lens if x <= 5) / n_s
    M["long_sentence_pct"] = 100.0 * sum(1 for x in lens if x >= 25) / n_s

    # 끝맺음
    classes = [classify_ending(s) for s in sents]
    names = [c[0] for c in classes]
    spec = {}
    for nm, is_spec, _ in classes:
        if is_spec:
            spec[nm] = spec.get(nm, 0) + 1
    top = max(spec.items(), key=lambda kv: kv[1]) if spec else ("", 0)
    M["ending_top_share_pct"] = 100.0 * top[1] / n_s
    M["ending_top_name"] = top[0]
    run = best = 0
    best_name, prev = "", None
    for nm, is_spec, _ in classes:
        if is_spec and nm == prev:
            run += 1
        else:
            run = 1 if is_spec else 0
        prev = nm if is_spec else None
        if run > best:
            best, best_name = run, nm
    M["ending_max_run"] = best
    M["ending_max_run_name"] = best_name if best >= 2 else ""
    dist = {}
    for nm in names:
        dist[nm] = dist.get(nm, 0) + 1
    M["ending_entropy"] = entropy(list(dist.values()))
    M["ending_distribution"] = dict(sorted(dist.items(), key=lambda kv: -kv[1]))
    levels = {}
    for _, _, lv in classes:
        levels[lv] = levels.get(lv, 0) + 1
    M["speech_levels"] = dict(sorted(levels.items(), key=lambda kv: -kv[1]))

    # 문장 첫머리, 문단
    M["starter_conj_pct"] = 100.0 * sum(1 for s in sents if s.startswith(CONJ_ADVERBS)) / n_s
    M["para_len_mean"] = statistics.mean(para_lens) if para_lens else 0.0
    M["para_len_cv"] = cv(para_lens)

    # 낱말 모양
    M["jeok_per_100_eojeol"] = 100.0 * sum(1 for w in words if re.search(r"[가-힣]적(인|으로|이|$)", re.sub(r"[^가-힣]", "", w))) / n_w
    # 어휘 다양성: 어절 50개 창을 한 칸씩 밀며 서로 다른 어절의 비율을 낸 평균 (MATTR).
    # 조사가 붙은 어절 단위라 형태소 기준 값보다 높게 나온다. 같은 사람의 글끼리만 견준다.
    norm = [re.sub(r"[^\w가-힣]", "", w) for w in words]
    norm = [w for w in norm if w]
    win = 50
    if len(norm) >= win:
        ratios = [len(set(norm[i:i + win])) / win for i in range(len(norm) - win + 1)]
        M["eojeol_mattr"] = sum(ratios) / len(ratios)
    elif norm:
        M["eojeol_mattr"] = len(set(norm)) / len(norm)
    else:
        M["eojeol_mattr"] = 0.0
    # 연구와 KatFish 자료에서 사람 글과 AI 글이 갈린 지표 (references/research-basis.md)
    prose_text = " ".join(strip_md(b["text"]) for b in prose)
    clean = [re.sub(r"[.,!?\"'”“’‘()]", "", w) for w in words]
    M["nominal_suffix_100"] = 100.0 * sum(1 for w in words if NOMSUF.match(w)) / n_w
    M["causal_100"] = 100.0 * len(CAUSAL.findall(prose_text)) / n_w
    M["first_person_100"] = 100.0 * sum(1 for w in clean if FIRST_PERSON.match(w)) / n_w
    M["disc_start_pct"] = 100.0 * sum(1 for s in sents if s.startswith(DISCOURSE_STARTERS)) / n_s
    M["concessive_100"] = 100.0 * len(CONCESSIVE.findall(prose_text)) / n_w
    M["digits_100"] = 100.0 * len(re.findall(r"\d+", prose_text)) / n_w
    M["hedge_100"] = 100.0 * len(HEDGE_MARKERS.findall(prose_text)) / n_w
    M["oblig_100"] = 100.0 * len(OBLIGATION_MARKERS.findall(prose_text)) / n_w
    try:
        from diagnose import count_patterns, load_catalog
        cnt = count_patterns([{"kind": "prose", "text": prose_text, "line": 1}], load_catalog(), "essay")
        M["pattern_hits_100"] = 100.0 * sum(c["count"] for c in cnt.values()) / n_w
    except Exception:
        pass
    # 2026-12-04 재대조에서 더한 지표
    pos = []
    segs = []
    for s in sents:
        if "," not in s:
            continue
        L = max(1, len(s))
        pos += [i / L for i, ch in enumerate(s) if ch == ","]
        segs += [len(eojeols(x)) for x in s.split(",") if eojeols(x)]
    M["comma_rel_pos"] = statistics.mean(pos) if pos else 0.0
    M["comma_seg_eojeol"] = statistics.mean(segs) if segs else 0.0
    M["long100_pct"] = 100.0 * sum(1 for s in sents if len(s) > 100) / n_s
    M["para_34_pct"] = 100.0 * sum(1 for n in para_lens if 3 <= n <= 4) / max(1, len(para_lens))
    M["connective_100"] = 100.0 * len(CONNECTIVES.findall(prose_text)) / n_w
    M["informal_100"] = 100.0 * len(INFORMAL.findall(prose_text)) / n_w
    M["self_voice_100"] = 100.0 * len(SELF_VOICE.findall(prose_text)) / n_w
    mixed = []
    for b in prose:
        lv = set()
        for s in split_sentences(strip_md(b["text"])):
            if re.search(r"[\"“”'‘’]", s) or len(eojeols(s)) < 1:
                continue
            x = classify_ending(s)[2]
            if x in LEVELS:
                lv.add(x)
        if len(lv) >= 2:
            mixed.append({"line": b["line"], "levels": sorted(lv)})
    M["speech_mix_paras"] = len(mixed)
    M["speech_mix_detail"] = mixed
    M["hedge_count"] = len(HEDGE_MARKERS.findall(all_text))
    M["obligation_count"] = len(OBLIGATION_MARKERS.findall(all_text))
    M["negation_count"] = len(NEGATION_MARKERS.findall(all_text))

    # 서식
    raw = "\n".join(b["text"] for b in blocks)
    M["bold_count"] = len(re.findall(r"\*\*[^*\n]+\*\*", raw))
    M["emoji_count"] = len(EMOJI.findall(raw))
    M["dash_count"] = len(re.findall(r"—|–|―", raw))
    M["middot_count"] = len(re.findall(r"[·‧・]", raw))
    n_lines = max(1, len(blocks))
    M["bullet_share_pct"] = 100.0 * sum(1 for b in blocks if b["kind"] == "bullet") / n_lines
    M["heading_per_1000_chars"] = 1000.0 * sum(1 for b in blocks if b["kind"] == "heading") / max(1, M["n_chars"])
    M["paren_english_count"] = len(re.findall(r"[가-힣]\s?\([A-Za-z][A-Za-z .\-]{1,40}\)", raw))

    # 형태소 분석기가 있을 때만
    try:
        from kiwipiepy import Kiwi  # type: ignore
        kiwi = Kiwi()
        tags, josa = [], {}
        for s in sents:
            for tok in kiwi.tokenize(s):
                tags.append(tok.tag)
                if tok.tag.startswith("J"):
                    josa[tok.form] = josa.get(tok.form, 0) + 1
        content = [t for t in tags if t[0] in "NVM"]
        if content:
            M["noun_share_pct"] = 100.0 * sum(1 for t in content if t.startswith("N")) / len(content)
            M["predicate_share_pct"] = 100.0 * sum(1 for t in content if t.startswith("V")) / len(content)
            M["josa_entropy"] = entropy(list(josa.values()))
        if len(tags) >= 2:
            bi = list(zip(tags, tags[1:]))
            M["pos_bigram_div"] = len(set(bi)) / len(bi)
        M["tagger"] = "kiwipiepy"
    except Exception:
        M["tagger"] = "없음"
    return M


def judge(M, profile=None, genre="essay"):
    """기준을 벗어난 지표 목록을 만든다. 본인 글 기준이 있으면 그것을, 없으면 임시 기준을 쓴다."""
    flags = []
    if M["n_sentences"] < 8:
        return flags, "문장이 8개 미만이라 지표로 판단하지 않습니다 (짧은 글에서는 값이 크게 흔들림)."
    if profile and profile.get("ranges"):
        for key, rng in profile["ranges"].items():
            if key not in M or not isinstance(M[key], (int, float)):
                continue
            lo, hi = rng["low"], rng["high"]
            if M[key] < lo or M[key] > hi:
                flags.append({"metric": key, "value": M[key], "side": "낮음" if M[key] < lo else "높음",
                              "basis": "본인 글 범위 %.2f~%.2f (샘플 %d편)" % (lo, hi, profile.get("n_samples", 0))})
        return flags, "본인 글 기준으로 판단했습니다."
    kind = GENRE_KIND.get(genre, "essay")
    base = load_baseline()
    if base and kind in base:
        hs = base[kind]["human"]["stats"]
        for key, d in AI_DIRECTION[kind].items():
            x, st = M.get(key), hs.get(key)
            if x is None or st is None:
                continue
            if (d > 0 and x > st["p90"]) or (d < 0 and x < st["p10"]):
                flags.append({"metric": key, "value": x, "side": "높음" if d > 0 else "낮음",
                              "basis": "학생 글의 %d%%가 %.2f %s" % (90, st["p90"] if d > 0 else st["p10"],
                                                                 "이하" if d > 0 else "이상")})
        who = "중고등학생 논설문 %d편" % base[kind]["human"]["n"] if kind == "essay" else "논문 초록 %d편" % base[kind]["human"]["n"]
        note = "본인 글 기준이 없어 사람 글(%s, KatFish)의 범위로 판단했습니다." % who
        if kind == "formal":
            note += " 보고서와 논문은 사람 글과 AI 글이 지표로 잘 갈리지 않아 2층 패턴을 더 믿습니다."
        return flags, note
    for key, op, val, why in PROVISIONAL[kind]:
        x = M.get(key)
        if x is None:
            continue
        hit = (op == ">" and x > val) or (op == ">=" and x >= val) or (op == "<" and x < val)
        if hit:
            flags.append({"metric": key, "value": x, "side": "높음" if op.startswith(">") else "낮음",
                          "basis": "임시 기준 %s %s. %s" % (op, val, why)})
    return flags, "본인 글 기준이 없어 임시 기준으로 판단했습니다. 참고만 하세요."


def load_baseline():
    try:
        with open(BASELINE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def human_side(M, genre="essay"):
    """사람 글에 흔한데 이 글에는 거의 없는 신호. 고칠 거리가 아니고 '사실이 있으면 더할 수 있는 것'이다."""
    kind = GENRE_KIND.get(genre, "essay")
    base = load_baseline()
    if not base or kind not in base or M.get("n_sentences", 0) < 8:
        return []
    hs = base[kind]["human"]["stats"]
    out = []
    for key in HUMAN_SIDE[kind]:
        st, x = hs.get(key), M.get(key)
        if st is None or x is None or st["p50"] <= 0:
            continue
        if x < st["p50"] * 0.5:
            out.append({"metric": key, "value": x, "human_median": st["p50"]})
    return out


def print_report(M, flags, note):
    label = {k: (d, n) for k, d, n in METRIC_INFO}
    flagged = {f["metric"]: f for f in flags}
    print("분량: %s자 (공백 포함 %s자), 문장 %d개, 문단 %d개, 어절 %d개" % (
        format(M["n_chars"], ","), format(M["n_chars_with_spaces"], ","), M["n_sentences"], M["n_paragraphs"], M["n_eojeol"]))
    print(note)
    print("\n[지표]")
    for key, desc, nd in METRIC_INFO:
        if key not in M:
            continue
        mark = ""
        if key in flagged:
            mark = "   <-- %s (%s)" % (flagged[key]["side"], flagged[key]["basis"])
        extra = ""
        if key == "ending_top_share_pct" and M.get("ending_top_name"):
            extra = "  [%s]" % M["ending_top_name"]
        if key == "ending_max_run" and M.get("ending_max_run_name"):
            extra = "  [%s]" % M["ending_max_run_name"]
        if key in METRIC_REF and not mark:
            mark = "   (참고만: %s)" % METRIC_REF[key]
        print("  %-36s %*.*f%s%s" % (desc, 7, nd, M[key], extra, mark))
    print("\n[끝맺음 분포] " + ", ".join("%s %d" % kv for kv in list(M["ending_distribution"].items())[:8]))
    print("[말의 높낮이] " + ", ".join("%s %d" % kv for kv in M["speech_levels"].items()))
    print("[세기 표지] 완곡 %d, 당위 %d, 부정 %d" % (M["hedge_count"], M["obligation_count"], M["negation_count"]))
    if M["tagger"] == "없음":
        print("[참고] 형태소 분석기가 없어 명사 비율과 조사 다양성은 재지 않았습니다.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--genre", default="essay", choices=sorted(GENRE_KIND))
    ap.add_argument("--profile", help="본인 글 기준 파일 (build_profile.py 가 만든 JSON)")
    ap.add_argument("--json", help="결과를 JSON 으로 저장")
    a = ap.parse_args(argv)
    M = measure_blocks(read_blocks(a.file))
    profile = json.load(open(a.profile, encoding="utf-8")) if a.profile else None
    flags, note = judge(M, profile, a.genre)
    print("파일: " + a.file)
    print_report(M, flags, note)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"metrics": M, "flags": flags, "note": note}, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
