// tools/maps/dashboard_shot.mjs (issue #153): look at a built dashboard in headless Chromium, for the render-and-look loop and the
// smoke test.  Node 22+ (its own WebSocket and fetch), no package; the browser is $TD_CHROME or Playwright's cached headless shell.
//
//   node tools/maps/dashboard_shot.mjs <dashboard.html[#hash]> <out.png | -> [--size=1920x1080] [steps, run in order ...]
//     --hash=view=gap&focus=West   go to that state of the page        --mouse=x,y[,click]   move (and click) at a point of the window
//     --eval=<js>                  run it in the page                  --key=Tab,Tab,Enter   press keys
//     --dump=<js expression>       print `dump: <its JSON>`            --sleep=<ms>
//
// It drives the browser over the DevTools protocol in real time and waits after every step for the page's own "the map has drawn" mark
// (body[data-map=idle], or failed when it could not start: an error whenever it says so, also when a later step clears it or during the picture) and for its maps to be at rest (AT_REST): `chrome --screenshot --virtual-time-budget` cannot be used, the map's worker never answers
// under virtual time and the map comes out blank.  --no-sandbox: the GPU process does not start inside an agent sandbox; the page
// is a local file and the last line printed lists every request that was not file:, blob: or data: (there must be none).
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync} from 'node:fs';
import {homedir, tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

function browser() {
  if (process.env.TD_CHROME) return process.env.TD_CHROME;
  for (const root of [join(homedir(), 'Library', 'Caches', 'ms-playwright'), join(homedir(), '.cache', 'ms-playwright'), join(process.env.LOCALAPPDATA || '', 'ms-playwright')]) {
    if (!existsSync(root)) continue;
    for (const d of readdirSync(root).filter((d) => d.startsWith('chromium_headless_shell-')).sort().reverse())
      for (const sub of readdirSync(join(root, d))) for (const exe of ['chrome-headless-shell', 'chrome-headless-shell.exe', 'headless_shell']) if (existsSync(join(root, d, sub, exe))) return join(root, d, sub, exe);
  }
  return null;
}
if (process.argv.includes('--which')) { console.log(browser() || ''); process.exit(browser() ? 0 : 2); }
const [page, png, ...steps] = process.argv.slice(2);
const exe = browser();
if (!page || !png) { console.error('usage: node tools/maps/dashboard_shot.mjs <dashboard.html[#hash]> <out.png | -> [--size=WxH] [--hash= --eval= --mouse= --key= --dump= --sleep= ...]'); process.exit(1); }
if (!exe) { console.error('no headless Chromium: set TD_CHROME to a chrome or chrome-headless-shell binary'); process.exit(2); }
const [file, hash = ''] = page.split('#');
const url = (/^[a-z]+:\/\//.test(file) ? file : pathToFileURL(resolve(file)).href) + (hash ? '#' + hash : '');
const [W, H] = (steps.find((a) => a.startsWith('--size=')) || '--size=1920x1080').slice(7).split('x').map(Number);
const profile = mkdtempSync(join(tmpdir(), 'td-shot-'));
process.on('exit', () => { try { rmSync(profile, {recursive: true, force: true, maxRetries: 9, retryDelay: 50}); } catch {} });       // the browser has ended by then; its helpers may still write for a moment
// On a Mac the GPU draws the map: the software renderer, used elsewhere, takes about 13 cores for one browser.  No fallback: a map that does not start is said below, with the renderer asked for.
const GL = process.platform === 'darwin' ? ['--use-angle=metal'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
// port 0: the browser takes a free port and writes it to its profile folder, so two at once never share one; the pipe is not read: the
// browser ends by itself when it closes, however this script ended (a kill -9 included)
const proc = spawn(exe, ['--headless', '--no-sandbox', ...GL, '--remote-debugging-port=0', '--remote-debugging-pipe',
  `--user-data-dir=${profile}`, `--window-size=${W},${H}`, '--hide-scrollbars', 'about:blank'], {stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe']});
proc.on('exit', (c, s) => { console.log('ERROR: the browser ended:', s || c); process.exit(1); });          // by itself: the end below takes this away first
// In the page, before its scripts: keep the maps it makes and whether each is at rest (it drew all it was asked to, and no camera moves).  The page's own mark is not
// enough right after a step: it says idle until the page has taken the step, and while the labels it has just placed are not drawn yet.  So also keep what is still due: the event of
// a change of the hash or of a step through the history, and the timers of up to 1 s (the page's longer ones, 5 s and 30 s, clear a note and give up on a map).  And tell of every `failed`.
const KEEP_MAPS = `(() => { const maps = globalThis.shotMaps = [], due = globalThis.shotDue = new Set(), {setTimeout: start, clearTimeout: stop} = globalThis, go = history.go.bind(history); let lib;
  globalThis.setTimeout = (f, ms = 0, ...a) => { const id = start(() => { due.delete(id); f(...a); }, ms); if (!(ms > 1000)) due.add(id); return id; };
  globalThis.clearTimeout = (id) => { due.delete(id); stop(id); };
  navigation.addEventListener('navigate', (e) => { if (e.hashChange) due.add('hashchange'); });
  history.go = (n = 0) => { if (n && navigation.entries()[navigation.currentEntry.index + n]) due.add('popstate'); go(n); };
  history.back = () => history.go(-1); history.forward = () => history.go(1);
  for (const t of ['hashchange', 'popstate']) addEventListener(t, () => due.delete(t));
  new MutationObserver((ms) => { if (document.body?.dataset.map === 'failed' || ms.some((m) => m.oldValue === 'failed')) shotFailed(''); }).observe(document, {subtree: true, attributeFilter: ['data-map'], attributeOldValue: true});
  Object.defineProperty(globalThis, 'maplibregl', {configurable: true, get: () => lib, set(v) { const M = v.Map; lib = v;
    v.Map = class extends M { constructor(o) { super(o); maps.push(this); this.on('render', () => { this.shotRest = false; }); this.on('idle', () => { this.shotRest = true; }); } }; }}); })()`;
// Two frames with nothing due first: what a step asked of a map is being drawn by then, and the page has seen its new sizes (its ResizeObserver).
const AT_REST = `(async () => { for (const _ of [1, 2]) { await new Promise((r) => requestAnimationFrame(r)); if (shotDue.size) return false; } const mark = document.body?.dataset.map;
  return mark === 'failed' || mark === 'idle' && globalThis.shotMaps.every((m) => !m.getContainer().getClientRects().length || m.shotRest && m.loaded() && !m.isMoving()); })()`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ws, code = 0;
try {
  let at;
  for (let i = 0; i < 300 && !at; i++) { await sleep(200); try { at = readFileSync(join(profile, 'DevToolsActivePort'), 'utf8').match(/^(\d+)\n(\/devtools\/.+)/); } catch {} }
  if (!at) throw new Error(`the browser did not start: no DevToolsActivePort in ${profile} after 60 s`);
  ws = new WebSocket(`ws://127.0.0.1:${at[1]}${at[2]}`);
  await new Promise((r) => ws.addEventListener('open', r));
  let id = 0;
  const pending = new Map(), requests = [];
  ws.addEventListener('message', (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
    else if (m.method === 'Runtime.consoleAPICalled') console.log('console.' + m.params.type + ':', m.params.args.map((a) => a.value ?? a.description ?? '').join(' '));
    else if (m.method === 'Runtime.exceptionThrown') { code = 1; console.log('EXCEPTION:', m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); }
    else if (m.method === 'Runtime.bindingCalled') { code = 1; console.log(`the map did not start (renderer asked for: ${GL.join(' ')})`); }
    else if (m.method === 'Network.requestWillBeSent') requests.push(m.params.request.url);
  });
  const send = (method, params = {}, sessionId) => new Promise((res, rej) => { pending.set(++id, (m) => m.error ? rej(new Error(method + ': ' + m.error.message)) : res(m.result)); ws.send(JSON.stringify({id, method, params, sessionId})); });
  const {targetId} = await send('Target.createTarget', {url: 'about:blank'});
  const {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true});
  const S = (m, p) => send(m, p, sessionId);
  for (const d of ['Runtime', 'Page', 'Network']) await S(d + '.enable');
  await S('Emulation.setDeviceMetricsOverride', {width: W, height: H, deviceScaleFactor: 1, mobile: false});
  await S('Runtime.addBinding', {name: 'shotFailed'});
  await S('Page.addScriptToEvaluateOnNewDocument', {source: KEEP_MAPS});
  await S('Page.navigate', {url});
  const run = async (expression) => { const r = await S('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true}); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  const drawn = async () => {
    const end = Date.now() + 60000;
    while (Date.now() < end) { try { if (await Promise.race([run(AT_REST), sleep(end - Date.now())])) return; } catch {} await sleep(25); }
    code = 1; console.log('TIMED OUT waiting for the map to draw');
  };
  const press = async (key) => { const p = {key, code: key, windowsVirtualKeyCode: {Tab: 9, Enter: 13, Escape: 27}[key] || 0}; await S('Input.dispatchKeyEvent', {type: 'keyDown', ...p}); await S('Input.dispatchKeyEvent', {type: 'keyUp', ...p}); };
  await drawn();
  for (const a of steps) {
    const v = a.slice(a.indexOf('=') + 1);
    if (a.startsWith('--hash=')) await run(`location.hash = ${JSON.stringify(v)}`);
    else if (a.startsWith('--eval=')) await run(v);
    else if (a.startsWith('--dump=')) console.log('dump:', JSON.stringify(await run(v)));
    else if (a.startsWith('--sleep=')) await sleep(+v);
    else if (a.startsWith('--key=')) for (const k of v.split(',')) await press(k);
    else if (a.startsWith('--mouse=')) {
      const [x, y, click] = v.split(',');
      await S('Input.dispatchMouseEvent', {type: 'mouseMoved', x: +x, y: +y});
      if (click) for (const type of ['mousePressed', 'mouseReleased']) await S('Input.dispatchMouseEvent', {type, x: +x, y: +y, button: 'left', clickCount: 1});
    } else continue;
    await drawn();
  }
  if (png !== '-') await sleep(400);
  if (png !== '-') { writeFileSync(png, Buffer.from((await S('Page.captureScreenshot', {format: 'png'})).data, 'base64')); console.log('wrote', resolve(png)); await run('0'); }     // (its answer comes after a `failed` said during the capture)
  const outside = requests.filter((u) => !/^(file|blob|data|about):/.test(u));
  if (outside.length) code = 1;
  console.log('requests not local:', JSON.stringify(outside));
} catch (err) {
  code = 1;
  console.log('ERROR:', err.message);
} finally {
  try { ws?.close(); } catch {}
  proc.removeAllListeners('exit').kill('SIGKILL');
  await once(proc, 'exit');
}
process.stdout.write('', () => process.exit(code));       // once a pipe has taken all that was written: exit() drops the rest
