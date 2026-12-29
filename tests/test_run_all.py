"""tests/run_all.py on made-up test files in a temporary folder: every test runs once and is reported as one by one, the output of each whole and apart; the
browser limit (two runs at once share it), the tests that run alone, a worker that dies, a test that never ends, and a Ctrl-C or a kill -9 that leaves nothing running."""
import collections
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

from tests import run_all

HERE = os.path.dirname(os.path.abspath(__file__))
BROWSER = "chromium"            # (apart from its bracket: the runner takes a test with the two together for a browser test)
SPAN = """import json, os, time
def span(name, seconds):
    t0 = time.time()
    time.sleep(seconds)
    with open(os.path.join({log!r}, name), "a") as f:
        f.write(json.dumps([t0, time.time(), os.getpid()]) + "\\n")
"""


def runner(d, files, *args, **settings):
    """The runner started on `files` {name: text}, in the folder `d`, each with span(name, seconds) that logs when it ran."""
    os.makedirs(log := os.path.join(d, "log"))
    for name, text in files.items():
        with open(os.path.join(d, name), "w") as f:
            f.write(SPAN.format(log=log) + text)
    settings = {"HERE": d, "SECONDS": os.path.join(d, "seconds.json"), "SLOTS": os.path.join(d, "slots"), **settings}
    code = f"import sys; sys.path.insert(0, {HERE!r}); import run_all; vars(run_all).update({settings!r}); sys.exit(run_all.main({list(args)!r}))"
    return subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def spans(d):
    log = os.path.join(d, "log")
    return {n: [json.loads(ln) for ln in open(os.path.join(log, n))] for n in os.listdir(log)}


def most_at_once(rows):
    return max(sum(a <= t < b for a, b, _ in rows) for t, _, _ in rows)


def test_every_test_runs_once_in_parallel_with_the_browser_limit_and_the_lone_ones_last():
    """Two files of six browser tests, a file of eight others and one lone test, at six processes and two browsers: every test runs once, two browser tests at most
    at any time, the lone one after all others end; the seconds are kept for the next run's order.  -j 1 and -k report the same tests."""
    files = {f"test_{f}.py": "".join(f"def test_{i}():\n    {BROWSER} = lambda: span('b{f}{i}', 0.1)\n    {BROWSER}()\n" for i in range(6)) for f in "ab"}
    files["test_c.py"] = "".join(f"def test_{i}():\n    span('c{i}', 0.1)\n" for i in range(8)) + "def test_lone():\n    span('lone', 0.1)\n"
    want = {f"test_{f}.py::test_{i}" for f, n in (("a", 6), ("b", 6), ("c", 8)) for i in range(n)} | {"test_c.py::test_lone"}
    for args in ([], ["-j", "1"], ["-k", "test_c"]):
        with tempfile.TemporaryDirectory() as d:
            p = runner(d, files, *(args or ["-j", "6"]), BROWSERS=2, JOIN=0.0, ALONE={"test_c.py::test_lone": "made up"})
            out = p.communicate(timeout=60)[0]
            here = {t for t in want if "-k" not in args or "test_c" in t}
            got = collections.Counter(re.findall(r"^PASS  (\S+)  \(\d+\.\ds\)$", out, re.M))
            assert p.returncode == 0 and got == collections.Counter(here) and out.endswith(f"\n\n{len(here)} passed, 0 failed, {len(want) - len(here)} skipped\n"), out
            ran = spans(d)
            assert len(ran) == len(here) and all(len(rows) == 1 for rows in ran.values()), ran
            assert set(json.load(open(os.path.join(d, "seconds.json")))) == here
            browsers, every = [r for n, (r,) in ran.items() if n[0] == "b"], [r for (r,) in ran.values()]
            if not args:
                assert most_at_once(browsers) == 2 and most_at_once(every) <= 6 and len({pid for _, _, pid in every}) >= 5, ran
                assert ran["lone"][0][0] >= max(b for n, ((_, b, _),) in ran.items() if n != "lone"), ran
            if args == ["-j", "1"]:
                assert most_at_once(every) == 1 and len({pid for _, _, pid in every}) == 1, ran


def test_a_failure_a_dead_worker_and_what_a_test_prints_are_each_reported_under_its_own_name():
    """A failing test's traceback is under its line and again at the end; a test that kills its process, or exits, is a FAIL that names it and the tests after it still run; a process
    that dies after its tests is a FAIL too; 40 lines printed by a test, by its child process and on stderr are together before its line, and nothing of them elsewhere; the exit code is 1."""
    loud = "import subprocess, sys\n" + "".join(f"""def test_{i}():
    for _ in range(10):
        print("loud {i}"); print("loud {i}", file=sys.stderr); time.sleep(0.002)
    subprocess.run([sys.executable, "-c", "print('loud {i}\\\\n' * 20, end='')"])
""" for i in range(4))
    bad = """import signal, sys
def test_fails(): assert 1 == 2, "one is not two"
def test_dies(): print("last words"); os.kill(os.getpid(), signal.SIGKILL)
def test_exits(): sys.exit(3)
def test_after(): print("SKIP  a line of its own")
"""
    late = "import atexit\ndef test_ends_badly(): atexit.register(os._exit, 4)\n"
    with tempfile.TemporaryDirectory() as d:
        p = runner(d, {"test_loud.py": loud, "test_loud2.py": loud.replace("loud ", "LOUD "), "test_bad.py": bad, "test_late.py": late}, "-j", "5")
        out = p.communicate(timeout=60)[0]
    assert p.returncode == 1 and "\n10 passed, 4 failed, 0 skipped\nfailures:\n" in out, out
    assert set(out.split("failures:\n")[1].split()) == {"test_late.py::(exit)"} | {f"test_bad.py::test_{t}" for t in ("fails", "dies", "exits")}, out
    ran, end = out.split("\n\n---", 1)
    assert re.search(r"^FAIL  test_bad.py::test_fails  \(0\.\ds\)\nTraceback", ran, re.M) and all(t.count("AssertionError: one is not two") == 1 for t in (ran, end)), out
    assert re.search(r"^last words\nits process died: SIGKILL\nFAIL  test_bad.py::test_dies  \(", ran, re.M) and "its process died: exit code 3\nFAIL  test_bad.py::test_exits  (" in ran, out
    assert "SKIP  a line of its own\nPASS  test_bad.py::test_after" in ran, out
    for name, word in (("test_loud", "loud"), ("test_loud2", "LOUD")):
        for i in range(4):
            assert f"{word} {i}\n" * 40 + f"PASS  {name}.py::test_{i}  (" in ran and ran.count(f"{word} {i}\n") == 40, (name, i)


def test_a_test_that_never_ends_is_a_failure_and_the_run_goes_on():
    """With a limit of 6 s: a test that hangs with a child in a session of its own, one deaf to the Ctrl-C, and a process that does not exit after its last test are each a FAIL that names
    them, with where they hung; the other tests of their file run, in another process; nothing is left running."""
    child = """import signal, subprocess, sys, threading
def child():
    p = subprocess.Popen([sys.executable, "-c", "import signal, time; signal.signal(signal.SIGINT, signal.SIG_IGN); print(1, flush=True); time.sleep(100)"],
                         stdout=subprocess.PIPE, start_new_session=True)
    p.stdout.readline(); span(f"{p.pid}", 0); span(f"{os.getpid()}", 0)
"""
    files = {"test_hang.py": child + "def test_one(): pass\ndef test_two(): pass\ndef test_hangs(): child(); time.sleep(100)\n",        # (the last is the first to run)
             "test_deaf.py": child + "def test_deaf(): signal.signal(signal.SIGINT, signal.SIG_IGN); child(); time.sleep(100)\n",
             "test_stays.py": child + "def test_stays(): span(f'{os.getpid()}', 0); threading.Thread(target=time.sleep, args=(100,)).start()\n"}
    bad = ("test_hang.py::test_hangs", "test_deaf.py::test_deaf", "test_stays.py::(exit)")
    with tempfile.TemporaryDirectory() as d:
        p = runner(d, files, "-j", "3", LIMIT=6.0, GRACE=1.0)
        try:
            out = p.communicate(timeout=60)[0]
        finally:
            p.kill()
        pids = os.listdir(os.path.join(d, "log"))
    alive = subprocess.run(["ps", "-o", "pid=,command=", "-p", ",".join(pids)], capture_output=True, text=True).stdout
    assert p.returncode == 1 and "\n3 passed, 3 failed, 0 skipped\nfailures:\n" in out and len(pids) == 5 and not alive, (out, pids, alive)
    assert set(out.split("failures:\n")[1].split()) == set(bad) and "in test_hangs\n" in out, out
    for name in bad:
        assert re.search(rf"^it did not end in 6 s: its process was ended\nFAIL  {re.escape(name)}  \(\d+\.\ds\)$", out, re.M), (name, out)


def test_two_runs_at_once_share_the_browser_slots_and_the_wait_for_one_is_not_a_tests_time():
    """Two runs of four browser tests of 1 s and an instant one, two slots for both: never more than two at a time, all pass though the last waits longer than the limit of 2.5 s, which
    a test that hangs once it has its slot still meets."""
    text = "".join(f"def test_{i}():\n    {BROWSER} = lambda: span('b{i}', {s})\n    {BROWSER}()\n" for i, s in enumerate((0, 1, 1, 1, 1)))
    hang = f"def test_hangs():\n    {BROWSER} = lambda: time.sleep(100)\n    {BROWSER}()\n"
    with tempfile.TemporaryDirectory() as d:
        runs = [runner(os.path.join(d, x), {"test_b.py": text, **more}, "-j", "6", BROWSERS=2, JOIN=0.0, LIMIT=2.5, GRACE=1.0, SLOTS=os.path.join(d, "slots")) for x, more in (("x", {}), ("y", {"test_h.py": hang}))]
        try:
            outs = [p.communicate(timeout=60)[0] for p in runs]
        finally:
            [p.kill() for p in runs]
        rows = [r for x in "xy" for rs in spans(os.path.join(d, x)).values() for r in rs]
    assert "\n5 passed, 0 failed, 0 skipped\n" in outs[0] and "\n5 passed, 1 failed, 0 skipped\nfailures:\n  test_h.py::test_hangs\n" in outs[1], outs
    assert len(rows) == 10 and most_at_once(rows) == 2, rows


def test_a_ctrl_c_or_a_kill_ends_every_worker_and_what_it_started():
    """Two tests at once, each with a child in a session of its own that ignores the Ctrl-C, one of them deaf to it too: SIGINT or SIGTERM to the runner ends all of them, and the runner
    with an error.  The workers take a Ctrl-C also when the run was started in the background, where SIGINT is ignored."""
    text = """import signal, subprocess, sys
def test_{0}():
    if "{0}" == "deaf": signal.signal(signal.SIGINT, signal.SIG_IGN)
    else: assert signal.getsignal(signal.SIGINT) is signal.default_int_handler
    p = subprocess.Popen([sys.executable, "-c", "import signal, time; signal.signal(signal.SIGINT, signal.SIG_IGN); print(1, flush=True); time.sleep(100)"],
                         stdout=subprocess.PIPE, start_new_session=True)
    p.stdout.readline()
    span(f"{{p.pid}}", 0); span(f"{{os.getpid()}}", 0)
    time.sleep(100)
"""
    for sig in (signal.SIGINT, signal.SIGTERM):
        keep = signal.signal(signal.SIGINT, signal.SIG_IGN if sig == signal.SIGTERM else signal.default_int_handler)      # inherited by the runner
        with tempfile.TemporaryDirectory() as d:
            try:
                p = runner(d, {"test_a.py": text.format("a"), "test_deaf.py": text.format("deaf")}, "-j", "2", GRACE=1.0)
                end = time.time() + 30
                while len(pids := os.listdir(os.path.join(d, "log"))) < 4 and time.time() < end:
                    time.sleep(0.05)
                p.send_signal(sig)
                out = p.communicate(timeout=30)[0]
            finally:
                signal.signal(signal.SIGINT, keep)
                p.kill()
            end = time.time() + 5       # a killed process is reaped by launchd
            while (alive := subprocess.run(["ps", "-o", "pid=,command=", "-p", ",".join(pids)], capture_output=True, text=True).stdout) and time.time() < end:
                time.sleep(0.1)
            assert len(pids) == 4 and p.returncode != 0 and not alive, (sig, pids, alive, out)


def test_a_kill_9_ends_the_workers_too_and_frees_the_browser_slot():
    """One slot for three runs.  A run whose worker waits for it, killed with -9 while another has it, leaves no process; so does the one that has it, whose test hangs with a child, or
    ends by itself just then and leaves the child; the third run gets the slot within a few seconds."""
    text = f"import subprocess\ndef test_b():\n    {BROWSER} = lambda: subprocess.Popen(['sleep', '100'])\n    {BROWSER}(); up = os.getppid(); span('has', 0)\n    %s\n"
    waits = f"span('loaded', 0)\ndef test_b():\n    {BROWSER} = lambda: None\n    {BROWSER}()\n"

    def until(what, seconds):
        end = time.time() + seconds
        while not what() and time.time() < end:
            time.sleep(0.05)
        return what()

    for last in ("time.sleep(100)", "while os.getppid() == up: time.sleep(0.01)"):
        with tempfile.TemporaryDirectory() as d:
            runs, seen = [], set()
            start = lambda x, text: runs.append(runner(os.path.join(d, x), {"test_b.py": text}, BROWSERS=1, SLOTS=os.path.join(d, "slots"))) or runs[-1]
            left = lambda rows: run_all._under(p for p, _ in rows) & rows
            try:
                has = start("has", text % last)
                assert until(lambda: "has" in spans(os.path.join(d, "has")), 20)
                seen |= (of_has := run_all._under([has.pid]))
                if "100" in last:
                    waiting = start("waits", waits)
                    assert until(lambda: len(spans(os.path.join(d, "waits")).get("loaded", [])) == 2, 20)       # by the runner and by its worker, which then waits
                    seen |= (of_waiting := run_all._under([waiting.pid]))
                    waiting.kill(), waiting.wait()
                    assert len(of_waiting) == 2 and until(lambda: not left(of_waiting), 5) and left(of_has) == of_has, (of_waiting, left(of_waiting))
                has.kill(), has.wait()
                out = start("third", waits).communicate(timeout=10)[0]
                assert len(of_has) == 3 and "\n1 passed, 0 failed, 0 skipped\n" in out and until(lambda: not left(of_has), 5), (of_has, left(of_has), out)
            finally:
                for p in runs:
                    seen |= run_all._under([p.pid]) if p.poll() is None else set()
                for pid, _ in left(seen):
                    os.kill(pid, signal.SIGKILL)
