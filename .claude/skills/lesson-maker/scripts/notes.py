"""The teacher's notes are written once, in <aside class="notes"> of slides.html. Here they become the part of guide.tex
that goes slide by slide, and the text of the lesson as a student sees it (for the second reader)."""
import html, json, os, re
from html.parser import HTMLParser

import deck

INLINE, BLOCK = {"b", "strong"}, {"p", "ul", "ol", "li", "table", "tr", "th", "td"}


def of_class(section, name):
    """[(start, end, the inside)] of the elements with this class, each with everything inside it."""
    out = []
    for m in re.finditer(rf"<(\w+)\b({deck.ATTR})\s*>", section):
        if name not in str(deck.attrs(m.group(2)).get("class", "")).split() or out and m.start() < out[-1][1]:
            continue
        depth, end = 1, (len(section), len(section))
        for q in re.finditer(rf"<(/?){m.group(1)}\b[^>]*>", section[m.end():]):
            depth += -1 if q.group(1) else 1
            if not depth:
                end = (m.end() + q.start(), m.end() + q.end())
                break
        out.append((m.start(), end[1], section[m.end():end[0]]))
    return out


def answer(section):
    """(right letter of the vote or "", the text of the .answer card or "") of one slide."""
    votes = [deck.attrs(a) for a in re.findall(rf"<ol\b({deck.ATTR})\s*>", section)]
    card = of_class(section, "answer")
    return next((v["right"] for v in votes if "vote" in str(v.get("class", "")).split() and v.get("right")), ""), card[0][2].strip() if card else ""


def of_slides(path):
    """[(number, title, note)] in the small markup of the slides. The answer of a vote comes first, by itself."""
    out = []
    for n, s in enumerate(deck.SECTION.findall(deck.read(path)), 2):
        note, title = deck.NOTES.search(s), re.search(r"<h2\b[^>]*>(.*?)</h2>", s, re.S)
        letter, card = answer(s)
        word = deck.WORDS["answer"]
        first = (f"<p>**{word} ${letter}$.** {card}</p>" if letter else f"<p>**{word}** {card}</p>") if letter or card else ""
        text = note.group(1).strip() if note else ""
        if first or text:
            out.append((n, title.group(1).strip() if title else "", first + ("\n" if first and text else "") + text))
    return out


class Tex(HTMLParser):
    """The few tags that are allowed in a note -> LaTeX. `code` and maths are kept aside before, so `i < n` is safe."""

    def __init__(self, tex):
        super().__init__(convert_charrefs=True)
        self.tex, self.out, self.bad, self.keep = tex, [], [], []
        self.row, self.cell, self.rows = None, None, []

    def convert(self, note):
        def hold(m):
            self.keep.append(m.group(0))
            return f"\x02{len(self.keep) - 1}\x02"
        self.feed(re.sub(r"`[^`]+`|\$[^$\n]+\$", hold, note))
        self.close()
        t = re.sub(r"\s*\n\s*", "\n", "".join(self.out)).strip()
        t = re.sub(r"(\\par\s+){2,}", lambda m: "\\par\n", t)
        return re.sub(r"^(\\par\s+)+|(\\par\s*)+$", "", t).strip()

    def words(self, s):
        s = re.sub("\x02(\\d+)\x02", lambda m: self.keep[int(m.group(1))], s)
        return self.tex(s)

    def put(self, s):
        (self.out if self.cell is None else self.cell).append(s)

    def handle_data(self, s):
        if self.row is None or self.cell is not None:
            self.put(self.words(s))

    def handle_starttag(self, t, a):
        a = dict(a)
        if t in INLINE:
            self.put("\\textbf{")
        elif t == "br":
            self.put("\\newline " if self.cell is not None else "\\par\n")
        elif t in ("ul", "ol"):
            self.put("\n\\begin{%s}[nosep]\n" % ("itemize" if t == "ul" else "enumerate"))
        elif t == "li":
            self.put("\\item ")
        elif t == "table":
            self.rows = []
        elif t == "tr":
            self.row = []
        elif t in ("td", "th"):
            self.cell, self.kind = [], (t, "o" if "o" in (a.get("class") or "").split() else "g")
        elif t != "p":
            self.bad.append(t)

    def handle_endtag(self, t):
        if t in INLINE:
            self.put("}")
        elif t in ("ul", "ol"):
            self.put("\\end{%s}\n" % ("itemize" if t == "ul" else "enumerate"))
        elif t in ("p", "li"):
            self.put("\\par\n" if t == "p" else "\n")
        elif t in ("td", "th"):
            self.row.append((*self.kind, "".join(self.cell).strip()))
            self.cell = None
        elif t == "tr":
            self.rows.append(self.row)
            self.row = None
        elif t == "table":
            self.out.append(self.table())

    def table(self):
        n = max(map(len, self.rows))
        size = [max(6, min(60, max(len(re.sub(r"\\\w+|[{}$]", "", r[i][2])) for r in self.rows if len(r) > i))) for i in range(n)]
        w = [round((0.92 - 0.035 * n) * s / sum(size), 3) for s in size]
        kinds = [next((r[i][1] for r in self.rows if len(r) > i), "g") for i in range(n)]
        spec = "|"
        for i in range(n):
            spec += f"{kinds[i]}{{{w[i]}\\textwidth}}" + ("I " if i + 1 < n and kinds[i] == "g" and kinds[i + 1] == "o" else "|")
        L = ["\\par", f"{{\\renewcommand{{\\arraystretch}}{{1.25}}\\small\\tablekeep{{{min(8, len(self.rows) + 2)}}}", f"\\begin{{longtable}}{{{spec}}}", "\\hline"]
        for r in self.rows:
            head = all(c[0] == "th" for c in r)
            L.append(" & ".join(("\\outHead{%s}" if c[1] == "o" else "\\inHead{%s}") % c[2] if head else c[2] for c in r) + " \\\\ \\hline" + ("\\endhead" if head else ""))
        return "\n" + "\n".join(L + ["\\end{longtable}}", ""])


def guide(path, tex, rep):
    """The LaTeX between %<notes> and %</notes> of guide.tex."""
    L = ["\\begin{enumerate}[label=\\textbf{%s \\arabic*:}, wide=0pt, itemsep=0.6em]" % deck.WORDS["slide"]]
    for n, title, note in of_slides(path):
        T = Tex(tex)
        body, head = T.convert(note), Tex(tex).convert(title)
        if T.bad:
            rep.error(f"slide {n}", f"the notes may use p, br, b, ul, ol, li and table, not <{T.bad[0]}>")
        L += [f"\\setcounter{{enumi}}{{{n - 1}}}", f"\\item \\textbf{{{head}}}\\par", body, "\\filbreak"]
    return "\n".join(L + ["\\end{enumerate}"]) if len(L) > 1 else ""  # a list without items is an error in LaTeX


# ------------------------------------------------------------------ the second reader
def student_tex(t):
    """The body of a .tex document without solutions, comments and %RUN lines."""
    code = []

    def hold(m):  # % is an operator in C#
        code.append(m.group(0))
        return f"\x02{len(code) - 1}\x02"
    t = re.sub(r"(?m)(?<!\\)%.*\n?", "", re.sub(r"\\begin\{minted\}.*?\\end\{minted\}", hold, t, flags=re.S))
    out, stack = [], []  # stack of [name, is this branch visible]
    for part in re.split(r"(\\if[a-z]+\b|\\else\b|\\fi\b)", t):
        if re.fullmatch(r"\\if[a-z]+", part):
            stack.append([part, part not in ("\\ifwithsols", "\\ifwhiteblack")])
        elif part == "\\else" and stack:
            stack[-1][1] = not stack[-1][1]
        elif part == "\\fi" and stack:
            stack.pop()
        elif all(v for _, v in stack):
            out.append(part)
    t = "".join(out)
    while (a := t.find("\\rotatebox{180}")) >= 0:  # answers that are printed upside down
        k, depth = a + len("\\rotatebox{180}"), 0
        while k < len(t):
            depth += {"{": 1, "}": -1}.get(t[k], 0) if t[k - 1] != "\\" else 0
            k += 1
            if depth == 0:
                break
        t = t[:a] + "(the answers are printed here upside down)" + t[k:]
    m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", t, re.S)
    t = re.sub(r"\n{3,}", "\n\n", m.group(1) if m else t).strip()
    return re.sub("\x02(\\d+)\x02", lambda m: code[int(m.group(1))], t)


def texts(v):
    return [v] if isinstance(v, str) else [s for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else []) for s in texts(x)]


def student_text(d, plan, lab):
    """Everything a student gets, without answers, outputs or notes. The hints of the lab are at the end, to be read after the work."""
    L = ["# Slides"]
    for n, s in enumerate(deck.SECTION.findall(deck.read(os.path.join(d, "slides.html"))), 2) if os.path.exists(os.path.join(d, "slides.html")) else []:
        s = deck.NOTES.sub("", s)
        for a, b, _ in reversed(of_class(s, "answer")):
            s = s[:a] + s[b:]
        blocks = []

        def pre(m):
            a = deck.attrs(m.group(1))
            use = f"(uses {a['use']})\n" if a.get("use") else ""
            more = [a["before"]] if a.get("before") else []  # students do not see it in the listing, so the reader must not think that they do
            more += [f"Console.WriteLine({c});" for c in deck.bars(a.get("call") or "") if c]
            blocks.append("\n```\n" + use + m.group(2).strip("\n") + "\n```\n" + ("(Not on the slide. Students see it only if the teacher runs the program step by step: " + " ".join(more) + ")\n" if more and a.get("live") else ""))
            return f"\x01{len(blocks) - 1}\x01"
        s = re.sub(r"<cells\b([^>]*)>(.*?)</cells>", lambda m: f"\n(drawing of {deck.attrs(m.group(1)).get('var') or 'a string'}: " + ", ".join(f"{i} '{c}'" for i, c in enumerate(html.unescape(m.group(2)))) + ")\n", s, flags=re.S)
        letters = iter("ABCDEFGH")
        s = re.sub(r"<ol\b[^>]*class=\"[^\">]*\bvote\b.*?</ol>", lambda m: re.sub(r"<li\b[^>]*>", lambda _: f"\n{next(letters)}. ", m.group(0)), deck.PRE.sub(pre, s), flags=re.S)
        s = html.unescape(re.sub(r"</?[a-z][a-z0-9]*\b[^<>]*>", " ", re.sub(r"</?(?:p|li|tr|h2|div|br)\b[^<>]*>", "\n", s)))
        s = re.sub(r"\n\s*\n+", "\n", re.sub("\x01(\\d+)\x01", lambda m: blocks[int(m.group(1))], s)).strip()
        L.append(f"\n## Slide {n}\n{s}")
    for f, name in (("worksheet.tex", "Worksheet"), ("summary.tex", "Summary")):
        if os.path.exists(os.path.join(d, f)):
            L.append(f"\n# {name}\n" + student_tex(open(os.path.join(d, f), encoding="utf-8-sig").read()))
    code = os.path.join(d, "code")
    given = {q["file"] for q in plan.get("code", []) if q.get("student")} | {f for x in (lab or {}).get("exercises", []) + (lab or {}).get("demos", []) for f in (x.get("use") or "").split("|")}
    if os.path.exists(os.path.join(d, "slides.html")):
        given |= {f for m in deck.PRE.finditer(deck.read(os.path.join(d, "slides.html"))) for f in str(deck.attrs(m.group(1)).get("use", "")).split("|")}
    for f in sorted(q for q in os.listdir(code) if f"code/{q}" in given) if os.path.isdir(code) else []:  # the others may be solutions
        L.append(f"\n# File code/{f}\n```\n{open(os.path.join(code, f), encoding='utf-8-sig').read().strip()}\n```")
    for i, q in enumerate((lab or {}).get("demos", []), 1):
        L.append(f"\n# Lab, program {i} of the simulator: {q['title']}\n{q.get('text', '')}\n```\n{q['code'].strip()}\n```" + (f"\ninput: {json.dumps(q['input'], ensure_ascii=False)}" if q.get("input") else ""))
    for i, x in enumerate((lab or {}).get("exercises", []), 1):
        y = {k: v for k, v in x.items() if k in ("text", "code", "starter", "input", "lines", "options", "watch")}
        if x["type"] == "parsons":
            y["lines"] = sorted(q.strip() for q in x["lines"] + x.get("distractors", []))
        if x["type"] == "verdict":
            y["lines"] = [q["text"] for q in x["lines"]]
        if x["type"] == "choice":
            y["options"] = [q["text"] for q in x["options"]]
        L.append(f"\n# Lab exercise {i}: {x['title']} ({x['type']})\n" + "\n".join(f"{k}: " + (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)) for k, v in y.items()))
    if lab:
        L.append("\n# PART 2: hints of the lab. Read this only after you have answered everything above")
        L += [f"\nLab exercise {i}: " + " / ".join(f"{k}. {h}" for k, h in enumerate(x["hints"], 1)) for i, x in enumerate(lab.get("exercises", []), 1)]
        L += ["\n" + " ".join(texts(t)) for t in lab.get("trouble", [])]
    return "\n".join(L) + "\n"
