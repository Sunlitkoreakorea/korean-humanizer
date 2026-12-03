#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""번역체와 AI 티 나는 표현을 기계적으로 찾는다.

  python style_check.py 문서.md
  python style_check.py main.tex --json hits.json
  python style_check.py 보고서.docx --fail-on high

읽을 수 있는 형식: .md .txt .tex .docx .hwpx
한국어 줄에는 번역체 규칙을, 영어 줄에는 AI 티와 한국식 영어 규칙을 적용한다.

이 스크립트는 후보를 찾아 줄 뿐이다. 걸린 표현이 모두 틀린 것은 아니고,
비유나 어색한 흐름처럼 스크립트가 못 찾는 문제도 있다. 판단은 읽는 쪽이 한다.

건너뛰는 것: 마크다운 코드 블록, LaTeX 주석과 명령, 수식.
그대로 둘 줄에는 `style-ok` 라고 적어 두면 검사하지 않는다
(마크다운은 <!-- style-ok -->, LaTeX는 % style-ok).
--allow "문구" 를 주면 그 문구가 들어간 걸린 항목은 뺀다 (양식에 인쇄된 문구, 인용문).
"""
import argparse
import json
import os
import re
import sys
import zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HIGH, MID, LOW = "높음", "보통", "낮음"

# (id, 심각도, 정규식, 이름, 고치는 방법)
KO_RULES = [
    ("middot", HIGH, r"[·‧・]", "가운뎃점", "쉼표, 띄어쓰기, '및'으로 바꾼다"),
    ("dash", HIGH, r"—|–|―", "긴 줄표", "쉼표나 마침표로 문장을 나눈다"),
    ("daehan", HIGH, r"에\s?(대한|대해서?|대하여|관한|관해서?|관하여)(?![가-힣])",
     "~에 대한, ~에 대해", "목적어로 바꾼다. '효과에 대한 조사를 했다' → '효과를 조사했다'"),
    ("tonghae", HIGH, r"[을를]\s?(통해서?|통하여|통한)(?![가-힣])",
     "~을 통해", "'~로', '~해서', '~에서'로 바꾼다. '실험을 통해 확인했다' → '실험으로 확인했다'"),
    ("geosida", HIGH, r"것\s?(입니다|이었습니다)", "~것입니다",
     "서술어로 끝낸다. '중요한 것입니다' → '중요합니다'"),
    ("mandeulda", HIGH, r"(하게|하도록|[가-힣]게)\s?만(들었|든다|드는|듭니다|들어\s?(준다|줍니다|주었))",
     "~하게 만들다", "원인을 주어로 둔 사동 번역이면 고친다. '집중하게 만들었다' → '덕분에 집중했다'. "
                   "실제로 무엇을 만든 것이면 그대로 둔다"),
    ("double_passive", HIGH, r"(되어지|되어진|보여지|보여진|쓰여지|쓰여진|불리워|잊혀지|잊혀진|나뉘어지|읽혀지|믿겨지|짜여지|모아지)",
     "이중 피동", "'되어진다' → '된다', '보여진다' → '보인다'"),
    # 강조체: 사실에 글쓴이의 놀람을 얹는 맺음과 부사. 사용자가 2026-12-02에 AI 같다고 지적했다.
    # 예: "설명 없이 한 줄뿐입니다" → "설명 없이 적혀 있습니다"
    ("emphasis_end", HIGH, r"뿐(이다|입니다|이었다|이었습니다|이에요|이었어요|이고|이며|이라서?)(?![가-힣])|에\s?(불과(하다|합니다|했다|했습니다|하며|하고|한)|지나지\s?않)|에\s?그(친다|칩니다|쳤다|쳤습니다|치고|쳐서?)(?![가-힣])|(이|가)\s?전부(다|이다|입니다|였다|였습니다)(?![가-힣])|(그게|그것이|이게)\s?다(이다|입니다|였다|였습니다)?[.!]",
     "강조형 맺음 (~뿐입니다, ~에 불과합니다, ~이 전부입니다)",
     "사실을 그대로 적고 판단은 읽는 사람에게 맡긴다. '설명 없이 한 줄뿐입니다' → '설명 없이 적혀 있습니다', '3%에 불과합니다' → '3%입니다'"),
    ("emphasis_adv", MID, r"(?<![가-힣])(무려|고작|심지어)(?![가-힣])|(?<=[가-힣])조차|(?<![가-힣])그것도\s|(?<![가-힣])단\s(한|하나|두|세|\d)|하나도\s?(없|안|못)|(?<![가-힣])한\s?(번|줄|장|건|푼|마디|명)도\s",
     "강조 부사 (무려, 조차, 심지어, 단 한, 하나도)", "빼고 사실만 적는다. '설명조차 없습니다' → '설명이 없습니다', '무려 1억 원' → '1억 원'"),
    ("geosida2", MID, r"것\s?(이다|이었다)(?![가-힣])", "~것이다",
     "추측이 아니면 서술어로 끝낸다. '필요한 것이다' → '필요하다'"),
    ("isseoseo", MID, r"(?<!집)(?<!학교)(?<!교실)(?<!방)(?<!여기)(?<!거기)(?<!안)(?<!밖)(?<!옆)(?<!위)(?<!아래)(?<!곳)"
                      r"(?<!기숙사)(?<!도서관)(?<!실험실)(?<!현장)에\s?있어서?(?=[\s,])", "~에 있어서",
     "'~에서', '~할 때'로 바꾼다. 실제로 어디에 있다는 뜻이면 그대로 둔다"),
    ("inhae", MID, r"(으로|로)\s?인(해서?|하여|한)(?![가-힣])", "~로 인해", "'~때문에', '~해서'로 바꾼다"),
    ("uihae", MID, r"에\s?의(해서?|하여|한|하면)(?![가-힣])", "~에 의해",
     "행위자를 주어로 세운다. '연구팀에 의해 개발된' → '연구팀이 개발한'"),
    ("have", MID, r"[을를]\s?(가지고|갖고)\s?(있|계)|[을를]\s?(가진다|갖는다|가집니다|갖습니다|가지며|가졌다|가졌습니다)",
     "~을 가지고 있다", "'~이 있다'로 바꾼다. '장점을 가지고 있다' → '장점이 있다'"),
    ("oneof", MID, r"중\s?(의\s?)?하나(이다|입니다|다|로|인|였다|였습니다)?(?![가-힣])", "~중 하나",
     "'가장 ~한 것 중 하나'는 영어식이다. 꼭 필요하지 않으면 뺀다"),
    ("ui_chain", MID, r"[가-힣]+의\s[가-힣]+의\s[가-힣]+의\s", "'의'가 세 번 이어짐", "풀어서 쓴다"),
    ("pronoun", MID, r"(?<![가-힣])(그것은|그것이|그것을|그것의|그들은|그들이|그들의|그녀는|그녀가)", "대명사",
     "가리키는 말을 다시 쓰거나 주어를 뺀다"),
    ("bulguhago", MID, r"에도\s?불구하고", "~에도 불구하고", "'~지만', '~는데도'로 바꾼다"),
    ("ganeung", MID, r"것이\s?가능|가능하게\s?(한다|했다|합니다|했습니다|해\s?준다|해\s?줍니다)", "~하는 것이 가능하다",
     "'~할 수 있다'로 바꾼다"),
    ("pilyoro", MID, r"[을를]\s?필요로\s?(한다|하는|합니다|했다|하며|하고)", "~을 필요로 하다", "'~이 필요하다'로 바꾼다"),
    ("thought_passive", MID, r"(생각|판단|사료)(된다|됩니다|되어진다|되었다|되었습니다)", "생각된다, 판단된다",
     "누가 판단했는지 드러낸다. '~라고 판단된다' → '~라고 봤다', '~다'"),
    ("boda", MID, r"(?<=[\s(])보다\s(더\s)?[가-힣]+(한|은|는|인|게|이)\s", "'보다'로 시작하는 비교",
     "'보다 정확한' → '더 정확한'"),
    ("robuteo", LOW, r"(으로|로)부터", "~로부터", "'~에서', '~에게서'가 자연스러우면 바꾼다"),
    ("suhaeng", LOW, r"[을를]\s?(수행|진행|실시)(하였|했|한다|합니다|하여|해서?|하고)", "~을 수행하다, 진행하다",
     "동사 하나로 줄인다. '분석을 수행했다' → '분석했다'"),
    ("giban", LOW, r"에\s?기반(하여|해서?|한|을\s?둔)|[을를]\s?기반으로\s?(하여|해서?|한)", "~에 기반하여",
     "'~로', '~을 바탕으로'로 바꾼다"),
    ("sikida", LOW, r"[가-힣]{2,}시(킨다|켰다|키는|킵니다|켰습니다|켜서?|키고|키며|킬)", "~시키다",
     "'향상시키다' → '높이다', '감소시키다' → '줄이다'처럼 쉬운 동사가 있으면 바꾼다"),
    ("jeok_jeok", LOW, r"[가-힣]+적\s[가-힣]+적(인|으로)?\s", "'~적'이 이어짐", "하나로 줄이거나 풀어 쓴다"),
    ("sasil", LOW, r"라는\s?(사실|점에서)", "~라는 사실, ~라는 점에서", "'~해서', '~이므로'로 줄일 수 있는지 본다"),
    ("jegong", LOW, r"[을를]\s?제공(한다|합니다|했다|했습니다|하며|하고|하는)", "~을 제공하다",
     "'~을 준다', '~이 생긴다'로 바꿀 수 있는지 본다"),
    ("wichi", LOW, r"에\s?위치(한|하고|해|하여)(\s?있)?", "~에 위치한", "'~에 있는'으로 바꾼다"),
]

_AI_WORDS = (r"delve[sd]?|delving|leverag(e|es|ed|ing)|utiliz(e|es|ed|ing|ation)|groundbreaking|cutting-edge|"
             r"crucial(ly)?|pivotal|paramount|landscape|realm|tapestry|testament|underscor(e|es|ed|ing)|"
             r"showcas(e|es|ed|ing)|foster(s|ed|ing)?|seamless(ly)?|holistic(ally)?|paradigm|myriad|plethora|"
             r"intricate|nuanced|multifaceted|notably|importantly|interestingly|remarkably|ever-evolving|"
             r"rapidly evolving|game-chang\w+|harness(es|ed|ing)?|unlock(s|ed|ing)?|empower(s|ed|ing)?|"
             r"streamlin(e|es|ed|ing)|invaluable|meticulous(ly)?|commendable|noteworthy")

EN_RULES = [
    ("overclaim", HIGH, r"\b(to the best of our knowledge|for the first time|the first (study|work|paper|meta-analysis|review)|"
                        r"undoubtedly|obviously|clearly (shows?|demonstrates?|proves?)|prove[sd]?\b|proof that)",
     "과장하거나 단정하는 표현", "근거가 있는 만큼만 말한다. 'we found no prior ... in the databases searched'"),
    ("konglish_plural", HIGH, r"\b(researches|informations|equipments|evidences|datas|softwares|feedbacks|knowledges|"
                              r"advices|furnitures|staffs|homeworks)\b", "셀 수 없는 명사의 복수형",
     "'studies', 'information', 'equipment', 'evidence'처럼 고친다"),
    ("konglish_prep", HIGH, r"\b(discuss(es|ed)? about|mention(s|ed)? about|explain(s|ed)? about|emphasiz(e|es|ed) on|"
                            r"research(es|ed)? about|consider(s|ed)? about|can be able to|according to me)\b",
     "한국식 영어 전치사", "'discuss X', 'mention X', 'emphasize X'처럼 전치사를 뺀다"),
    ("ai_words", MID, r"\b(%s)\b" % _AI_WORDS, "AI 글에 자주 나오는 단어", "평범한 단어로 바꾸거나 뺀다 ('use', 'important', 'show')"),
    ("filler", MID, r"\b(it is (important|worth|interesting|crucial) to note that|it is worth noting that|"
                    r"it should be noted that|it is well known that|plays? an? (crucial|vital|key|important|pivotal|"
                    r"significant|essential) role|due to the fact that|in today's \w+|in recent years, there has been|"
                    r"a growing body of|serves? as a|stands? as a|shed(s|ding)? light on|pav(e|es|ed|ing) the way)\b",
     "뜻 없이 자리만 차지하는 구", "빼고 바로 내용을 말한다"),
    ("emdash", HIGH, r"—|\s--\s", "em dash", "쉼표, 괄호, 마침표로 바꾼다"),
    ("vague_intens", MID, r"\b(significant(ly)?|robust(ly|ness)?|comprehensive(ly)?|novel|substantial(ly)?|dramatic(ally)?|"
                          r"extensive(ly)?|vast(ly)?)\b", "크기를 부풀리는 단어",
     "'significant'는 통계적 유의성을 말할 때만 쓴다. 나머지는 숫자로 바꾸거나 뺀다"),
    ("and_so_on", MID, r"\b(and so on|and so forth|a lot of|lots of|many kinds of|nowadays|these days|more and more|"
                       r"in case of|by using)\b", "한국어를 옮긴 듯한 구",
     "'such as A and B', 'many', 'recently', 'for', 'using'으로 바꾼다"),
    ("in_order_to", LOW, r"\b(in order to|in terms of|with respect to|with regard to|the fact that|as a matter of fact|"
                         r"a (wide|broad|large) (range|variety|number) of)\b", "길게 늘인 구",
     "'to', 'for', 'about', 'many'로 줄인다"),
    ("not_only", LOW, r"\bnot only\b[^.]{0,80}\bbut also\b", "not only A but also B", "'A and B'로 충분한지 본다"),
    ("passive_conduct", LOW, r"\b(was|were|is|are|been) (conducted|performed|carried out|done|made|implemented)\b",
     "수동태로 '했다'를 말함", "주어를 세운다. 'An analysis was conducted' → 'We analyzed'"),
    ("starter", LOW, r"(?:^|(?<=[.!?]\s))(Moreover|Furthermore|Additionally|In addition|Consequently|Hence|Overall|"
                     r"In conclusion|In summary|To summarize|Indeed|Notably),", "문장 첫머리 접속 부사",
     "앞 문장과 내용으로 이어지면 뺀다. 한 문서에 여러 번 나오면 AI 티가 난다"),
    ("etc", LOW, r"\betc\.", "etc.", "구체적으로 적거나 'such as'로 바꾼다"),
]

KO_LONG, EN_LONG = 110, 40  # 문장 길이 기준: 한국어 글자 수, 영어 단어 수

# '~게 만들다'가 물건을 그렇게 만들었다는 뜻일 때가 많은 부사. 이 말 뒤의 '만들다'는 걸지 않는다.
MAKE_ADVERBS = ("쉽게", "크게", "작게", "싸게", "빠르게", "새롭게", "다르게", "가볍게", "무겁게", "얇게", "두껍게",
                "길게", "짧게", "넓게", "좁게", "높게", "낮게", "단단하게", "튼튼하게", "간단하게", "똑같게",
                "둥글게", "평평하게", "매끄럽게", "함께", "이렇게", "그렇게", "어떻게")


def read_lines(path):
    """문서에서 (줄 번호, 원문, 검사할 글) 목록을 만든다."""
    ext = os.path.splitext(path)[1].lower()
    out = []
    if ext == ".docx":
        import docx
        d = docx.Document(path)
        paras = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                for c in row.cells:
                    paras.append(c.text)
        for i, t in enumerate(paras, 1):
            out.append((i, t, t))
        return out, "문단"
    if ext == ".hwpx":
        i = 0
        with zipfile.ZipFile(path) as z:
            for name in sorted(n for n in z.namelist() if re.search(r"Contents/section\d+\.xml$", n)):
                xml = z.read(name).decode("utf-8", "replace")
                for para in re.findall(r"<hp:p[ >].*?</hp:p>", xml, re.S):
                    t = "".join(re.findall(r"<hp:t[^>]*>(.*?)</hp:t>", para, re.S))
                    t = re.sub(r"<[^>]+>", "", t)
                    for a, b in (("&lt;", "<"), ("&gt;", ">"), ("&amp;", "&"), ("&quot;", '"'), ("&apos;", "'")):
                        t = t.replace(a, b)
                    i += 1
                    out.append((i, t, t))
        return out, "문단"
    if ext == ".hwp":
        raise SystemExit("HWP 원본은 읽지 못합니다. 한글에서 HWPX나 텍스트로 저장한 뒤 다시 돌리세요.")
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        raw = f.read().splitlines()
    in_code = False
    skip_env = 0
    for i, line in enumerate(raw, 1):
        text = line
        if ext == ".tex":
            if re.search(r"\\begin\{(tabular|equation|align|verbatim|lstlisting|thebibliography)", line):
                skip_env += 1
            if skip_env:
                text = ""
            if re.search(r"\\end\{(tabular|equation|align|verbatim|lstlisting|thebibliography)", line):
                skip_env = max(0, skip_env - 1)
            text = re.sub(r"(?<!\\)%.*", "", text)
            text = re.sub(r"\$[^$]*\$", " X ", text)
            text = re.sub(r"\\(cite|ref|eqref|label|input|includegraphics|bibliography|bibliographystyle|usepackage|"
                          r"documentclass|begin|end|url)\*?(\[[^\]]*\])*\{[^}]*\}", " ", text)
            text = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", text)
            text = re.sub(r"\\.", " ", text)
            text = text.replace("{", " ").replace("}", " ").replace("~", " ").replace("--", "-")
            text = re.sub(r"<<.*?>>", " ", text)
        else:
            if line.strip().startswith("```"):
                in_code = not in_code
                text = ""
            elif in_code:
                text = ""
            else:
                text = re.sub(r"`[^`]*`", " ", text)                    # 인라인 코드
                text = re.sub(r"\]\([^)]*\)", "]", text)                # 링크 주소
                text = re.sub(r"https?://\S+", " ", text)
        out.append((i, line, text))
    return out, "행"


def hangul_ratio(s):
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if "가" <= c <= "힣") / len(letters)


def snippet(text, start, end, width=28):
    a, b = max(0, start - width), min(len(text), end + width)
    s = text[a:start] + "【" + text[start:end] + "】" + text[end:b]
    return ("…" if a > 0 else "") + " ".join(s.split()) + ("…" if b < len(text) else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--max-per-rule", type=int, default=8, help="규칙마다 보여 줄 최대 건수")
    ap.add_argument("--allow", action="append", default=[], help="이 문구가 들어간 항목은 뺀다 (여러 번 가능)")
    ap.add_argument("--only", choices=["ko", "en"], help="한 언어 규칙만 적용")
    ap.add_argument("--json", help="결과를 JSON 파일로도 저장")
    ap.add_argument("--fail-on", choices=["high", "mid"], help="해당 심각도 이상이 남으면 종료 코드 1")
    a = ap.parse_args(argv)

    lines, unit = read_lines(a.file)
    hits = []
    ko_chars = en_words = ko_sent = en_sent = 0
    starters = {}
    for no, raw, text in lines:
        if "style-ok" in raw or not text.strip():
            continue
        is_ko = hangul_ratio(text) >= 0.2
        lang = "ko" if is_ko else "en"
        if a.only and a.only != lang:
            continue
        if is_ko:
            ko_chars += len(re.sub(r"\s", "", text))
        else:
            if len(re.findall(r"[A-Za-z]{2,}", text)) < 3:
                continue
            en_words += len(re.findall(r"[A-Za-z][A-Za-z'\-]*", text))
        for rid, sev, pat, name, fix in (KO_RULES if is_ko else EN_RULES):
            flags = 0 if is_ko else re.I
            if rid == "starter":
                flags = 0
            for m in re.finditer(pat, text, flags):
                snip = snippet(text, m.start(), m.end())
                if any(al in text for al in a.allow):
                    continue
                if rid == "mandeulda":
                    before = text[:m.start()] + m.group(1)
                    if before.endswith(MAKE_ADVERBS):
                        continue
                # '"~에 대해"'처럼 물결표를 붙여 표현 자체를 예로 든 것은 쓴 것이 아니라서 건너뛴다
                if is_ko and "~" in text[max(0, m.start() - 3):m.start() + 1]:
                    continue
                hits.append({"rule": rid, "sev": sev, "name": name, "fix": fix, "line": no, "lang": lang,
                             "match": m.group(0).strip(), "text": snip})
        # 문장 길이
        for sent in re.split(r"(?<=[.!?。])\s+|(?<=다\.)\s*", text):
            sent = sent.strip()
            if not sent:
                continue
            if is_ko:
                ko_sent += 1
                n = len(re.sub(r"\s", "", sent))
                if n > KO_LONG and not sent.startswith("|"):
                    hits.append({"rule": "long_ko", "sev": LOW, "name": "긴 문장 (%d자 넘음)" % KO_LONG,
                                 "fix": "둘로 나눈다. 한 문장에 내용 하나", "line": no, "lang": "ko",
                                 "match": "%d자" % n, "text": sent[:60] + "…"})
            else:
                en_sent += 1
                n = len(re.findall(r"[A-Za-z][A-Za-z'\-]*", sent))
                if n > EN_LONG:
                    hits.append({"rule": "long_en", "sev": LOW, "name": "긴 문장 (%d단어 넘음)" % EN_LONG,
                                 "fix": "둘로 나눈다", "line": no, "lang": "en", "match": "%d단어" % n,
                                 "text": sent[:70] + "…"})
        if is_ko:
            for m in re.finditer(r"(?:^|(?<=[.!?]\s))(또한|그리고|따라서|그러므로|하지만|그러나|더불어|뿐만 아니라)[\s,]", text):
                starters[m.group(1)] = starters.get(m.group(1), 0) + 1

    # 접속사가 문장의 20%를 넘게 문장을 열면 알린다
    n_start = sum(starters.values())
    if ko_sent >= 10 and n_start / ko_sent > 0.2:
        hits.append({"rule": "starters_ko", "sev": LOW, "name": "접속사로 시작하는 문장이 많음",
                     "fix": "내용으로 이어지는 곳은 접속사를 뺀다", "line": 0, "lang": "ko",
                     "match": ", ".join("%s %d회" % kv for kv in sorted(starters.items(), key=lambda kv: -kv[1])),
                     "text": "문장 %d개 중 %d개" % (ko_sent, n_start)})

    count = {HIGH: 0, MID: 0, LOW: 0}
    for h in hits:
        count[h["sev"]] += 1
    print("파일: %s" % a.file)
    print("분량: 한국어 %s자 (문장 %d개), 영어 %s단어 (문장 %d개)" % (format(ko_chars, ","), ko_sent, format(en_words, ","), en_sent))
    print("걸린 표현: 높음 %d건, 보통 %d건, 낮음 %d건" % (count[HIGH], count[MID], count[LOW]))
    if ko_chars:
        ko_high = sum(1 for h in hits if h["sev"] == HIGH and h["lang"] == "ko")
        print("한국어 1,000자당 높음 %.1f건" % (1000.0 * ko_high / ko_chars))
    if not hits:
        print("걸린 표현이 없습니다. 비유, 어색한 흐름, 내용 문제는 직접 읽어서 확인하세요.")
    order = {HIGH: 0, MID: 1, LOW: 2}
    groups = {}
    for h in hits:
        groups.setdefault((order[h["sev"]], h["rule"]), []).append(h)
    for (_, rid), hs in sorted(groups.items(), key=lambda kv: (kv[0][0], -len(kv[1]))):
        print("\n[%s] %s  (%d건)\n  고치는 방법: %s" % (hs[0]["sev"], hs[0]["name"], len(hs), hs[0]["fix"]))
        for h in hs[:a.max_per_rule]:
            where = "전체" if h["line"] == 0 else "%d%s" % (h["line"], unit)
            print("  %s: %s" % (where, h["text"]))
        if len(hs) > a.max_per_rule:
            print("  ... 외 %d건 (--max-per-rule 로 더 볼 수 있음)" % (len(hs) - a.max_per_rule))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"file": a.file, "counts": {"high": count[HIGH], "mid": count[MID], "low": count[LOW]},
                       "ko_chars": ko_chars, "en_words": en_words, "hits": hits}, f, ensure_ascii=False, indent=2)
    if a.fail_on == "high" and count[HIGH]:
        return 1
    if a.fail_on == "mid" and (count[HIGH] or count[MID]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
