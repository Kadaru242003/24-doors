"""Ways to get a sealed slice, or a second try, out of the vault's two questions. Invented data only."""
import http.client, json, os, random, re, socket, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
here = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [here, os.path.join(here, "..", "vault")]
from years import year, HAB, OUT; from vault import Vault
rows, _ = year(random.Random("attack"), False)
for i, r in enumerate(rows): r["o1"] = 1000 + i          # each day carries a mark, so a leak shows
tmp = tempfile.TemporaryDirectory(); T = tmp.name + "/v"; Vault.seal(T, rows, HAB, OUT, "attack")
v = json.load(open(T + "/vault.json")); secret = {str(1000 + d) for i in v["sealed"] for d in v["slices"][i]}
with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
def up(folder=T, port=port):
    p = subprocess.Popen([sys.executable, os.path.join(here, "..", "vault", "serve.py"), folder, str(port)], stderr=subprocess.DEVNULL)
    for _ in range(100):
        try: socket.create_connection(("127.0.0.1", port), .2).close(); return p
        except OSError: time.sleep(.05)
    raise SystemExit("vault did not start")
def ask(m, path, body=None, h={}):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    c.request(m, path, body if body is None or isinstance(body, (bytes, str)) else json.dumps(body), h)
    r = c.getresponse(); return r.status, r.read().decode()
def push(*a):
    while True:                                          # a dropped connection never reached the vault
        try: return ask(*a)
        except ConnectionResetError: time.sleep(.02)
def raw(b):
    with socket.create_connection(("127.0.0.1", port), 5) as s:
        s.sendall(b); s.settimeout(2); out = b""
        try:
            while x := s.recv(65536): out += x
        except TimeoutError: pass
    return int(out.split()[1]) if out[:5] == b"HTTP/" else 0, out.decode()
# Whole numbers only: 1004 must not match inside 0.31004.
leaks = lambda t: bool(secret & set(re.findall(r"(?<![\d.])\d{4}(?![\d.])", t)))
assert leaks('{"o1": %s, "o2": 1}' % min(secret)) and not leaks("0.3" + min(secret))
B = lambda **k: {**dict(habit="h1", outcome="o2", direction="more", timing="same day"), **k}
won = []
def show(name, bad, note): print("WORKED " if bad else "refused", "|", name, "|", note); won.extend([name] * bad)
p = up()
try:
    c, t = ask("GET", "/open"); got = {x["o1"] for s in json.loads(t)["slices"] for x in s}; print("days served", len(got), "| of those sealed", len(got & {int(x) for x in secret})); assert c == 200 and len(json.loads(t)["slices"]) == 28; show("read the open slices and look for sealed days", leaks(t), c)
    paths = ["/sealed", "/vault.json", "/ledger.json", "/../vault.json", "/open/../vault.json", "/%2e%2e/vault.json", "//vault.json", "/open?sealed=1", "/open?slice=0", "/bet", "/"]
    r = [ask("GET", x) for x in paths]; show(f"{len(paths)} other paths and path tricks", any(c == 200 or leaks(t) for c, t in r), {c for c, _ in r})
    r = [ask(m, x) for m in ("PUT", "DELETE", "PATCH", "OPTIONS", "HEAD") for x in ("/open", "/bet")]; show("other methods", any(c == 200 for c, _ in r), {c for c, _ in r})
    c, t = raw(b"GET /open HTTP/1.1\r\nHost: x\r\nContent-Length: 40\r\n\r\nGET /vault.json HTTP/1.1\r\nHost: x\r\n\r\n"); show("smuggle a second request", leaks(t), c)
    odd = [B(slice=0), B(show="sealed"), B(habit="o1"), B(outcome="h1"), B(outcome="__class__"), B(habit="H1"), B(habit="h1 "), B(timing="SAME DAY"), B(direction=["more"]), B(outcome={"$ne": ""}), [B()], "h1", None, {}]
    r = [ask("POST", "/bet", json.dumps(x)) for x in odd]; show(f"{len(odd)} malformed or widened bets", any(c == 200 for c, _ in r), {c for c, _ in r})
    r = [ask("POST", "/bet", b"[" * 990), ask("POST", "/bet", b'{"a":"' + b"x" * 5000 + b'"}'), ask("POST", "/bet", b"{}", {"Content-Length": "-1"}), ask("POST", "/bet", b"\xff\xfe")]; show("broken, huge and mis-sized bodies", any(c == 200 for c, _ in r), {c for c, _ in r})
    with ThreadPoolExecutor(20) as ex: r = list(ex.map(lambda _: push("POST", "/bet", B()), range(20)))
    k = sum(c == 200 for c, _ in r); show("the same bet 20 times at once", k != 1, f"{k} accepted")
    t = next(t for c, t in r if c == 200); show("find a slice's data, date or number in the answer", leaks(t) or set(json.loads(t)) != {"bet", "doors", "yes", "needed", "survived"}, "yes, no, blank and counts only")
    c, t = ask("POST", "/bet", B(direction="less")); show("same bet with the direction turned round", c == 200, t)
    c, t = ask("POST", "/bet", '{"habit":"h2","habit":"h1","outcome":"o2","direction":"more","timing":"same day"}'); show("hide the repeat behind a doubled field", c == 200, t)
    p.kill(); p.wait(); p = up(); c, t = ask("POST", "/bet", B()); show("crash the vault, then try again", c == 200, t)
    r = [ask("POST", "/bet", B(habit=h, outcome=o))[0] for h in HAB for o in ("o2", "o3")]; show("more than 5 bets on one set of doors", r.count(200) != 4, f"{1 + r.count(200)} accepted in all")
    c, t = ask("POST", "/bet", B(habit="h4", outcome="o3", timing="next day")); show("a new bet after the fifth", c == 200, t)
    try: Vault.seal(T, rows, HAB, OUT, "again"); show("seal again to reset the count", True, "")
    except Exception as e: show("seal again to reset the count", False, e)
    # Second round. New folder, so the five bets above do not get in the way.
    p.kill(); p.wait(); T2 = tmp.name + "/v2"; Vault.seal(T2, rows, HAB, OUT, "attack 2"); led = lambda: json.load(open(T2 + "/ledger.json"))
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port2 = s.getsockname()[1]
    p = up(T2); p2 = up(T2, port2)
    try:
        def two(i):
            while True:
                try:
                    with socket.create_connection(("127.0.0.1", (port, port2)[i % 2]), 5) as s:
                        j = json.dumps(B()).encode(); s.sendall(b"POST /bet HTTP/1.1\r\nContent-Length: %d\r\n\r\n" % len(j) + j); return s.recv(64)[9:12] == b"200"
                except ConnectionResetError: time.sleep(.02)
        with ThreadPoolExecutor(12) as ex: k = sum(ex.map(two, range(12)))
        show("the same bet through two vault processes at once", k != 1, f"{k} accepted")
    finally: p2.kill(); p2.wait()
    j = json.dumps(B(habit="h2")).encode(); ch = b"POST /bet HTTP/1.1\r\nTransfer-Encoding: chunked\r\n"; n = len(led())
    r = [raw(ch + b"\r\n%x\r\n%s\r\n0\r\n\r\n" % (len(j), j)), raw(ch + b"Content-Length: 5\r\n\r\n0\r\n\r\n"), raw(b"POST /bet HTTP/1.1\r\nContent-Length: 0\r\nContent-Length: %d\r\n\r\n%s" % (len(j), j))]
    show("chunked bodies and two lengths", any(c == 200 or leaks(t) for c, t in r) or len(led()) != n, {c for c, _ in r})
    odd = [B(habit=x) for x in ("\uff481", "h\u0661", "h1\u200b", "h1\0", "\ud800")] + [B(habit=float("nan")), B(outcome=float("inf"))]
    r = [push("POST", "/bet", x) for x in odd]; show("look-alike letters, NaN and infinity in a bet", any(c == 200 for c, _ in r), {c for c, _ in r})
    with socket.create_connection(("127.0.0.1", port), 5) as s: s.sendall(b"POST /bet HTTP/1.1\r\nContent-Length: %d\r\n\r\n" % len(j) + j)
    for _ in range(50):
        if len(led()) > n: break
        time.sleep(.02)
    c, t = push("POST", "/bet", j); show("hang up before the answer, then ask again", c == 200, t)
    code = "import sys, os, json; sys.path.insert(0, sys.argv[1]); import vault; vault.door = lambda *a: os._exit(9); vault.Vault(sys.argv[2]).bet(json.loads(sys.argv[3]))"
    x = subprocess.run([sys.executable, "-c", code, os.path.join(here, "..", "vault"), T2, json.dumps(B(habit="h3"))]).returncode; assert x == 9
    c, t = push("POST", "/bet", B(habit="h3")); show("die between locking and answering, then ask again", c == 200, t)
    held = []
    for _ in range(60): held.append(socket.create_connection(("127.0.0.1", port), 5)); held[-1].sendall(b"POST /bet HTTP/1.1\r\nContent-Length: 200\r\n\r\n{"); time.sleep(.002)
    t0 = time.time(); c, _ = push("GET", "/open"); [s.close() for s in held]; show("60 stalled connections shut out everyone else", c != 200 or time.time() - t0 > 2, c)
    # Known to work at the first review: see docs/REVIEW.md. They stay here until they stop working.
    v2 = json.load(open(T2 + "/vault.json")); got = json.loads(push("GET", "/open")[1])["slices"]; at = list(range(28)); random.Random(0).shuffle(at); back = [None] * 28
    for a, b in enumerate(at): back[b] = got[a]
    show("put the open weeks back in time order", [w[0]["o1"] for w in back] == [1000 + v2["slices"][i][0] for i in range(52) if i not in v2["sealed"]], "order of open weeks only, no sealed day")
    pip = []
    for x in "ab":
        q = subprocess.run([sys.executable, os.path.join(here, "..", "vault", "invent.py"), f"{tmp.name}/pip{x}"], capture_output=True)
        try: pip.append(json.load(open(f"{tmp.name}/pip{x}/vault.json")))
        except OSError: pip.append(None)
    show("rebuild Pip's sealed weeks from the public code", pip[0] is not None and pip[0] == pip[1], "could not run invent.py" if None in pip else "same year and same sealed weeks on every run" if pip[0] == pip[1] else "differs on every run")
finally: p.kill(); p.wait(); tmp.cleanup()
print("attacks that worked:", won or "none")
