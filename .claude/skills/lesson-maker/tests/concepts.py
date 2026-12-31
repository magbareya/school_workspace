"""Compares engine/concepts.json with the book and the OOP worksheets: where does each concept first appear in code?"""
import glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import originality as o  # noqa: E402
SRC = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "src"))


def places():
    for p in sorted(glob.glob(os.path.join(SRC, "basics", "book", "ch*.tex"))):
        yield os.path.basename(p)[:4], p
    for p in sorted(glob.glob(os.path.join(SRC, "..", "bagrut_questions", "oop", "*.tex")) + glob.glob(os.path.join(SRC, "oop", "exs", "*.tex"))):
        m = re.search(r"[-\\/](oop\d)", p)
        if m:
            yield m.group(1), p


# Places where the book uses something on purpose before it is taught, and says so to the students.
KNOWN = {("loop", "ch04")}


if __name__ == "__main__":
    first, order = {}, o.STAGES["order"]
    for stage, p in places():
        t = re.sub(r"(?m)^[ \t]*%.*$", "", open(p, encoding="utf-8").read())
        for m in o.CODE.finditer(t):
            for i in o.concepts(m.group(1)):
                first.setdefault(i, {}).setdefault(stage, []).append(f"{os.path.basename(p)}:{t[:m.start(1)].count(chr(10)) + 1}")
    bad = 0
    for c in o.STAGES["concepts"]:
        got = sorted(first.get(c["id"], {}), key=order.index)
        early = [s for s in got if order.index(s) < order.index(c["from"]) and (c["id"], s) not in KNOWN]
        ok = c["from"] in got and not early
        bad += not ok
        if not ok or "-v" in sys.argv:
            print("ok  " if ok else "LOOK", c["id"], "table:", c["from"], "found first in:", got[:1], [first[c["id"]][s][:3] for s in early])
    print(f"{len(o.STAGES['concepts'])} concepts, {bad} differ from the book")
    sys.exit(bool(bad))
