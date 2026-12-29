"""tools/maps/dashboard_shot.mjs on a small made-up page (no map library, so it is fast): a step is read only once the page has taken it, a map that said `failed` is an error to
the end, and the browser's profile folder is gone afterwards."""
import json
import os
import subprocess
import tempfile
import time

from tests import test_dashboard as page_

PAGE = """<!doctype html><meta charset="utf-8"><style>a, button {position: fixed; left: 0; top: 100px} button {top: 200px}</style><body data-map="idle"><p id="v">#start</p><a href="#link">link</a><button>later</button>
<script>
const v = document.querySelector('#v'), later = (h, n = 6) => setTimeout(() => n ? later(h, n - 1) : location.hash = h, 50);       // 350 ms later, by seven timers
addEventListener('hashchange', () => { v.textContent = location.hash; });
addEventListener('keydown', () => later('key'));
document.querySelector('button').onclick = () => later('mouse');
setTimeout(() => {}, 90000);                            // (a timer of the page that is no step's: waited for, it is a TIMED OUT)
</script>"""


def shot(*steps, png="-", **env):
    """(exit code, what it printed, its `dump:` values, the profile folders left) of the script on PAGE, with a picture `png`."""
    node, script = page_.chromium()
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "page.html"), "w") as f:
            f.write(PAGE)
        r = subprocess.run([node, script, os.path.join(d, "page.html"), png, "--size=800x600", *steps], cwd=d, capture_output=True, text=True, timeout=120, env={**os.environ, "TMPDIR": d, **env})
        return r.returncode, r.stdout + r.stderr, [json.loads(ln[6:]) for ln in r.stdout.splitlines() if ln.startswith("dump: ")], [n for n in os.listdir(d) if n.startswith("td-shot-")]


def test_a_step_is_read_after_the_page_has_taken_it_also_when_it_takes_it_later():
    """A hash (a new one, the present one, none), and a change of the hash that a script, the history, a link, a key or a click makes at once or 350 ms later: what is read next is the new view."""
    if page_.chromium() is None:
        return
    see = "--dump=v.textContent"
    steps = {"--hash=a": "#a", "--hash=": "", "--hash=b": "#b", "--eval=later('eval')": "#eval", "--eval=location.hash = 'c'": "#c", "--eval=history.back()": "#eval", "--eval=history.go(9)": "#eval",
             "--eval=clearTimeout(setTimeout(() => {}, 900))": "#eval", "--key=x": "#key", "--mouse=9,209,click": "#mouse", "--mouse=9,109,click": "#link"}
    code, out, seen, left = shot(*[s for step in steps for s in (step, *[step] * (step == "--hash=a"), see)])
    assert code == 0 and dict(zip(steps, seen)) == steps and len(seen) == len(steps) and not left, (out, left)


def test_a_map_that_failed_is_an_error_also_when_a_later_step_clears_it_and_no_profile_folder_is_left():
    """The mark `failed` cleared by the next step, or in the same one, or by a new load of the page: exit 1; an exception in a step, and a browser that ends by itself: exit 1; no folder left."""
    if page_.chromium() is None:
        return
    mark = "document.body.dataset.map = '%s'"
    for steps in ([f"--eval={mark % 'failed'}", f"--eval={mark % 'idle'}"], [f"--eval={mark % 'failed'}; {mark % 'idle'}"], [f"--eval={mark % 'failed'}", "--eval=location.reload()"]):
        code, out, _, left = shot(*steps)
        assert code == 1 and "the map did not start" in out and "requests not local: []" in out and not left, (steps, code, out, left)
    for steps, env, said in ((["--eval=nothing.here"], {}, "ERROR: ReferenceError"), ([], {"TD_CHROME": "/usr/bin/false"}, "ERROR: the browser ended: 1")):
        code, out, _, left = shot(*steps, **env)
        assert code == 1 and said in out and not left, (steps, code, out, left)


def test_a_map_that_fails_while_the_picture_is_taken_is_an_error():
    """The mark `failed` 0.2 s after the last step, while the script settles for the picture (0.4 s), and at the end of 0.7 s in which the page is busy and the picture waits for it: exit 1, with the picture."""
    if page_.chromium() is None:
        return
    for busy in (0, 700):
        code, out, _, left = shot(f"--eval=setInterval(() => {{ const end = performance.now() + {busy}; while (performance.now() < end); document.body.dataset.map = 'failed'; }}, 200)", png="a.png")
        assert code == 1 and "the map did not start" in out and "a.png" in out and "TIMED OUT" not in out and not left, (busy, code, out, left)


def test_a_large_output_is_whole_when_its_reader_is_slow_and_the_exit_code_is_the_same():
    """8 MB of a `dump:` through a pipe whose reader stops for 3 s after the first of it: all of it and the lines after it are there, with exit 0, and exit 1 when a later step is an error."""
    if page_.chromium() is None:
        return
    node, script = page_.chromium()
    for more, code, last in (([], 0, "requests not local: []"), (["--eval=nothing.here"], 1, "ERROR: ReferenceError")):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "page.html"), "w") as f:
                f.write(PAGE)
            p = subprocess.Popen([node, script, os.path.join(d, "page.html"), "-", "--size=800x600", "--dump='x'.repeat(8e6)", *more], cwd=d, stdout=subprocess.PIPE, text=True, env={**os.environ, "TMPDIR": d})
            out = p.stdout.read(1)
            time.sleep(3)
            out += p.stdout.read()
            assert p.wait(60) == code and out.startswith('dump: "' + "x" * 8_000_000 + '"\n') and out.splitlines()[1].startswith(last), (more, p.returncode, len(out), out[-200:])
