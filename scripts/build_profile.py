#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""말투 기록: 글쓴이가 직접 쓴 글 몇 편에서 기준값과 말버릇을 뽑는다.

  python build_profile.py 내글1.md 내글2.docx 내글3.txt --name cover-letter
      → ../profiles/voice_cover-letter.json  (measure.py, diagnose.py 의 --profile 로 쓴다)
      → ../profiles/voice_cover-letter.md    (사람이 읽는 말투 기록)

AI 도움 없이 쓴 글만 넣는다. AI가 다듬은 글을 넣으면 AI 버릇이 "내 말투"로 기록된다.
글 종류마다 따로 만든다 (자기소개서, 보고서, 발표 원고). 3편 이상을 권한다.
"""
import argparse
import datetime
import json
import os
import re
import statistics
import sys

from ko_text import CONJ_ADVERBS, eojeols, hangul_ratio, read_blocks, split_sentences, strip_md
from measure import METRIC_INFO, measure_blocks

HERE = os.path.dirname(os.path.abspath(__file__))
RANGE_KEYS = ["comma_sentence_pct", "commas_per_100_eojeol", "comma_after_connective_pct", "sent_len_mean",
              "sent_len_cv", "short_sentence_pct", "long_sentence_pct", "ending_top_share_pct", "ending_max_run",
              "ending_entropy", "starter_conj_pct", "para_len_mean", "jeok_per_100_eojeol", "eojeol_mattr"]
STOP = set("그리고 그러나 하지만 그래서 또한 따라서 저는 나는 제가 내가 우리는 이 그 저 것 수 등 및 더 가장 매우 "
           "있다 있습니다 했다 했습니다 한다 합니다 된다 됩니다 있는 하는 되는 위해 대한 통해".split())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--name", default="default", help="기록 이름 (글 종류)")
    ap.add_argument("--outdir", default=os.path.join(HERE, "..", "profiles"))
    a = ap.parse_args(argv)

    per_file, openers, tails, vocab, levels = [], {}, {}, {}, {}
    exemplars = []   # 고칠 때 옆에 둘 본인 글 문단 (파일마다 하나, 최대 5개)
    marks = {"!": 0, "?": 0, "…": 0, "(": 0}
    first_person = total_sents = total_chars = 0
    for path in a.files:
        blocks = read_blocks(path)
        M = measure_blocks(blocks)
        if M["n_sentences"] < 5:
            print("건너뜀 (문장 5개 미만): " + path)
            continue
        per_file.append((path, M))
        cands = [strip_md(b["text"]) for b in blocks if b["kind"] == "prose" and hangul_ratio(b["text"]) >= 0.2]
        cands = [c for c in cands if 120 <= len(c) <= 500 and len(split_sentences(c)) >= 3]
        if cands and len(exemplars) < 5:
            exemplars.append({"file": os.path.basename(path), "text": max(cands, key=len)})
        for lv, n in M["speech_levels"].items():
            levels[lv] = levels.get(lv, 0) + n
        for b in blocks:
            if b["kind"] != "prose" or hangul_ratio(b["text"]) < 0.2:
                continue
            text = strip_md(b["text"])
            total_chars += len(re.sub(r"\s", "", text))
            for k in marks:
                marks[k] += text.count(k)
            for s in split_sentences(text):
                ws = eojeols(s)
                if len(ws) < 2:
                    continue
                total_sents += 1
                first = re.sub(r"[^가-힣A-Za-z]", "", ws[0])
                openers[first] = openers.get(first, 0) + 1
                tail = re.sub(r"[^가-힣]", "", ws[-1])[-4:]
                tails[tail] = tails.get(tail, 0) + 1
                if re.search(r"(^|\s)(저는|제가|저의|제|나는|내가|나의|내|우리는|우리가)\s", " " + s):
                    first_person += 1
                for w in ws:
                    w = re.sub(r"[^가-힣]", "", w)
                    if len(w) >= 2 and w not in STOP:
                        vocab[w] = vocab.get(w, 0) + 1
    if not per_file:
        print("쓸 수 있는 글이 없습니다.", file=sys.stderr)
        return 2

    n = len(per_file)
    ranges = {}
    for k in RANGE_KEYS:
        xs = [M[k] for _, M in per_file]
        lo, hi, mean = min(xs), max(xs), statistics.mean(xs)
        # 편수가 적으면 범위를 넉넉히 잡는다. 좁게 잡으면 본인 글도 걸린다.
        margin = 0.25 * (hi - lo) if n >= 3 else 0.0
        floor = 0.30 * abs(mean) if n < 3 else 0.10 * abs(mean)
        margin = max(margin, floor, 0.5 if k == "ending_max_run" else 0.0)
        ranges[k] = {"low": round(max(0.0, lo - margin), 3), "high": round(hi + margin, 3), "mean": round(mean, 3)}

    top = lambda d, k: sorted(d.items(), key=lambda kv: -kv[1])[:k]
    profile = {
        "name": a.name, "created": datetime.date.today().isoformat(), "n_samples": n,
        "files": [os.path.basename(p) for p, _ in per_file], "ranges": ranges,
        "speech_levels": dict(top(levels, 5)),
        "openers": [w for w, c in top(openers, 15) if c >= 2],
        "sentence_tails": [w for w, c in top(tails, 15) if c >= 2],
        "frequent_words": [w for w, c in top(vocab, 40) if c >= 3],
        "first_person_pct": round(100.0 * first_person / max(1, total_sents), 1),
        "per_1000_chars": {k: round(1000.0 * v / max(1, total_chars), 2) for k, v in marks.items()},
        "conj_openers": [w for w, c in top({k: v for k, v in openers.items() if k in CONJ_ADVERBS}, 8)],
        "caution": "편수가 3편 미만이면 범위가 넓다. 참고만 한다." if n < 3 else "",
        "exemplars": exemplars,
    }
    os.makedirs(a.outdir, exist_ok=True)
    jpath = os.path.join(a.outdir, "voice_%s.json" % a.name)
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(profile, f, ensure_ascii=False, indent=2)

    label = {k: d for k, d, _ in METRIC_INFO}
    main_level = max(levels.items(), key=lambda kv: kv[1])[0] if levels else "알 수 없음"
    lines = ["# 말투 기록: %s" % a.name, "",
             "만든 날: %s, 글 %d편 (%s)" % (profile["created"], n, ", ".join(profile["files"])), "",
             "## 한눈에", "",
             "- 말의 높낮이: 주로 %s (%s)" % (main_level, ", ".join("%s %d문장" % kv for kv in profile["speech_levels"].items())),
             "- 문장 길이: 평균 %.1f어절, 들쭉날쭉함 %.2f" % (ranges["sent_len_mean"]["mean"], ranges["sent_len_cv"]["mean"]),
             "- 쉼표가 든 문장: %.0f%%" % ranges["comma_sentence_pct"]["mean"],
             "- 1인칭으로 시작하거나 1인칭이 든 문장: %.0f%%" % profile["first_person_pct"],
             "- 느낌표 %.1f, 물음표 %.1f, 말줄임표 %.1f, 괄호 %.1f (1,000자당)" % tuple(
                 profile["per_1000_chars"][k] for k in ("!", "?", "…", "(")),
             "", "## 자주 쓰는 말", "",
             "- 문장을 여는 말: " + (", ".join(profile["openers"]) or "뚜렷한 것 없음"),
             "- 문장을 닫는 꼴: " + (", ".join(profile["sentence_tails"]) or "뚜렷한 것 없음"),
             "- 자주 나오는 낱말: " + (", ".join(profile["frequent_words"][:25]) or "뚜렷한 것 없음"),
             "", "## 기준 범위", "", "| 지표 | 낮은 쪽 | 평균 | 높은 쪽 |", "|---|---|---|---|"]
    for k in RANGE_KEYS:
        r = ranges[k]
        lines.append("| %s | %.2f | %.2f | %.2f |" % (label.get(k, k), r["low"], r["mean"], r["high"]))
    if exemplars:
        lines += ["", "## 본인 글 예시 (고칠 때 옆에 두고 리듬과 말버릇을 맞춘다)", "",
                  "주제는 따라 하지 않는다. 문장 길이, 끝맺음, 이유를 대는 방식, 문단을 여는 말을 본다.", ""]
        for i, ex in enumerate(exemplars, 1):
            lines += ["### 예시 %d (%s)" % (i, ex["file"]), "", ex["text"], ""]
    lines += ["", "## 쓰는 법", "",
              "- 고칠 때 이 범위 안으로 맞춘다. 범위 밖으로 벗어난 지표만 건드린다.",
              "- 여는 말, 닫는 꼴, 자주 나오는 낱말은 고친 글에서도 살린다. 더 격식 있는 말로 바꾸지 않는다.",
              "- 이 기록에 없는 표현을 새로 넣을 때는 글쓴이가 쓸 법한 말인지 본다."]
    if profile["caution"]:
        lines += ["", "주의: " + profile["caution"]]
    mpath = os.path.join(a.outdir, "voice_%s.md" % a.name)
    with open(mpath, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("글 %d편으로 말투 기록을 만들었습니다." % n)
    print("  " + jpath)
    print("  " + mpath)
    return 0


if __name__ == "__main__":
    sys.exit(main())
