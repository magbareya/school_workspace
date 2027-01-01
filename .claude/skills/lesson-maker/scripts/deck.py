"""The slides: reads slides.html (one <section> for each slide), writes one offline HTML deck, tests it in Chrome and prints it as PDF."""
import html, json, os, re, tempfile

from lab import launch, CONTRAST, page as make_page, used

ATTR = r'(?:\s+[\w-]+(?:="(?:[^"\\]|\\.)*")?)*'
PRE = re.compile(rf"<pre\b({ATTR})\s*>\n?(.*?)</pre>", re.S)
SECTION = re.compile(r"<section\b[^>]*>(.*?)</section>", re.S)
NOTES = re.compile(r"<aside\b[^>]*>(.*?)</aside>", re.S)
MATH = {r"\rightarrow": "→", r"\leftarrow": "←", r"\leq": "≤", r"\geq": "≥", r"\neq": "≠", r"\cdot": "·", r"\times": "×", r"\%": "%"}
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine", "terms.json"), encoding="utf-8") as f:
    WORDS = json.load(f)["slides"]
TIMED = {"recall", "check", "solo", "pair", "lab", "exit"}


def attrs(s):
    """`run out="3" call="F(\\"ab\\")"` -> dict; \\" inside a value is a quote, a name alone is True."""
    return {m.group(1): True if m.group(2) is None else m.group(2).replace('\\"', '"') for m in re.finditer(r'([\w-]+)(?:="((?:[^"\\]|\\.)*)")?', s)}


def bars(s):
    """The parts between | signs; \\| is a real | (for example in the operator ||)."""
    return [x.replace("\\|", "|") for x in re.split(r"(?<!\\)\|", s)]


def read(path):
    """The file without comments; line numbers stay as they are."""
    with open(path, encoding="utf-8-sig") as f:
        return re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), f.read(), flags=re.S)


def count(path):
    return 1 + len(SECTION.findall(read(path)))  # the title slide is made from lesson.json


def full(a, code, d):
    """The complete program of a <pre run>: the classes of use="code/X.cs", what comes before the block, the block, and a print for every call."""
    py = a.get("lang") == "python"
    show = "\nprint({})" if py else "\nConsole.WriteLine({});"
    return (used(d, a["use"]) + "\n\n" if a.get("use") else "") + (a["before"] + "\n" if a.get("before") else "") + code.rstrip("\n") + "".join(show.format(c) for c in bars(a.get("call", "")) if c)


def programs(path, run=True):
    """The programs that run, or (run=False) the code that is only shown."""
    t, P = read(path), []
    if not run:
        return [{"where": f"slides.html:{t[:m.start()].count(chr(10)) + 1}", "code": m.group(2), "lang": a.get("lang", "csharp")} for m in PRE.finditer(t) for a in [attrs(m.group(1))] if not a.get("run") and a.get("lang", "csharp") in ("csharp", "python")]
    for m in PRE.finditer(t):
        a = attrs(m.group(1))
        if a.get("run"):
            P.append({"where": f"slides.html:{t[:m.start()].count(chr(10)) + 1}", "code": full(a, m.group(2), os.path.dirname(path)), "own": m.group(2), "input": bars(a["in"]) if "in" in a else [], "expect": bars(a["out"]) if "out" in a else None, "fails": a.get("fails"), "engine": True, "live": bool(a.get("live")), "lang": a.get("lang", "csharp")})
    return P


def lint(path, rep, lint_words, lint_code):
    t = read(path)
    line = lambda i: t[:i].count("\n") + 1  # noqa: E731
    for m in PRE.finditer(t):
        a = attrs(m.group(1))
        lint_code("slides.html", m.group(2).rstrip("\n"), line(m.start(2)), rep, a.get("lang", "csharp"))
        for k in ("before", "call"):  # a live run shows them too
            lint_code("slides.html", str(a.get(k) or ""), line(m.start()), rep, a.get("lang", "csharp"))
        if a.get("live") and (not a.get("run") or a.get("lang") == "python"):
            rep.error(f"slides.html:{line(m.start())}", "'live' needs 'run' and C#")
    for m in re.finditer(r"<cells\b[^>]*>(.*?)</cells>", t, re.S):
        if any(ord(c) > 0xffff for c in html.unescape(m.group(1))):
            rep.error(f"slides.html:{line(m.start())}", "a symbol in <cells> takes two places in a C# string, so the indexes of the drawing would be wrong")
    if len(re.findall(r"<pre\b", t)) != len(PRE.findall(t)):
        rep.error("slides.html", "a <pre> has attributes that cannot be read (write them as name=\"value\", with \\\" for a quote inside)")
    prose = PRE.sub(lambda m: "\n" * m.group(0).count("\n"), t)
    lint_words("slides.html", prose, rep)
    for n, s in enumerate(prose.split("\n"), 1):
        if part := next((q for q in re.findall(r"`([^`]*)`", s) if re.search("[\u0600-\u06ff]", q)), None):
            rep.error(f"slides.html:{n}", f"Arabic text inside code: {part[:60]}")
        s = re.sub(r"`[^`]*`|\$[^$]*\$|<[^<>]*>", " \\\\ ", s)
        for m in re.finditer(r"(?<![\w.])(\d+)(?![\w.])", s):
            if re.search("[\u0600-\u06ff]", s):
                rep.warn(f"slides.html:{n}", f"bare number {m.group(1)}: write ${m.group(1)}$")
    for m in re.finditer(rf"<ol\b({ATTR})\s*>(.*?)</ol>", t, re.S):
        a, n = attrs(m.group(1)), len(re.findall(r"<li\b", m.group(2)))
        if "vote" in str(a.get("class", "")).split() and (n > 6 or str(a.get("right")) not in "ABCDEF"[:n] or len(str(a.get("right"))) != 1):
            rep.error(f"slides.html:{line(m.start())}", f"a vote needs right=\"...\" with the letter of one of its {n} options (at most 6)")
    for i, m in enumerate(SECTION.finditer(t), 2):
        if len(re.findall(r"<h2\b", m.group(1))) != 1:
            rep.error(f"slides.html:{line(m.start())}", f"slide {i} needs exactly one <h2>")
        words = re.sub(r"<[^<>]*>|[`$]", " ", PRE.sub(" ", NOTES.sub(" ", m.group(1)))).split()
        if len(words) > 75:
            rep.warn(f"slides.html:{line(m.start())}", f"slide {i} has {len(words)} words: the class reads or listens, not both")


def rich(s):
    """`code`, $5$ and **bold** in the text between tags; tags stay as they are."""
    keep = []

    def hold(h):
        keep.append(h)
        return f"\x00{len(keep) - 1}\x00"

    def maths(m):
        x = re.sub(r"\\text\{([^{}]*)\}", r"\1", m.group(1))
        for a, b in MATH.items():
            x = x.replace(a, b)
        if "\\" in x:
            raise SystemExit(f"slides.html: this maths is not known to the slides: ${m.group(1)}$")
        return hold(f'<span class="m">{html.escape(x)}</span>')
    s = re.sub(r"`([^`]+)`", lambda m: hold(f"<code>{html.escape(m.group(1))}</code>"), s)
    s = re.sub(r"\$([^$\n]+)\$", maths, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    while "\x00" in s:
        s = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m.group(1))], s)
    return s


def step(a, *names):
    """The class (with "step" from either way of writing it) and the number of the step."""
    c = " ".join([*names, *(a.get("class") or "").split()] + (["step"] if a.get("step") else []))
    return f' class="{c}"' + (f' data-step="{a["data-step"]}"' if a.get("data-step") else "")


def pre(m, d):
    a, code = attrs(m.group(1)), m.group(2).rstrip("\n")
    q = lambda v: html.escape(v, quote=True).replace("\n", "&#10;")  # noqa: E731
    o = f'{step(a, *([] if chr(10) in code else ["one"]))} data-src="{q(code)}"' + (' data-lang="python"' if a.get("lang") == "python" else "")
    if a.get("focus"):
        o += f' data-focus="{a["focus"]}"'
    if a.get("live"):
        o += f' data-full="{q(full(a, code, d))}" data-in="{q(json.dumps(bars(a["in"]) if "in" in a else []))}"' + (f' data-watch="{q(a["watch"])}"' if a.get("watch") else "") + (f' data-memory="{a["memory"]}"' if a.get("memory") else "")
    return f"<pre{o}></pre>" + (f'<button class="golive">{WORDS["live"]}</button>' if a.get("live") else "")


def cells(m):
    a, word = attrs(m.group(1)), html.unescape(m.group(2))
    var = f'<td class="var">{a["var"]}</td>' if a.get("var") else ""
    row = lambda c, x: f'<tr{c}>{x}</tr>'  # noqa: E731
    return f'<div{step(a, "cells")}><table>' + row(' class="idx"', ("<td class=\"var\"></td>" if var else "") + "".join(f"<td>{i}</td>" for i in range(len(word)))) + row("", var + "".join(f"<td>{html.escape(c)}</td>" for c in word)) + "</table></div>"


def vote(m):
    """<ol class="vote" right="B">: letters for the options, and the right one is marked when the answer is shown."""
    a, n = attrs(m.group(1)), iter("ABCDEF")

    def li(q):
        x, b = next(n), attrs(q.group(1))
        right = ["right"] if x == a.get("right") else []
        return f'<li{step(b, *right) if right or b else ""}><b>{x}</b><span>'
    body = re.sub(rf"<li\b({ATTR})\s*>", li, m.group(2)).replace("</li>", "</span></li>")
    return f'<ol{step(a)}>{body}</ol>'


def plain(s):
    return re.sub(r"[`*$]", "", s)


def write_html(d, plan, path):
    import lesson  # the Arabic names of the kinds
    import notes
    kinds = lesson.TERMS["plan"]["kinds"]
    times, timer, parts, sessions = {}, {}, [], []
    for ses in plan["sessions"]:
        at = 0
        sessions.append({"title": plain(ses["title"]), "stop": plain(ses.get("stop", "")), "late": plain(ses.get("late", ""))})
        for i, x in enumerate(ses["segments"]):
            for a, b in re.findall(r"(\d+)(?:-(\d+))?", str(x.get("slides") or "")):
                for s in range(int(a), int(b or a) + 1):
                    times.setdefault(s, {"from": at, "to": at + x["min"], "part": len(parts), "session": len(sessions) - 1})
                    if x["kind"] in TIMED:
                        timer.setdefault(s, (f"{ses['title']}-{i}", x["min"]))
            at += x["min"]
            parts.append({"title": plain(x["title"]), "kind": kinds[x["kind"]], "min": x["min"], "session": len(sessions) - 1})
    title, src = rich("".join(q if i % 2 else html.escape(q) for i, q in enumerate(re.split(r"(`[^`]+`|\$[^$\n]+\$)", plan["title"])))), read(os.path.join(d, "slides.html"))
    out = [f'<div class="body"><p class="huge">{title}</p><div class="rule"></div><p class="big" style="color:inherit">{WORDS["teacher"]}</p><p>{WORDS["school"]}</p></div>']
    said = {n: t for n, _, t in notes.of_slides(os.path.join(d, "slides.html"))}
    for number, s in enumerate(SECTION.findall(src), 2):
        s = NOTES.sub("", s)
        blocks = []

        def keep(h):
            blocks.append(h)
            return f"\x01{len(blocks) - 1}\x01"
        s = PRE.sub(lambda m: keep(pre(m, d)), s)
        s = re.sub(rf"<cells\b({ATTR})\s*>(.*?)</cells>", lambda m: keep(cells(m)), s, flags=re.S)
        s = re.sub(rf'<ol\b((?={ATTR}\s*>)[^>]*\bclass="[^">]*\bvote\b[^>]*)>(.*?)</ol>', vote, s, flags=re.S)
        h2 = re.search(r"<h2\b[^>]*>.*?</h2>", s, re.S)
        h2 = h2.group(0) if h2 else "<h2></h2>"
        s = rich(h2) + '<div class="body">' + rich(s.replace(h2, "", 1).strip()) + "</div>"
        s = re.sub(r"\x01(\d+)\x01", lambda m: blocks[int(m.group(1))], s)
        out.append(s + (f'<aside class="notes" hidden>{rich(said[number])}</aside>' if number in said else ""))
    N, slides = len(out), []
    for i, s in enumerate(out, 1):
        t = f'<button class="timer" data-t="{html.escape(timer[i][0])}" data-min="{timer[i][1]}" aria-label="{WORDS["timer"]}"></button>' if i in timer else ""
        foot = f'<div class="foot"><span class="m">{i} / {N}</span>{t}<span>{title if i > 1 else ""}</span></div>'
        slides.append(f'<section class="slide{" first" if i == 1 else ""}" aria-label="{WORDS["slide"]} {i}">{s}{foot}</section>')
    data = json.dumps({"plan": times, "parts": parts, "sessions": sessions, "title": plain(plan["title"]), "id": os.path.basename(os.path.normpath(d))}, ensure_ascii=False).replace("<", "\\u003c")
    page = make_page("deck.html", {"/*TITLE*/": html.escape(plain(plan["title"])), "/*DATA*/": data, "/*SLIDES*/": "\n".join(slides)})
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)


SIZE = r"""() => slides.map((s, i) => {
  go(i, 'end'); const b = s.querySelector('.body'), bad = [], h = s.querySelector('h2');
  if (b.scrollHeight > b.clientHeight + 1) bad.push(`the content is ${b.scrollHeight - b.clientHeight}px too tall`);
  if (h && h.scrollWidth > h.clientWidth + 1) bad.push('the title is too long for one line');
  const B = b.getBoundingClientRect(), z = B.width / b.offsetWidth;
  b.querySelectorAll('*').forEach(e => { const r = e.getBoundingClientRect(); if (r.width && (r.left < B.left - 3 || r.right > B.right + 3)) bad.push(`too wide: ${e.tagName.toLowerCase()} ${e.textContent.trim().slice(0, 30)}`); if (e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).display !== 'inline') bad.push(`too wide: ${e.tagName.toLowerCase()} ${e.textContent.trim().slice(0, 30)}`); });
  return [...new Set(bad)].slice(0, 3);
})"""


LEAK = r"""() => [...document.querySelectorAll('pre .ln.on')].some(e => getComputedStyle(e).backgroundColor !== 'rgba(0, 0, 0, 0)') || [...document.querySelectorAll('.answer,.notes')].some(e => e.offsetParent) || [...document.querySelectorAll('ol.vote')].some(v => new Set([...v.children].map(e => { const c = getComputedStyle(e), b = getComputedStyle(e.firstChild); return [c.backgroundColor, c.borderTopColor, c.opacity, b.backgroundColor].join(); })).size > 1)"""


def same(s):
    """An output as it is compared: without spaces at the end of a line and empty lines at the end."""
    return "\n".join(q.rstrip() for q in s.split("\n")).rstrip("\n")


def check_browser(path, expected, rep):
    """expected: the programs of the file, to compare what the live runs print. Also writes slides.pdf beside the HTML file."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        rep.error("slides", "playwright is not installed (pip install playwright), so the slides were not tested and there is no PDF")
        return
    shots = os.path.join(tempfile.gettempdir(), "lesson-review", os.path.basename(os.path.dirname(path)) + "-slides")
    os.makedirs(shots, exist_ok=True)
    for f in os.listdir(shots):
        try:
            os.remove(os.path.join(shots, f))
        except OSError:  # open in another program
            pass
    with sync_playwright() as p:
        browser = launch(p)
        if not browser:
            rep.error("slides", "no Chrome or Edge was found, so the slides were not tested and there is no PDF")
            return
        page = browser.new_context(viewport={"width": 1280, "height": 720}, reduced_motion="reduce").new_page()
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("request", lambda r: requests.append(r.url) if not r.url.startswith(("file:", "data:", "about:")) else None)
        page.goto("file:///" + os.path.abspath(path).replace("\\", "/"))
        sizes = page.evaluate(SIZE)
        for i, bad in enumerate(sizes, 1):
            for b in bad:
                rep.error(f"slide {i}", b)
        for i in range(len(sizes)):
            page.evaluate("i => go(i, 'end')", i)
            for c in page.evaluate(CONTRAST):
                rep.error(f"slide {i + 1}", f"contrast below 4.5: {c}")
            for j in range(page.locator(".slide.on .golive").count()):
                src, given = page.evaluate("j => { const v = document.querySelectorAll('.slide.on .golive')[j].previousElementSibling.dataset; return [v.full, JSON.parse(v.in)]; }", j)
                want = next((e for e in expected if e["code"] == src and e["input"] == given), None)
                if not want:  # lint has already said that "run" is missing
                    continue
                page.locator(".slide.on .golive").nth(j).click()
                if page.evaluate("live.src") != src:
                    rep.error(f"slide {i + 1}", "the button runs another program of the slide")
                if page.evaluate("document.activeElement.tagName") == "BUTTON":
                    rep.error(f"slide {i + 1}", "the button keeps the focus, so Space presses it again")
                n, tight = 0, False
                while not page.evaluate("live.done") and n < 150:
                    page.keyboard.press("PageDown") if n < 4 else page.evaluate("live.step()")
                    n += 1
                    tight = tight or page.evaluate("!!live.tight")
                    if n == 24:
                        page.screenshot(path=os.path.join(shots, f"live-{i + 1}{f'-{j + 1}' if j else ''}.png"))
                if not page.evaluate("live.done"):  # a long program: with the button, to the end or to the limit of the page
                    page.evaluate("live.many(() => false)")
                r = page.evaluate("({out: live.out, fail: live.fail, wide: live.box.querySelector('.src').scrollWidth - live.box.querySelector('.src').clientWidth, tall: Math.max(live.box.querySelector('.left').scrollHeight - 588, live.box.querySelector('.trace') ? live.box.querySelector('.trace').offsetHeight - live.box.querySelector('.tr').clientHeight : 0)})")
                if n < 24:
                    page.screenshot(path=os.path.join(shots, f"live-{i + 1}{f'-{j + 1}' if j else ''}.png"))
                if r["fail"] != bool(want["fails"]) or (want["fails"] not in ("Timeout", "StackOverflowException") and want["expect"] is not None and same(r["out"]) != same("\n".join(map(str, want["expect"])))):
                    rep.error(f"slide {i + 1}", f"the live run printed {r['out']!r}")
                if r["wide"] > 2 or r["tall"] > 2 or tight:
                    rep.error(f"slide {i + 1}", "the live run does not fit on the slide")
                page.evaluate("stopLive()")
        for i in range(len(sizes)):  # nothing may lie on top of the buttons of a slide
            page.evaluate("i => go(i, 'end')", i)
            if page.evaluate("[...slides[cur].querySelectorAll('button')].some(b => { const r = b.getBoundingClientRect(); return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) !== b; })"):
                rep.error(f"slide {i + 1}", "a button is covered and cannot be clicked")
        page.evaluate("go(0)")  # the whole deck with the keyboard, as in class
        n = 0
        while page.evaluate("cur < slides.length - 1 || k < last[cur]") and n < 400:
            page.keyboard.press("ArrowLeft")
            n += 1
        page.keyboard.press("ArrowRight")
        if page.evaluate("cur") != len(sizes) - 1 - (1 if page.evaluate("last[slides.length - 1]") == 0 else 0):
            rep.error("slides", "the arrow keys do not go through the whole deck")
        with page.expect_popup() as pop:
            page.keyboard.press("n")
        page.evaluate("go(1)")
        if not pop.value.inner_text("#t").startswith("2."):
            rep.error("slides", "the teacher's window does not follow the slides")
        # a lesson of known length: two parts, one of them late, and then the line for LOG.md
        line = page.evaluate("""() => { R = null; const M = 60e3, now = Date.now(); go(1); R.start = now - ((D.plan[3] || { to: 33 }).to + 7) * M; /* seven minutes late, in every plan */ R.last = now - 7 * M; go(2); R.last = Date.now() - 33 * M; real(); clock();
          const late = tw.document.getElementById('pace').textContent; endLesson(); tw.document.getElementById('hard').value = 'a|b'; tw.document.getElementById('hard').oninput(); const out = [late, tw.document.getElementById('line').value, ...[2, 3].map(i => `${D.parts[D.plan[i].part].kind} ${D.parts[D.plan[i].part].min}←`)]; localStorage.removeItem(RKEY); R = null; return out; }""")
        want = [line[2] + "7", line[3] + "33"] if line[2] != line[3] or page.evaluate("D.plan[2].part !== D.plan[3].part") else [line[2] + "40"]
        if any(w not in line[1] for w in want) or "a/b" not in line[1] or line[1].count("|") != 6 or "7" not in line[0]:
            rep.error("slides", f"the time of the lesson is not measured correctly: {line}")
        pop.value.close()
        # the PDF goes to students: the answers must not be in it, also when they were just shown on the screen
        page.evaluate("slides.forEach((s, i) => go(i, 'end'))")
        page.evaluate("slides.forEach(s => s.querySelectorAll('.answer').forEach(e => e.classList.add('show')))")
        page.evaluate("document.querySelectorAll('ol.vote').forEach(v => v.classList.add('shown')); document.querySelectorAll('pre[data-focus] .ln').forEach(e => e.classList.add('on'))")
        page.emulate_media(media="print")
        if page.evaluate(LEAK):
            rep.error("slides.pdf", "an answer, a marked line or a teacher's note can be seen in the PDF")
        page.emulate_media(media="null")  # not "screen": then only one slide would be printed
        page.evaluate("go(0)")
        pdf = os.path.splitext(path)[0] + ".pdf"
        page.pdf(path=pdf, prefer_css_page_size=True, print_background=True)
        with open(pdf, "rb") as f:
            pages = len(re.findall(rb"/Type\s*/Page\b(?!s)", f.read()))
        if pages != len(sizes):
            rep.error("slides.pdf", f"{pages} pages for {len(sizes)} slides")
        if errors:
            rep.error("slides", f"JavaScript errors: {errors[:3]}")
        if requests:
            rep.error("slides", f"the deck loads from the network: {requests[:3]}")
        browser.close()
    print(f"      slides: {len(sizes)} slides tested in the browser with {n} clicks")
