# -*- coding: utf-8 -*-
"""공통 도구: 문서 읽기, 문단과 문장 나누기, 끝맺음 분류.

형태소 분석기 없이 돌아가도록 만들었다. 그래서 값은 어절과 겉모양 기준의 근사다.
"""
import os
import re
import sys
import zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def read_blocks(path):
    """문서를 블록 목록으로 읽는다. 블록: {"kind", "text", "line"}.

    kind: prose(줄글), heading, bullet, table, code. 지표는 prose에서만 잰다.
    """
    ext = os.path.splitext(path)[1].lower()
    blocks = []
    if ext == ".docx":
        import docx
        d = docx.Document(path)
        for i, p in enumerate(d.paragraphs, 1):
            t = p.text.strip()
            if not t:
                continue
            kind = "heading" if (p.style is not None and p.style.name.lower().startswith(("heading", "제목"))) else "prose"
            blocks.append({"kind": kind, "text": t, "line": i})
        return blocks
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
                    if t.strip():
                        blocks.append({"kind": "prose", "text": t.strip(), "line": i})
        return blocks
    if ext == ".hwp":
        raise SystemExit("HWP 원본은 읽지 못합니다. HWPX나 텍스트로 저장한 뒤 다시 돌리세요.")
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        raw = f.read().splitlines()
    in_code = False
    buf, buf_line = [], 0
    # 빈 줄 없이 한 줄에 한 문단씩 붙여 넣은 글(한글, 메신저에서 복사한 글)은 줄마다 문단으로 본다.
    plain = [x.strip() for x in raw if x.strip() and not re.match(r"^(#|\||```|[-*+•∙▪◦]\s|\d+[.)]\s)", x.strip())]
    ends = sum(1 for x in plain if re.search(r"[.!?…。][\"'”’)\]]*$", x))
    nz = [j for j, x in enumerate(raw) if x.strip()]
    inner_blank = bool(nz) and any(not raw[j].strip() for j in range(nz[0], nz[-1] + 1))
    line_mode = ext != ".tex" and len(plain) >= 2 and not inner_blank and ends >= 0.7 * len(plain)

    def flush():
        if buf:
            blocks.append({"kind": "prose", "text": " ".join(buf).strip(), "line": buf_line})
            buf.clear()

    for i, line in enumerate(raw, 1):
        s = line.strip()
        if ext == ".tex":
            s = re.sub(r"(?<!\\)%.*", "", s).strip()
            if re.match(r"\\(section|subsection|subsubsection|title|chapter)\*?\{", s):
                flush()
                blocks.append({"kind": "heading", "text": re.sub(r"\\[a-zA-Z]+\*?\{|\}", "", s), "line": i})
                continue
            s = re.sub(r"\$[^$]*\$", " X ", s)
            s = re.sub(r"\\(cite|ref|label|input|includegraphics|begin|end|usepackage|documentclass|bibliography\w*)"
                       r"\*?(\[[^\]]*\])*\{[^}]*\}", " ", s)
            s = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", s).replace("{", " ").replace("}", " ").replace("~", " ")
            s = s.strip()
        if s.startswith("```"):
            flush()
            in_code = not in_code
            continue
        if in_code:
            continue
        if not s:
            flush()
            continue
        if s.startswith("#"):
            flush()
            blocks.append({"kind": "heading", "text": s.lstrip("# ").strip(), "line": i})
        elif s.startswith("|"):
            flush()
            blocks.append({"kind": "table", "text": s, "line": i})
        elif re.match(r"^([-*+•∙▪◦]|\d+[.)])\s+", s):
            flush()
            blocks.append({"kind": "bullet", "text": re.sub(r"^([-*+•∙▪◦]|\d+[.)])\s+", "", s), "line": i})
        else:
            if not buf:
                buf_line = i
            buf.append(s)
            if line_mode:
                flush()
    flush()
    return blocks


_ABBR = re.compile(r"(?<=\d)\.(?=\d)")


def split_sentences(text):
    """줄글 한 문단을 문장으로 나눈다."""
    t = _ABBR.sub("∯", text)
    parts = re.split(r"(?<=[.!?…。])[\"'”’)\]]*\s+", t)
    out = []
    for p in parts:
        p = p.replace("∯", ".").strip()
        if p:
            out.append(p)
    return out


def eojeols(sentence):
    return [w for w in re.split(r"\s+", sentence.strip()) if re.search(r"[가-힣A-Za-z0-9]", w)]


def hangul_ratio(s):
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if "가" <= c <= "힣") / len(letters)


def strip_md(text):
    """굵은 글씨 표시, 인라인 코드, 링크 주소를 걷어 낸 글."""
    t = re.sub(r"`[^`]*`", " ", text)
    t = re.sub(r"\]\([^)]*\)", "]", t)
    t = re.sub(r"https?://\S+", " ", t)
    return t.replace("**", "").replace("__", "")


# 문장 끝맺음 분류. 위에서부터 먼저 맞는 것으로 정한다.
# (이름, 정규식, 구체적인 구문인가). 구체적인 구문만 "같은 끝맺음 반복"으로 센다.
ENDING_CLASSES = [
    ("~ㄹ 수 있다", r"수\s?(있|없)(습니다|다|어요|었다|었습니다|을 것이다|을 것입니다)$", True),
    ("~것이다", r"것\s?(입니다|이다|이었다|이었습니다|이에요|예요)$", True),
    ("~고 있다", r"고\s?있(습니다|다|어요|었다|었습니다)$", True),
    ("~해야 한다", r"[가-힣]야\s?(합니다|한다|했다|했습니다|해요|할 것이다|할 것입니다)$", True),
    ("~필요가 있다", r"필요(가|는)?\s?(있습니다|있다|합니다|하다)$", True),
    ("~로 보인다", r"(보입니다|보인다|듯합니다|듯하다|듯 합니다|듯 하다|것 같습니다|것 같다|것 같아요)$", True),
    ("~게 되었다", r"게\s?(되었습니다|되었다|됐습니다|됐다|됩니다|된다)$", True),
    ("~기 때문이다", r"때문(입니다|이다)$", True),
    ("~라고 할 수 있다", r"(라고|다고)\s?(할 수 있습니다|할 수 있다|하겠습니다|하겠다|볼 수 있습니다|볼 수 있다)$", True),
    ("~였다(과거)", r"(었|았|였|했|됐|렀|웠|왔|났|갔|졌|썼)(습니다|다|어요)$", False),
    ("~된다", r"(됩니다|된다|돼요)$", False),
    ("~이다", r"(입니다|이다|이에요|예요)$", False),
    ("~한다", r"(합니다|한다|해요)$", False),
    ("~있다/없다", r"(있|없)(습니다|다|어요)$", False),
    ("물음", r"(까|나요|가요|는가|ㄴ가|니|냐)$", False),
    ("그 밖의 합니다체", r"(?<!아)니다$", False),
    ("그 밖의 해요체", r"요$", False),
    ("그 밖의 한다체", r"다$", False),
    ("명사로 끝남", r"(음|함|임|됨|것|기|중|예정|필요)$", False),
]


def sentence_tail(sentence):
    """문장 끝에서 따옴표와 문장 부호를 뗀 글."""
    return re.sub(r"[\s.!?…。\"'”’)\]]+$", "", sentence)


def classify_ending(sentence):
    """(끝맺음 이름, 구체적인 구문인가, 말의 높낮이)를 돌려준다."""
    tail = sentence_tail(sentence)
    name, specific = "기타", False
    for nm, pat, spec in ENDING_CLASSES:
        if re.search(pat, tail):
            name, specific = nm, spec
            break
    if re.search(r"((?<!아)니다|니까|십시오|시오)$", tail):
        level = "합니다체"
    elif re.search(r"요$", tail):
        level = "해요체"
    elif re.search(r"(다|는가|ㄴ가|냐|자|라)$", tail):
        level = "한다체"
    elif re.search(r"[가-힣](오|소)$", tail):
        level = "하오체"
    elif re.search(r"[가-힣](어|아|여|야|지|줘|봐|해|돼|와|워|니|래|걸|군|구나|네|게)$", tail):
        level = "해체"
    elif re.search(r"(음|함|임|됨|것|기)$", tail):
        level = "개조식"
    else:
        level = "기타"
    return name, specific, level


# 쉼표 앞에 오는 연결어미 (어절 끝 모양). 형태소 분석 없이 겉모양으로만 본다.
CONNECTIVE_BEFORE_COMMA = re.compile(
    r"(하고|이고|되고|[가-힣]고|[가-힣]며|면서|지만|는데|은데|[가-힣]ㄴ데|인데|한데|아서|어서|해서|여서|니까|으나|"
    r"[가-힣]나|으면|[가-힣]면|므로|도록|거나|든지|다가|려고|으려|자마자|더라도|어도|아도|해도)$")
CONJ_ADVERBS = ("그리고", "그러나", "하지만", "따라서", "또한", "그런데", "그러므로", "즉", "한편", "게다가", "더불어",
                "나아가", "그래서", "결국", "특히", "다만", "반면", "물론", "예를 들어", "결론적으로", "요약하면",
                "뿐만 아니라", "이처럼", "이렇듯", "이와 같이")

# 완곡 표지와 당위 표지 사전은 im-not-ai(MIT, epoko77-ai)의 검문 사전(HEDGE_RE, DEONTIC_RE)을 옮기고
# 몇 가지를 더했다. 고친 글에서 이 개수가 줄면 주장 세기가 바뀐 것으로 본다.
HEDGE_MARKERS = re.compile(
    r"수\s*(?:있다|있습니다|있을)|것으로\s*(?:보인다|보입니다|전망|판단|추정|알려)|가능성[이도은을에]|[을ㄹ]\s*수도|수도\s*있|"
    r"[로으]\s*보인다|[로으]\s*보입니다|판단된다|판단됩니다|여겨진다|여겨집니다|해석된다|추정된다|기대된다|우려된다|"
    r"듯하|듯\s*싶|것\s*같|전망(?:이다|된다|한다|했다|입니다|이며|하고)|예상(?:된다|이다|한다|했다|됩니다)|단정하기|"
    r"여지(?:도|가)?\s*있|배제할\s*수\s*없|지도\s*모르|일지도|을지도|어쩌면|아마")


def _open_syllables():
    """받침이 없고 모음이 ㅏ ㅐ ㅓ ㅔ ㅕ ㅘ ㅙ ㅚ ㅝ ㅞ 인 음절 (있어야, 봐야, 줘야의 '어, 봐, 줘').
    '분야', '시야' 같은 명사의 '야'를 당위로 세지 않으려고 쓴다 (im-not-ai 방식)."""
    vowels = (0, 1, 4, 5, 6, 9, 10, 11, 14, 15)
    return "".join(chr(0xAC00 + (cho * 21 + jung) * 28) for cho in range(19) for jung in vowels)


_OPEN = "[" + _open_syllables() + "]"
OBLIGATION_MARKERS = re.compile(
    _OPEN + r"야\s*(?:한다|합니다|했다|하며|하고|하는|할|함|했어요|했어|해요|해서|해도|하지요|하죠|해|된다|됩니다)|"
    + _OPEN + r"야만|필요가\s*있|필요하다|필요합니다|요구된다|요구됩니다|시급하다|시급합니다|바람직하다|바람직합니다|"
    r"촉구한다|당부한다|[가-힣]지\s*않으면\s*안\s*(?:된다|됩니다|되며|돼|되)|반드시|마땅히")
# '아니라'는 'A가 아니라 B' 대조에 주로 쓰여 부정에서 뺀다. 대구를 고치면 자연히 줄어들기 때문이다.
NEGATION_MARKERS = re.compile(r"않[았는다습으을고지]|못\s?[하했한]|없[다습었는으을고지]|아니[다며고지]|아닙니다|아닌|(?<![가-힣])안\s[가-힣]")


def speech_level_of(blocks):
    """글 전체에서 가장 많이 쓴 말의 높낮이."""
    counts = {}
    for b in blocks:
        if b["kind"] != "prose" or hangul_ratio(b["text"]) < 0.2:
            continue
        for s in split_sentences(strip_md(b["text"])):
            if len(eojeols(s)) < 2:
                continue
            lv = classify_ending(s)[2]
            if lv != "기타":
                counts[lv] = counts.get(lv, 0) + 1
    if not counts:
        return "알 수 없음", counts
    return max(counts.items(), key=lambda kv: kv[1])[0], counts
