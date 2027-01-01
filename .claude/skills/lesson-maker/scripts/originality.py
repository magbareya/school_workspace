"""Two checks on the programs of a lesson: is an example already a question or a solution somewhere in the repository,
and does it use something that the class has not learned yet (engine/concepts.json)."""
import collections, glob, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = re.compile(r"\\begin\{minted\}(?:\[[^\]]*\])?\{(csharp|python)\}\n?(.*?)\\end\{minted\}", re.S)
METHOD = re.compile(r"\b(?:public|private|protected|static)\b[\w\s\[\],]*?\b(\w+)\s*\([^(){};]*\)\s*(?::\s*(?:base|this)\s*\([^{}]*\)\s*)?\{")
TOKEN = re.compile(r'\$?"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'|\d+(?:\.\d+)?|[A-Za-z_]\w*|\+\+|--|[-+*/%<>=!]=|&&|\|\||\S')
KEEP = set("int double bool char string void static public private protected class interface if else while for return new true false null this base const virtual override abstract is as object Console WriteLine Write ReadLine Math Length Parse Substring IndexOf ToString Equals CompareTo GetLength Abs Max Min Pow Sqrt Random Next".split())
KEEP_PY = set("int float str bool list def return if elif else while for in range and or not True False None is len print input append sum max min abs round".split())
COMMON = {"Main", "ToString", "Equals", "CompareTo", "Print", "Add", "Sum", "Max", "Min", "Count", "Average", "Swap", "Run", "Show", "Foo", "Test"}


def bare(code):
    """The code without comments."""
    return re.sub(r'("(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\')|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or " ", code, flags=re.S)


def body(code, start):
    depth = 0
    for i in range(start, len(code)):
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        if depth == 0:
            return code[start:i + 1]
    return code[start:]


def shape(code):
    """The tokens with every invented name replaced by its number of appearance: renaming variables changes nothing."""
    names, out = {}, []
    for t in TOKEN.findall(bare(code)):
        out.append(names.setdefault(t, f"v{len(names)}") if re.match(r"[A-Za-z_]", t) and t not in KEEP else t)
    return out


def py_lines(code):
    """(indentation, text) of every line of a Python program, without comments and empty lines."""
    code = re.sub(r'("(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')|#[^\n]*', lambda m: m.group(1) or "", code)
    return [(len(s) - len(s.lstrip()), s.strip()) for s in code.expandtabs(4).split("\n") if s.strip()]


def py_shape(lines):
    """As shape(), for Python: the indentation is a part of the program."""
    names, out, deep = {}, ["python"], [lines[0][0]] if lines else []
    for ind, s in lines:
        if ind > deep[-1]:
            deep.append(ind)
            out.append(">")
        while ind < deep[-1] and len(deep) > 1:
            deep.pop()
            out.append("<")
        out += [names.setdefault(t, f"v{len(names)}") if re.match(r"[A-Za-z_]", t) and t not in KEEP_PY else t for t in TOKEN.findall(s)] + [";"]
    return out


def parts(code, lang):
    """([(name, shape) of every method], shape of the whole code)"""
    if lang != "python":
        return [(n, tuple(shape(b))) for n, b in methods(code)], tuple(shape(code))
    lines, found = py_lines(code), []
    for i, (ind, s) in enumerate(lines):
        if m := re.match(r"def\s+(\w+)", s):
            end = next((k for k in range(i + 1, len(lines)) if lines[k][0] <= ind), len(lines))
            found.append((m.group(1), tuple(py_shape([(ind, s[m.end():]), *lines[i + 1:end]]))))
    return found, tuple(py_shape(lines))


def methods(code):
    code = bare(code)
    for m in METHOD.finditer(code):
        yield m.group(1), body(code, m.end() - 1)


def simple(name):
    """Names that say nothing about the task."""
    return name in COMMON or re.match(r"(Get|Set|Is|Has)[A-Z]|(get|set|is|has)_", name) or not re.match(r"[A-Z][a-z0-9]+[A-Z]|[a-z0-9]+_[a-z]", name)


def questions(root, title=None):
    """(place, code, language) of every program that is a question or a solution. The explanations of the book do not count."""
    for p in glob.glob(os.path.join(root, "src", "**", "*.*"), recursive=True) + glob.glob(os.path.join(root, "bagrut_questions", "**", "*.tex"), recursive=True):
        q = os.path.relpath(p, root).replace("\\", "/")
        if not p.endswith((".tex", ".cs", ".py")) or "/lessons/" in q and not other_worksheet(p, title) or "/lessonNotes/" in q or "/topicPlans/" in q:
            continue
        with open(p, encoding="utf-8-sig", errors="replace") as f:
            t = f.read()
        if not p.endswith(".tex"):
            yield q, t, "python" if p.endswith(".py") else "csharp"
            continue
        t = re.sub(r"(?m)^[ \t]*%.*$", "", t)
        spans = [(0, len(t))] if "/book/" not in q else [m.span() for m in re.finditer(r"\\begin\{chapterExs\}.*?\\end\{chapterExs\}", t, re.S)]
        for a, b in spans:
            for m in CODE.finditer(t, a, b):
                yield f"{q}:{t[:m.start(2)].count(chr(10)) + 1}", m.group(2), m.group(1)
            for m in re.finditer(r"\\textenglish\{((?:\w|\\_)+)(?:\([^{}]*\))?\}", t[a:b]):  # names in the text of a question
                yield f"{q}:{t[:a + m.start()].count(chr(10)) + 1}", m.group(1).replace("\\_", "_"), "name"


def other_worksheet(path, title):
    """Is this the worksheet of another lesson than the one with this title?"""
    plan = os.path.join(os.path.dirname(path), "lesson.json")
    if not os.path.basename(path).startswith("worksheet") or not os.path.exists(plan):
        return False
    with open(plan, encoding="utf-8-sig") as f:
        return json.load(f).get("title") != title


def loops(code):
    """The shape of every loop that is not inside another loop: a solution may be shown without its method."""
    code, i = bare(code), 0
    while m := re.compile(r"\b(?:for|while)\s*\(").search(code, i):
        k, depth = m.end(), 1
        while k < len(code) and depth:
            depth += {"(": 1, ")": -1}.get(code[k], 0)
            k += 1
        block = re.compile(r"\s*\{").match(code, k)
        end = block.end() - 1 + len(body(code, block.end() - 1)) if block else k
        if block:
            yield tuple(shape(code[m.start():end]))
        i = end


def results(code, shown=False):
    """The shape of every expression that is the whole solution of a method (return ...;). shown: also of what an example prints or keeps."""
    code = bare(code)
    for m in re.finditer(r"\breturn\b([^;{}]+);" + (r"|\bWrite(?:Line)?\s*\(([^;{}]+)\)\s*;|(?<![=!<>+\-*/%])=(?!=)([^;{}]+);" if shown else ""), code):
        if shown or re.search(r"\{\s*$", code[:m.start()]) and re.match(r"\s*\}", code[m.end():]):
            s = tuple(shape(next(g for g in m.groups() if g)))
            if len(s) >= 8:
                yield s


def check_reuse(programs, root, allow, rep, title=None):
    names, shapes, exact, rounds, short = (collections.defaultdict(list) for _ in range(5))  # of this worksheet: the loops, and the methods that only return an expression
    def read(p):  # a program without methods is compared as it is shown, without the code that only tests it
        found, whole = parts(p["code"], p.get("lang", "csharp"))
        mine = parts(p.get("own", p["code"]), p.get("lang", "csharp"))
        return found, mine[1] if not mine[0] else None

    def learn(at, found, whole):
        for n, s in found:
            names[n].append(at)
            shapes[s].append(at)
            exact[n, s].append(at)
        if whole:
            shapes[whole].append(at)
    for at, code, lang in questions(root, title):
        if lang == "name":
            names[code].append(at)
        else:
            learn(at, *read({"code": code, "lang": lang}))
    for p in programs:  # the questions of this lesson
        if p["where"].startswith("worksheet.tex"):
            learn(p["where"], *read(p))
            for s in loops(p["code"]) if p.get("lang") != "python" else []:
                rounds[s].append(p["where"])
            for s in results(p["code"]) if p.get("lang") != "python" else []:
                short[s].append(p["where"])
    said = set()

    def warn(where, key, text):
        if key not in said and key not in allow:
            said.add(key)
            rep.warn(where, text)
    for p in programs:
        mine = p["where"].startswith("worksheet.tex")  # a question is not compared with itself
        near = lambda s: len(s) >= 30 or len(s) >= 12 and any(q.startswith("worksheet.tex") for q in shapes.get(s, []))  # noqa: E731  a short method may look like another one by chance, but not in the same lesson
        at = lambda places: next((q for q in places if not (mine and q.startswith("worksheet.tex"))), None)  # noqa: E731,B023
        found, whole = read(p)
        for n, s in found:
            if (near(s) or len(s) >= 12 and n not in COMMON and at(exact.get((n, s), []))) and s in shapes and at(shapes[s]):
                warn(p["where"], n, f"'{n}' is the same code as in {at(shapes[s])}. Change the example, or add \"{n}\" to 'allow' in lesson.json")
            elif not simple(n) and n in names and at(names[n]):
                warn(p["where"], n, f"the name '{n}' is used in {at(names[n])}: is it the same question? If not, add \"{n}\" to 'allow' in lesson.json")
        for s in loops(p.get("own", p["code"])) if not mine and p.get("lang") != "python" else []:
            if s in rounds and not any(n in said for n, _ in found):
                warn(p["where"], p["where"], f"the loop is the same as in {rounds[s][0]}. Change the example, or add \"{p['where']}\" to 'allow' in lesson.json")
        for s in results(p.get("own", p["code"]), True) if not mine and p.get("lang") != "python" else []:
            if s in short and not any(n in said for n, _ in found):
                warn(p["where"], p["where"], f"the expression is the whole solution in {short[s][0]}. Change the example, or add \"{p['where']}\" to 'allow' in lesson.json")
        if whole and near(whole) and whole in shapes and at(shapes[whole]):
            warn(p["where"], p["where"], f"the same code is in {at(shapes[whole])}. Change the example, or add \"{p['where']}\" to 'allow' in lesson.json")


# ------------------------------------------------------------------ what the class has learned
with open(os.path.join(HERE, "..", "engine", "concepts.json"), encoding="utf-8") as f:
    STAGES = json.load(f)


def nested(code):
    """Is there a loop inside a loop, at any depth?"""
    def end(i, a, b):
        depth = 0
        for k in range(i, len(code)):
            depth += {a: 1, b: -1}.get(code[k], 0)
            if depth == 0:
                return k + 1
        return len(code)
    for m in re.finditer(r"\b(?:for|while)\s*(?=\()", code):
        start = i = end(m.end(), "(", ")")
        while h := re.compile(r"\s*(?:if|for|while)\s*(?=\()").match(code, i):  # without braces
            i = end(h.end(), "(", ")")
        rest = code[i:].lstrip()
        stop = end(len(code) - len(rest), "{", "}") if rest.startswith("{") else i
        if re.search(r"\b(?:for|while)\s*\(", code[start:stop]):
            return True
    return False


def concepts(code):
    """The ids of everything in concepts.json that the code uses."""
    inside = lambda m: '$"" ' + "".join(f";{q};" for q in re.findall(r"\{([^{}]*)\}", re.sub(r"\{\{|\}\}", "", m.group(0))))  # noqa: E731  the expressions of $"{...}" are code
    code = re.sub(r'\$"(?:\\.|[^"\\\n])*"', inside, bare(code))
    code = re.sub(r'(?<!\$)"(?:\\.|[^"\\\n])*"', '""', re.sub(r"'(?:\\.|[^'\\\n])+'", "'c'", code))
    return {c["id"] for c in STAGES["concepts"] if (nested(code) if c["id"] == "nested" else re.search(c["find"], code, re.S))}


def check_stage(programs, stage, allow, rep):
    order = STAGES["order"]
    programs = [p for p in programs if p.get("lang") != "python"]
    if not programs:
        return
    if stage not in order:
        rep.error("plan", f"'stage' must say how far the class is: {', '.join(order)}")
        return
    late = {c["id"]: c for c in STAGES["concepts"] if order.index(c["from"]) > order.index(stage) and c["id"] not in allow}
    seen = {}
    for p in programs:
        if p.get("fails") != "compile":
            for i in concepts(p["code"]) & set(late):
                seen.setdefault(i, []).append(p["where"])
    for i, places in seen.items():
        rep.warn(places[0], f"uses {late[i]['name']}, taught in {late[i]['from']}, but the lesson is at {stage}" + (f" (and {len(places) - 1} more places)" if len(places) > 1 else "") + f". Change it, or add \"{i}\" to 'allow' in lesson.json")
