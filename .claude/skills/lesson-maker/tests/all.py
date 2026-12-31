"""All tests of the skill. The parts do not depend on each other, so three run at the same time."""
import os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
JOBS = [("checks.py",), ("oop.py",), ("differential.py",), ("repo_programs.py",), ("fuzz_oop.py", "500", str(int(time.time()) % 100000)), ("concepts.py",), ("messages.js",), ("watch.js",), ("wrapper.py",), ("pages.py",)]


def run(job):
    t = time.time()
    r = subprocess.run(["node" if job[0].endswith(".js") else sys.executable, os.path.join(HERE, job[0]), *job[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, cwd=os.path.join(HERE, ".."))
    return job, r.returncode, (r.stdout + r.stderr).strip(), time.time() - t


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    bad = 0
    with ThreadPoolExecutor(3) as ex:
        for job, code, out, sec in ex.map(run, JOBS):
            bad += bool(code)
            print(f"{'FAIL' if code else 'ok  '} {' '.join(job)} ({sec:.0f} s): {out if code else out.splitlines()[-1]}")
    sys.exit(bool(bad))
