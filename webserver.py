
import sys
import time
import json
import asyncio

import switches
import lcd

# Counts page loads and switch commands (not the status polls of an open page), so that
# main.py can wake the display on a request without an open browser tab keeping it lit.
nrequests = 0

# Static page: everything that changes comes from /api/state, which the page polls every
# second, so switching with the board's button shows up in the browser within a second.
PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>433 MHz switches</title>
<style>
:root { --bg:#f4f5f7; --card:#fff; --text:#1d1f23; --muted:#6b7280; --line:#e3e5e9;
        --on:#16a34a; --off:#9ca3af; --accent:#2563eb; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#111318; --card:#1b1e25; --text:#e8eaee; --muted:#9097a3; --line:#2a2e37;
          --off:#4b5260; --accent:#4f8cff; } }
* { box-sizing:border-box; }
body { margin:0; font:16px/1.4 system-ui,-apple-system,"Segoe UI",sans-serif;
       background:var(--bg); color:var(--text); }
main { max-width:560px; margin:0 auto; padding:20px 16px 40px; }
header { display:flex; align-items:center; gap:10px; margin-bottom:18px; }
h1 { font-size:20px; margin:0; flex:1; }
.dot { width:10px; height:10px; border-radius:50%; background:var(--off); }
.dot.live { background:var(--on); }
.sub { color:var(--muted); font-size:13px; margin:-12px 0 18px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:12px;
        padding:14px 16px; margin-bottom:10px; display:flex; align-items:center; gap:12px; }
.name { flex:1; font-weight:600; }
.name small { display:block; color:var(--muted); font-weight:400; font-size:13px; }
.state { font-size:13px; font-weight:600; padding:3px 10px; border-radius:99px;
         background:var(--off); color:#fff; min-width:44px; text-align:center; }
.card.on .state { background:var(--on); }
button { font:inherit; font-size:14px; padding:8px 14px; border-radius:8px; cursor:pointer;
         border:1px solid var(--line); background:transparent; color:var(--text); }
button.cur { border-color:var(--accent); color:var(--accent); }
button:disabled { opacity:.5; cursor:wait; }
h2 { font-size:14px; color:var(--muted); font-weight:600; margin:26px 0 8px;
     text-transform:uppercase; letter-spacing:.04em; }
pre { margin:0; padding:12px 14px; border-radius:12px; background:#0d1a0f; color:#7dff9a;
      font:14px/1.5 ui-monospace,Menlo,Consolas,monospace; overflow-x:auto; }
</style>
</head>
<body>
<main>
<header><h1>433 MHz switches</h1><span class="dot" id="dot" title="live"></span></header>
<p class="sub" id="sub">connecting&hellip;</p>
<div id="list"></div>
<h2>Device display</h2>
<pre id="screen"></pre>
</main>
<script>
const $ = id => document.getElementById(id);
let busy = 0;

function card(i) {
  const c = document.createElement('div');
  c.className = 'card';
  c.innerHTML = '<div class="name"><span></span><small></small></div>' +
    '<span class="state"></span><button>On</button><button>Off</button>';
  const b = c.querySelectorAll('button');
  b[0].onclick = () => send(i, true);
  b[1].onclick = () => send(i, false);
  return c;
}

function render(s) {
  $('sub').textContent = s.machine + ' \\u00b7 ' + s.time;
  const list = $('list');
  if (list.children.length !== s.switches.length) {
    list.innerHTML = '';
    s.switches.forEach((_, i) => list.appendChild(card(i)));
  }
  s.switches.forEach((sw, i) => {
    const c = list.children[i];
    c.classList.toggle('on', sw.on);
    c.querySelector('.name span').textContent = sw.name;
    c.querySelector('.name small').textContent = 'S' + i;
    c.querySelector('.state').textContent = sw.on ? 'ON' : 'OFF';
    const b = c.querySelectorAll('button');
    b[0].classList.toggle('cur', sw.on);
    b[1].classList.toggle('cur', !sw.on);
  });
  $('screen').textContent = s.screen.join('\\n');
}

function live(ok) { $('dot').classList.toggle('live', ok); }

async function load() {
  if (busy || document.hidden) return;
  try {
    const r = await fetch('/api/state', {cache: 'no-store'});
    render(await r.json());
    live(true);
  } catch (e) { live(false); }
}

async function send(i, on) {
  busy++;
  const buttons = document.querySelectorAll('button');
  buttons.forEach(b => b.disabled = true);
  try {
    const r = await fetch('/api/l' + i + (on ? 'on' : 'off'), {cache: 'no-store'});
    render(await r.json());
    live(true);
  } catch (e) { live(false); }
  buttons.forEach(b => b.disabled = false);
  busy--;
}

setInterval(load, 1000);
document.addEventListener('visibilitychange', load);
load();
</script>
</body>
</html>
"""

def state():
    t = time.localtime()
    return json.dumps({
        "machine": str(sys.implementation._machine),
        "time": "{:02d}:{:02d}:{:02d}".format(t[3], t[4], t[5]),
        "version": switches.version,
        "switches": [{"name": switches.switches[i][0], "on": switches.state[i]}
                     for i in range(switches.nswitches())],
        "screen": lcd.screenLines(),
    })

def parseSwitch(name):
    """'l0on' -> (0, True), 'l1off' -> (1, False), anything else -> None."""
    if not name.startswith("l"):
        return None
    if name.endswith("on"):
        num, on = name[1:-2], True
    elif name.endswith("off"):
        num, on = name[1:-3], False
    else:
        return None
    if not num.isdigit() or int(num) >= switches.nswitches():
        return None
    return int(num), on

async def send(writer, status, ctype, body, extra=""):
    writer.write(f"HTTP/1.0 {status}\r\nContent-Type: {ctype}\r\nCache-Control: no-store\r\n{extra}\r\n")
    if body:
        writer.write(body)
    await writer.drain()

async def webserver(reader, writer):
    global nrequests

    try:
        # Receive and parse the request line, skip the headers
        request_line = await reader.readline()
        while True:
            line = await reader.readline()
            if line in (b"\r\n", b"\n", b""):   # b"": client closed the connection
                break
        try:
            path = request_line.decode().split()[1].split("?")[0]
        except (IndexError, UnicodeError):
            path = "/"

        if path == "/api/state":
            # polled every second by an open page: no log, does not wake the display
            await send(writer, "200 OK", "application/json", state())
            return

        print(f"Request received: {path}")
        if path in ("/", "/index.html"):
            nrequests += 1
            await send(writer, "200 OK", "text/html; charset=utf-8", PAGE)
        elif path.startswith("/api/") and parseSwitch(path[5:]):
            # used by the page: switch and answer with the new state
            nrequests += 1
            intno, on = parseSwitch(path[5:])
            switches.switch(on, intno)
            await send(writer, "200 OK", "application/json", state())
        elif parseSwitch(path[1:]):
            # the old URLs (/l0on, /l1off...) still work, e.g. from scripts or bookmarks;
            # redirect to the page so reloading it does not repeat the command
            nrequests += 1
            intno, on = parseSwitch(path[1:])
            switches.switch(on, intno)
            await send(writer, "303 See Other", "text/plain", "", "Location: /\r\n")
        else:
            await send(writer, "404 Not Found", "text/plain", "not found")
    except Exception as e:
        print("Web request error:", e)
    finally:
        writer.close()
        await writer.wait_closed()
