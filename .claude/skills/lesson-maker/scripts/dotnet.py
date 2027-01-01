"""Runs C# programs with the real .NET compiler, and the same programs with the lab engine.

All programs are compiled in one project, so a whole lesson takes one build. Programs that do not
compile are found from the compiler messages and removed, and the rest is built again."""
import json, os, re, shutil, subprocess, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "engine", "csharp.js")
RUNNER = r"""
using System; using System.IO; using System.Threading; using System.Collections.Generic; using System.Text.Json; using System.Globalization;
class Page : StringWriter { // a program that prints without end stops here and does not fill the memory
  public override void Write(char c) { Check(); base.Write(c); }
  public override void Write(string s) { Check(); base.Write(s); }
  public override void Write(char[] b, int i, int n) { Check(); base.Write(b, i, n); }
  void Check() { if (GetStringBuilder().Length > 2000000) throw new TimeoutException(); }
}
static class Runner {
  static void Main(string[] args) {
    var inputs = JsonSerializer.Deserialize<Dictionary<string, string[]>>(File.ReadAllText(args[0]));
    var done = new HashSet<string>(args[2].Split(','));
    using var log = new StreamWriter(args[1], true) { AutoFlush = true }; // one line when a program starts and one when it ends
    CultureInfo.DefaultThreadCurrentCulture = CultureInfo.CurrentCulture = new CultureInfo("en-US");
    foreach (var t in typeof(Runner).Assembly.GetTypes()) {
      if (!t.Name.StartsWith("Entry_")) continue;
      string id = t.Name.Substring(6), err = "";
      if (done.Contains(id)) continue;
      log.WriteLine(JsonSerializer.Serialize(new[] { id }));
      var sw = new Page(); sw.NewLine = "\n";
      Console.SetOut(sw); Console.SetIn(new StringReader(string.Join("\n", inputs[id]) + (inputs[id].Length > 0 ? "\n" : "")));
      var th = new Thread(() => {
        try { t.GetMethod("Go").Invoke(null, null); }
        catch (Exception e) { err = (e.InnerException ?? e).GetType().Name; }
      }, 1024 * 1024); // the stack of a normal program
      th.IsBackground = true; th.Start();
      bool stuck = !th.Join(4000);
      if (stuck || err == "TimeoutException") err = "Timeout";
      log.WriteLine(JsonSerializer.Serialize(new[] { id, err == "Timeout" ? "" : sw.ToString(), err }));
      if (stuck) break; // its thread cannot be stopped, so the other programs run in a new process
    }
    Environment.Exit(0);
  }
}
"""
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net{v}.0</TargetFramework>
<AssemblyName>lab</AssemblyName><Nullable>disable</Nullable><ImplicitUsings>disable</ImplicitUsings>
<StartupObject>Runner</StartupObject><SatelliteResourceLanguages>en</SatelliteResourceLanguages><TreatWarningsAsErrors>false</TreatWarningsAsErrors>
</PropertyGroup></Project>"""


def available():
    """Is there a .NET SDK? (The runtime alone cannot compile.)"""
    return shutil.which("dotnet") is not None and bool(subprocess.run(["dotnet", "--list-sdks"], capture_output=True, text=True).stdout.strip())


def _sdk():
    out = subprocess.run(["dotnet", "--list-sdks"], capture_output=True, text=True).stdout
    return max(int(x) for x in re.findall(r"^(\d+)\.", out, re.M))


def _blank(code, holes=False):
    """The code with comments and texts blanked out (same length), so that searches find only real code. holes: {x} in $"..." is code too."""
    if holes:
        inside = lambda m: re.sub(r"\{\{|\}\}|\{([^{}]*)\}|[^\n]", lambda q: f" {q.group(1)} " if q.group(1) is not None else " " * len(q.group(0)), m.group(0))  # noqa: E731
        code = re.sub(r'//[^\n]*|/\*.*?\*/|\$"(?:\\.|[^"\\\n])*"|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'', lambda m: inside(m) if m.group(0)[0] == "$" else m.group(0), code, flags=re.S)
    keep = lambda m: re.sub(r"[^\n]", " ", m.group(0))  # noqa: E731
    return re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'', keep, code, flags=re.S)


TYPE_DEF = r"(?:\b(?:public|internal|private|protected|abstract|static|sealed)\s+)*\b(?:class|interface)\s+\w+[^{;]*\{"
METHOD_DEF = r"(?:\b(?:public|private|internal)\s+)*\bstatic\s+(?:(?:public|private|internal)\s+)*[\w\[\],]+(?:<[\w\[\], <>]+>)?(?:\[,?\])*\s+\w+(?:<\w+>)?\s*\([^)]*\)\s*\{"


def _take(code, pattern):
    """Definitions that match the pattern, with their bodies, and everything outside them."""
    seen, found, rest, pos = _blank(code), "", "", 0
    for m in re.finditer(pattern, seen):
        if m.start() < pos:
            continue
        depth, k = 0, m.end() - 1
        while k < len(code):
            depth += {"{": 1, "}": -1}.get(seen[k], 0)
            k += 1
            if depth == 0:
                break
        rest += code[pos:m.start()]
        found += code[m.start():k] + "\n"
        pos = k
    return found, rest + code[pos:]


def _open_namespaces(code):
    """namespace School { ... } -> its content: every program gets a namespace of its own."""
    while m := re.search(r"\bnamespace\s+[\w.]+\s*([{;])", _blank(code)):
        seen, depth, end = _blank(code), 0, None
        for k in range(m.start(1), len(code)) if m.group(1) == "{" else ():
            depth += {"{": 1, "}": -1}.get(seen[k], 0)
            if depth == 0:
                end = k
                break
        code = code[:m.start()] + (code[m.end():] if end is None else code[m.end():end] + code[end + 1:])
    return code


MAIN = re.compile(r"\b((?:(?:public|private|protected|internal|static)\s+)+)(void|int)\s+Main\s*\(\s*(string\s*\[\s*\]\s*\w+\s*)?\)")


def _main(code):
    """The first method that C# accepts as the start of a program, or None."""
    return next((m for m in MAIN.finditer(_blank(code)) if "static" in m.group(1).split()), None)


def _wrap(i, code):
    """Puts one program in its own namespace. Statements and methods outside a class go into a class of their own."""
    lines = {"using System;"}
    for m in reversed(list(re.finditer(r"\busing\s+(?:static\s+)?[\w.]+\s*;", _blank(code)))):  # also beside a comment, or two in one line
        lines.add(" ".join(m.group(0).split()))
        code = code[:m.start()] + code[m.end():]
    using = "".join(f"{u}\n" for u in sorted(lines))
    code = _open_namespaces(code)
    classes, rest = _take(code, TYPE_DEF)
    methods, rest = _take(rest, METHOD_DEF)
    seen = _blank(classes)
    main = _main(classes)
    if main and not _blank(rest).strip():
        call = re.findall(r"\bclass\s+(\w+)", seen[: main.start()])[-1]
    else:
        call = "Top__"
    loose = ""
    if methods or _blank(rest).strip() or not main:
        body = "" if _main(methods) and not _blank(rest).strip() else "public static void Main() {\n" + rest + "\n}"
        loose = "static class Top__ {\n" + methods + body + "\n}\n"
    body = classes + loose
    main = _main(body) if call != "Top__" else _main(loose)
    args = "new string[0]" if main.group(3) else ""
    for m in reversed([m for m in MAIN.finditer(_blank(body)) if "static" in m.group(1).split()]):  # the runner must reach it
        body = body[:m.start(1)] + "public static " + body[m.end(1):]
    return f"{using}namespace Lab__{i} {{\n{body}\npublic static class Entry_{i} {{ public static void Go() {{ {call}.Main({args}); }} }}\n}}\n"


def run_programs(progs):
    """progs: [{'code', 'input': [...]}] -> [{'compile': 'CS0266 ...' or '', 'out': str, 'error': exception name}]"""
    res = [{"compile": "", "out": "", "error": ""} for _ in progs]
    if not progs:
        return res
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        def put(name, text):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        put("lab.csproj", CSPROJ.replace("{v}", str(_sdk())))
        put("Runner.cs", RUNNER)
        put("in.json", json.dumps({str(i): [str(q) for q in p.get("input") or []] for i, p in enumerate(progs)}))
        for i, p in enumerate(progs):
            put(f"P{i}.cs", _wrap(i, p["code"]))
        for _ in range(5):  # syntax errors hide type errors, so a few rounds may be needed
            b = subprocess.run(["dotnet", "build", "-v", "q", "--nologo", "-o", os.path.join(d, "bin")], cwd=d, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if b.returncode == 0:
                break
            hit = set()
            for i, code, msg in re.findall(r"[\\/]P(\d+)\.cs\(\d+,\d+\): error (CS\d+): (.*?)(?: \[|$)", b.stdout, re.M):
                i = int(i)
                hit.add(i)
                if code not in res[i]["compile"]:
                    res[i]["compile"] += f"{code} {msg}; "
            if not hit:
                raise RuntimeError("dotnet build failed:\n" + b.stdout[-3000:] + b.stderr[-1000:])
            for i in hit:
                os.remove(os.path.join(d, f"P{i}.cs"))
        out = os.path.join(d, "out.txt")
        left, done = sum(not r["compile"] for r in res), {}
        while len(done) < left:  # one round, and one more after each program that ends the whole process
            r = subprocess.run(["dotnet", os.path.join(d, "bin", "lab.dll"), os.path.join(d, "in.json"), out, ",".join(done)], cwd=d, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            before = len(done)
            with open(out, encoding="utf-8") as f:
                for k, *end in map(json.loads, f):  # a program that started and did not end: no exception can be caught there
                    done[k] = end or done.get(k) or ["", "StackOverflowException"]
            if len(done) == before:
                raise RuntimeError("the programs could not be run:\n" + r.stderr[-2000:])
        for k, (text, err) in done.items():
            res[int(k)].update(out=re.sub(rf"Lab__{k}\.(?=\w)", "", text), error=err)  # without the namespace
    return res


def run_engine(progs):
    """The same programs in the lab engine -> [{'kind': None/'compile'/'runtime', 'code', 'line', 'out'}]"""
    if not progs:
        return []
    js = ("const {CS}=require(process.argv[1]);const P=JSON.parse(require('fs').readFileSync(0,'utf8'));"
          "console.log(JSON.stringify(P.map(p=>{const r=CS.run(p.code,p.input||[]);"
          "return {out:r.out,last:r.last,kind:r.error&&r.error.kind,code:r.error&&r.error.code,line:r.error&&r.error.line,args:r.error&&r.error.args}})))")
    r = subprocess.run(["node", "-e", js, os.path.abspath(ENGINE)], input=json.dumps(progs), capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise RuntimeError(r.stderr)
    return json.loads(r.stdout)
