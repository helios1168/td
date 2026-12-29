"""
run_all.py -- plain test runner for tests (pytest-compatible layout).

Discovers every `test_*.py` in this directory, imports it, and runs every callable
whose name starts with `test_`.  A module that sets `SLOW = True` is skipped unless
the environment variable `TD_SLOW=1` is set.

Run from the repo root:
    .venv/bin/python3 tests/run_all.py            # fast tests
    TD_SLOW=1 .venv/bin/python3 tests/run_all.py  # + slow modules
    .venv/bin/python3 tests/run_all.py -k export  # name filter
    .venv/bin/python3 tests/run_all.py -j 1       # one by one in this process (pdb works)

Files run beside each other, each in a process of its own (never two files in one: HiGHS's
thread pool is the process's, AGENTS.md trap 18), the longest first by the last run's seconds; a
file with much left gets more processes.  A test's output is printed whole when it ends.  One that
does not end in LIMIT seconds is a FAIL: its process and what it started are ended, and the rest of
its file runs in a new one (with -j 1 there is no limit).

Exit status is nonzero if any test fails.  Also works under `pytest tests`.
"""
from __future__ import annotations
import argparse, atexit, collections, contextlib, ctypes, importlib.util, inspect, json, os, select, signal
import subprocess, sys, tempfile, threading, time, traceback, types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
if ROOT not in sys.path:            # so `import td` works however this is invoked
    sys.path.insert(0, ROOT)

JOBS = 14                           # processes at once (-j N): of 18 cores, some for what the tests start themselves
BROWSERS = 8                        # of them on tests that drive Chromium, for all runs on the machine together: with the GPU 8 took 10.4 s for what 1 did in 8.2 s
SLOTS = os.path.join(tempfile.gettempdir(), "td_test_browsers")         # a file for each of these: a browser test holds the lock of one (not with -j 1)
ALONE: dict = {}                    # {"file::test": why}: run at the end with nothing beside them
JOIN = 30.0                         # s of work left for each: under it a file gets no further process
LIMIT = 600.0                       # s for one test, and for a process to end after its last: the slowest took 152 s on a busy machine
GRACE = 10.0                        # s a stopped test has to end what it started
SECONDS = os.path.join(tempfile.gettempdir(), "td_test_seconds.json")   # the last run's, for all worktrees


def _load(path):
    name = "tests." + os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tests(mod):
    return {k: v for k, v in vars(mod).items() if k.startswith("test_") and callable(v)}


def _run(full, fn):
    """Run one test and print its line; (its seconds, its traceback or "")."""
    t0, tb = time.time(), ""
    try:
        fn()
    except Exception:
        tb = traceback.format_exc()
    seconds = time.time() - t0
    print(f"{'FAIL' if tb else 'PASS'}  {full}  ({seconds:.1f}s)", flush=True)
    sys.stderr.write(tb)
    return seconds, tb


def _slot(folder, n):
    """Wait for a slot: the lock of one of `n` files in `folder`, for as long as what this returns is open (a process that dies frees its own)."""
    import fcntl                                               # (Windows has none, and no workers)
    os.makedirs(folder, exist_ok=True)
    while True:
        for i in range(n):
            f = open(os.path.join(folder, str(i)), "w")
            with contextlib.suppress(BlockingIOError):
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return f
            f.close()
        time.sleep(0.1)


def _watch(runner):
    """In a worker: once the process `runner` is gone (a kill -9: nobody else can) end this one and its group."""
    while os.getppid() == runner:
        time.sleep(1)
    os.killpg(0, signal.SIGKILL)


def _work(path, todo, done, slots, n, runner):
    """A worker process: runs the tests of the file `path` that come by name on the pipe `todo`, and
    answers each with a line of JSON on `done`; with `slots` each waits for one of the `n` there and an
    empty line says that it starts.  Its stdout and stderr are one file, emptied before each test."""
    threading.Thread(target=_watch, args=(runner,), daemon=True).start()
    atexit.register(lambda: os.getppid() == runner or os.killpg(0, signal.SIGKILL))         # it ends by itself before `_watch` looks: what its tests left running
    signal.signal(signal.SIGINT, signal.default_int_handler)   # ignored in a run started with `&`: tests send it to themselves
    sys.argv = sys.argv[:1]
    sys.stdout.reconfigure(line_buffering=True)
    for fd in (todo, done):
        os.set_inheritable(fd, False)
    tests = _tests(_load(path))
    with os.fdopen(todo) as names, os.fdopen(done, "w", closefd=False) as out:      # open until the process has ended: the runner waits for that
        for name in map(str.strip, names):
            os.lseek(1, 0, os.SEEK_SET)
            os.ftruncate(1, 0)
            with _slot(slots, n) if slots else contextlib.nullcontext():
                if slots:
                    print(file=out, flush=True)
                result = _run(f"{os.path.basename(path)}::{name}", tests[name])
            ctypes.CDLL(None).fflush(None)                     # what HiGHS printed through C
            print(json.dumps(result), file=out, flush=True)


def _start(group):
    (todo, to), (out, done) = os.pipe(), os.pipe()
    log = tempfile.TemporaryFile()
    proc = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--worker", group[0], str(todo), str(done),
                             SLOTS if group[1] == "browser" else "", str(BROWSERS), str(os.getpid())],
                            pass_fds=(todo, done), stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                            start_new_session=True)
    os.close(todo), os.close(done)
    return types.SimpleNamespace(proc=proc, group=group, log=log, to=os.fdopen(to, "w"), out=os.fdopen(out, "rb", 0), name="", t0=0.0)


def _in_processes(todo, seconds, jobs, results):
    """Run `todo` {(path, kind): test names}, kind "", "browser" or "alone", in at most `jobs` worker
    processes; adds (file::test, its seconds, its traceback or "") to `results` as they end."""
    full = lambda group, name: f"{os.path.basename(group[0])}::{name}"
    cost = lambda group, name: seconds.get(full(group, name), 20.0 if group[1] == "browser" else 1.0)
    for group, names in todo.items():
        names.sort(key=lambda n: cost(group, n))               # the longest is popped first
    live = []

    def pick():
        """The group that most needs one more process, or None."""
        on = collections.Counter(w.group for w in live)
        browsers = sum(n for (_, kind), n in on.items() if kind == "browser")
        can = []
        for group, names in todo.items():
            left = sum(cost(group, n) for n in names) / (on[group] + 1)
            if names and (not on[group] or left > JOIN) and (group[1] != "browser" or browsers < BROWSERS) \
                    and (group[1] != "alone" or not live and not any(todo[g] for g in todo if g[1] != "alone")):
                can.append((left, group))
        return max(can)[1] if can else None

    def feed(w):
        w.name, w.t0 = todo[w.group].pop() if todo[w.group] else "", time.time()
        if w.name and w.group[1] == "browser":
            w.t0 = float("inf")                                # until it says that it has a slot
        with contextlib.suppress(BrokenPipeError):             # it is dead: `out` says so
            if w.name:
                print(w.name, file=w.to, flush=True)
            else:
                w.to.close()                                   # and it ends

    try:
        while True:
            while len(live) < jobs and (group := pick()):
                live.append(_start(group))
                feed(live[-1])
            if not live:
                return
            oldest = min(live, key=lambda w: w.t0)
            ready = select.select([w.out for w in live], [], [], min(LIMIT, max(0.0, oldest.t0 + LIMIT - time.time())))[0]
            late = not ready and time.time() >= oldest.t0 + LIMIT
            for w in [w for w in live if w.out in ready] or [oldest] * late:
                if late:
                    _stop([w.proc])
                line, name = b"" if late else w.out.readline(), w.name            # (unbuffered: `select` sees a second line)
                if line == b"\n":                             # it has its slot: the test starts
                    w.t0 = time.time()
                    continue
                said = os.pread(w.log.fileno(), os.fstat(w.log.fileno()).st_size, 0).decode(errors="replace")
                if line.endswith(b"\n"):
                    print(said, end="", flush=True)
                    results.append((full(w.group, name), *json.loads(line)))
                    feed(w)
                    continue
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(w.proc.pid, signal.SIGKILL)      # what its tests left running
                code = w.proc.wait()                           # it ended: told to, or in a test
                live.remove(w)
                if name or code or late:                       # (it can also die, or hang, on its way out, after its tests)
                    name = name or "(exit)"
                    said += f"it did not end in {LIMIT:g} s: its process was ended\n" if late else \
                        f"its process died: {signal.Signals(-code).name if code < 0 else f'exit code {code}'}\n"
                    results.append((full(w.group, name), max(0.0, time.time() - w.t0), said))
                    print(f"{said}FAIL  {full(w.group, name)}  ({results[-1][1]:.1f}s)", flush=True)
    finally:
        if live:
            for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                signal.signal(s, signal.SIG_IGN)
            _stop([w.proc for w in live])


def _under(pids):
    """{(pid, start time)} of the processes `pids` and all below them."""
    ps = subprocess.run(["ps", "-axo", "pid=,ppid=,lstart="], capture_output=True, text=True).stdout
    rows = [(int(p), int(pp), t.strip()) for p, pp, t in (ln.split(None, 2) for ln in ps.splitlines())]
    found, n = set(pids), 0
    while len(found) > n:
        n = len(found)
        found |= {p for p, pp, _ in rows if pp in found}
    return {(p, t) for p, _, t in rows if p in found}


def _stop(procs):
    """End the workers and all they started, also in sessions of their own: a Ctrl-C, so that a test's
    `finally` ends what it started, and after GRACE a kill."""
    seen, end = _under(p.pid for p in procs), time.time() + GRACE
    for p in procs:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(p.pid, signal.SIGINT)
    while (now := _under(p for p, _ in seen)) & seen and time.time() < end:
        seen |= now
        time.sleep(0.2)
        for p in procs:
            p.poll()                                           # reaped: gone from `ps`
    for pid, _ in _under(p for p, _ in seen) & seen:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--worker"]:
        return _work(argv[1], int(argv[2]), int(argv[3]), argv[4], int(argv[5]), int(argv[6]))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-k", default="", help="only the tests with this text in file::test")
    ap.add_argument("-j", type=int, default=JOBS if os.name == "posix" else 1, help="processes at once (default %(default)s)")
    args = ap.parse_args(argv)
    slow = os.environ.get("TD_SLOW", "0") not in ("", "0")
    os.chdir(ROOT)                      # every script assumes the repo root
    files = sorted(f for f in os.listdir(HERE) if f.startswith("test_") and f.endswith(".py"))
    n_skip, results, todo = 0, [], collections.defaultdict(list)
    for f in files:
        mod = _load(os.path.join(HERE, f))
        if getattr(mod, "SLOW", False) and not slow:
            print(f"SKIP  {f}  (set TD_SLOW=1)")
            n_skip += 1
            continue
        for name, fn in _tests(mod).items():
            full = f"{f}::{name}"
            if args.k not in full:
                n_skip += 1
            elif args.j == 1:
                results.append((full, *_run(full, fn)))
            else:                       # ponytail: a browser test names in_chromium or chromium itself; one behind a new helper needs that name here
                kind = "alone" if full in ALONE else "browser" if "chromium(" in inspect.getsource(fn) else ""
                todo[os.path.join(HERE, f), kind].append(name)
    try:
        with open(SECONDS) as fh:
            seconds = json.load(fh)
    except (OSError, ValueError):
        seconds = {}
    if todo:
        for s in (signal.SIGTERM, signal.SIGHUP):              # the workers are in sessions of their own: end them too
            if signal.getsignal(s) == signal.SIG_DFL:
                signal.signal(s, lambda n, _: sys.exit(128 + n))
        planned = sorted(f"{os.path.basename(p)}::{n}" for (p, _), names in todo.items() for n in names)
        _in_processes(todo, seconds, args.j, results)
        assert planned == sorted(r[0] for r in results if not r[0].endswith("::(exit)")), "a test was not run once"
    with open(f"{SECONDS}.{os.getpid()}", "w") as fh:
        json.dump({**seconds, **{full: round(s, 1) for full, s, _ in results}}, fh)
    os.replace(fh.name, SECONDS)
    failed = [(full, tb) for full, _, tb in results if tb]
    for full, tb in failed:
        print(f"\n--- {full}\n{tb}", end="")
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed, {n_skip} skipped")
    if failed:
        print("failures:", *(full for full, _ in failed), sep="\n  ")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
