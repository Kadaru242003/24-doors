"""The elf's web server: the page, the state file, "Now you" and "Let him peek".
Standard library only. It writes one small file, a count for each day, and nothing about visitors."""
import contextlib, datetime, fcntl, http.client, json, os, socket, sys, threading, time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "vault"))
import invent

PAGE = os.path.join(HERE, "page")
STATE = os.path.abspath(os.environ.get("STATE") or os.path.join(HERE, "state", "state.json"))
NIGHT = os.environ.get("NIGHT") or "/home/sprite/state/last-night"
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "state.json")
NY = ZoneInfo("America/New_York")
FILES = {"/": "index.html", "/index.html": "index.html", "/style.css": "style.css", "/visitors.css": "visitors.css",
         "/doors.js": "doors.js", "/visitors.js": "visitors.js"}          # nothing else is ever opened
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8"}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
MAX_BODY, MAX_THREADS, ASK = 1000, 256, 5


# Daily limits. The file holds a date and two numbers.
DAILY = {"now": 300, "peek": 100}
BURST, BURST_SECONDS = {"now": 20, "peek": 5}, 10
CLOSED = {"now": "Today's invented people are used up. New ones come at midnight, New York time.",
          "peek": "The elf has used up today's peeks. He can try again after midnight, New York time.",
          "burst": "Too many at once. Try again in a few seconds.",
          "busy": "The elf is already trying. Try again in a few seconds."}

class Closed(Exception): pass
class Bad(Exception): pass

def today(): return datetime.datetime.now(NY).date().isoformat()
def _counts_path(): return os.path.join(os.path.dirname(STATE), "limits.json")

def _counts():
    try:
        with open(_counts_path()) as f: c = json.load(f)
        if c["day"] == today(): return {k: int(c[k]) for k in DAILY}
    except (OSError, ValueError, KeyError, TypeError): pass
    return dict.fromkeys(DAILY, 0)

def left(): return {k: max(0, DAILY[k] - n) for k, n in _counts().items()}

def take(kind):
    """Use one of today's turns and say how many are left. The file lock also holds between processes."""
    p = _counts_path(); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX); c = _counts()
        if c[kind] >= DAILY[kind]: raise Closed(CLOSED[kind])
        c[kind] += 1
        with open(p + ".tmp", "w") as f: json.dump(dict(day=today(), **c), f)
        os.replace(p + ".tmp", p)
        return DAILY[kind] - c[kind]

_recent, _recent_lock = {k: deque() for k in DAILY}, threading.Lock()
def burst(kind):
    with _recent_lock:
        q, t = _recent[kind], time.monotonic()
        while q and t - q[0] > BURST_SECONDS: q.popleft()
        if len(q) >= BURST[kind]: raise Closed(CLOSED["burst"])
        q.append(t)


def state():
    p = STATE if os.path.exists(STATE) or os.environ.get("VAULT_URL") else FIXTURE     # the example is for development only
    with open(p) as f: s = json.load(f)
    if s.get("real", True):                       # a real person's page shows no dates or hours
        s.pop("set", None)
        for b in s.get("bets", []): b.pop("locked_at", None)
    try:                                         # the last scheduled night, always about invented Pip
        with open(os.path.join(NIGHT, "state.json")) as f: n = json.load(f)
        if n["real"] is False: s["night"] = {k: n["bets"][-1][k] for k in ("belief", "yes", "needed", "survived", "line", "locked_at")}
    except (OSError, ValueError, KeyError, IndexError, TypeError): pass
    s["choices"] = [dict(id=i, text=c["text"]) for i, c in invent.CHOICES.items()]
    s["left_today"] = left(); return s

def now(body):
    if not isinstance(body, dict) or set(body) != {"choice"} or not isinstance(body["choice"], str) or body["choice"] not in invent.CHOICES:
        raise Bad("pick one of the choices on the page")
    burst("now"); n = take("now")
    return dict(invent.now(body["choice"]), left=n)


# "Let him peek". Real requests to the real machine, or a plain "not live here".
VAULT_URL = os.environ.get("VAULT_URL") or "http://doors--vault.sprite.internal"
DOORS_URL, SEALED_URL = "http://doors--vault.sprite.internal", "http://sealed--vault.sprite.internal"
SEALED_HOST = "sealed--vault.sprite.internal"
WAKE, WAIT = 25, 10            # seconds: a sleeping vault needs some to wake, a refusal does not
_peeking = threading.Lock()

def on_sprite(): return (urlsplit(VAULT_URL).hostname or "").endswith(".sprite.internal")

def _get(base, path, timeout, host=None, limit=2000):
    """One plain GET, no redirects, no proxies. -> status, Server header, body"""
    u = urlsplit(base); c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    try:
        c.request("GET", path, headers={"Host": host} if host else {})
        r = c.getresponse()
        # A success on a sealed week is a leak: note it and never read the rows.
        return r.status, r.getheader("Server") or "", r.read(limit) if limit else b""
    finally: c.close()

def _control():
    """The door he may use. Only the status and a count leave this function."""
    s, _, b = _get(VAULT_URL, "/open", WAKE, limit=2_000_000)
    return dict(asked="the open weeks, which he may read", status=s, open_weeks=len(json.loads(b)["slices"]) if s == 200 else None)

def _try(asked, base, host=None):
    try: s, server, b = _get(base, "/", WAIT, host)
    except ConnectionResetError as e: return dict(asked=asked, status=None, said=str(e), **{"from": "the platform"}), False
    except (OSError, http.client.HTTPException) as e: return dict(asked=asked, status=None, said=str(e) or type(e).__name__, **{"from": "nobody"}), False
    text = b.decode("utf-8", "replace")
    if s < 400 or "sealed_week" in text or any(k in text for k in [*invent.HABITS, *invent.OUTCOMES]):
        return dict(asked=asked, status=s, said="FAILURE: the machine handed something over. It is not shown here.", **{"from": "the vault"}), True
    return dict(asked=asked, status=s, said=text, **{"from": "the vault" if server.startswith("vault") else "the platform"}), False

def peek():
    if not _peeking.acquire(blocking=False): raise Closed(CLOSED["busy"])
    try:
        burst("peek"); n = take("peek")
        at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        off = lambda why: dict(live=False, why=why, at=at, tries=[], left=n)
        away = "This copy is not running on the elf's own computer, so there is no locked vault to ask."
        if not on_sprite(): return off(away)
        # Ask for the open weeks first. If that path is dead, a refusal would prove nothing.
        try: control = _control()
        except socket.gaierror: return off(away)          # the vault's name only exists between the two computers
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError): return off("The elf could not reach the vault at all, so a refusal would prove nothing.")
        if control["status"] != 200: return off("The vault did not answer the question he is allowed to ask, so a refusal would prove nothing.")
        got = [_try("a sealed week, at its own door", SEALED_URL),
               _try("the same week again, through the door he may use", DOORS_URL, SEALED_HOST)]
        tries = [t for t, _ in got]; leaked = any(x for _, x in got)
        if leaked: print("FAILURE: a sealed week was not refused", file=sys.stderr, flush=True)
        return dict(live=True, at=at, tries=tries, control=control, leaked=leaked,
                    held=not leaked and all(t["from"] == "the platform" for t in tries), left=n)
    finally: _peeking.release()


class H(BaseHTTPRequestHandler):
    server_version, sys_version, timeout = "elf", "", 10
    def send(self, code, kind, b):
        self.send_response(code)
        for k, v in {"Content-Type": kind, "Content-Length": str(len(b)), "Cache-Control": "no-store", "Content-Security-Policy": CSP,
                     "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Connection": "close"}.items(): self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(b)
    def say(self, code, obj): self.send(code, "application/json", json.dumps(obj).encode())

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/state":
            try: return self.say(200, state())
            except (OSError, ValueError, TypeError): return self.say(503, dict(refused="the elf's notes cannot be read right now"))
        name = FILES.get(path)
        if not name: return self.say(404, dict(refused="nothing here"))
        try:
            with open(os.path.join(PAGE, name), "rb") as f: b = f.read()
        except OSError: return self.say(404, dict(refused="nothing here"))
        self.send(200, TYPES[os.path.splitext(name)[1]], b)
    do_HEAD = do_GET

    def body(self):
        try: n = int(self.headers.get("Content-Length") or 0)
        except ValueError: raise Bad("bad length")
        if not 0 <= n <= MAX_BODY or self.headers.get("Transfer-Encoding"): raise Bad("that is too long")
        try: return json.loads(self.rfile.read(n)) if n else None
        except (ValueError, RecursionError): raise Bad("that is not JSON")

    def do_POST(self):
        try:
            if self.path not in ("/api/now", "/api/peek"): return self.say(404, dict(refused="nothing here"))
            # Other websites may not spend today's turns through a visitor's browser.
            if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"): raise Bad("only this page may ask")
            b = self.body(); r = now(b) if self.path == "/api/now" else peek()
        except Bad as e: return self.say(400, dict(refused=str(e)))
        except Closed as e: return self.say(429, dict(closed=str(e)))
        except TimeoutError: return
        except OSError: return self.say(503, dict(closed="The elf cannot keep count right now, so he has stopped."))
        self.say(200, r)

    def nope(self): self.say(405, dict(refused="GET and POST only"))
    do_PUT = do_DELETE = do_PATCH = do_OPTIONS = nope
    def log_message(self, *a): pass

class Server(ThreadingHTTPServer):
    """At most MAX_THREADS visitors at one moment. The next is turned away, not queued."""
    daemon_threads, request_queue_size = True, 256
    def __init__(self, *a): self.room = threading.BoundedSemaphore(MAX_THREADS); super().__init__(*a)
    def process_request(self, request, addr):
        if not self.room.acquire(blocking=False): return self.shutdown_request(request)
        try: super().process_request(request, addr)
        except BaseException: self.room.release(); raise
    def process_request_thread(self, request, addr):
        # A visitor has a few seconds in all to finish asking. After that we stop listening, but may still answer.
        def deaf():
            with contextlib.suppress(OSError): request.shutdown(socket.SHUT_RD)
        t = threading.Timer(ASK, deaf); t.daemon = True; t.start()
        try: super().process_request_thread(request, addr)
        finally: t.cancel(); self.room.release()
    def handle_error(self, request, addr): pass          # a dropped visitor is not logged

if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        # On a Sprite, every address. Anywhere else, only this computer: a laptop must not show its owner to the Wi-Fi.
        Server((("0.0.0.0" if os.path.isdir("/home/sprite") else "127.0.0.1"), int(os.environ.get("PORT") or 8080)), H).serve_forever()
