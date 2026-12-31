"""Random class hierarchies with random statements, in the style of the Bagrut questions "valid, compile error or
runtime error, and what is printed?". Every program runs in .NET and in the simulator.
Usage: python fuzz_oop.py [programs] [seed]"""
import os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from dotnet import run_programs, run_engine
from codes import right_reason

NAMES, METHODS = ["A", "B", "C", "D"], ["F", "G", "H"]


def hierarchy(r):
    """Class texts. Mostly legal; now and then a modifier is wrong, because these errors are asked about too."""
    n, wrong = r.randint(2, 4), r.random() < 0.12
    names = NAMES[:n]
    base = {c: (r.choice(names[:i]) if i and r.random() < 0.9 else None) for i, c in enumerate(names)}
    abstract = {c: r.random() < 0.15 and c != names[-1] for c in names}
    face = r.random() < 0.35
    types = ["int", "object", "double", "string"] + names * 2 + (["I"] if face else [])
    ints = set()
    sigs, out = {}, []  # sigs[c]: (name, params) -> [kind, return type, access] of what c inherits or declares
    if face:
        out.append("public interface I { void F(); int K(A other); }")
    for i, c in enumerate(names):
        up = dict(sigs.get(base[c], {}))
        body, mine = [f'    protected int n{c} = {i + 1}; private int p{c} = {i + 5}; public int v = {i * 10};'], {}
        has_int = r.random() < 0.4
        body.append(f'    public {c}() {{ Console.WriteLine("ctor {c}"); }}')
        if has_int:
            init = r.choice(["", " : this()"])
            ints.add(c)
            body.append(f'    public {c}(int k){init} {{ this.v = k; Console.WriteLine("ctor {c} int " + v); }}')
        for _ in range(r.randint(1, 4)):
            name, ps = r.choice(METHODS), tuple(r.choice(types) for _ in range(r.choice([0, 0, 1, 1, 1, 2])))
            if up and r.random() < 0.6:
                name, ps = r.choice(list(up))
            if (name, ps) in mine:
                continue
            old = up.get((name, ps))
            if old and old[0] in ("virtual", "abstract", "override"):
                kind = r.choice(["override"] * 5 + ["new", "new virtual"] if old[0] != "abstract" else ["override"])
            elif old:
                kind = r.choice(["new", "", "new virtual"])
            else:
                kind = r.choice(["", "virtual", "virtual"] + (["abstract"] if abstract[c] else []))
            ret, acc = (old[1], old[2]) if kind == "override" else (r.choice(["void", "int", "string"]), r.choice(["public"] * 6 + ["protected"]))
            if wrong and r.random() < 0.3:
                kind = r.choice(["", "virtual", "override", "abstract"])
            mine[(name, ps)] = [kind.split()[-1] if kind else "", ret, acc]
            args = ", ".join(f"{t} a{k}" for k, t in enumerate(ps))
            say = f'"{c}.{name}({",".join(ps)})"'
            inner = r.choice(["", "", f" Console.WriteLine(v + n{c});", " Console.WriteLine(this);"])
            if old and kind == "override" and old[0] != "abstract" and r.random() < 0.4:
                inner += f' base.{name}({", ".join(f"a{k}" for k in range(len(ps)))});'
            end = {"void": "", "int": " return v;", "string": f' return "r{c}";'}[ret]
            head = f'    {acc} {kind + " " if kind else ""}{ret} {name}({args})'
            body.append(head + (";" if kind == "abstract" else f" {{ Console.WriteLine({say});{inner}{end} }}"))
        if r.random() < 0.3:
            body.append(f'    public override string ToString() {{ return "{c}" + {r.choice(["v", "base.ToString()", f"p{c}"])}; }}')
        if r.random() < 0.2:
            body.append(f'    public override bool Equals(object o) {{ return o is {c}; }}')
        if not abstract[c]:  # what is still abstract must be written
            for (name, ps), (kind, ret, acc) in up.items():
                if kind == "abstract" and (name, ps) not in mine and not (wrong and r.random() < 0.5):
                    end = {"void": "", "int": " return 1;", "string": ' return "x";'}[ret]
                    args = ", ".join(f"{t} a{k}" for k, t in enumerate(ps))
                    body.append(f'    {acc} override {ret} {name}({args}) {{ Console.WriteLine("{c}.{name} must");{end} }}')
                    mine[(name, ps)] = ["override", ret, acc]
        sigs[c] = {**up, **mine}
        is_face = face and r.random() < 0.5
        if is_face:
            if ("F", ()) not in sigs[c] or sigs[c][("F", ())][1:] != ["void", "public"]:
                if ("F", ()) not in mine and ("F", ()) not in up:
                    body.append(f'    public virtual void F() {{ Console.WriteLine("{c}.F for I"); }}')
                    sigs[c][("F", ())] = ["virtual", "void", "public"]
            body.append(f'    public {"new " if r.random() < 0.3 else ""}int K(A other) {{ Console.WriteLine("{c}.K"); return {i}; }}')
        parents = [base[c]] if base[c] else []
        out.append(f'public {"abstract " if abstract[c] else ""}class {c}{" : " + ", ".join(parents + (["I"] if is_face else [])) if parents or is_face else ""}\n{{\n' + "\n".join(body) + "\n}")
    return "\n".join(out), names, base, abstract, face, sigs, ints


def program(r):
    text, names, base, abstract, face, sigs, ints = hierarchy(r)
    real = [c for c in names if not abstract[c]]
    types = names + ["object"] + (["I"] if face else [])
    up = lambda c: [c] + (up(base[c]) if base[c] else [])  # noqa: E731
    main, var = [], []
    for i in range(r.randint(2, 4)):
        obj = r.choice(real)
        st = r.choice(up(obj) * 6 + ["object"] + (types if r.random() < 0.1 else []))
        main.append(f"{st} x{i} = {'(' + st + ')' if r.random() < 0.15 else ''}new {obj}({r.choice(['', '7']) if obj in ints else ''});" if r.random() < 0.95 else f"{st} x{i} = null;")
        var.append((f"x{i}", st))
    def ref():
        v, st = r.choice(var)
        k = r.random()
        if k < 0.2:
            t = r.choice([c for c in names if st in up(c) or c in up(st)] or types if r.random() < 0.8 and st in names else types)
            return f"(({t}){v})", t
        if k < 0.27:
            t = r.choice(types)
            return f"({v} as {t})", t
        return v, st
    def arg():
        return r.choice([lambda: ref()[0]] * 5 + [lambda: "3", lambda: "'c'", lambda: "2.5", lambda: '"s"', lambda: "null"])()
    def fit(t):  # mostly an argument that can be given
        if r.random() < 0.12:
            return arg()
        if t in ("int", "double", "string"):
            return {"int": "4", "double": r.choice(["4", "2.5"]), "string": '"s"'}[t]
        good = [v for v, st in var if t == "object" or st in sigs and t in up(st)]
        return r.choice(good) if good else r.choice(["null", f"new {r.choice(real)}()"] + [f"({t})x0"] * 2)
    for _ in range(r.randint(1, 3)):
        k, (v, st) = r.random(), ref()
        if k < 0.62:
            known = [m for m in sigs[st]] if st in sigs else [("F", ()), ("ToString", ())]
            if known and r.random() < 0.85:
                name, ps = r.choice(known)
                args = ", ".join(fit(t) for t in ps)
            else:
                name, args = r.choice(METHODS + ["K", "ToString", "Equals"]), ", ".join(arg() for _ in range(r.randint(0, 1)))
            main.append(f"{v}.{name}({args});")
        elif k < 0.72:
            main.append(f"Console.WriteLine({v} is {r.choice(types)});")
        elif k < 0.8:
            main.append(f"Console.WriteLine({v} == {ref()[0]});")
        elif k < 0.88:
            main.append(f"Console.WriteLine({v}.{r.choice(['v', 'v', 'v', 'v', 'v', 'n' + r.choice(names), 'p' + r.choice(names)])});")
        elif k < 0.94:
            main.append(f"{r.choice(var)[0]} = {r.choice(var)[0]};")
        else:
            main.append(f'Console.WriteLine("" + {v});')
    return text + "\n" + "\n".join(main)


if __name__ == "__main__":
    n, seed = (int(x) for x in ([a for a in sys.argv[1:] if a != "-v"] + ["400", "1"][len([a for a in sys.argv[1:] if a != "-v"]):]))
    r = random.Random(seed)
    P = [{"code": program(r), "input": []} for _ in range(n)]
    real, mine = run_programs(P), run_engine(P)
    bad, kinds = 0, {"ok": 0, "compile": 0, "runtime": 0}
    for i, (p, a, b) in enumerate(zip(P, real, mine)):
        kinds["compile" if a["compile"] else "runtime" if a["error"] else "ok"] += 1
        same = b["kind"] == "compile" and right_reason(b["code"], a["compile"]) if a["compile"] else a["out"] == b["out"] and bool(a["error"]) == (b["kind"] == "runtime")
        if not same:
            bad += 1
            if bad <= 6:
                print(f"--- program {i}\n{p['code']}\n  .NET  : {a}\n  engine: {b}")
    if "-v" in sys.argv:
        import collections, re
        print(collections.Counter(c for a in real for c in set(re.findall(r"CS\d+", a["compile"]))).most_common(20))
    print(f"{n} random programs (seed {seed}): {kinds['ok']} valid, {kinds['compile']} compile errors, {kinds['runtime']} runtime errors in .NET; {bad} differences")
    sys.exit(bool(bad))
