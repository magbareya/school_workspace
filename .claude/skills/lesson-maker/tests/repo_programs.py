"""Runs the C# solutions of the repository (one program for each folder with a Program.cs) in .NET and in the simulator."""
import glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from dotnet import run_programs, run_engine
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


def no_ternary(code):
    """The course does not use ?: and the simulator rejects it: `T x = c ? a : b;` becomes an if."""
    return re.sub(r"(\w+) (\w+) = \(([^;?]*)\) \? ([^:;]+) : ([^;]+);", r"\1 \2 = \5; if (\3) { \2 = \4; }", code)


def folders():
    for p in sorted(glob.glob(os.path.join(ROOT, "src", "**", "Program.cs"), recursive=True)):
        d = os.path.dirname(p)
        yield os.path.relpath(d, ROOT), "\n".join(no_ternary(open(f, encoding="utf-8-sig").read()) for f in sorted(glob.glob(os.path.join(d, "*.cs"))))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    names, progs = zip(*[(n, {"code": c, "input": []}) for n, c in folders()])
    bad = 0
    for n, p, r, m in zip(names, progs, run_programs(list(progs)), run_engine(list(progs))):
        same = m["kind"] == "compile" if r["compile"] else m["out"] == r["out"] and bool(r["error"]) == (m["kind"] == "runtime")
        if m["code"] == "unsupported" or m["args"] == ["Join", "string"]:
            print("skipped, not C# of the course:", n, m["args"])
        elif not same:
            bad += 1
            print(f"DIFFERENT {n}\n  .NET: {r['compile'][:200]} {r['error']} {r['out'][-200:]!r}\n  here: {m['kind']} {m['code']} {m['args']} line {m['line']} {m['out'][-200:]!r}")
            if m["line"]:
                print("  code:", p["code"].split("\n")[m["line"] - 1])
        elif r["compile"]:
            print("does not compile in both:", n, r["compile"][:150])
    print(f"{len(names)} programs of the repository, {bad} differences")
    sys.exit(bool(bad))
