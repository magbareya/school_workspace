"""Forms of a C# file that the simulator does not need but real C# accepts: they must also work in scripts/dotnet.py."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from dotnet import run_programs  # noqa: E402

FILES = [  # code, output, exception
    ("using System;\nusing System.Collections.Generic;\nclass Program { static void Main() { List<int> a = new List<int>(); a.Add(4); Console.WriteLine(a.Count); } }", "1", ""),
    ("using System;\nnamespace School\n{\n    class Dog { public string Name() { return \"Rex\"; } }\n    class Program { static void Main(string[] args) { Console.WriteLine(new Dog().Name()); } }\n}", "Rex", ""),
    ("using System;\nnamespace School;\nclass Program { static void Main() { Console.WriteLine(\"namespace X {\"); } }", "namespace X {", ""),
    ("class Node<T> { public T Value; public Node(T v) { Value = v; } }\nstatic Node<int> Make(int x) { return new Node<int>(x); }\nConsole.WriteLine(Make(3).Value);", "3", ""),
    ("int n = 1; while (n > 0) { Console.WriteLine(n); }", "", "Timeout"),
    ("int n = 1; while (n > 0) { n = 2; }", "", "Timeout"),
    ("static int F(int n) { return F(n + 1) + 1; } static void Main() { Console.WriteLine(F(0)); }", "", "StackOverflowException"),
    ("using System; // Console\nusing System.IO; using System.Text;\nConsole.WriteLine(\"N0.Widget Infinity\");", "N0.Widget Infinity", ""),
    ("class Dog { } Console.WriteLine(new Dog()); Console.WriteLine(new Dog[1]);", "Dog\nDog[]", ""),
    ("Console.WriteLine(1.0 / 0); Console.WriteLine(2.5);", "\u221e\n2.5", ""),
]
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    bad = [(c, r) for (c, out, err), r in zip(FILES, run_programs([{"code": c} for c, _, _ in FILES])) if r["compile"] or r["out"].strip() != out or r["error"] != err]
    for c, r in bad:
        print(c, "\n  ->", r)
    # A program that prints nothing: a compile error of the simulator alone must still be reported
    import contextlib, io, dotnet, lesson
    dotnet.run_programs = lambda P: [{"compile": "", "out": "", "error": ""} for _ in P]
    dotnet.run_engine = lambda P: [{"kind": "compile", "code": "badOp2", "args": [], "out": ""} for _ in P]
    rep = lesson.Report()
    with contextlib.redirect_stdout(io.StringIO()):
        lesson.check_programs([{"where": "x", "code": "int x = 1;", "expect": None, "fails": None}], rep)
    if not rep.errors:
        bad.append("a silent program hides a compile error of the simulator")
        print(bad[-1])
    import notes, originality
    if lesson.place(os.path.join(os.path.dirname(os.path.abspath(__file__)), "oop_lesson")) != os.path.join("samples", "oop_lesson") or lesson.place(os.path.join(lesson.ROOT, "src", "a", "lessons", "x")) != os.path.join("a", "lessons", "x"):
        bad.append("the pages of a lesson would go to a wrong folder")
        print(bad[-1])
    told = notes.student_text(lesson.ROOT + "/src/basics/lessons/07-strings_scan", {}, {"demos": [{"title": "Demo", "code": "int demo = 1;"}]})
    if "RemoveDashes" not in told or "int demo = 1;" not in told or "0 '" not in told or "s[i] != c" in told.split("# Summary")[1]:
        bad.append("the second reader does not get everything, or gets answers")
        print(bad[-1])
    slide = '<h2>x</h2><ol right="B" class="vote"><li>1</li></ol><div class="card answer">one <div>two</div> three</div><table class="answer"><tr><td>four</td></tr></table>'
    if notes.answer(slide) != ("B", "one <div>two</div> three") or [q[2] for q in notes.of_class(slide, "answer")][1:] != ["<tr><td>four</td></tr>"]:
        bad.append("the answers of a slide are not found")
        print(bad[-1], notes.answer(slide))
    if "array" not in originality.concepts('Console.WriteLine("http://x"); int[] a = new int[2];') or "cast" not in originality.concepts("Dog d = (Dog)a;") or "cast" in originality.concepts("Dog d = new Dog(a); // (Dog)a"):
        bad.append("what a program uses is not found")
        print(bad[-1])
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        for code in ('Console.WriteLine("a // b"); break;', "int m = a > b ? s.Length : 0;", "double m = a > b ? 1.5 : 0;", "int m = a > b\n    ? 1\n    : 0;"):
            lesson.lint_code("x", code, 1, rep)
        lesson.lint_code("fine", 'Console.WriteLine("really? yes: break;"); // a ? b : c', 1, rep)
    if said.getvalue().count("ERROR") != 4 or "fine" in said.getvalue():
        bad.append("forbidden C#: " + said.getvalue())
        print(bad[-1])
    if lesson.tex("**a `x` b** c **d `y_1` 50%** $x_1$") != "\\textbf{a $x$ b} c \\textbf{d \\textenglish{y\\_1} 50\\%} $x_1$":
        bad.append("bold text with code: " + lesson.tex("**a `x` b** c **d `y_1` 50%** $x_1$"))
        print(bad[-1])
    loops = {"for (;;) { if (i > 0) { if (j > 0) { for (;;) { x++; } } } }": True, "for (;;) for (;;) { }": True, "for (;;) { x++; } while (y) { }": False, "for (;;) { if (F(x)) { x++; } } for (;;) { }": False}
    if any(originality.nested(c) != yes for c, yes in loops.items()):
        bad.append("nested loops")
        print(bad[-1])
    if lesson.run_python([{"code": "raise SystemExit(1)", "input": []}])[0]["error"] != "exit code 1":
        bad.append("a Python program that fails without a message")
        print(bad[-1])
    if lesson.run_python([{"code": "print(input())", "input": []}])[0]["error"] != "EOFError" or lesson.run_python([{"code": "print(len(input()))", "input": [""]}])[0]["out"].strip() != "0":
        bad.append("the input of a Python program")
        print(bad[-1])
    if lesson.run_python([{"code": "while True:\n    print('x' * 1000)", "input": []}])[0]["error"] != "Timeout":
        bad.append("a Python program that prints without end")
        print(bad[-1])
    slow = lesson.run_python([{"code": "while True:\n    pass", "input": ["x" * 1000] * 300}, {"code": "print(int(input()) + 1)\nprint(input() == '')", "input": [4, ""]}])
    if slow[0]["error"] != "Timeout" or slow[1]["out"].split() != ["5", "True"]:
        bad.append("the input of a Python program")
        print(bad[-1], slow)
    if lesson.tex("`3.14` `-5` `x`") != "$3.14$ $-5$ $x$":
        bad.append("numbers in the guide")
        print(bad[-1])
    fields = lambda q: [n for _, n in lesson.without_this(lesson.dotnet._blank(q))]  # noqa: E731
    good = "class A {\n private int count, sum;\n private static int all = 0;\n public A(int count) { this.count = count; sum = 0; }\n public int GetCount() { return count; }\n public int Twice(int sum) { int k = sum; return this.count * 2 + k; }\n public static int All() { return all; }\n public bool Same(A other) { return other.count == this.count; }\n}"
    if [n for _, n in lesson.without_this(lesson.dotnet._blank('class A {\n private string name;\n public string F() { return $"{name} {{name}} name"; }\n}', holes=True))] != ["name"]:
        bad.append("a field in an interpolated text")
        print(bad[-1])
    if fields(good) != ["sum", "count"]:
        bad.append("fields without this")
        print(bad[-1], fields(good))
    if "string" not in originality.concepts('string w = "a"; Console.WriteLine($"{{x}} {w.Length}");') or "string" in originality.concepts('Console.WriteLine($".Length {{.Length}}");'):
        bad.append("what an expression inside a text uses")
        print(bad[-1])
    one = originality.parts("def sum_even(n):\n    s = 0\n    for i in range(n):\n        if i % 2 == 0:\n            s += i  # add\n    return s\n", "python")
    two = originality.parts("x = 1\ndef other(k):\n  t = 0\n  for j in range(k):\n\n    if j % 2 == 0:\n      t += j\n  return t\nprint(other(4))", "python")
    flat = originality.parts("def other(k):\n    t = 0\n    for j in range(k):\n        if j % 2 == 0:\n            t += j\n        return t\n", "python")
    if one[0][0][1] != two[0][0][1] or one[0][0][1] == flat[0][0][1]:
        bad.append("the same Python method with other names")
        print(bad[-1])
    print(f"{len(FILES)} files, {len(bad)} wrong")
    sys.exit(bool(bad))
