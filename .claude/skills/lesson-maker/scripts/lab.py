"""The interactive lab: reads lab.json, lists its programs, writes one offline HTML file and tests it in Chrome."""
import json, os, random, re, shutil, tempfile
from html import escape
from concurrent.futures import ThreadPoolExecutor

import dotnet

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "engine")
TYPES = {"predict", "trace", "fill", "parsons", "debug", "choice", "write", "verdict"}
ROUTES = ("guided", "regular", "challenge")
SECRET = ("solution", "bad", "distractors", "output", "fails")  # never copied into the student's file; the page finds the output by running the code


def text(v):
    return "\n".join(map(str, v)) if isinstance(v, list) else "" if v is None else str(v)  # an output may be written as a number


def used(d, names):
    """The classes of the lesson that a program needs: "code/Animals.cs" or several files with "|" between them."""
    code = []
    for n in (names or "").split("|"):
        if n:
            if not os.path.exists(os.path.join(d, n)):
                raise SystemExit(f"use=\"{names}\": the file {n} does not exist in the lesson")
            with open(os.path.join(d, n), encoding="utf-8-sig") as f:
                code.append(f.read().strip("\n"))
    return "\n\n".join(code)


def page(name, marks):
    """One offline HTML file: a page of engine/ with the simulator, the texts, the drawing and the data inside."""
    def part(n):
        with open(os.path.join(ENGINE, n), encoding="utf-8") as f:
            return f.read()
    out = part(name)
    marks = {"/*MEMORY*/": part("memory.css"), "/*ENGINE*/": part("csharp.js"), "/*MESSAGES*/": part("messages.js"), "/*VIEW*/": part("view.js"), **marks}
    for mark, value in marks.items():
        assert out.count(mark) == 1, mark
        out = out.replace(mark, value if mark == "/*SLIDES*/" else value.replace("</script", "<\\/script"))
    return out


def strings(v):
    """All texts inside a value of lab.json."""
    return [v] if isinstance(v, str) else [s for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else []) for s in strings(x)]


def tight(s):
    return re.sub(r"\s+", "", s).strip(";")


def gives_away(x, said, own=False):
    """Code in a text that students can read before they solve exercise x, and that is its solution. None if there is none.
    own: the text is a hint of x itself; elsewhere a name alone, such as count, says nothing."""
    parts = re.findall(r"`([^`]+)`", said)
    whole = [x["solution"]["text"]] if x["type"] == "debug" else [v for v in x["solution"].values() if re.search(r"\W", tight(v))] if x["type"] == "fill" else []
    if x["type"] == "predict" and own:  # the whole output, in the right order
        lines = [q.strip() for q in text(x["output"]).split("\n") if q.strip()]
        if len(lines) > 1 and re.search(r"[^A-Za-z0-9\n]+".join(map(re.escape, lines)) + r"(?![A-Za-z0-9])", said):
            return ", ".join(lines)
    for p in list(whole):  # a = a + b may also be written as a += b
        if m := re.fullmatch(r"\s*(\w+)\s*=\s*\1\s*([+\-*/])\s*([^+\-*/]+?);?\s*", p):
            whole.append(f"{m.group(1)} {m.group(2)}= {m.group(3)}")
    def alone(p):  # as a whole expression: i < n - 1 and i < n && ok do not give away i < n
        return any(not re.search(r"[A-Za-z0-9_.]$|(?:[+\-*/%]|&&|\|\|)\s*$", said[:m.start()]) and not re.match(r"[A-Za-z0-9_\[(]|\.[A-Za-z]|\s*(?:[+\-*/%]|&&|\|\|)\s*[A-Za-z0-9_(!]", said[m.end():]) for m in re.finditer(r"\s*".join(map(re.escape, tight(p))), said))
    if plain := next((p for p in whole if len(tight(p)) > 4 and alone(p)), None):  # also without the ` signs
        return plain.strip()
    if x["type"] == "debug":  # a piece of the corrected line that is not in the code with the mistake
        return next((p for p in parts if len(tight(p)) > 2 and tight(p) in tight(x["solution"]["text"]) and tight(p) not in tight(x["code"])), None)
    if x["type"] == "fill":
        return next((p for p in parts if len(tight(p)) > (2 if own else 4) and (own or re.search(r"\W", tight(p))) and tight(p) in map(tight, x["solution"].values())), None)
    if x["type"] == "write":
        body = [q for q in map(tight, x["solution"].split("\n")[1:]) if len(q) > 1]
        if len(body) > 2 and sum(q in tight(said) for q in body) >= len(body) - 1:  # the lines of the method, also with one line written in another way
            return said
        return next((p for p in [said] if len(tight(x["solution"])) > 20 and tight(x["solution"]) in tight(p)), None)
    return None


def load(d, goals, rep, lint_words, lint_code):
    path = os.path.join(d, "lab.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8-sig") as f:
        raw = f.read()
    lab = json.loads(raw)
    lint_words("lab.json", raw, rep)
    for m in re.findall(r"\$([^$\n\"]*\\[^$\n\"]*)\$", re.sub(r"`[^`\n]*`", "", raw)):
        rep.error("lab.json", f"the lab shows only simple maths such as $5$ or $i < n$, not ${m}$")
    seen = set()
    for s in strings([lab.get("trouble", []), lab.get("routes") or {}, lab.get("goals", []), lab.get("subtitle", ""), [[q["title"], q.get("text", "")] for q in lab.get("demos", [])]]):
        if part := next((q for q in re.findall(r"`([^`]*)`", s) if re.search("[\u0600-\u06ff]", q)), None):
            rep.error("lab.json", f"Arabic text inside code: {part[:60]}")
    for q in lab.get("demos", []):
        q["code"] = text(q["code"])
        lint_code(f"lab demo '{q['title']}'", q["code"], 1, rep)
        if q.get("use"):
            q["code"] = used(d, q["use"]) + "\n\n" + q["code"]
            if q.get("loop"):  # the line was counted in the code of lab.json
                q["loop"] += used(d, q["use"]).count("\n") + 2
    for q in lab.get("demos", []) + lab["exercises"]:
        for c in re.findall(r"(\w+)\s*\(", " ".join(q.get("watch") or [])):
            if c not in ("GetLength", "Substring", "IndexOf", "Contains", "Equals", "CompareTo", "LastIndexOf", "StartsWith", "EndsWith", "ToUpper", "ToLower", "Trim", "Abs", "Max", "Min", "Pow", "Sqrt", "Round", "Floor", "Ceiling"):
                rep.error("lab.json", f"'watch' cannot call {c}: it might change the program")
    for x in lab["exercises"]:
        w = f"lab {x.get('id')}"
        gone = [k for k in ("id", "type", "title", "goal", "where", "level", "text", "hints") if k not in x]
        if gone:
            raise SystemExit(f"{w}: '{gone[0]}' is missing")
        if x["id"] in seen:
            rep.error(w, "id used twice")
        seen.add(x["id"])
        if x["type"] not in TYPES:
            rep.error(w, f"unknown type {x['type']}")
        if x["goal"] not in range(1, goals + 1):
            rep.error(w, f"goal {x['goal']} does not exist")
        if len(x["hints"]) != 3:
            rep.error(w, "exactly three hints are needed")
        for k in ("code", "starter"):
            if k in x:
                x[k] = text(x[k])
        if x["type"] == "parsons":  # a piece of several lines is a list
            x["lines"], x["distractors"] = [text(q) for q in x["lines"]], [text(q) for q in x.get("distractors", [])]
        for i, t in enumerate(x.get("tests", []), 1):  # students see this code in the simulator
            for k in ("before", "after"):
                lint_code(f"{w} test {i} {k}", t.get(k) or "", 1, rep)
        if x.get("use"):  # the classes are shown above the exercise and added to every program and test
            x["classes"] = used(d, x["use"])
            for t in x.get("tests", []):
                t["before"] = x["classes"] + ("\n" + t["before"] if t.get("before") else "")
        if x["type"] == "verdict":
            if not x.get("lines") or any(not q.get("text") or not q.get("answer") for q in x["lines"]):
                rep.error(w, "every line needs 'text' and 'answer' (ok, compile, or the name of the exception)")
            elif len({q["answer"] for q in x["lines"]}) < 2:
                rep.warn(w, "all lines have the same answer")
        if x["type"] == "write":
            x["solution"] = text(x["solution"])
            x["bad"] = [text(b) for b in x.get("bad", [])]
            lint_code(w + " solution", x["solution"], 1, rep)
            lint_code(w + " starter", x.get("starter", ""), 1, rep)
        elif "code" in x and x["type"] != "debug":  # there the code has a mistake on purpose
            lint_code(w, x["code"], 1, rep)
        if x["type"] == "parsons":
            lint_code(w, "\n".join(x["lines"]), 1, rep)
        for t in x.get("tests", []):
            t["output"] = text(t.get("output"))
        if x["type"] in ("debug", "fill") and "solution" in x:
            lint_code(w + " solution", solved(x, x["solution"]), 1, rep)
        shown = [x[k] for k in ("code", "starter", "lines", "distractors", "solution", "tests", "watch", "output") if k in x and not (k == "lines" and x["type"] == "verdict")]
        if x["type"] == "verdict":
            shown.append([[q.get("text"), q.get("output")] for q in x.get("lines", [])])
        for s in strings(shown):
            if re.search("[\u0600-\u06ff]", s):
                rep.error(w, f"Arabic text inside code: {s.strip()[:60]}")
        gaps = re.findall(r"__(\d+)__", x["code"]) if x["type"] == "fill" else []
        if len(gaps) != len(set(gaps)):
            rep.error(w, "the same gap number is used twice: every gap needs its own number")
        if x["type"] in ("write", "fill", "debug") and not x.get("bad"):
            rep.error(w, "'bad' (at least one typical wrong answer) is missing, so the feedback is not tested")
        if x["type"] == "parsons" and len(x["lines"] + x.get("distractors", [])) < 3:
            rep.error(w, "parsons needs at least 3 lines to put in order")
        if x["type"] in ("write", "fill", "debug", "parsons") and not x.get("tests"):
            rep.error(w, "'tests' are missing")
        if x["type"] == "choice":
            if sum(bool(o.get("correct")) for o in x["options"]) != 1:
                rep.error(w, "exactly one correct option is needed")
            if any(not o.get("say") for o in x["options"]):
                rep.error(w, "every option needs 'say' (feedback)")
        for s in strings(x):
            if part := next((q for q in re.findall(r"`([^`]*)`", s) if re.search("[\u0600-\u06ff]", q)), None):
                rep.error(w, f"Arabic text inside code: {part[:60]}")
        for i, h in enumerate(x["hints"], 1):
            if part := gives_away(x, h, own=True):
                rep.error(w, f"hint {i} contains the solution: {part[:80]}")
    said = [("trouble", " ".join(strings(t))) for t in lab.get("trouble", [])] + [(f"demo '{q['title']}'", q.get("text", "")) for q in lab.get("demos", [])] + [(f"route {k}", r["text"]) for k, r in (lab.get("routes") or {}).items()] + [(f"the text of {x['id']}", x["text"]) for x in lab["exercises"]]
    said += [(f"a hint of {x['id']}", " ".join(x["hints"])) for x in lab["exercises"]]
    for at, s in said:  # students read these before they solve anything
        for x in lab["exercises"]:
            if (part := gives_away(x, s)) and at != f"a hint of {x['id']}":
                rep.error("lab", f"{at} gives away the solution of exercise {x['id']}: {part[:80]}")
    for g in range(1, goals + 1):
        if not any(x["goal"] == g for x in lab["exercises"]):
            rep.warn("lab", f"no exercise for goal {g}")
    in_class = {x["goal"] for x in lab["exercises"] if x["where"] == "class"}
    if lab.get("routes") and (gone := [k for k in ROUTES if k not in lab["routes"]]):
        rep.error("lab routes", f"the route '{gone[0]}' is missing: the class chooses between {', '.join(ROUTES)}")
    goal_of = {x["id"]: x["goal"] for x in lab["exercises"]}
    plan = os.path.join(d, "lesson.json")
    rounds = [set(s["goals"]) for ses in json.load(open(plan, encoding="utf-8-sig"))["sessions"] for s in ses["segments"] if s["kind"] == "lab"] if os.path.exists(plan) else []
    if rounds and not lab.get("routes"):
        rep.error("lab routes", f"'routes' is missing: {', '.join(ROUTES)}, with the exercises of every round")
    if len(rounds) == 1 and (two := [k for k, r in (lab.get("routes") or {}).items() if r.get("second")]):
        rep.error("lab routes", f"the route '{two[0]}' has a second round, but lesson.json has only one lab part")
    for name, r in (lab.get("routes") or {}).items():
        for part, goals_now in zip(("exercises", "second"), rounds):
            if early := [i for i in r.get(part, []) if i in goal_of and goal_of[i] not in goals_now]:
                rep.error("lab routes", f"the route '{name}' has {early[0]} (goal {goal_of[early[0]]}) in '{part}', but that round in lesson.json practises only {sorted(goals_now)}")
            if gone := goals_now - {goal_of.get(i) for i in r.get(part, [])}:
                rep.error("lab routes", f"lesson.json says that this round practises goal {min(gone)}, but the route '{name}' has no exercise for it in '{part}'")
    if gone := set().union(*rounds) - in_class:
        rep.error("lab", f"lesson.json says that goal {min(gone)} is practised in the lab, but no exercise for it has \"where\": \"class\"")
    home = {x["id"] for x in lab["exercises"] if x["where"] != "class"}
    for name, r in (lab.get("routes") or {}).items():
        if early := home & set(r["exercises"] + r.get("second", [])):
            rep.error("lab routes", f"the route '{name}' needs {min(early)} in class, but that is homework (move it to 'more')")
        if name not in ROUTES:
            rep.error("lab routes", f"there is no route '{name}' (only {', '.join(ROUTES)})")
        way = r["exercises"] + r.get("second", [])  # the exercises for students who finish early do not count
        for i in way + r.get("more", []):
            if i not in seen:
                rep.error("lab routes", f"exercise {i} does not exist")
        for g in sorted(in_class - {x["goal"] for x in lab["exercises"] if x["id"] in way}):
            rep.warn("lab routes", f"the route '{name}' has no exercise for goal {g}, which other students practise in class")
    return lab


def solved(x, answer):
    """The complete code of an exercise for a given answer (the same thing the page builds)."""
    if x["type"] == "write":
        return answer
    if x["type"] == "fill":
        return re.sub(r"__(\d+)__", lambda m: answer[m.group(1)], x["code"])
    if x["type"] == "parsons":
        return "\n".join(answer)
    if x["type"] == "debug":
        lines = x["code"].split("\n")
        lines[answer["line"] - 1] = answer["text"]
        return "\n".join(lines)


def programs(lab):
    P = []
    for q in lab.get("demos", []):
        P.append({"where": f"lab demo '{q['title']}'", "code": q["code"], "input": q.get("input", []), "expect": None, "fails": q.get("fails")})
    for x in lab["exercises"]:
        w = f"lab {x['id']}"
        whole = (x["classes"] + "\n\n" if x.get("classes") else "") + x.get("code", "")
        if x["type"] in ("predict", "trace"):
            P.append({"where": w, "code": whole, "own": x["code"], "input": x.get("input", []), "expect": x.get("output"), "fails": None})
        elif x["type"] == "verdict":
            for i, q in enumerate(x["lines"], 1):
                fails = None if q["answer"] == "ok" else q["answer"]
                P.append({"where": f"{w} line {i}", "code": whole + '\nConsole.WriteLine("@@");\n' + q["text"], "input": x.get("input", []), "expect": None if fails else text(q.get("output", "")), "fails": fails, "after": "@@\n"})
        elif x["type"] == "choice" and x.get("code") and x.get("runs", True):
            P.append({"where": w, "code": whole, "own": x["code"], "input": x.get("input", []), "expect": x.get("output"), "fails": x.get("fails")})
        elif x["type"] in ("write", "fill", "parsons", "debug"):
            code = solved(x, x["lines"] if x["type"] == "parsons" else x["solution"])
            if x["type"] == "debug" and x.get("tests"):  # the code with the mistake must fail in the way that the lesson says
                t = x["tests"][0]
                P.append({"where": f"{w} (the given code)", "code": (t["before"] + "\n" if t.get("before") else "") + x["code"] + (f"\nConsole.WriteLine({t['call']});" if t.get("call") else "") + ("\n" + t["after"] if t.get("after") else ""), "own": x["code"], "input": t.get("input", []), "expect": None, "fails": x.get("fails")})
            for i, t in enumerate(x.get("tests", []), 1):
                full = (t["before"] + "\n" if t.get("before") else "") + code + (f"\nConsole.WriteLine({t['call']});" if t.get("call") else "") + ("\n" + t["after"] if t.get("after") else "")
                P.append({"where": f"{w} test {i}", "code": full, "own": code, "input": t.get("input", []), "expect": text(t["output"]), "fails": None, "exact": bool(t.get("call")) and not t.get("after")})
    return P


def returned(lab, rep=None):
    """The output of a test does not say what the method returns (it may print something itself, and null prints nothing), so the page also gets the value."""
    T = [(x, t, (t["before"] + "\n" if t.get("before") else "") + solved(x, x["lines"] if x["type"] == "parsons" else x["solution"]) + f"\nConsole.WriteLine({t['call']});")
         for x in lab["exercises"] if x["type"] in ("write", "fill", "parsons", "debug") for t in x.get("tests", []) if t.get("call")]
    if not shutil.which("node"):
        return  # check_programs reports it
    for (x, t, code), r in zip(T, dotnet.run_engine([{"code": code, "input": t.get("input", [])} for _, t, code in T])):
        if not r["kind"]:
            t["returns"] = r.get("last")
            said, got = text(t.get("output")).split("\n"), r["out"][:-1].split("\n")  # with 'after' the output goes on, but the value is compared exactly here too
            if rep and t.get("after") and len(said) >= len(got) and got[-1] != said[len(got) - 1] and got[-1].rstrip() == said[len(got) - 1].rstrip():
                rep.error(f"lab {x['id']}", f"{t['call']} returns {got[-1]!r}, with other spaces at its end than the lesson says")
            inside = {q.strip() for q in re.split(r"[{},]", re.sub(r'"[^"]*"', "", t["returns"] or ""))}
            if rep and not t.get("after") and inside & set(re.findall(r"\bclass\s+(\w+)", code)):
                rep.error(f"lab {x['id']}", f"{t['call']} gives objects, and the lab compares only their class: print what is in them in 'after', or call a method of the object")


def write_html(lab, path, rep=None):
    lesson = json.loads(json.dumps(lab))
    returned(lesson, rep)
    for x in lesson["exercises"]:
        if x["type"] == "parsons":
            all_lines = x["lines"] + x.get("distractors", [])
            order = list(range(len(all_lines)))
            rnd = random.Random(x["id"])
            while len(order) > 1 and (order == sorted(order) or order[0] == 0):
                rnd.shuffle(order)
            x["extra"] = len(x.get("distractors", []))
            x["lines"] = ["\n".join(s.strip() for s in all_lines[i].split("\n")) for i in order]
        for k in SECRET:
            x.pop(k, None)
        for q in x["lines"] if x["type"] == "verdict" else []:
            q.pop("answer"), q.pop("output", None)  # the page finds the answers by running the lines
    data = json.dumps(lesson, ensure_ascii=False).replace("<", "\\u003c")  # no </script> and no <!-- inside the page
    html = page("lab.html", {"/*TITLE*/": escape(re.sub(r"[`*$]", "", lab["title"])), "/*DATA*/": data})
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)


SOLVE = r"""([x, kind, value]) => {
  const a = LAB[x.id];
  if (kind === 'empty') return [a.click(), a.box.querySelector('.fb').textContent];
  if (x.type === 'write') a.set(value);
  if (x.type === 'fill') a.set([...a.box.querySelectorAll('pre.fill input')].map(i => value[i.dataset.b]));
  if (x.type === 'debug') a.set([value.line - 1, value.text]);
  if (x.type === 'choice' || x.type === 'predict') a.set(value);
  if (x.type === 'verdict') a.set(value === null ? a.answers : a.answers.map((q, i) => i === value ? (q[0] === 'ok' ? ['compile', ''] : ['ok', '']) : q));
  if (x.type === 'trace') a.set(value === null ? a.answers.map(v => v === '' ? '-' : v) : a.answers.map((v, i) => i === value ? (/^'?[a-z]'?$/i.test(v) ? (v === v.toLowerCase() ? v.toUpperCase() : v.toLowerCase()) : '999') : v));
  if (x.type === 'parsons') {
    const left = a.get().map(q => q[0]), page = a.x.lines, r = [];
    value.forEach(t => { const i = left.findIndex(j => page[j] === t.split('\n').map(s => s.trim()).join('\n')); r.push([left[i], false]); left.splice(i, 1); });
    a.order(r.concat(left.map(i => [i, true])));
  }
  return [a.click(), a.box.querySelector('.fb').textContent];
}"""
EMPTY = r"""([code, input, watch, loop, filled]) => { // what is wrong with a tracing table (filled: students complete it)
  let t, n = 0; try { const vm = CS.start(CS.compile(code), input); t = new Trace(code, watch, loop, vm.prog); for (const s of vm.steps) { t.see(vm, s); if (++n > 3000) break; } } catch (e) { if (!t) return []; }
  if (filled && n > 3000) return ['the program has more than 3000 steps, so its tracing table is not complete: make it shorter'];
  if ((filled || loop) && !t.rows.length) return ['the tracing table has no rows' + (loop ? `: is there a loop in line ${loop}?` : '')];
  return t.rows.length ? watch.filter(w => t.rows.every(r => !r.v[w])).map(w => `the column ${w} of the tracing table is always empty: is it written correctly?`) : [];
}"""
CONTRAST = r"""() => {
  const lum = c => { const v = c.map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
  const rgb = s => { const m = s.match(/[\d.]+/g).map(Number); return m.length > 3 && m[3] === 0 ? null : m.slice(0, 3); }, bad = new Set();
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) {
    const e = n.parentElement; if (!n.textContent.trim() || !e.offsetParent || e.closest('script,style') || e.closest('button:disabled')) continue;
    const st = getComputedStyle(e); let b = e, bg = null; while (b && !(bg = rgb(getComputedStyle(b).backgroundColor))) b = b.parentElement; bg = bg || [255, 255, 255];
    const x = lum(rgb(st.color)), y = lum(bg), r = (Math.max(x, y) + .05) / (Math.min(x, y) + .05); if (r < 4.5) bad.add(e.className + ' ' + e.tagName + ' ' + r.toFixed(2) + ' ' + n.textContent.trim().slice(0, 20));
  } return [...bad];
}"""


def check_browser(lab, path, rep):
    """Opens the finished file in Chrome, in computer and phone width (at the same time), and does every exercise."""
    with ThreadPoolExecutor(2) as ex:
        for job in [ex.submit(check_width, lab, path, rep, *v) for v in (("computer", 1200), ("phone", 360))]:
            job.result()


def launch(p):
    """Chrome, Edge, or the browser of Playwright; None if there is none."""
    for channel in ("chrome", "msedge", None):
        try:
            return p.chromium.launch(channel=channel) if channel else p.chromium.launch()
        except Exception:  # this browser is not installed
            continue


def check_width(lab, path, rep, name, width):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        rep.error("lab", "playwright is not installed (pip install playwright), so the lab was not tested in a browser")
        return
    shots = os.path.join(tempfile.gettempdir(), "lesson-review", os.path.basename(os.path.dirname(path)) + "-lab")
    os.makedirs(shots, exist_ok=True)
    done = 0
    with sync_playwright() as p:
        browser = launch(p)
        if not browser:
            rep.error("lab", "no Chrome or Edge was found, so the lab was not tested in a browser")
            return
        page = browser.new_context(viewport={"width": width, "height": 850}, reduced_motion="reduce").new_page()
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("request", lambda r: requests.append(r.url) if not r.url.startswith(("file:", "data:")) else None)
        page.goto("file:///" + os.path.abspath(path).replace("\\", "/"))
        if errors:
            rep.error(f"lab ({name})", f"the page does not start: {errors[0]}")
            browser.close()
            return

        def wide(when):
            over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            if over > 1:
                rep.error(f"lab ({name})", f"the page is {over}px too wide {when}")
        wide("at the start")
        for i, q in enumerate(lab.get("demos", [])):
            page.click(f"#demos button >> nth={i}")
            steps = 0
            while page.is_enabled("#step") and steps < 400:
                page.click("#step") if steps < 3 else page.evaluate("document.querySelector('#step').click()")
                steps += 1
            if page.is_enabled("#step"):  # a long program: to the end, or to the limit of the page
                page.click("#run")
            say = page.inner_text("#say")
            if ("\u2717" in say) != bool(q.get("fails")):
                rep.error(f"lab demo '{q['title']}'", f"ended with: {say}")
            page.click("#reset")  # and a picture from the middle of the run
            for _ in range(steps * 2 // 3):
                page.evaluate("document.querySelector('#step').click()")
            page.locator("#sim").screenshot(path=os.path.join(shots, f"{name}-demo{i + 1}.png"))
            wide(f"after demo {i + 1}")
        asked = 0
        for i, q in enumerate(lab.get("demos", [])):  # the guessing mode must ask, and accept an answer
            page.click(f"#demos button >> nth={i}")
            page.check("#guess")
            for _ in range(120):
                if page.is_visible("#ask"):
                    asked += 1
                    if asked == 1:
                        page.locator("#sim").screenshot(path=os.path.join(shots, f"{name}-guess.png"))
                    page.click("#ask button >> nth=0")
                    if not page.inner_text("#score").endswith(f" {asked}"):
                        rep.error("lab", f"the guessing mode did not count the answer: {page.inner_text('#score')}")
                    break
                if not page.is_enabled("#step"):
                    break
                page.evaluate("document.querySelector('#step').click()")
            page.uncheck("#guess")
        for q in lab.get("demos", []) + [x for x in lab["exercises"] if x["type"] == "trace"] if name == "computer" else []:
            for c in page.evaluate(EMPTY, [(q["classes"] + "\n\n" if q.get("classes") else "") + q["code"], q.get("input", []), q.get("watch") or [], q["loop"] + (q["classes"].count("\n") + 2 if q.get("classes") else 0) if q.get("loop") else None, q.get("type") == "trace"]):
                rep.error(f"lab {q.get('id') or q['title']}", c)
        for x in lab["exercises"]:
            w = f"lab {x['id']} ({name})"
            go = lambda kind, v=None: page.evaluate(SOLVE, [{"id": x["id"], "type": x["type"]}, kind, v])  # noqa: E731,B023
            cls, msg = go("empty")
            if cls != "fb":
                rep.error(w, f"an empty answer is graded: {msg}")
            if x["type"] == "choice":
                good = next(i for i, o in enumerate(x["options"]) if o.get("correct"))
                bad = [i for i in range(len(x["options"])) if i != good]
            elif x["type"] == "predict":
                good = page.evaluate("([c, i]) => CS.run(c, i).out", [(x["classes"] + "\n\n" if x.get("classes") else "") + x["code"], x.get("input", [])])
                good = good if good.strip() else "-"
                bad = [text(b["answer"]) for b in x.get("wrong", [])] + ["zzz" if good.strip() != "zzz" else "yyy"]
            elif x["type"] == "verdict":
                good, bad = None, list(range(len(x["lines"])))
            elif x["type"] == "trace":
                good, bad = None, page.evaluate("id => { const v = LAB[id].answers, i = v.findIndex(q => /^'?[a-z]'?$/i.test(q)); return i < 0 ? [0] : [0, i]; }", x["id"])  # also 'A' for 'a'
            elif x["type"] == "parsons":
                good, bad = x["lines"], [x["lines"][::-1]]
            else:
                good, bad = x["solution"], x["bad"]
                if x["type"] == "debug" and page.evaluate("id => { const x = L.exercises.find(q => q.id === id); return grade(x.code, Object.assign({}, x, { tests: x.tests.slice(0, 1) })).ok; }", x["id"]):
                    rep.error(w, "the code that is given passes the first test, so there is no mistake to find in it")
            if x["type"] == "write" and x.get("starter") and page.evaluate("s => !(CS.headers(s) || CS.headers(s + '\\n{\\n}'))", text(x["starter"])):
                rep.error(w, "the code in 'starter' has a mistake, so the lab cannot check that the definition stays as it is")
            for b in bad:
                cls, msg = go("answer", b)
                if cls != "fb no" or len(msg) < 15:
                    rep.error(w, f"a wrong answer got '{cls}' {msg}: {str(b)[:80]}")
                elif name == "computer" and x["type"] in ("write", "fill", "debug", "verdict"):
                    print(f"      feedback {x['id']}: {msg[:150]}".replace("\n", " "))
            cls, msg = go("answer", good)
            if cls != "fb ok":
                rep.error(w, f"the correct answer got '{cls}': {msg}")
            done += 1
            n = page.evaluate("id => { const b = LAB[id].box, h = [...b.querySelectorAll('button')].find(q => /\\u062a\\u0644\\u0645\\u064a\\u062d/.test(q.textContent)); for (let i = 0; i < 5; i++) h.click(); return b.querySelectorAll('.hint').length; }", x["id"])
            if n != 3:
                rep.error(w, f"{n} hints instead of 3")
        wide("after the exercises")
        solved_all = page.evaluate("LAB && L.exercises.every(x => P[x.id].ok)")
        if not solved_all:
            rep.error(f"lab ({name})", "not every exercise is marked as solved")
        page.reload()
        if not page.evaluate("L.exercises.every(x => P[x.id].ok)"):
            rep.error(f"lab ({name})", "the progress is lost after a reload")
        small = page.evaluate("[...document.querySelectorAll('button,select,input')].filter(b => b.offsetParent && b.getBoundingClientRect().height < 24).length")
        if small:
            rep.error(f"lab ({name})", f"{small} controls are smaller than 24px")
        nolabel = page.evaluate("[...document.querySelectorAll('input,textarea,select')].filter(b => b.offsetParent && !b.labels.length && !b.getAttribute('aria-label')).map(b => b.id)")
        if nolabel:
            rep.error(f"lab ({name})", f"fields without a label: {nolabel}")
        for c in page.evaluate(CONTRAST):
            rep.error(f"lab ({name})", f"contrast below 4.5: {c}")
        for _ in range(9):
            page.evaluate("document.querySelector('#large').click()")
        wide("with large text")
        for _ in range(9):
            page.evaluate("document.querySelector('#small').click()")
        page.evaluate("document.querySelector('#large').click(); document.querySelector('#large').click()")
        page.screenshot(path=os.path.join(shots, f"{name}.png"), full_page=True)
        if errors:
            rep.error(f"lab ({name})", f"JavaScript errors: {errors[:3]}")
        if requests:
            rep.error(f"lab ({name})", f"the page loads from the network: {requests[:3]}")
        browser.close()
    print(f"      lab: {done} exercises tested in the browser, {name} width, screenshots in {shots}")
