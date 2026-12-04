"""원본 도구의 예문이 이 스킬에 걸리는지 보는 도구. 시험(run_tests.py)과 대조 기록(merge-map.md)이 함께 쓴다.

예문이 '따라서', '-고,', '~하시기 바랍니다'처럼 토막이면 문장 안에 넣어 본다. 넣은 문장 자체가 걸리는 번호는 뺀다.
한 예문을 잡는 것: 2층 패턴, 2층 어휘(모든 등급), 3층 규칙(높음만, diagnose 와 같음).
"""
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SKILL, "scripts"))




def fill(t):
    """예문 가운데의 '~'(아무 말이나 들어가는 자리)를 흔한 낱말로 채운다. 앞머리의 '~'는 variants 가 뗀다."""
    def rep(m):
        nxt = m.group(1)
        if nxt and nxt in "하해한할함했":
            return "정리" + nxt
        if nxt and nxt in "이인일을":
            return "결과" + nxt
        if nxt == "다":
            return "크다"
        return "결과를" + (nxt or "")
    head = len(t) - len(t.lstrip("~-"))
    return t[:head] + re.sub(r"~(.?)", rep, t[head:])


def variants(t):
    """토막 예문을 문장으로 만든 것들. (문장, 덧붙인 틀) 목록."""
    t = t.strip()
    out = [(t, "")]
    if "~" in t.lstrip("~-"):
        f = fill(t)
        out += [(s, fr) for s, fr in variants(f) if (s, fr) not in out]
        return out
    short = len(t) <= 12 or t[:1] in "~-"
    if not short:
        return out
    w = t.lstrip("~-").strip()
    if not w:
        return out
    # 홀로 쓰는 낱말: 문장 첫머리, 문장 가운데, 앞 문장 뒤
    out.append((w + " 결과를 다시 확인했다.", "결과를 다시 확인했다."))
    out.append(("그는 " + w + " 다시 말했다.", "그는 다시 말했다."))
    out.append(("결과를 봤다. " + w + " 다시 확인했다.", "결과를 봤다. 다시 확인했다."))
    # 앞말에 붙는 토막: 명사 뒤('를 진행', '에의'), 용언 줄기 뒤('고,', '는 점이다'), '~하시기'
    out.append(("그는 학교" + w + " 다시 말했다.", "그는 학교 다시 말했다."))
    out.append(("그는 일을 하" + w + " 다시 말했다.", "그는 일을 하 다시 말했다."))
    out.append(("그 내용을 참고" + w + " 다시 말했다.", "그 내용을 참고 다시 말했다."))
    # 피동 토막('지게 된다')은 '-어' 뒤에 붙는다
    out.append(("그것이 만들어" + w + " 다시 말했다.", "그것이 만들어 다시 말했다."))
    return out


class Prober:
    def __init__(self):
        import catalog
        self.cat = catalog.compiled()
        with open(os.path.join(SKILL, "references", "lexicon.json"), encoding="utf-8") as f:
            self.lex = json.load(f)["entries"]
        for e in self.lex:
            e["_re"] = re.compile(e["regex"])
            e["_ex"] = re.compile(e["exclude"]) if e.get("exclude") else None
        spec = importlib.util.spec_from_file_location("sc_probe", os.path.join(SKILL, "scripts", "style_check.py"))
        sc = importlib.util.module_from_spec(spec)
        saved = sys.stdout
        try:
            spec.loader.exec_module(sc)
        finally:
            sys.stdout = saved
        self.user = [("U-" + rid, re.compile(pat)) for rid, sev, pat, name, fix in sc.KO_RULES if sev == sc.HIGH]
        import measure
        from ko_text import classify_ending, split_sentences
        self._m, self._ce, self._ss = measure, classify_ending, split_sentences

    def metric_hits(self, t):
        """1층 지표 가운데 예문 하나로도 볼 수 있는 것. 말의 높낮이 섞임과 글쓴이 개입 표지(사람 쪽 신호)."""
        h = set()
        lv = {self._ce(s)[2] for s in self._ss(t) if not re.search(r"[\"“”'‘’]", s)}
        if len(lv & set(self._m.LEVELS)) >= 2:
            h.add("M:speech_mix_paras")
        if self._m.SELF_VOICE.search(t):
            h.add("M:self_voice_100")
        return h

    def hits(self, t):
        h = set(self.metric_hits(t))
        for q in self.cat:
            if q["_re"].search(t):
                h.add(q["id"])
        for e in self.lex:
            m = e["_re"].search(t)
            if m and not (e["_ex"] and e["_ex"].search(t[max(0, m.start() - 12):m.end() + 12])):
                h.add("L:" + e["id"])
        for rid, r in self.user:
            if r.search(t):
                h.add(rid)
        return h

    def probe(self, t):
        """예문 하나를 잡는 번호들. 토막이면 문장에 넣은 것 가운데 하나라도 잡으면 된다."""
        best = set()
        for s, frame in variants(t):
            h = self.hits(s) - (self.hits(frame) if frame else set())
            best |= h
        return sorted(best)

    def probe_strict(self, t):
        """갈래 대조(branch_items.json)에 쓰는 엄격한 판정. 틀과 이어 붙여 새 낱말이 생기지 않도록 토막의 첫 글자에 맞는 틀만 쓰고,
        틀의 한다체와 섞여 생기는 '말의 높낮이 섞임'은 세지 않는다."""
        best = set()
        for s, frame in strict_frames(t):
            h = self.hits(s) - (self.hits(frame) if frame else set())
            if frame:
                h.discard("M:speech_mix_paras")
            best |= h
        return sorted(best)


def strict_frames(t):
    """(문장, 덧붙인 틀) 목록. '그것이 만들어' 같은 틀은 그 틀이 필요한 토막('지게 된다')에만 쓴다.
    가운데의 '~'는 fill 로 채우고, 앞머리의 '~', '-'(앞말에 붙는다는 표시)는 떼고 본다."""
    t = t.strip()
    out = [(t, "")]
    if "~" in t.lstrip("~-"):
        t = fill(t)
        out.append((t, ""))
    w = t.lstrip("~-").strip()
    if not w or (len(w) > 14 and t[:1] not in "~-"):
        return out
    out += [(w + " 결과를 다시 확인했다.", "결과를 다시 확인했다."), ("그는 " + w + " 다시 말했다.", "그는 다시 말했다."),
            ("결과를 봤다. " + w + " 다시 확인했다.", "결과를 봤다. 다시 확인했다.")]
    if w[:1] in "을를이가은는의에과와로도만께적들성화인일라":
        out.append(("그는 학교" + w + " 다시 말했다.", "그는 학교 다시 말했다."))
    if w[:1] in "고며는면던여게기음ㄴ":
        out.append(("그는 일을 하" + w + " 다시 말했다.", "그는 일을 하 다시 말했다."))
    if w[:1] == "하":
        out.append(("그 내용을 참고" + w + " 다시 말했다.", "그 내용을 참고 다시 말했다."))
    if re.match(r"(지게|지고|지는|지며|지다|진다|졌|집니)", w):
        out.append(("그것이 만들어" + w + " 다시 말했다.", "그것이 만들어 다시 말했다."))
    return out


def load_items(path=os.path.join(HERE, "source_items.json")):
    with open(path, encoding="utf-8") as f:
        return json.load(f)
