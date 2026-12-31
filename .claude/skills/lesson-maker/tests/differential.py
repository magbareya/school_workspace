"""Compares the lab engine with the real C# compiler on every program of programs.txt and programs_oop.txt.

Each program starts with a header line: "### in=<line|line> [err=<Exception>]" or "### cs=<error code>".
Usage: python differential.py [extra programs file ...]"""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from dotnet import run_programs, run_engine
from codes import right_reason


def load(path):
    out = []
    for part in re.split(r"^### ?", open(path, encoding="utf-8").read(), flags=re.M)[1:]:
        head, code = part.split("\n", 1)
        opts = dict(re.findall(r"(in|err|cs)=(.*?)(?= (?:err|cs)=|$)", head))
        out.append({"code": code, "input": opts["in"].split("|") if opts.get("in") else [], "err": opts.get("err"), "cs": opts.get("cs")})
    return out


if __name__ == "__main__":
    progs = [p for f in ([os.path.join(HERE, "programs.txt"), os.path.join(HERE, "programs_oop.txt")] + sys.argv[1:]) for p in load(f)]
    real, mine = run_programs(progs), run_engine(progs)
    bad = 0
    for i, (p, r, m) in enumerate(zip(progs, real, mine), 1):
        if r["compile"]:
            ok = m["kind"] == "compile" and (not p["cs"] or p["cs"] in r["compile"]) and right_reason(m["code"], r["compile"])
        else:
            ok = not p["cs"] and m["kind"] != "compile" and (r["out"] == m["out"] or r["error"] == "StackOverflowException") and bool(r["error"]) == (m["kind"] == "runtime") and (r["error"] or None) == p["err"]
        if not ok:
            bad += 1
            print(f"--- program {i}\n{p['code'].strip()}\n  .NET  : {json.dumps(r)}\n  engine: {json.dumps(m)}")
    print(f"{len(progs)} programs, {bad} differences")
    sys.exit(bool(bad))
