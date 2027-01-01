"""Does the checker catch mistakes? Breaks the example lesson in many ways; each time the right message must appear."""
import contextlib, io, json, os, shutil, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import deck  # noqa: E402
import lab as labtool  # noqa: E402
import lesson  # noqa: E402
import originality  # noqa: E402

OOP = os.path.join(HERE, "oop_lesson")
with open(os.path.join(HERE, "texts.json"), encoding="utf-8") as f:  # Arabic texts of the example lesson and of the pages
    AR = json.load(f)
EXAMPLE = os.path.join(lesson.ROOT, "src", "basics", "lessons", "07-strings_scan")
G, SL, WS, LAB, PLAN = "guide.tex", "slides.html", "worksheet.tex", "lab.json", "lesson.json"


def plan(change):
    def f(d):
        p = os.path.join(d, PLAN)
        j = json.loads(lesson.read(p))
        change(j, j["sessions"][0]["segments"])
        open(p, "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False))
    return f


def ex(i, change):
    def f(d):
        p = os.path.join(d, LAB)
        j = json.loads(lesson.read(p))
        change(next(x for x in j["exercises"] if x["id"] == i))
        open(p, "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False))
    return f


def swap(name, old, new):
    def f(d):
        p = os.path.join(d, name)
        t = lesson.read(p)
        assert old in t, old
        open(p, "w", encoding="utf-8", newline="\n").write(t.replace(old, new, 1))
    return f


def reuse(d):
    """Takes a real solution of the book, renames its variables and shows it as an example."""
    import re
    path = os.path.join(lesson.ROOT, "src", "basics", "book", "ch07-strings_chars.tex")
    text = lesson.read(path)
    text = text[text.index("\\begin{chapterExs}"):]
    code = next(c for lang, c in originality.CODE.findall(text) if len(list(originality.methods(c))) == 1 and len(originality.shape(c)) > 60 and "Main" not in c)
    swap(SL, "<h2>" + AR["title"] + "</h2>", "<h2>" + AR["title"] + "</h2>\n<pre run>\n" + re.sub(r"\bi\b", "place", code) + "</pre>")(d)


def log(d):
    row = "| 2026-10-01 | x | " + AR["log"] + " | a | b |\n"
    open(os.path.join(os.path.dirname(d), "LOG.md"), "w", encoding="utf-8").write(lesson.read(os.path.join(lesson.SKILL, "engine", "LOG.md")) + row * 3)


def troubles(text):
    def f(d):
        p = os.path.join(d, LAB)
        j = json.loads(lesson.read(p))
        j["trouble"][0]["do"] += " " + text
        open(p, "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False))
    return f


def demo(change):
    def f(d):
        p = os.path.join(d, LAB)
        j = json.loads(lesson.read(p))
        change(j["demos"][0])
        open(p, "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False))
    return f


def without_lab(d):
    os.remove(os.path.join(d, LAB))
    swap(SL, "<h2>" + AR["title"] + "</h2>", "<h2>" + AR["title"] + '</h2>\n<pre run live fails="ArgumentNullException">\nint x = int.Parse(Console.ReadLine());\n</pre>')(d)


def shared_class(d):
    with open(os.path.join(d, "code", "Shared.cs"), "w", encoding="utf-8") as f:
        f.write("public class Shared\n{\n    public static void Show()\n    {\n        for (int i = 0; i < 3; i++)\n            Console.WriteLine(i);\n    }\n}\n")
    swap(SL, "<h2>" + AR["title"] + "</h2>", "<h2>" + AR["title"] + '</h2>\n<pre run use="code/Shared.cs" out="0|1|2">\nShared.Show();\n</pre>')(d)


def command(d):
    """The whole command "lesson.py check", without the browser."""
    nothing = lambda *q, **k: None  # noqa: E731
    with mock.patch.object(deck, "check_browser", nothing), mock.patch.object(deck, "write_html", nothing), mock.patch.object(labtool, "check_browser", nothing), mock.patch.object(labtool, "write_html", nothing), mock.patch.object(sys, "argv", ["lesson.py", "check", d]):
        try:
            lesson.main()
        except SystemExit:
            pass


def early_index(d):
    plan(lambda j, s: j.update(stage="ch06"))(d)
    for f in (LAB, WS, "summary.tex"):
        os.remove(os.path.join(d, f))
    with open(os.path.join(d, SL), "w", encoding="utf-8") as f:
        f.write('<section>\n<h2>x</h2>\n<pre run out="a">\nstring s = "abc";\nConsole.WriteLine(s[0]);\n</pre>\n</section>\n')


def short_copy(d):
    """A method of 29 tokens with a name that says little, as it is written in a worksheet."""
    t = lesson.read(os.path.join(lesson.ROOT, "src", "basics", "exs", "ex08-functions.tex"))
    a = t.index("public static bool IsAccepted")
    code = t[a:t.index("\\end{minted}", a)].rstrip()
    swap(SL, 'string w = "CLOUD";', 'string w = "CLOUD";\n</pre>\n<pre run>\n' + code.replace("\\", "\\\\") + "\n</pre>\n<pre run>\nint z = 1;")(d)


def without_route(d):
    p = os.path.join(d, LAB)
    j = json.loads(lesson.read(p))
    del j["routes"]["regular"]
    open(p, "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False))


def solution_on_slide(d):
    t = lesson.read(os.path.join(d, WS))
    block = t[t.index("public static", t.index("%RUN call=\"EvenPlaces")):]
    swap(SL, "<h2>" + AR["title"] + "</h2>", "<h2>" + AR["title"] + "</h2>\n<pre>\n" + block[:block.index("\\end{minted}")] + "</pre>")(d)


def solution_in_summary(d, run="%RUN"):
    t = lesson.read(os.path.join(d, "worksheet.tex"))
    block = t[t.index("\\begin{minted}", t.index("%RUN call=\"EvenPlaces")):]
    with open(os.path.join(d, "summary.tex"), "a", encoding="utf-8") as f:
        f.write("\n" + run + "\n" + block[:block.index("\\end{minted}")] + "\\end{minted}\n")


CASES = [  # what is broken, how, a part of the expected message ("" = no error at all), stage
    ("nothing", lambda d: None, "", "all"),
    ("too long", plan(lambda j, s: s[7].update(min=30)), "do not fit", "plan"),
    ("goal not practised", plan(lambda j, s: [x.update(goals=[g for g in x["goals"] if g != 3]) for x in s if x["kind"] == "lab"]), "goal 3 is never practised", "plan"),
    ("goal not checked", plan(lambda j, s: s[-1].update(goals=[2])), "goal 4 is never checked", "plan"),
    ("no pairs", plan(lambda j, s: [x.update(kind="solo") for x in s if x["kind"] == "pair"]), "no pair work", "plan"),
    ("only listening", plan(lambda j, s: [s[3].update(kind="explain"), s[4].update(min=9)]), "only listen", "plan"),
    ("no exit ticket", plan(lambda j, s: s.pop()), "exit ticket", "plan"),
    ("slide without time", plan(lambda j, s: s[4].update(slides="")), "have no time", "plan"),
    ("slide that does not exist", plan(lambda j, s: s[4].update(slides="6, 20")), "do not exist", "plan"),
    ("word", swap(G, AR["text"], AR["word1"]), AR["method"], "lint"),
    ("word with a prefix", swap(G, AR["text"], AR["word2"]), AR["index"], "lint"),
    ("number in textenglish", swap(G, AR["printed"] + " $3$", AR["printed"] + " \\textenglish{3}"), "write $3$", "lint"),
    ("textenglish in maths", swap(G, "$i = 3$", "$\\textenglish{i} = 3$"), "inside $...$", "lint"),
    ("Arabic in code", swap(SL, "// first", "// " + AR["first"]), "Arabic text inside code", "lint"),
    ("no braces", swap(WS, "        if (s[i] != s[0])\n        {\n            x++;\n        }", "        if (s[i] != s[0])\n            x++;"), "without braces", "lint"),
    ("break", swap(WS, "            found = true;", "            found = true; break;"), "'break'", "lint"),
    ("wrong output on a slide", swap(SL, 'out="3"', 'out="4"'), "the lesson says '4'", "run"),
    ("word on a slide", swap(SL, AR["title"], AR["word3"]), AR["method"], "lint"),
    ("slide without a title", swap(SL, "<h2>" + AR["title"] + "</h2>", ""), "exactly one <h2>", "lint"),
    ("slide too full", swap(SL, "<li>" + AR["item"] + "</li>", ("<li>" + AR["try"] + "</li>") * 14), "too tall", "slides"),
    ("slide too wide", swap(SL, AR["counter"], "W" * 40), "too wide", "slides"),
    ("live run prints something else", swap(SL, '<pre run out="2" live', '<pre run out="5" live'), "the live run printed", "slides"),
    ("solution that does not compile", swap(WS, "    return res;", "    return ress;"), "does not compile", "run"),
    ("bug hunt without a bug", swap("code/BugHunt1.cs", "i <= s.Length", "i < s.Length"), "should fail", "run"),
    ("program that stops", swap("code/CountLetter.cs", "i < s.Length", "i <= s.Length"), "stops with IndexOutOfRangeException", "run"),
    ("lab solution is wrong", ex("first", lambda x: x.update(solution=[q.replace("count++", "count--") for q in x["solution"]])), "the lesson says", "run"),
    ("lab expects a wrong result", ex("stretch", lambda x: x["tests"][0].update(output="wow")), "the lesson says 'wow'", "run"),
    ("two hints", ex("pin", lambda x: x["hints"].pop()), "three hints", "lab"),
    ("two correct options", ex("stop", lambda x: x["options"][0].update(correct=True)), "one correct option", "lab"),
    ("nothing wrong to test", ex("lost", lambda x: x.pop("bad")), "'bad'", "lab"),
    ("unknown route", swap(LAB, '"last2", "capitals"]', '"last2", "capital"]'), "does not exist", "lab"),
    ("a wrong answer is accepted", ex("first", lambda x: x.update(bad=[x["solution"]])), "a wrong answer got 'fb ok'", "browser"),
    ("a note with a tag that has no LaTeX", swap(SL, AR["note"], "<img>" + AR["note"]), "the notes may use", "guide"),
    ("no place for the notes", swap(G, "%<notes>", "%"), "one block %<notes>", "guide"),
    ("a solution of the book as an example", reuse, "is the same code as in", "reuse"),
    ("a method name of a worksheet", swap(SL, "public static int Check(string s)", "public static int BusesNeeded(string s)"), "the name 'BusesNeeded' is used", "reuse"),
    ("an allowed name", lambda d: (swap(SL, "public static int Check(string s)", "public static int BusesNeeded(string s)")(d), plan(lambda j, s: j.update(allow=["BusesNeeded"]))(d)), "", "reuse"),
    ("arrays before they are taught", swap(SL, 'string w = "CLOUD";', 'string w = "CLOUD";\n</pre>\n<pre run>\nint[] a = new int[3];'), "uses an array, taught in ch08", "reuse"),
    ("no stage", plan(lambda j, s: j.pop("stage")), "'stage' must say", "reuse"),
    ("earlier lessons were too short", log, "'pair' parts took 1.5 times", "plan"),
    ("LaTeX in the lab", ex("pin", lambda x: x.update(text=x["text"] + " $a \\leq b$")), "only simple maths", "lab"),
    ("a wrong verdict", ex("valid", lambda x: x["lines"][3].update(answer="compile")), "lab valid line 4", "run", OOP),
    ("a verdict without an answer", ex("valid", lambda x: x["lines"][0].pop("answer")), "every line needs", "lab", OOP),
    ("a class file that does not exist", ex("flute", lambda x: x.update(use="code/Nothing.cs")), "Nothing.cs does not exist", "lab", OOP),
    ("abstract classes before they are taught", swap("code/Instruments.cs", "public class Instrument", "public abstract class Instrument"), "uses abstract classes", "reuse", OOP),
    ("a loop without end, on purpose", swap(SL, "<h2>" + AR["title"] + "</h2>", "<h2>" + AR["title"] + '</h2>\n<pre run fails="Timeout">\nint x = 1;\nwhile (x > 0)\n{\n    Console.WriteLine(x);\n}\n</pre>'), "", "run"),
    ("signs of LaTeX in the plan", plan(lambda j, s: s[2].update(students="80% " + AR["students"] + " & C# a_b")), "", "plan"),
    ("do on a line of its own", swap(WS, "            found = true;", "            do\n            {\n                found = true;\n            } while (!found);"), "'do'", "lint"),
    ("else without braces beside a brace", swap(WS, "    return found;", "    if (found)\n    {\n        return true;\n    } else return false;"), "without braces", "lint"),
    ("a stepped program without its number", lambda d: None if "data-step=\"2\"" in deck.pre(deck.PRE.search('<pre class="step" data-step="2">\nint x = 1;\n</pre>'), d) else 1 / 0, "", "plan"),
    ("a goal that does not exist", plan(lambda j, s: s[-1].update(goals=[9])), "has goal 9", "plan"),
    ("a goal that is practised only in an optional part", plan(lambda j, s: [x.update(optional=True) for x in s if 3 in x["goals"]]), "goal 3 is practised only in an optional part", "plan"),
    ("a random number, and a real | in call and out", swap("summary.tex", "%RUN", '%RUN call="1 > 2 \\|\\| 2 > 1" out="True|a \\| b" before="Random r = new Random();"\n\\begin{minted}{csharp}\nConsole.Write("");\n\\end{minted}\n%RUN'), "'True\\na | b'", "run"),
    ("random numbers are different in every run", swap(SL, "<h2>" + AR["title"] + "</h2>", "<h2>" + AR["title"] + "</h2>\n<pre run>\nRandom r = new Random();\nConsole.WriteLine(r.Next(1, 1000000));\n</pre>"), "", "run"),
    ("an exercise without hints", ex("pin", lambda x: x.pop("hints")), "'hints' is missing", "lab"),
    ("live without run does not stop the browser check", swap(SL, '<pre run out="3" live>', "<pre live>"), "", "slides"),
    ("two parts with one slide", plan(lambda j, s: s[3].update(slides="4")), "slide 4 belongs to two parts", "plan"),
    ("two parts that share one of their slides", plan(lambda j, s: s[3].update(slides="4-5")), "slide 4 belongs to two parts", "plan"),
    ("a part without a slide", plan(lambda j, s: (s[2].update(slides="4-5"), s[3].update(slides=""))), "has no slide of its own", "plan"),
    ("Arabic in the starter of an exercise", ex("first", lambda x: x["starter"].insert(2, "// " + AR["first"])), "Arabic text inside code", "lab"),
    ("Arabic in code with a mistake", ex("lost", lambda x: x["code"].append("// " + AR["first"])), "Arabic text inside code", "lab"),
    ("Arabic in a line that is too much", ex("pin", lambda x: x["distractors"].append("// " + AR["first"])), "Arabic text inside code", "lab"),
    ("the table of problems shows a solution", troubles('`string res = "";`'), "gives away the solution of exercise lost", "lab"),
    ("the table of problems shows a part of a solution", troubles("`i < s.Length`"), "gives away the solution of exercise double", "lab"),
    ("a hint shows the corrected line", ex("double", lambda x: x["hints"].append(x["hints"].pop() + " `i < s.Length`")), "hint 3 contains the solution", "lab"),
    ("a route without one of the goals", swap(LAB, '"second": ["pin", "double"], "more": ["first"', '"second": ["pin"], "more": ["double", "first"'), "no exercise for goal 4", "warnings"),
    ("a solution of the worksheet in the summary, without %RUN", lambda d: solution_in_summary(d, ""), "is the same code as in worksheet.tex", "reuse"),
    ("a solution of the worksheet on a slide, without run", solution_on_slide, "is the same code as in worksheet.tex", "reuse"),
    ("a goal that is checked only in an optional part", plan(lambda j, s: s[3].update(optional=True)), "goal 1 is checked only in an optional part", "plan"),
    ("a hint with the text of a blank", ex("capitals", lambda x: x["hints"].append(x["hints"].pop() + " `s[i]`")), "hint 3 contains the solution", "lab"),
    ("a hint with the solution of another exercise", ex("double", lambda x: x["hints"].append(x["hints"].pop() + ' `string res = "";`')), "a hint of double gives away the solution of exercise lost", "lab"),
    ("string methods in the tracing table", demo(lambda q: q["watch"].append("s.ToUpper()")), "", "lab"),
    ("a short solution of the worksheet with another name", swap("summary.tex", "%RUN", "\\begin{minted}{csharp}\npublic static bool Matches(string t)\n{\n    return t[0] == t[t.Length - 1];\n}\n\\end{minted}\n%RUN"), "'Matches' is the same code as in worksheet.tex", "reuse"),
    ("an empty line as input", swap(SL, "<h2>" + AR["title"] + "</h2>", "<h2>" + AR["title"] + '</h2>\n<pre run in="" out="0">\nConsole.WriteLine(Console.ReadLine().Length);\n</pre>'), "", "run"),
    ("Arabic in the text of a console", swap(WS, "\\begin{minted}{text}\n", "\\begin{minted}{text}\n" + AR["first"] + "\n"), "Arabic text inside code", "lint"),
    ("a route with an unknown name", swap(LAB, '"regular": {', '"normal": {'), "there is no route 'normal'", "lab"),
    ("live slides without a lab are compared too", without_lab, "simulator disagrees", "command"),
    ("a class that is only in use", shared_class, "if / else / for / while without braces", "command"),
    ("a column of the tracing table without values", ex("zoom", lambda x: x.update(watch=["s[j]" if w == "s[i]" else w for w in x["watch"]])), "is always empty", "browser"),
    ("a prediction that is really zzz", ex("last2", lambda x: x.update(code=['for (int i = 0; i < 3; i++)', '{', '    Console.Write("z");', '}'], output=["zzz"], wrong=[])), "", "browser"),
    ("a symbol of a string before strings are taught", lambda d: early_index(d), "uses the symbols and methods of a string", "reuse"),
    ("a part with negative minutes", plan(lambda j, s: (s[7].update(min=21), s[8].update(min=-5))), "needs a whole number of minutes", "plan"),
    ("a plan without free minutes", plan(lambda j, s: s[7].update(min=13)), "0 minutes are free", "plan"),
    ("a double lesson without a plan for being late", plan(lambda j, s: j["sessions"][0].pop("late")), "'late' is missing", "plan"),
    ("90 minutes of teaching", plan(lambda j, s: j.update(net=90)), "45 minutes are 40", "plan"),
    ("a lab part without a lab", lambda d: os.remove(os.path.join(d, LAB)), "there is no lab.json", "plan"),
    ("an answer in a table of the worksheet", swap(WS, "\\ifwithsols\\outCode{'4'}\\fi", "\\outCode{'4'}"), "students see the result", "lint"),
    ("the given code fails in another way", ex("double", lambda x: x.update(code=[q.replace("i <= s.Length;", "i = s.Length;") for q in x["code"]])), "should fail with IndexOutOfRangeException", "run"),
    ("a hint with the lines of the solution", ex("first", lambda x: x["hints"].append(x["hints"].pop() + " int count = 0; for (int i = 0; i <= s.Length - 1; i++) { if (s[i] == s[0]) { count++; } } return count;")), "hint 3 contains the solution", "lab"),
    ("outputs written as numbers", ex("capitals", lambda x: [t.update(output=int(t["output"])) for t in x["tests"]]), "", "run"),
    ("Arabic in the code of an option", ex("stop", lambda x: x["options"][0].update(text='`Console.WriteLine("' + AR["solved"] + '");`')), "Arabic text inside code", "lab"),
    ("a symbol of two places in a drawing", swap(SL, "</cells>", chr(0x1f600) + "</cells>"), "takes two places", "lint"),
    ("exercises in the wrong round", swap(LAB, '"exercises": ["last2", "capitals"], "second": ["pin", "double"], "more": ["zoom", "stop"]', '"exercises": ["pin", "double"], "second": ["last2", "capitals"], "more": ["zoom", "stop"]'), "practises only [1, 2]", "lab"),
    ("a new goal that only the recall question checks", plan(lambda j, s: (s[-1].update(goals=[4]), s[0].update(goals=[2]))), "the exit part does not have this goal", "plan"),
    ("a solution without its method", swap(SL, 'string w = "CLOUD";', 'string w = "CLOUD";\n</pre>\n<pre run>\nstring word = "PLANET";\nstring all = "";\nfor (int k = 0; k < word.Length; k += 2)\n{\n    all = all + word[k];\n}\nConsole.WriteLine(all);'), "the loop is the same as in worksheet.tex", "reuse"),
    ("a short solution of a worksheet", short_copy, "is the same code as in", "reuse"),
    ("a hint that asks about a wrong condition", ex("capitals", lambda x: x["hints"].append(x["hints"].pop() + " `i < s.Length - 1`?")), "", "lab"),
    ("inputs written as numbers", ex("last2", lambda x: x.update(input=[4, 7])), "", "run"),
    ("a test without braces", ex("first", lambda x: x["tests"][0].update(after="for (int i = 0; i < 1; i++) Console.Write(1);")), "without braces", "lab"),
    ("Arabic in the code of a demo text", swap(LAB, '"trouble": [', '"trouble": [ {"see": "`' + AR["solved"] + '()`", "why": "x", "do": "y"},'), "Arabic text inside code", "lab"),
    ("half a minute", plan(lambda j, s: s[7].update(min=3.5)), "needs a whole number of minutes", "plan"),
    ("a solution that students can see", swap(WS, "\\ifwithsols\n\\begin{boxSolution}", "\\iftrue\n\\begin{boxSolution}"), "a boxSolution is visible to students", "lint"),
    ("a gap number twice", ex("capitals", lambda x: x.update(code=x["code"] + ["// __1__"])), "the same gap number is used twice", "lab"),
    ("a tracing table that is too long", ex("zoom", lambda x: x.update(code=["string s = \"ab\";", "int count = 0;", "for (int i = 0; i < 2; i++)", "{", "    for (int k = 0; k < 900; k++)", "    {", "        count++;", "    }", "}"])), "more than 3000 steps", "browser"),
    ("a corrected line without braces", ex("double", lambda x: x.update(solution={"line": 4, "text": "    for (int k = 0; k < 1; k++) s = s + \"\"; for (int i = 0; i < s.Length; i++)"})), "without braces", "lab"),
    ("Arabic in the code before a live program", swap(SL, '<pre run out="04617"', '<pre run before="string q = \\"' + AR["solved"] + '\\";" out="04617"'), "Arabic text inside code", "lint"),
    ("a solution that returns a space too much", ex("stretch", lambda x: x.update(solution=[q.replace("return res;", 'return res + " ";') for q in x["solution"]])), "other spaces at its end", "run"),
    ("code that has no mistake in it", ex("double", lambda x: x.update(code=[q.replace("i <= s.Length;", "i <= s.Length - 1;") for q in x["code"]])), "there is no mistake to find", "browser"),
    ("a hint with the corrected line, without signs of code", ex("lost", lambda x: x["hints"].append(x["hints"].pop() + ' string res = "";')), "hint 3 contains the solution", "lab"),
    ("a hint with the solution in short form", ex("lost", lambda x: x.update(solution={"line": 8, "text": "            res = res + s[i];"}, hints=["a", "b", "`res += s[i];`"])), "hint 3 contains the solution", "lab"),
    ("a hint with the whole output", ex("last2", lambda x: x["hints"].append("`L`, `O`, `6`")), "contains the solution", "lab"),
    ("a hint that asks about a longer condition", ex("capitals", lambda x: x["hints"].append(x["hints"].pop() + " `i < s.Length && s[i] != ' '`?")), "", "lab"),
    ("a round without one of its goals", swap(LAB, '"exercises": ["last2", "capitals"], "second": ["pin", "double"], "more": ["zoom", "stop"]', '"exercises": ["last2", "capitals"], "second": ["pin"], "more": ["zoom", "stop"]'), "practises goal 4, but the route", "lab"),
    ("a goal of the lab that is only homework", ex("double", lambda x: x.update(where="home")), "no exercise for it has", "lab"),
    ("the answer of a question in one expression", swap(SL, 'string w = "CLOUD";', 'string w = "CLOUD";\nbool same = w[0] == w[w.Length - 1];'), "the whole solution in worksheet.tex", "reuse"),
    ("Remove of a class is not Remove of a string", swap(SL, 'string w = "CLOUD";', 'string w = "CLOUD";\nlist.Remove(w);'), "", "lint"),
    ("Remove of an object in an array", swap(SL, 'string w = "CLOUD";', 'string w = "CLOUD";\nbags[0].Remove(1);'), "", "lint"),
    ("no routes", swap(LAB, '"routes"', '"notes"'), "'routes' is missing", "lab"),
    ("one round in the plan and two in the lab", plan(lambda j, s: s[-2].update(kind="solo")), "has a second round", "lab"),
    ("a file with Main that does not run", lambda d: open(os.path.join(d, "code", "CountLetter.cs"), "a", encoding="utf-8").close() or swap("code/CountLetter.cs", " Main(", " main(")(d), "nothing in this file runs", "run"),
    ("a mistake in the starter", ex("first", lambda x: x.update(starter=["public static int CountLikeFirst(string s"])), "the code in 'starter' has a mistake", "browser"),
    ("numbers in braces", swap(SL, 'string w = "CLOUD";', 'string w = "CLOUD";\nConsole.WriteLine("Value: {0}", 7);'), "the old way with {0}", "lint"),
    ("a string operation that is not allowed", swap(SL, 'string w = "CLOUD";', 'string w = "CLOUD";\nw = w.Replace("C", "c");'), "string operations of the Bagrut", "lint"),
    ("a route is missing", lambda d: without_route(d), "the route 'regular' is missing", "lab"),
    ("homework in a route of the class", swap(LAB, '"last2", "capitals"]', '"last2", "capitals", "first"]'), "but that is homework", "lab"),
    ("slides in another order than the parts", plan(lambda j, s: (s[4].update(slides="12"), s[10].update(slides="6"))), "comes before the slides of an earlier part", "plan"),
    ("a check on a slide that has none", swap(PLAN, "$5$\"", "$9$\""), "says that it is checked on slide 9", "plan"),
    ("input that is missing is not an exception of C#", swap(SL, "<h2>" + AR["title"] + "</h2>", "<h2>" + AR["title"] + '</h2>\n<pre run fails="ArgumentNullException">\nint x = int.Parse(Console.ReadLine());\n</pre>'), "simulator disagrees", "run"),
    ("an option of a vote that appears later", swap(SL, "<li>`res = res + s[i];`</li>", '<li class="step">`res = res + s[i];`</li>'), "", "slides"),
    ("words with the ending of the accusative", swap(G, AR["text"], AR["word4"]), AR["method"], "lint"),
    ("a solution of the worksheet in the summary", solution_in_summary, "is the same code as in worksheet.tex", "reuse"),
    ("a %RUN block with a method and no call", solution_in_summary, "", "run"),
    ("%RUN without a program", lambda d: open(os.path.join(d, "summary.tex"), "a", encoding="utf-8").write('\n%RUN out="3"\n'), "no code block after this %RUN", "run"),
    ("a wrong output before an exception", swap(SL, '<pre run fails="IndexOutOfRangeException">', '<pre run fails="IndexOutOfRangeException" out="zzz">'), "but the lesson says 'zzz'", "run"),
    ("one line to put in order", ex("pin", lambda x: x.update(lines=["return res;"], distractors=[])), "at least 3 lines", "lab"),
    ("a vote with a letter that is not there", swap(SL, 'right="', 'right="F'), "a vote needs right", "lint"),
    ("the page is too wide", ex("last2", lambda x: x.update(title="W" * 90)), "too wide", "browser"),
]


def run(i):
    name, change, want, stage, *source = CASES[i]
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "lesson")
        shutil.copytree(source[0] if source else EXAMPLE, d)
        change(d)
        out, rep = io.StringIO(), lesson.Report()
        out.reconfigure = lambda **k: None  # the command sets the encoding of the console
        stop = ""
        try:
            with contextlib.redirect_stdout(out):
                if stage == "command":
                    command(d)
                p = lesson.check_plan(d, rep)
                lab = labtool.load(d, len(p["goals"]), rep, lesson.lint_words, lesson.lint_code)
                if stage in ("lint", "all"):
                    for f in (G, WS, "summary.tex"):
                        lesson.lint_tex(os.path.join(d, f), rep)
                    deck.lint(os.path.join(d, SL), rep, lesson.lint_words, lesson.lint_code)
                if stage in ("guide", "all"):
                    lesson.sync_guide(d, p, rep)
                if stage in ("reuse", "all"):
                    P = lesson.programs(d, p, lab, rep) + lesson.shown_code(d, lab)
                    originality.check_reuse(P, lesson.ROOT, set(p.get("allow", [])), rep, p["title"])
                    originality.check_stage(P, p.get("stage"), set(p.get("allow", [])), rep)
                if stage in ("run", "all"):
                    lesson.check_programs(lesson.programs(d, p, lab, rep), rep)
                if stage == "browser" and not source:  # only what was changed: "nothing" does the whole example
                    with open(os.path.join(EXAMPLE, "lab.json"), encoding="utf-8") as f:
                        known = {x["id"]: x for x in json.load(f)["exercises"]}
                    with open(os.path.join(d, "lab.json"), encoding="utf-8") as f:
                        changed = [x["id"] for x in json.load(f)["exercises"] if x != known.get(x["id"])]
                    if changed:
                        lab["exercises"], lab["routes"] = [x for x in lab["exercises"] if x["id"] in changed], None
                if stage in ("browser", "all"):
                    labtool.write_html(lab, os.path.join(tmp, "x", "lab.html"))
                    html = lesson.read(os.path.join(tmp, "x", "lab.html"))
                    if '"solution"' in html or "res = res + s[i - 1]" in html:
                        rep.error("lab", "the solutions are in the student's file")
                    labtool.check_browser(lab, os.path.join(tmp, "x", "lab.html"), rep)
                if stage in ("slides", "all"):
                    deck.write_html(d, p, os.path.join(tmp, f"deck{i}", "slides.html"))
                    deck.check_browser(os.path.join(tmp, f"deck{i}", "slides.html"), deck.programs(os.path.join(d, SL)), rep)
        except SystemExit as e:  # the script refuses to go on
            stop = str(e)
        errors = [f"ERROR {stop}"] if stop else [q for q in out.getvalue().split("\n") if q.startswith("ERROR") or (stage in ("reuse", "all", "plan", "warnings") or stage == "lint" and want) and q.startswith("WARN")]
        good = any(want in q for q in errors) if want else not errors
        return name, good, errors


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    failed, todo = 0, [i for i, c in enumerate(CASES) if not sys.argv[1:] or any(q in c[0] for q in sys.argv[1:])]  # checks.py "route" "hint": only the cases with these words
    with ProcessPoolExecutor(5) as pool:
        slow = ["all", "browser", "slides", "command", "run"]  # these start first, so nothing waits for them at the end
        jobs = {i: pool.submit(run, i) for i in sorted(todo, key=lambda i: slow.index(CASES[i][3]) if CASES[i][3] in slow else 9)}
        for name, good, errors in (jobs[i].result() for i in todo):
            failed += not good
            print("ok  " if good else "FAIL", name, "" if good else errors[:4])
    print(f"{len(todo) - failed} of {len(todo)} as expected")
    sys.exit(bool(failed))
