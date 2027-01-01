"""The lab and the slides in the browser, in situations that the example lesson does not have."""
import copy, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import deck  # noqa: E402
import lab as labtool  # noqa: E402
import lesson  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

with open(os.path.join(HERE, "texts.json"), encoding="utf-8") as f:  # Arabic texts of the example lesson and of the pages
    AR = json.load(f)
EXAMPLE = os.path.join(lesson.ROOT, "src", "basics", "lessons", "07-strings_scan")
BAD = []


def check(name, good):
    print("ok  " if good else "FAIL", name)
    if not good:
        BAD.append(name)


def one(kind, **change):
    x = copy.deepcopy(next(x for x in LAB["exercises"] if x["type"] == kind))
    x.update(change)
    return x


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rep = lesson.Report()
    PLAN = lesson.check_plan(EXAMPLE, rep)
    LAB = labtool.load(EXAMPLE, len(PLAN["goals"]), rep, lesson.lint_words, lesson.lint_code)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser = labtool.launch(p)
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        path = os.path.join(tmp, "lab.html")

        def show(lab):
            labtool.write_html(lab, path)
            page.goto("file:///" + path.replace("\\", "/"))

        # The buttons run the code that is written in the editor now
        show(dict(LAB, routes=None))
        page.click("#edit")
        page.fill("#src", 'Console.WriteLine("new code");')
        page.click("#run")
        check("run uses the edited code", page.inner_text("#out").strip() == "new code" and page.is_hidden("#editor"))
        page.click("#edit")
        page.fill("#src", "int x = ;")
        page.click("#step")
        check("a mistake in the edited code is shown", AR["compile error"] in page.inner_text("#say"))
        page.click("#edit")
        page.fill("#src", "int x = 5; Random rnd = new Random(); x++;")
        page.click("#step")
        page.click("#step")
        check("stepping works again after a mistake, also with Random", "[object" not in page.inner_text("#sim") and "x = 5" in page.inner_text("#vars"))

        page.evaluate("""() => { toSim('string s = "abc"; for (int i = 0; i <= s.Length; i++) { Console.WriteLine(s[i]); }', []); }""")
        page.click("#run")
        check("after an error the variables and the table are shown", "i = 3" in page.inner_text("#vars") and page.locator("#trace tr").count() == 5 and page.locator("#view .err").count() == 1)
        page.evaluate("""() => { toSim('string s = "ab"; while (s.Length > 0) { s = s + s; }', []); }""")
        page.click("#run")
        check("a text that grows without end", AR["simulator"] in page.inner_text("#say"))
        page.evaluate("() => { toSim('static int F(int n) { return F(n + 1); } Console.WriteLine(F(1));', []); }")
        page.click("#run")
        check("calls without end", AR["recursion"] in page.inner_text("#say"))

        # Without demos: the simulator appears when an exercise sends code to it; a program that prints nothing; work that was not checked
        quiet = one("predict", id="quiet", title="</script><!-- a < b", code='if (1 > 2) { Console.WriteLine("A"); }', input=[], output="", wrong=[])
        show(dict(LAB, id="t1", demos=[], routes=None, exercises=[quiet, one("write"), one("parsons")]))
        write, pars = page.evaluate("[L.exercises[1].id, L.exercises[2].id]")
        check("no simulator without demos", page.is_hidden("#sim"))
        check("an empty answer is not graded", page.evaluate("LAB.quiet.click()") == "fb")
        page.fill("#pquiet", "A")
        check("a wrong output is wrong", "no" in page.evaluate("LAB.quiet.click()"))
        page.fill("#pquiet", "-")
        check("- means that nothing is printed", "ok" in page.evaluate("LAB.quiet.click()"))
        page.fill(f"#w{write}", "// my draft")
        page.click("#copy")
        check("the summary has work that was not checked", "// my draft" in page.input_value("#report"))
        page.click(f"#x-{write} button:has-text('{AR["simulator"]}')")
        check("the simulator appears", page.is_visible("#sim"))

        # The teacher corrects an exercise with the same id: the old places are dropped, written code stays
        page.click(f"#x-{pars} .pars li:nth-child(2) button")
        moved = page.evaluate(f"JSON.stringify(P['{pars}'].v)")
        page.reload()
        check("work is kept", page.evaluate(f"JSON.stringify(LAB['{pars}'].get())") == moved and page.input_value(f"#w{write}") == "// my draft")
        longer = one("parsons")
        longer["lines"].append("// end")
        show(dict(LAB, id="t1", demos=[], routes=None, exercises=[quiet, one("write"), longer]))
        n = page.evaluate("L.exercises[2].lines.length")
        check("a corrected exercise shows all its lines", page.locator(f"#x-{pars} .pars li").count() == n and page.input_value(f"#w{write}") == "// my draft")

        check("operators need no spaces around them", page.evaluate("has('if(n%10==0)', '%') && has('a&&b', '&&') && has('for(;;)', 'for') && !has('before(1)', 'for') && !has('force', 'for')"))
        check("Python colours", page.evaluate("hlPy('x = n // 10 # half')") == '<span class="c"># half</span>'.join(["x = n // <span class=\"n\">10</span> ", ""]))

        # Grading: the value must be exact, the given definition stays, and "solved" belongs to the answer that was checked
        show(dict(LAB, id="t2", routes=LAB["routes"]))
        name = page.evaluate("L.exercises.findIndex(x => x.id === 'first')")
        grade = lambda i, code: page.evaluate("([i, c]) => { LAB[i].set(c); return LAB[i].click(); }", [i, code])  # noqa: E731
        good = {x["id"]: x["solution"] for x in LAB["exercises"] if x["type"] == "write"}
        check("a space too much in a returned text", grade("stretch", good["stretch"].replace("return res;", 'return res + " ";')) == "fb no" and grade("stretch", good["stretch"]) == "fb ok")
        check("the method prints the text and returns nothing", grade("stretch", good["stretch"].replace("return res;", 'Console.Write(res); return "";')) == "fb no" and "return" in page.inner_text("#x-stretch .fb"))
        check("null is not an empty text", grade("stretch", good["stretch"].replace('string res = "";', "string res = null;")) == "fb no" and "Stretch(" not in page.inner_text("#x-stretch .fb"))  # found by a hidden test, which is not shown
        check("another type in the given definition", grade("first", good["first"].replace("static int", "static string").replace("return count;", 'return "" + count;')) == "fb no" and "int CountLikeFirst(string)" in page.inner_text("#x-first .fb"))
        check("a pointer without an array", grade("first", good["first"].replace("int count = 0;", "int count = 0; int[] a = null; a[0]++;")) == "fb no" and "NullReferenceException" in page.inner_text("#x-first .fb"))
        check("a hidden test that stops with an error stays hidden", grade("stretch", good["stretch"].replace('string res = "";', 'string res = "" + s[0]; res = "";')) == "fb no" and "Stretch(" not in page.inner_text("#x-stretch .fb") and "IndexOutOfRange" not in page.inner_text("#x-stretch .fb"))
        check("the correct answer", grade("first", good["first"]) == "fb ok" and page.evaluate("P.first.ok"))
        page.fill("#wfirst", good["first"] + " ")
        check("a changed answer is not solved any more", not page.evaluate("P.first.ok") and "ok" not in page.get_attribute("#x-first .fb", "class"))
        page.click("#copy")
        check("the summary does not call it solved", AR["solved"] not in page.input_value("#report").split(f"{name + 1}. ")[1].split("\n")[0])
        page.fill("#wfirst", good["first"])
        check("the old answer is solved again", page.evaluate("P.first.ok"))
        page.reload()
        check("solved after a reload", page.evaluate("P.first.ok && !P.pin.ok"))
        stricter = copy.deepcopy(LAB)
        next(x for x in stricter["exercises"] if x["id"] == "first")["tests"].append({"call": 'CountLikeFirst("bcb")', "output": "2"})
        show(dict(stricter, id="t2"))
        check("new tests: check again, and the code is still there", not page.evaluate("P.first.ok") and page.input_value("#wfirst") == good["first"])
        page.evaluate("() => { LAB.lost.set([3, 'for (int i = 1; i < s.Length; i++)']); LAB.lost.click(); }")
        page.click(f"#x-lost button:has-text('{AR["simulator"]}')")
        check("the simulator opens the test that failed", 'NoDots("...")' in page.input_value("#src"))
        page.click("#routes button >> nth=2")
        check("the two rounds of a route", page.locator("#routeText a").count() == len(LAB["routes"]["challenge"]["exercises"] + LAB["routes"]["challenge"]["second"] + LAB["routes"]["challenge"]["more"]))
        check("private instead of public in the given definition", grade("first", good["first"].replace("public static", "private static")) == "fb no")
        check("no outputs in the file", page.evaluate("L.exercises.every(x => x.output === undefined)"))
        page.evaluate("() => { toSim('Console.WriteLine(Console.ReadLine() + \"|\" + Console.ReadLine().Length);', ['a', '']); }")
        page.click("#run")
        check("an empty last input", page.inner_text("#out").strip() == "a|0")
        page.fill("#inp", "b\ncd\n")
        page.click("#reset")
        page.click("#run")
        check("the end of the last line is not an input", page.inner_text("#out").strip() == "b|2")

        # Spaces at the beginning of a line belong to the output; a method that prints and returns; only the routes that exist
        right = ['for (int i = 2; i >= 0; i--)', '{', '    for (int k = 0; k < i; k++)', '    {', '        Console.Write(" ");', '    }', '    Console.WriteLine("*");', '}']
        both = "public static int F(int n)\n{\n    Console.WriteLine(n);\n    return n * 2;\n}"
        show(dict(LAB, id="t3", routes={"guided": LAB["routes"]["guided"]}, exercises=[one("predict", id="tri", code="\n".join(right), output=["  *", " *", "*"], wrong=[]), one("write", id="both", starter="", solution=both, bad=[], tests=[{"call": "F(4)", "output": "4\n8"}]), *[x for x in LAB["exercises"] if x["id"] in str(LAB["routes"]["guided"])]]))
        check("the spaces of a triangle", [grade("tri", q) for q in ("*\n*\n*", "  *\n *\n*")] == ["fb no", "fb ok"])
        check("a method that prints and returns", [grade("both", q) for q in (both, both.replace("return n * 2;", "Console.WriteLine(n * 2);\n    return 0;"), both.replace("return n * 2;", "Console.Write(n * 2);\n    return 0;"))] == ["fb ok", "fb no", "fb no"])
        pair = 'public static int[] F()\n{\n    return new int[] { 1, 2 };\n}'
        show(dict(LAB, id="t4", routes=None, exercises=[one("write", id="arr", starter="", solution=pair, bad=[], tests=[{"call": "F()", "output": "System.Int32[]"}]), one("write", id="after", starter="", solution='public static string G()\n{\n    return "a";\n}', bad=[], tests=[{"call": "G()", "after": 'Console.WriteLine("c");', "output": "a\nc"}])]))
        check("the contents of an array", [grade("arr", q) for q in (pair, pair.replace("1, 2", "3, 4"))] == ["fb ok", "fb no"] and "{ 3, 4 }" in page.inner_text("#x-arr .fb"))
        check("printing before other code of the test", [grade("after", q) for q in ('public static string G() { return "a"; }', 'public static string G() { Console.Write("a"); return ""; }')] == ["fb ok", "fb no"])
        show(dict(LAB, id="t6", routes=None, exercises=[next(x for x in LAB["exercises"] if x["id"] == "zoom"), one("trace", id="lines", classes="class A\n{\n}", code="int x = 1;\nx = x + 1;", watch=["x"], loop=None, given=1, output=""), one("write", id="hid", starter="", solution="public static int F(int c)\n{\n    return 1;\n}", bad=[], tests=[{"call": "F('A')", "output": "1"}, {"call": "F(503)", "output": "1", "hidden": True}])]))
        head = [q.strip() for q in page.locator("#x-zoom table.trace th").all_inner_texts()]
        check("the condition comes before the cell that it protects", head[:3] == ["i", "i < s.Length", "s[i]"])
        fill = lambda a, b: page.evaluate("([a, b]) => { const t = LAB.zoom; t.set(t.answers.map(v => v === '' ? '-' : v.split(a).join(b))); return t.click(); }", [a, b])  # noqa: E731
        check("a char is not a string", [fill("'", '"'), fill("'", "\u2019"), fill("'", "")] == ["fb no", "fb ok", "fb ok"])
        plain = page.evaluate("() => { const t = LAB.zoom, f = g => { t.set(t.answers.map(v => v === '' ? '-' : g(v))); return t.click(); }; return [f(v => /^\\d+$/.test(v) ? '\"' + v + '\"' : v), f(v => /^(true|false)$/.test(v) ? '\"' + v + '\"' : v), f(v => /^(true|false)$/.test(v) ? v.toUpperCase() : v)]; }")
        check("1 is not \"1\" and true is not \"true\"", plain == ["fb no", "fb no", "fb ok"])
        check("lines are counted in the code that is shown", page.locator("#x-lines table.trace tbody tr td:first-child").all_inner_texts() == ["1", "2"])
        check("a hidden call that does not compile stays hidden", grade("hid", "public static int F(char c)\n{\n    return 1;\n}") == "fb no" and "503" not in page.inner_text("#x-hid .fb"))
        obj = "public static object F(int n)\n{\n    return n;\n}"
        show(dict(LAB, id="t7", routes=None, exercises=[one("write", id="obj", starter="", solution=obj, bad=[], tests=[{"call": "F(5)", "output": "5"}, {"call": "F(503)", "output": "503", "hidden": True}]), one("write", id="far", starter="", solution="public static int G(int n)\n{\n    int c = 0;\n    for (int i = 0; i < n * n; i++)\n    {\n        c++;\n    }\n    return c;\n}", bad=[], tests=[{"call": "G(165)", "output": "27225"}])]))
        check("the type of a value in an object", [grade("obj", obj.replace("return n;", q)) for q in ("return n;", "return n + 0.0;", 'return "" + n;')] == ["fb ok", "fb no", "fb no"])
        check("a hidden call stays hidden when the type is wrong", grade("obj", obj.replace("return n;", 'if (n > 9)\n    {\n        return "" + n;\n    }\n    return n;')) == "fb no" and "503" not in page.inner_text("#x-obj .fb"))
        check("a long run is graded like every other run", grade("far", "public static int G(int n)\n{\n    int c = 0;\n    for (int i = 0; i < n * n; i++)\n    {\n        c++;\n    }\n    return c;\n}") == "fb ok")
        two = "public static string[] T()\n{\n    return new string[] { \"a\", \"b\" };\n}"
        show(dict(LAB, id="t8", routes=None, exercises=[one("write", id="arr", starter="", solution=two, bad=[], tests=[{"call": "T()", "output": "System.String[]"}]), one("write", id="priv", starter="public static int F(int n)", solution="public static int F(int n)\n{\n    return n;\n}", bad=[], tests=[{"call": "F(5)", "output": "5"}])]))
        check("two texts are not one text with quotes in it", [grade("arr", two), grade("arr", two.replace('"a\", \"b"', '"x"').replace("{ \"a\", \"b\" }", "{ \"a\\\", \\\"b\" }"))] == ["fb ok", "fb no"])
        check("a starter without a body is compared too", [grade("priv", q + " static int F(int n)\n{\n    return n;\n}") for q in ("public", "private")] == ["fb ok", "fb no"])
        cls = "public class Flute : Tool\n{\n    private int n;\n    public Flute(int n)\n    {\n        this.n = n;\n    }\n}"
        show(dict(LAB, id="t5", routes=None, exercises=[one("write", id="cls", starter=cls, solution=cls, bad=[], tests=[{"before": "public class Tool { }", "after": "Flute f = new Flute(3); Console.WriteLine(1);", "output": "1"}])]))
        check("the given class stays as it is", [grade("cls", q) for q in (cls + "\n// done", cls.replace("public class", "class"), cls.replace(" : Tool", ""), cls.replace("private int n", "public int n"), cls.replace("}\n}", "}\n    public int Get()\n    {\n        return this.n;\n    }\n}"))] == ["fb ok", "fb no", "fb no", "fb no", "fb ok"])
        show(dict(LAB, id="t4", routes=None))
        page.check("#guess")
        page.click("#round")
        rows = page.locator("#trace tbody tr").count()
        check("the next condition is a question too", page.is_visible("#ask") and rows == 0)
        page.click("#ask button")
        check("and then its row appears", page.is_hidden("#ask") and page.locator("#trace tbody tr").count() == 1)
        show(dict(LAB, id="t3", routes={"guided": LAB["routes"]["guided"]}))
        check("only the routes that exist", [b.is_visible() for b in page.query_selector_all("#routes button")] == [True, False, False])

        # String cells are chars, as in C#; a char field is drawn as a char
        page.evaluate("""() => { toSim('string s = "\\u{1F600}X"; int i = 1; i = 2; Console.WriteLine(s[i]);', []); }""")
        for _ in range(3):
            page.click("#step")
        check("cells of a string", page.locator("#cells .idx td").count() == 4)
        page.evaluate("toSim('class A { public char c; public A() { this.c = (char)81; } } class Program { static void Main() { A a = new A(); a.c = a.c; } }', [])")
        page.click("#run")
        check("a char field is drawn as a char", "'Q'" in page.inner_text("#cells"))
        check(f"no script errors {errors[:2]}", not errors)

        browser.close()
    with tempfile.TemporaryDirectory() as tmp:  # two live programs on one slide, and lines that end with a space
        body = lesson.read(os.path.join(EXAMPLE, "slides.html"))
        objects = lesson.Report()
        labtool.write_html(dict(LAB, routes=None, exercises=[one("write", id="objs", starter="", solution="public static P[] F()\n{\n    return new P[] { new P(1) };\n}", bad=[], tests=[{"before": "class P { public int x; public P(int x) { this.x = x; } }", "call": "F()", "output": "P[]"}])]), os.path.join(tmp, "lab.html"), objects)
        check("a test that returns objects", objects.errors == 1)
        two = '<section>\n<h2>' + AR["two programs"] + '</h2>\n<pre run live out="1 2 |3 ">\nConsole.WriteLine("1 2 ");\nConsole.WriteLine("3 ");\n</pre>\n<pre run live out="second|">\nConsole.WriteLine("second");\nConsole.WriteLine("");\n</pre>\n</section>\n'
        same = "".join(f'<pre run live{s} in="{v}" out="{v}">\nConsole.WriteLine(Console.ReadLine());\n</pre>\n' for v, s in (("A", ""), ("B", ""), ("C", ""), ("D", " step")))
        two += '<section>\n<h2>' + AR["two programs"] + "</h2>\n" + same + "</section>\n"
        at = body.rindex("<section")
        with open(os.path.join(tmp, "slides.html"), "w", encoding="utf-8") as f:
            f.write(body[:at] + two + body[at:])
        shutil.copytree(os.path.join(EXAMPLE, "code"), os.path.join(tmp, "code"))
        out = os.path.join(tmp, "out", "slides.html")
        deck.write_html(tmp, PLAN, out)
        found = lesson.Report()
        deck.check_browser(out, deck.programs(os.path.join(tmp, "slides.html")), found)
        check("two live programs on one slide, each with its own button", not found.errors)
        with open(os.path.join(tmp, "slides.html"), "w", encoding="utf-8") as f:
            f.write('<section>\n<h2>' + AR["two programs"] + '</h2>\n<div class="card answer">3</div>\n<pre run out="3" focus="1|2|3">\nint a = 1;\nint b = 2;\nConsole.WriteLine(a + b);\n</pre>\n<div class="card step">1</div>\n</section>\n')
        deck.write_html(tmp, PLAN, out)
        with sync_playwright() as p:
            browser = labtool.launch(p)
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.goto("file:///" + out.replace("\\", "/") + "#2")
            seen = []
            for _ in range(5):
                seen.append(page.evaluate("getComputedStyle(document.querySelector('.slide.on .answer')).visibility"))
                page.keyboard.press("PageDown")
            page.keyboard.press("PageUp")
            check("the answer appears after the last marked line", seen == ["hidden"] * 4 + ["visible"])
            page.goto("file:///" + out.replace("\\", "/") + "#2")
            for _ in range(4):
                page.keyboard.press("PageDown")
            page.keyboard.press("b")
            dark = page.screenshot()
            page.evaluate("document.querySelector('#stage').remove()")
            check("nothing stays on a black screen", page.evaluate("document.body.classList.contains('blank')") and dark == page.screenshot())
            browser.close()
    print(f"{len(BAD)} wrong")
    sys.exit(bool(BAD))
