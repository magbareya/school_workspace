"""Lesson tool: creates, checks and builds one lesson folder (src/<subject>/lessons/<NN-name>/).

  lesson.py new   <subject> <NN-name>   copy the templates into a new lesson folder
  lesson.py check <lesson-dir>          plan, wording, C# programs, slides and lab in the browser
  lesson.py build <lesson-dir>          check, then build the other PDFs, student.zip and review images
  lesson.py reader <lesson-dir>         the lesson as a student gets it, without answers, for the second reader
  lesson.py times <subject>             planned and real minutes of the lessons in LOG.md
  lesson.py lint  <file.tex> ...        only the writing rules, for any document of the repository

Every message starts with ERROR (must be fixed) or WARN (look at it and decide)."""
import concurrent.futures as cf
import glob, json, os, re, shutil, subprocess, sys, tempfile, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(SKILL, "..", "..", ".."))
sys.path.insert(0, HERE)
import codes  # noqa: E402
import deck  # noqa: E402
import dotnet  # noqa: E402
import lab as labtool  # noqa: E402
import notes  # noqa: E402
import originality  # noqa: E402

TERMS = json.load(open(os.path.join(SKILL, "engine", "terms.json"), encoding="utf-8"))
AR, COMMA = "\u0600-\u06ff", "\u060c "
MARKS = re.compile("[\u064b-\u0652\u0640]")
KINDS = {"open", "recall", "explain", "demo", "check", "solo", "pair", "lab", "exit"}
PRACTICE, TEST = {"solo", "pair", "lab"}, {"check", "exit"}  # a recall question belongs to an earlier lesson
BANNED = re.compile(r"\b(break|continue|switch|do|goto|ref|out)\b(?=\s*[;({]|\s+\w|\s*$)")


class Report:
    def __init__(self):
        self.errors = self.warnings = 0

    def error(self, where, text):
        self.errors += 1
        print(f"ERROR {where}: {text}")

    def warn(self, where, text):
        self.warnings += 1
        print(f"WARN  {where}: {text}")


class Quiet(Report):
    def error(self, where, text):
        self.errors += 1

    def warn(self, where, text):
        self.warnings += 1


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def text_of(value):
    return labtool.text(value)


# ------------------------------------------------------------------ writing rules (AGENTS.md)
def plain(s):
    """Same length, without Arabic diacritics and with one form of alef, so that a search finds every spelling."""
    s = MARKS.sub("", s)
    return re.sub("[\u0622\u0623\u0625]", "\u0627", s)


def lint_words(where, text, rep):
    for n, line in enumerate(text.split("\n"), 1):
        for t in TERMS["terms"]:
            src, pat = (line, t["find"]) if t.get("raw") else (plain(line), plain(t["find"]))
            for m in re.finditer(TERMS["prefix"] + pat + TERMS["suffix"], src):
                (rep.warn if t.get("warn") else rep.error)(f"{where}:{n}", f"'{m.group(0)}' -> use '{t['use']}'")


def without_this(code):
    """(place, name) of every field that a method of its class uses without 'this.'. The code comes without texts and comments."""
    for c in re.finditer(r"\bclass\s+\w+[^{;]*\{", code):
        inside, start = originality.body(code, c.end() - 1), c.end() - 1
        flat, depth = "", 0  # the class without what is inside its methods, every symbol at its place
        for ch in inside:
            depth -= ch == "}"
            flat += ch if depth <= 1 or ch == "\n" else " "
            depth += ch == "{"
        fields = {n.strip() for m in re.finditer(r"\b(?:private|protected|public)\s+(?!static|const|class|abstract|override|virtual)[\w\[\],]+\s+(\w+(?:\s*,\s*\w+)*)\s*(?:=[^;(]*)?;", flat) for n in m.group(1).split(",")}
        for m in re.finditer(r"\b(?!new\b|return\b|else\b)[\w\[\],]+\s+\w+\s*\(([^()]*)\)[^{};]*\{|\b(?:public|private|protected)\s+\w+\s*\(([^()]*)\)[^{};]*\{", flat):
            if re.search(r"\bstatic\b", flat[flat.rfind("\n", 0, m.start()) + 1:m.start() + 1]) or fields and re.search(r"\bstatic\b[^;{}]*$", flat[:m.start()]):
                continue
            block = originality.body(inside, m.end() - 1)
            own = set(re.findall(r"(\w+)\s*(?:,|$)", m.group(1) or m.group(2) or "")) | set(re.findall(r"\b(?!return\b|new\b|else\b|is\b|as\b)[A-Za-z_]\w*(?:\[,?\])?\s+([A-Za-z_]\w*)\s*(?=[=;,]|\bin\b)", block))
            for u in re.finditer(r"(?<![\w.])[A-Za-z_]\w*", block):
                if u.group(0) in fields - own and not block[:u.start()].rstrip().endswith("."):
                    yield start + m.end() - 1 + u.start(), u.group(0)


def lint_code(where, code, first, rep, lang="csharp"):
    lines, real = code.split("\n"), dotnet._blank(code).split("\n")  # real: without comments and texts
    for i, line in enumerate(lines):
        at = f"{where}:{first + i}"
        if re.search(f"[{AR}]", line):
            rep.error(at, "Arabic text inside code")
        if lang != "csharp":
            continue
        for m in BANNED.finditer(real[i]):
            rep.error(at, f"'{m.group(1)}' is not used in this course")
        for m in re.finditer(r"(\w*)\s*\.(Replace|Insert|Remove)\s*\(", real[i]):
            left = line[:m.start()].rstrip()
            if not (re.search(rf"\bstring\s+(?:\w+\s*(?:=[^;]*)?,\s*)*{m.group(1)}\b", code) if m.group(1) else left.endswith('"') or re.search(r"\b(ToLower|ToUpper|Trim|ReadLine|ToString)\s*\(\s*\)$", left)):
                continue  # a method of another class may have this name
            rep.error(at, f"'{m.group(2)}' is not one of the string operations of the Bagrut")
        if re.search(r'\bConsole\s*\.\s*Write(?:Line)?\s*\(\s*"[^"]*\{\d+[^"{}]*\}', line) and "Console" in real[i]:
            rep.error(at, "the old way with {0} is not used in this course: join the texts with +, or write $\"...{x}...\"")
    if lang == "csharp":
        seen = dotnet._blank(code)
        for at, name in without_this(dotnet._blank(code, holes=True)):
            rep.warn(f"{where}:{first + seen[:at].count(chr(10))}", f"the field '{name}' is used without 'this.'")
        for m in re.finditer(r"(?<!\?)\?(?![.?\[])[^?:;{}]*:", seen):
            rep.error(f"{where}:{first + seen[:m.start()].count(chr(10))}", "the ?: operator is not used in this course")
        for m in re.finditer(r"\b(if|for|while)\s*\(|\belse\b(?!\s+if\b)", seen):
            end = m.end()
            if m.group(1):
                depth = 1
                while depth and end < len(seen):
                    depth += {"(": 1, ")": -1}.get(seen[end], 0)
                    end += 1
                if depth:  # only a part of the header is shown
                    continue
            if not seen[end:].lstrip().startswith("{"):
                rep.error(f"{where}:{first + seen[:m.start()].count(chr(10))}", "if / else / for / while without braces")
    if len(lines) > 32 and re.match(r".*(\.tex|slides\.html):?$", where):  # the files of code/ are not printed
        rep.warn(f"{where}:{first}", f"code block of {len(lines)} lines: split it, boxes do not break across pages")


CODE_RE = re.compile(r"\\begin\{(minted|lstlisting)\}(?:\[[^\]]*\])?(?:\{(\w+)\})?[^\n]*\n(.*?)\\end\{\1\}", re.S)


def lint_tex(path, rep):
    raw = read(path)
    where = os.path.relpath(path, ROOT).replace("\\", "/")
    text = re.sub(r"(?m)(?<!\\)%.*$", "", raw)
    for m in CODE_RE.finditer(raw):
        if raw[raw.rfind("\n", 0, m.start()) + 1:m.start()].lstrip().startswith("%"):
            continue
        lang = (m.group(2) or "csharp").lower()
        lint_code(where, m.group(3).rstrip("\n"), raw[:m.start(3)].count("\n") + 1, rep, lang)  # text of the console: only Arabic is searched
    if os.path.basename(path).startswith(("worksheet", "summary")) and "\\begin{boxSolution}" in notes.student_tex(raw):
        rep.error(where, "a boxSolution is visible to students: put it inside \\ifwithsols ... \\fi")
    if os.path.basename(path).startswith("worksheet") and (m := re.search(r"\\(?:outCode|resVal)\{[^{}]*\}*|\\res(?:True|False)\b", notes.student_tex(raw))):
        rep.warn(where, f"students see the result {m.group(0)}: an answer belongs inside \\ifwithsols ... \\fi, and a value that is given is written with \\inCode or \\inBool")
    prose = CODE_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    lint_words(where, prose, rep)
    for n, line in enumerate(prose.split("\n"), 1):
        at = f"{where}:{n}"
        for m in re.finditer(r"\\textenglish\{(-?\d+(?:\.\d+)?|[a-zA-Z])\}", line):
            rep.error(at, f"write ${m.group(1)}$ instead of {m.group(0)}")
        for m in re.finditer(r"(?<!\\)\$([^$]*)\$", line):
            if "\\textenglish" in m.group(1):
                rep.error(at, "\\textenglish inside $...$: use \\text{...}")
        if re.search(r"\\textenglish\{[^}]*\}\s*\$\\(right|Right|left)arrow", line):
            rep.error(at, "arrow next to \\textenglish is reversed: write all of it inside one $...$")
        for m in re.finditer(f"[{AR}]\\s+(\\d+)(?=\\s+[{AR}]|[.\u060c:\u061b]?\\s*$)", re.sub(r"\$[^$]*\$|\\\w+(\[[^\]]*\])?\{[^{}]*\}", " \\\\ ", line)):
            rep.warn(at, f"bare number {m.group(1)}: write ${m.group(1)}$")
    if "\\begin{document}" in text and "beamer_preamble" not in text:
        for m in list(re.finditer(r"\\section\*?\{", text))[1:]:
            if "exs/" in where or os.path.basename(path).startswith("worksheet"):
                if not re.search(r"\\clearpage\s*$", re.sub(r"\n\s*\n", "\n", text[max(0, m.start() - 200):m.start()])):
                    rep.warn(f"{where}:{text[:m.start()].count(chr(10)) + 1}", "\\clearpage is missing before \\section*")


# ------------------------------------------------------------------ the plan
def check_plan(d, rep):
    plan = json.loads(read(os.path.join(d, "lesson.json")))
    net, goals = plan["net"], plan["goals"]
    if not 2 <= len(goals) <= 4 * len(plan["sessions"]):
        rep.warn("plan", f"{len(goals)} goals: two to four per session are realistic")
    checks = {}  # goal -> the slides on which it is checked
    if net not in (40, 80):
        rep.warn("plan", f"'net' is {net}: 45 minutes are 40 minutes of teaching, and 90 are 80")
    practised, sure, tested, safe, shown = set(), set(), set(), set(), set()  # sure, safe: not only in a part that may be left out
    has_slides = os.path.exists(os.path.join(d, "slides.html"))
    for s, ses in enumerate(plan["sessions"], 1):
        for x in ses["segments"]:
            if type(x.get("min")) is not int or x["min"] <= 0:
                raise SystemExit(f"plan, session {s}: '{x['title']}' needs a whole number of minutes, more than 0 ('min')")
        seg, total = ses["segments"], sum(x["min"] for x in ses["segments"])
        where = f"plan, session {s}"
        print(f"      session {s}: {total} of {net} minutes")
        if total > net:
            rep.error(where, f"{total} minutes do not fit into {net}: move content out, do not shorten the numbers")
        elif total > net - 2:
            rep.warn(where, f"{net - total} minutes are free: leave 2-4, because something always takes longer")
        elif total < 0.8 * net:
            rep.warn(where, f"only {total} of {net} minutes are planned")
        if net >= 80 and not ses.get("late"):
            rep.warn(where, "'late' is missing: what is shortened in a double lesson when the class is behind?")
        for x in seg:
            if x["kind"] == "lab" and not os.path.exists(os.path.join(d, "lab.json")):
                rep.error(where, f"'{x['title']}' is work in the lab, but there is no lab.json: make it 'solo' with the worksheet or code/, and take the lab out of the slides, the homework and the guide")
            if x["kind"] not in KINDS:
                rep.error(where, f"unknown kind '{x['kind']}' ({', '.join(sorted(KINDS))})")
            wrong = [g for g in x["goals"] if g not in range(1, len(goals) + 1)]
            if wrong:
                raise SystemExit(f"{where}: '{x['title']}' has goal {wrong[0]}, but the plan has {len(goals)} goals")
            if x["kind"] in PRACTICE:
                practised |= set(x["goals"])
                sure |= set() if x.get("optional") else set(x["goals"])
            if x["kind"] in TEST:
                tested |= set(x["goals"])
                safe |= set() if x.get("optional") else set(x["goals"])
            if x["kind"] == "pair" and x["min"] < 8:
                rep.error(where, f"'{x['title']}': pair work needs at least 8 minutes")
            own = frames(x.get("slides"))
            if own & shown:  # the slides measure the time of every part
                rep.error(where, f"slide {min(own & shown)} belongs to two parts, and '{x['title']}' is the second: every part needs slides of its own, because they measure its time")
            elif not own and has_slides:
                rep.error(where, f"'{x['title']}' has no slide of its own: join it with the part before it, or give it a slide")
            elif own and shown and min(own) < max(shown):
                rep.error(where, f"'{x['title']}' has slide {min(own)}, which comes before the slides of an earlier part")
            shown |= own
            for g in x["goals"] if x["kind"] in TEST else []:
                checks.setdefault(g, set()).update(own)
        if not any(x["kind"] == "pair" for x in seg):
            rep.error(where, "no pair work")
        if seg[-1]["kind"] != "exit":
            rep.error(where, "the last segment must be the exit ticket")
        if not any(x["kind"] == "recall" for x in seg[:2]):
            rep.warn(where, "no recall question from an earlier lesson at the start")
        run = 0
        for x in seg:
            run = run + x["min"] if x["kind"] in ("explain", "demo", "open") else 0
            if run > 15:
                rep.error(where, f"students only listen for {run} minutes up to '{x['title']}'")
                run = 0
        if not ses.get("stop") or not ses.get("extra"):
            rep.error(where, "'stop' (where to stop) and 'extra' (what if time is left) are missing")
    for i in range(1, len(goals) + 1):
        for n in map(int, re.findall(deck.WORDS["slide"] + r"\s*\$(\d+)\$", goals[i - 1].get("check", ""))) if has_slides else []:
            if n not in checks.get(i, set()):
                rep.error("plan", f"goal {i} says that it is checked on slide {n}, but no check of this goal has that slide")
        if TERMS["plan"]["exit_ticket"] in goals[i - 1].get("check", "") and not any(i in x["goals"] for ses in plan["sessions"] for x in ses["segments"] if x["kind"] == "exit"):
            rep.error("plan", f"goal {i} says that the exit ticket checks it, but the exit part does not have this goal")
        if i not in practised:
            rep.error("plan", f"goal {i} is never practised by the students")
        elif i not in sure:
            rep.warn("plan", f"goal {i} is practised only in an optional part")
        if i not in tested:
            rep.error("plan", f"goal {i} is never checked")
        elif i not in safe:
            rep.warn("plan", f"goal {i} is checked only in an optional part")
    T, seen = read_log(os.path.join(os.path.dirname(d), "LOG.md")), {x["kind"] for ses in plan["sessions"] for x in ses["segments"]}
    for kind, (n, planned, real) in T.items():
        if kind in seen and n >= 3 and real >= 1.25 * planned:
            rep.warn("plan", f"'{kind}' parts took {real / planned:.1f} times the planned minutes in {n} earlier parts (LOG.md): give them more time")
    slides = os.path.join(d, "slides.html")
    if os.path.exists(slides):
        n = deck.count(slides)
        if shown - set(range(1, n + 1)):
            rep.error("plan", f"slides {sorted(shown - set(range(1, n + 1)))} do not exist (there are {n})")
        left = set(range(2, n + 1)) - shown
        if left:
            rep.error("plan", f"slides {sorted(left)} have no time in the plan")
    return plan


def read_log(path):
    """LOG.md -> {kind: (number of parts, planned minutes, real minutes)}; parts that were not reached do not count."""
    out = {}
    if os.path.exists(path):
        for kind, name in TERMS["plan"]["kinds"].items():
            t = [(int(a), int(b)) for a, b in re.findall(rf"(?<![{AR}]){name} (\d+) ?← ?(\d+)", read(path))]
            t = [q for q in t if q[1]]
            if t:
                out[kind] = (len(t), sum(a for a, _ in t), sum(b for _, b in t))
    return out


def place(d):
    """Where the pages of a lesson go: the same path under out/ as under src/. A lesson outside src/ is only a sample."""
    rel = os.path.relpath(d, os.path.join(ROOT, "src")) if os.path.splitdrive(d)[0].lower() == os.path.splitdrive(ROOT)[0].lower() else ".."
    return os.path.join("samples", os.path.basename(d)) if rel.split(os.sep)[0] in ("..", ".") else rel


def frames(s):
    out = set()
    for a, b in re.findall(r"(\d+)(?:-(\d+))?", str(s or "")):
        out |= set(range(int(a), int(b or a) + 1))
    return out


def tex(s):
    """Lesson text to LaTeX: `code` becomes \\textenglish, **bold** becomes \\textbf, & % # _ are escaped; $...$ stays as it is."""
    keep = []

    def hold(m):  # code and maths are put back at the end, so bold text may contain them
        part = m.group(1)
        if part is None:
            keep.append(m.group(0))
        else:
            esc = part.replace("\\", "\\textbackslash ")
            for c in "{}#%&_$":
                esc = esc.replace(c, "\\" + c)
            keep.append(f"${part}$" if re.fullmatch(r"-?\d+(?:\.\d+)?|[a-zA-Z]", part) else f"\\textenglish{{{esc}}}")
        return f"\x03{len(keep) - 1}\x03"
    s = re.sub(r"`([^`]*)`|\$[^$\n]+\$", hold, s or "")
    s = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", re.sub(r"(?<!\\)([&%#_])", r"\\\1", s))
    return re.sub("\x03(\\d+)\x03", lambda m: keep[int(m.group(1))], s)


def routes_table(lab):
    """The exercises of each route of lab.json, with the numbers that students see in the lab."""
    R, T = lab.get("routes") or {}, TERMS["plan"]
    if not R:
        return ""
    number = {x.get("id"): i for i, x in enumerate(lab["exercises"], 1)}
    keys = [k for k in ("exercises", "second", "more") if k == "exercises" or any(r.get(k) for r in R.values())]
    cell = "o{%s\\textwidth}|" % {1: 0.6, 2: 0.3, 3: 0.2}[len(keys)]
    L = ["{\\renewcommand{\\arraystretch}{1.25}\\small\\tablekeep{6}", "\\begin{longtable}{|g{0.3\\textwidth}I " + cell * len(keys) + "}", "\\hline",
         " & ".join([f"\\inHead{{{T['routes_head']['name']}}}"] + [f"\\outHead{{{h}}}" for h in [T["routes_head"][k] for k in keys]]) + " \\\\ \\hline\\endhead"]
    for key, name in T["routes"].items():
        if key in R:
            cells = [COMMA.join(f"${number[i]}$" for i in R[key].get(k, []) if i in number) or "—" for k in keys]
            L.append(" & ".join([name, *cells]) + " \\\\ \\hline")
    return "\n".join(L + ["\\end{longtable}}", ""])


def sync_guide(d, plan, rep):
    """Writes the goal and time tables, the notes of the slides and the routes of the lab into guide.tex, between the marks %<plan>, %<notes> and %<routes>."""
    path = os.path.join(d, "guide.tex")
    if not os.path.exists(path):
        return
    T, L = TERMS["plan"], []
    where = {i: [] for i in range(1, len(plan["goals"]) + 1)}
    for ses in plan["sessions"]:
        for x in ses["segments"]:
            if x["kind"] in PRACTICE:
                for g in x["goals"]:
                    if x["title"] not in where[g]:
                        where[g].append(x["title"])
    L += ["{\\renewcommand{\\arraystretch}{1.25}\\small\\tablekeep{6}",
          "\\begin{longtable}{|g{0.42\\textwidth}|g{0.25\\textwidth}I o{0.22\\textwidth}|}", "\\hline",
          f"\\inHead{{{T['goals_head'][0]}}} & \\inHead{{{T['goals_head'][1]}}} & \\outHead{{{T['goals_head'][2]}}} \\\\ \\hline\\endhead"]
    for i, g in enumerate(plan["goals"], 1):
        L.append(f"${i}$. {tex(g['text'])} & {tex(COMMA.join(where[i]))} & {tex(g['check'])} \\\\ \\hline")
    L.append("\\end{longtable}}")
    if plan.get("moved"):
        L += ["\\filbreak", f"\\begin{{boxNote}}[— {T['moved'].rstrip(':')}]", "\\begin{itemize}[nosep]"] + [f"\\item {tex(m)}" for m in plan["moved"]] + ["\\end{itemize}", "\\end{boxNote}"]
    for s, ses in enumerate(plan["sessions"], 1):
        total = sum(x["min"] for x in ses["segments"])
        h = T["time_head"]
        name = f"{T['session']} ${s}$: " if len(plan["sessions"]) > 1 else ""
        L += ["\\filbreak", f"\\subsection*{{{name}{tex(ses['title'])}}}",
              T["net"].format(net=plan["net"], sum=total, rest=plan["net"] - total),
              "{\\renewcommand{\\arraystretch}{1.2}\\small\\tablekeep{8}",
              "\\begin{longtable}{|G{0.09\\textwidth}|g{0.25\\textwidth}I o{0.35\\textwidth}|C{0.09\\textwidth}|C{0.09\\textwidth}|}", "\\hline",
              f"\\inHead{{{h[0]}}} & \\inHead{{{h[1]}}} & \\outHead{{{h[2]}}} & \\stepHead{{{h[3]}}} & \\stepHead{{{h[4]}}} \\\\ \\hline\\endhead"]
        for x in ses["segments"]:
            sl = str(x.get("slides", ""))
            sl = COMMA.join(f"${a}$" + (f" -- ${b}$" if b else "") for a, b in re.findall(r"(\d+)(?:-(\d+))?", sl)) or "—"
            opt = " " + T["optional"] if x.get("optional") else ""
            L.append(f"${x['min']}$ & {tex(x['title'])}{opt} & {tex(x['students'])} & {sl} & {COMMA.join(f'${g}$' for g in x['goals']) or '—'} \\\\ \\hline")
        L += [f"\\resVal{{${total}$}} & \\textbf{{{T['total']}}} & & & \\\\ \\hline", "\\end{longtable}}",
              f"\\noindent\\textbf{{{T['stop']}}} {tex(ses['stop'])}\\par", *([f"\\noindent\\textbf{{{T['late']}}} {tex(ses['late'])}\\par"] if ses.get("late") else []), f"\\noindent\\textbf{{{T['extra']}}} {tex(ses['extra'])}\\par"]
    t = read(path)
    new, n = re.subn(r"(?s)(%<plan>[^\n]*\n).*?(%</plan>)", lambda m: m.group(1) + "\n".join(L) + "\n" + m.group(2), t)
    if n != 1:
        raise SystemExit("guide.tex must contain one %<plan> ... %</plan> block")
    text = notes.guide(os.path.join(d, "slides.html"), tex, rep) if os.path.exists(os.path.join(d, "slides.html")) else ""  # no slides: no notes of earlier slides
    new, n = re.subn(r"(?s)(%<notes>[^\n]*\n).*?(%</notes>)", lambda m: m.group(1) + text + "\n" + m.group(2), new)
    if n != 1 and text:
        rep.error("guide.tex", "one block %<notes> ... %</notes> is needed: the notes of the slides are written there")
    lab = json.loads(read(os.path.join(d, "lab.json"))) if os.path.exists(os.path.join(d, "lab.json")) else {}
    routes = routes_table(lab)
    new, n = re.subn(r"(?s)(%<routes>[^\n]*\n).*?(%</routes>)", lambda m: m.group(1) + routes + m.group(2), new)
    if n != 1 and routes:
        rep.error("guide.tex", "one block %<routes> ... %</routes> is needed: the routes of lab.json are written there")
    if new != t:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)


# ------------------------------------------------------------------ programs
RUN_RE = re.compile(r"(?m)^[ \t]*%RUN\b(.*)$")


def programs(d, plan, lab, rep):
    """Everything that must run: code/ files, %RUN blocks in the documents, and the programs of the lab."""
    P = []
    for c in plan.get("code", []):
        P.append({"where": c["file"], "code": read(os.path.join(d, c["file"])), "input": c.get("input", []), "expect": c.get("output"), "fails": c.get("fails"), "engine": c.get("engine", True), "lang": "python" if c["file"].endswith(".py") else "csharp"})
    for name in ("summary.tex", "worksheet.tex", "guide.tex"):
        path = os.path.join(d, name)
        if not os.path.exists(path):
            continue
        t = read(path)
        for m in RUN_RE.finditer(t):
            at = f"{name}:{t[:m.start()].count(chr(10)) + 1}"
            b = CODE_RE.search(t, m.end())
            if not b:
                rep.error(at, "no code block after this %RUN line")
                continue
            o = dict(re.findall(r'(\w+)="((?:[^"\\]|\\.)*)"', m.group(1)))
            py = b.group(2) == "python"
            un = lambda s: s.replace('\\"', '"')  # noqa: E731
            code = labtool.used(d, o.get("use")) + "\n" + un(o.get("before", "")) + "\n" + b.group(3) + "".join((f"\nprint({un(c)})" if py else f"\nConsole.WriteLine({un(c)});") for c in deck.bars(o.get("call", "")) if c)
            P.append({"where": at, "code": code, "own": b.group(3), "input": deck.bars(un(o["in"])) if "in" in o else [], "expect": deck.bars(un(o["out"])) if "out" in o else None, "fails": o.get("fails"), "engine": True, "lang": "python" if py else "csharp"})
    if os.path.exists(os.path.join(d, "slides.html")):
        P += deck.programs(os.path.join(d, "slides.html"))
    if lab:
        P += labtool.programs(lab)
    return P


def shown_code(d, lab):
    """The code that students see and that is not in programs(): blocks without %RUN or 'run', and code with a mistake in the lab.
    It does not run, but it must not be a solution of a worksheet either, or use something that was not taught yet."""
    P = []
    for name in ("summary.tex", "worksheet.tex", "guide.tex"):
        path = os.path.join(d, name)
        if not os.path.exists(path):
            continue
        t = read(path)
        runs = {b.start() for b in (CODE_RE.search(t, m.end()) for m in RUN_RE.finditer(t)) if b}
        for b in CODE_RE.finditer(t):
            hidden = t[t.rfind("\n", 0, b.start()) + 1:b.start()].lstrip().startswith("%")
            lang = (b.group(2) or "csharp").lower()
            if b.start() not in runs and not hidden and lang in ("csharp", "python"):
                P.append({"where": f"{name}:{t[:b.start()].count(chr(10)) + 1}", "code": b.group(3), "lang": lang})
    if os.path.exists(os.path.join(d, "slides.html")):
        P += deck.programs(os.path.join(d, "slides.html"), run=False)
    return P + [{"where": f"lab {x['id']}", "code": x["code"]} for x in (lab or {}).get("exercises", []) if x.get("code") and x["type"] in ("debug", "choice")]


def run_python(P):
    """Runs every Python program (Python lessons) and returns the same fields as dotnet.run_programs."""
    def one(p):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "program.py")
            with open(path, "w", encoding="utf-8") as f:
                f.write(p["code"])
            with open(os.path.join(tmp, "in"), "w", encoding="utf-8", newline="\n") as f:
                f.write("".join(f"{q}\n" for q in p["input"]))
            o, e = (open(os.path.join(tmp, n), "w+", encoding="utf-8", errors="replace") for n in ("out", "err"))
            with o, e, open(os.path.join(tmp, "in"), encoding="utf-8") as given:
                r = subprocess.Popen([sys.executable, "-X", "utf8", "-I", path], stdin=given, stdout=o, stderr=e, cwd=tmp)
                end = time.time() + 10
                while r.poll() is None:  # a loop that never ends may also print without end
                    if time.time() > end or max(os.path.getsize(f.name) for f in (o, e)) > 2_000_000:
                        r.kill()
                        r.wait()
                        return {"compile": "", "error": "Timeout", "out": ""}
                    time.sleep(0.02)
                o.seek(0), e.seek(0)
                said, wrong = o.read(), e.read()
        last = (wrong.strip().split("\n") or [""])[-1]
        kind = (re.match(r"\w*", last).group(0) or f"exit code {r.returncode}") if r.returncode else ""
        return {"compile": last if kind in ("SyntaxError", "IndentationError", "TabError") else "", "error": kind, "out": said}
    with cf.ThreadPoolExecutor(6) as ex:
        return list(ex.map(one, P))


def compare(p, r, rep):
    """The result of the real language against what the lesson says."""
    w, norm = p["where"], lambda s: "\n".join(x.rstrip() for x in s.split("\n")).rstrip("\n")
    if p.get("fails"):  # a program that must not work: compile, or the name of an exception
        got = "compile" if r["compile"] else r["error"]
        if got != p["fails"]:
            rep.error(w, f"should fail with {p['fails']}, but: {got or 'it works'} {r['compile'][:160]}")
            return
        if got in ("compile", "Timeout"):
            return
    elif r["compile"]:
        return rep.error(w, "does not compile: " + r["compile"][:300])
    elif r["error"]:
        return rep.error(w, f"stops with {r['error']}")
    if p["expect"] is not None and norm(r["out"].split(p.get("after", "\0"))[-1]) != norm(text_of(p["expect"])):
        rep.error(w, f"prints {norm(r['out'].split(p.get('after', chr(0)))[-1])!r}, but the lesson says {norm(text_of(p['expect']))!r}")
    elif p.get("exact") and r["out"][:-1].split("\n")[-1] != text_of(p["expect"]).split("\n")[-1]:  # the lab compares returned values exactly
        rep.error(w, f"the solution returns a text with other spaces at its end than the lesson says: {r['out'][:-1]!r}")


def check_programs(P, rep, simulator=True):
    py = [p for p in P if p.get("lang") == "python"]
    for p, r in zip(py, run_python(py)):
        compare(p, r, rep)
    if py:
        print(f"      {len(py)} programs ran in Python")
    P = [p for p in P if p.get("lang") != "python"]
    if not P:
        return
    if not dotnet.available():
        rep.error("programs", "dotnet is not installed, so no program was checked with real C#")
        return
    if simulator and not shutil.which("node"):
        rep.error("programs", "node is not installed, so the lab simulator was not compared with real C#")
        simulator = False
    with cf.ThreadPoolExecutor(2) as ex:
        a, b = ex.submit(dotnet.run_programs, P), ex.submit(dotnet.run_engine, P if simulator else [])
        real, mine = a.result(), b.result() if simulator else [None] * len(P)
    for p, r, m in zip(P, real, mine):
        compare(p, r, rep)
        if m and p.get("engine", True):
            # What was printed is not compared when it is different in every run, or when the program never ends by itself
            free = re.search(r"\bRandom\b", dotnet._blank(p["code"])) or r["error"] in ("Timeout", "StackOverflowException")
            same = m["kind"] == "compile" and codes.right_reason(m["code"], r["compile"]) if r["compile"] else codes.same_end(r, m) and (bool(free) or m["out"] == r["out"])
            if m["code"] == "noMain" and not r["compile"]:  # only methods, and nothing that runs
                same = True
            if m["code"] == "noMain" and p["where"].startswith("code/") and re.search(r"\bmain\s*\(", dotnet._blank(p["code"]), re.I):
                rep.error(p["where"], "nothing in this file runs: Main must be written 'static void Main()'")
            if not same:
                rep.error(p["where"], f"the lab simulator disagrees with C#: simulator {m['kind']} {m['code']} {m['args']} {m['out']!r}, C# {r}")
    print(f"      {len(P)} programs ran in real C#" + (" and in the lab simulator" if simulator else ""))


# ------------------------------------------------------------------ building
def make(targets):
    """Builds all PDFs in parallel (the Makefile gives every lesson PDF its own minted cache)."""
    jobs = max(2, min(8, (os.cpu_count() or 4) // 3))
    try:
        r = subprocess.run(["make", "--no-print-directory", "-k", f"-j{jobs}", *targets], cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=400)
        said = r.stdout + r.stderr
        failed = set(re.findall(r"\*\*\* \[[^\]]*?(out/[^\s\]]+\.pdf)\]", said)) & set(targets) or (set(targets) if r.returncode else set())
    except subprocess.TimeoutExpired:
        said, failed = "timeout after 400 seconds", set(targets)
    for t in targets:
        log = os.path.join(ROOT, t[:-4] + ".log")
        full = open(log, encoding="utf-8", errors="replace").read() if os.path.exists(log) else ""
        over = [float(x) for x in re.findall(r"Overfull \\[hv]box \(([\d.]+)pt", full)]
        yield t, t not in failed and os.path.exists(os.path.join(ROOT, t)), re.findall(r"(?m)^! .*", full), over, bool(re.search(r"Reference .* undefined", full)), said


def build(d, plan, lab, rep):
    rel = place(d).replace("\\", "/")
    if rel.startswith("samples/"):
        return rep.error("build", "only a lesson inside src/ can be built")
    out = os.path.join(ROOT, "out", rel)
    os.makedirs(out, exist_ok=True)
    if not shutil.which("make"):
        return rep.error("build", "make is not installed, so no PDF and no student.zip was made")
    targets = []
    for name in ("guide", "summary", "worksheet"):
        f = os.path.join(d, name + ".tex")
        if os.path.exists(f):
            t = read(f)
            targets.append(f"out/{rel}/{name}.pdf")
            if "\\ifwithsols" in t:
                targets.append(f"out/{rel}/{name}_sols.pdf")
    for target, ok, bad, over, undef, said in make(targets):
        if not ok or bad:
            rep.error(target, "build failed: " + (" / ".join(bad[:3]) or said[-400:]))
        elif [x for x in over if x > 8]:
            rep.warn(target, f"content is {max(over):.0f}pt too large somewhere: look at the pages")
        if undef:
            rep.error(target, "undefined reference")
    student = [x for x, source in (("worksheet.pdf", "worksheet.tex"), ("lab.html", "lab.json")) if os.path.exists(os.path.join(d, source))]  # not what an earlier build left there, and not the summary: it explains the mistakes that the class will look for
    if os.path.exists(os.path.join(d, "slides.html")):
        targets.append(f"out/{rel}/slides.pdf")  # printed by deck.check_browser, only the review images are missing
    package = os.path.join(out, "student.zip")
    if not rep.errors:
        with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as z:
            for x in student:
                z.write(os.path.join(out, x), x)
            for c in plan.get("code", []):
                if c.get("student"):
                    z.write(os.path.join(d, c["file"]), c["file"])
    # a file that is open in another program may stay
    review = os.path.join(tempfile.gettempdir(), "lesson-review", os.path.basename(d))
    shutil.rmtree(review, ignore_errors=True)
    os.makedirs(review, exist_ok=True)
    try:
        import fitz
        from PIL import Image
        for t in targets:
            p = os.path.join(ROOT, t)
            if not os.path.exists(p):
                continue
            doc = fitz.open(p)
            pages = [q.get_pixmap(dpi=54 if "slides" in t else 70) for q in doc]
            if len(doc) > 1 and "slides" not in t:  # without the line with the number of the page
                end = max((b[3] for b in doc[-1].get_text("blocks") if b[3] < 0.92 * doc[-1].rect.height), default=0)
                if end < 0.2 * doc[-1].rect.height:
                    rep.warn(t, f"the last page ({len(doc)}) is almost empty: shorten the page before it")
            for k in range(0, len(pages), 6):
                ims = [Image.frombytes("RGB", (q.width, q.height), q.samples) for q in pages[k:k + 6]]
                w, h, cols = ims[0].width + 8, ims[0].height + 8, 3
                sheet = Image.new("RGB", (w * min(cols, len(ims)), h * ((len(ims) + cols - 1) // cols)), "#777777")
                for i, im in enumerate(ims):
                    sheet.paste(im, (w * (i % cols), h * (i // cols)))
                sheet.save(os.path.join(review, f"{os.path.basename(p)[:-4]}-{k // 6 + 1}.png"))
            print(f"      {t}: {len(pages)} pages")
    except ImportError:
        rep.warn("review", "PyMuPDF / Pillow are missing, so no page images were made")
    print("      no student package, because the build has errors" if rep.errors else f"      student package: out/{rel}/student.zip ({', '.join(student)})")
    print(f"      look at every image in {review}, and in the folders {os.path.basename(d)}-slides and {os.path.basename(d)}-lab beside it")
    return out, review


def new(subject, name):
    d = os.path.join(ROOT, "src", subject, "lessons", name)
    if os.path.exists(d):
        raise SystemExit(f"{d} already exists")
    shutil.copytree(os.path.join(SKILL, "templates"), d)
    scripts = os.path.relpath(os.path.join(ROOT, "scripts"), d).replace("\\", "/")  # a subject may be deeper: python/pythonA
    for f in glob.glob(os.path.join(d, "*.tex")):
        text = read(f).replace("../../../../scripts", scripts)
        with open(f, "w", encoding="utf-8", newline="\n") as h:
            h.write(text)
    log = os.path.join(os.path.dirname(d), "LOG.md")
    if not os.path.exists(log):
        shutil.copy(os.path.join(SKILL, "engine", "LOG.md"), log)
    print(f"created {os.path.relpath(d, ROOT)}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if len(a) < (3 if a[:1] == ["new"] else 2) or a[0] not in ("new", "check", "build", "lint", "reader", "times"):
        raise SystemExit(__doc__)
    if a[0] == "new":
        return new(a[1], a[2])
    if a[0] == "times":
        T, names = read_log(os.path.join(ROOT, "src", a[1], "lessons", "LOG.md")), TERMS["plan"]["kinds"]
        for kind, (n, planned, real) in T.items():
            print(f"{kind:8} {names[kind]:10} {n} parts, planned {planned / n:.1f}, real {real / n:.1f} minutes ({real / planned:.2f})")
        return print("" if T else "no lesson is in LOG.md yet")
    rep = Report()
    if a[0] == "reader":
        d = os.path.abspath(a[1])
        path = os.path.join(tempfile.gettempdir(), "lesson-review", os.path.basename(d) + "-student.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        lab = labtool.load(d, 1, Quiet(), lambda *q: None, lambda *q, **k: None) if os.path.exists(os.path.join(d, "lab.json")) else None
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(notes.student_text(d, json.loads(read(os.path.join(d, "lesson.json"))), lab))
        return print(f"written: {path}\nGive it to one new agent with the text of references/reviewer.md")
    if a[0] == "lint":
        for f in a[1:]:
            lint_tex(os.path.abspath(f), rep)
    else:
        d = os.path.abspath(a[1])
        package = os.path.join(ROOT, "out", place(d), "student.zip")
        if a[0] == "build" and os.path.exists(package):
            os.remove(package)  # also when this build stops with errors, nobody may send the package of an earlier one
        plan = check_plan(d, rep)
        sync_guide(d, plan, rep)
        for f in sorted(os.listdir(d)):
            if f.endswith((".tex", ".json", ".html")):
                left = [n for n, line in enumerate(read(os.path.join(d, f)).split("\n"), 1) if re.search(r"TODO|\btodo\b", line)]
                if left:
                    rep.error(f, f"still has TODO in lines {left[:8]}")
        for f in sorted(os.listdir(d)):
            if f.endswith(".tex"):
                lint_tex(os.path.join(d, f), rep)
        codes_of = set()
        slides = os.path.join(d, "slides.html")
        if os.path.exists(slides):
            deck.lint(slides, rep, lint_words, lint_code)
        for c in plan.get("code", []):
            codes_of.add(os.path.normpath(c["file"]))
        for f in sorted(codes_of | {os.path.relpath(f, d) for k in ("cs", "py") for f in glob.glob(os.path.join(d, "**", f"*.{k}"), recursive=True)}):  # also the classes that are only in use="..."
            lint_code(f.replace("\\", "/"), read(os.path.join(d, f)), 1, rep, "csharp" if f.endswith(".cs") else "python")
        lab = labtool.load(d, len(plan["goals"]), rep, lint_words, lint_code)
        rel = place(d)
        html = os.path.join(ROOT, "out", rel, "lab.html")
        with cf.ThreadPoolExecutor(3) as ex:
            P = programs(d, plan, lab, rep)
            allow = set(plan.get("allow", []))
            seen = P + shown_code(d, lab)
            originality.check_reuse(seen, ROOT, allow, rep, plan["title"])
            originality.check_stage(seen, plan.get("stage"), allow, rep)
            for p in P:  # the simulator runs in the lab and in the live programs of the slides
                p["engine"] = p.get("engine", True) and (bool(lab) or p.get("live", False))
            jobs = [ex.submit(check_programs, P, rep, any(p["engine"] and p.get("lang") != "python" for p in P))]
            if lab:
                labtool.write_html(lab, html, rep)
                jobs.append(ex.submit(labtool.check_browser, lab, html, rep))
            if os.path.exists(slides):
                show = os.path.join(ROOT, "out", rel, "slides.html")
                deck.write_html(d, plan, show)
                jobs.append(ex.submit(deck.check_browser, show, deck.programs(slides), rep))
            for j in jobs:
                j.result()
        if a[0] == "build" and not rep.errors:
            build(d, plan, lab, rep)
        elif a[0] == "build":
            print("not built: fix the errors first")
    print(f"{rep.errors} errors, {rep.warnings} warnings")
    sys.exit(bool(rep.errors))


if __name__ == "__main__":
    main()
