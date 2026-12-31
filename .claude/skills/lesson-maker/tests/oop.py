"""A small lesson with objects (oop_lesson/): its programs in real C# and in the simulator, its slides and lab in Chrome.
The finished pages stay in out/samples/oop/, and can be opened and tried."""
import json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import concurrent.futures as cf  # noqa: E402
import deck, lab as labtool, lesson  # noqa: E402,E401

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    d, out, rep = os.path.join(HERE, "oop_lesson"), os.path.join(lesson.ROOT, "out", "samples", "oop"), lesson.Report()
    plan = lesson.check_plan(d, rep)
    lab = labtool.load(d, len(plan["goals"]), rep, lesson.lint_words, lesson.lint_code)
    deck.lint(os.path.join(d, "slides.html"), rep, lesson.lint_words, lesson.lint_code)
    labtool.write_html(lab, os.path.join(out, "lab.html"))
    deck.write_html(d, plan, os.path.join(out, "slides.html"))
    with cf.ThreadPoolExecutor(3) as ex:
        for j in [ex.submit(lesson.check_programs, lesson.programs(d, plan, lab, rep), rep), ex.submit(labtool.check_browser, lab, os.path.join(out, "lab.html"), rep),
                  ex.submit(deck.check_browser, os.path.join(out, "slides.html"), deck.programs(os.path.join(d, "slides.html")), rep)]:
            j.result()
    print(f"{rep.errors} errors, {rep.warnings} warnings")
    sys.exit(bool(rep.errors))
