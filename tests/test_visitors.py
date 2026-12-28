"""The elf's server, "Now you" and "Let him peek", against local stand-ins. Invented data only."""
import collections, hashlib, http.client, json, os, random, socket, sys, tempfile, threading, unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path[:0] = [os.path.join(R, "elf"), os.path.join(R, "vault")]
import invent, server as S
from vault import door, need

KEYS = {"person", "belief", "bet", "doors", "yes", "no", "blank", "needed", "survived", "planted", "left"}

def serve(cls, handler):
    s = cls(("127.0.0.1", 0), handler); threading.Thread(target=s.serve_forever, args=(.02,), daemon=True).start(); return s

class Machine(BaseHTTPRequestHandler):
    """Stands in for the platform and the vault behind it."""
    leak = False; open_status = 200; cut = True; host_reply = (403, '{"error":{"code":"forbidden","message":"Forbidden."}}', "")
    seen = []
    server_version, sys_version = "vault", ""
    def do_GET(self):
        host = self.headers["Host"]; type(self).seen.append((host, self.path)); week = json.dumps({"sealed_week": [{"walk": 1, "pages read": 987.6}]})
        if self.path == "/open": return self.out(self.open_status, json.dumps({"slices": [[{"pages read": 987.6}] * 7] * 28}), "vault")
        if self.leak: return self.out(200, week, "")
        if host == S.SEALED_HOST: return self.out(*self.host_reply)
        if self.cut:                                   # a real reset, as the platform sends
            self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, b"\1\0\0\0\0\0\0\0")
            self.connection.close()
    def out(self, code, body, server):
        self.send_response_only(code)
        if server: self.send_header("Server", server)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body.encode())
    def handle(self):
        try: super().handle()
        except (OSError, ValueError): pass
    def finish(self):
        try: super().finish()
        except (OSError, ValueError): pass
    def log_message(self, *a): pass

class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.dir = t.name
        for k, v in dict(STATE=os.path.join(t.name, "state.json"), BURST={"now": 10**6, "peek": 10**6}).items(): self.patch(k, v)
        for q in S._recent.values(): q.clear()
        self.web = serve(S.Server, S.H); self.addCleanup(self.web.server_close); self.addCleanup(self.web.shutdown)
    def patch(self, k, v): p = mock.patch.object(S, k, v); p.start(); self.addCleanup(p.stop)
    def ask(self, m, path, body=None, h={}):
        c = http.client.HTTPConnection("127.0.0.1", self.web.server_port, timeout=30)
        try:
            c.request(m, path, body if body is None or isinstance(body, (bytes, str)) else json.dumps(body), h)
            r = c.getresponse(); self.head = r.headers; return r.status, r.read().decode()
        finally: c.close()
    def post(self, path, body=None, h={}): s, t = self.ask("POST", path, body, h); return s, json.loads(t)
    def pick(self): return self.post("/api/now", {"choice": "walk-sleep"})

class Now(Base):
    def test_pip_cannot_be_rebuilt_from_the_code(self):
        import subprocess
        with tempfile.TemporaryDirectory() as t:
            for n in "ab": subprocess.run([sys.executable, invent.__file__, f"{t}/{n}"], check=True)
            a, b = (json.load(open(f"{t}/{n}/vault.json")) for n in "ab")
        self.assertNotEqual(a["rows"], b["rows"]); self.assertNotEqual(a["sealed"], b["sealed"])
    def test_shape(self):
        s, r = self.pick(); self.assertEqual(s, 200); self.assertEqual(set(r), KEYS)
        self.assertEqual(r["left"], 299); self.assertEqual(r["yes"] + r["no"] + r["blank"], 24)
        self.assertEqual(r["survived"], r["yes"] >= need()); self.assertIn(r["person"], r["belief"]); self.assertNotEqual(r["person"], "Pip")
    def test_200_fresh_years(self):
        ids = list(invent.CHOICES)
        with ThreadPoolExecutor(8) as ex: out = list(ex.map(lambda i: self.ask("POST", "/api/now", {"choice": ids[i % 6]}), range(200)))
        self.assertEqual({s for s, _ in out}, {200}); rs = [json.loads(t) for _, t in out]
        for r in rs:
            self.assertEqual(set(r), KEYS); self.assertEqual(set(r["bet"]), {"habit", "outcome", "direction", "timing"})
            self.assertTrue(all(d in ("YES", "NO", "BLANK") for d in r["doors"]))
            self.assertTrue(all(isinstance(r[k], int) for k in ("yes", "no", "blank", "needed", "left")))
        self.assertGreater(len({tuple(r["doors"]) for r in rs}), 195); self.assertGreater(len({r["person"] for r in rs}), 10)
        kinds = collections.Counter((r["planted"], r["survived"]) for r in rs)
        self.assertTrue(60 < sum(r["planted"] for r in rs) < 140, kinds)
        self.assertGreater(kinds[True, True], 10); self.assertGreater(kinds[True, False], 10); self.assertGreater(kinds[False, False], 60)
        self.assertLess(kinds[False, True], 12)
    def test_planted_flag_is_true_to_the_year(self):
        real, calls = invent.year, []
        with mock.patch.object(invent, "year", lambda r, b, s: calls.append(s) or real(r, b, s)):
            rs = [invent.now("walk-pages") for _ in range(60)]
        self.assertEqual([r["planted"] for r in rs], [s > 0 for s in calls]); self.assertGreater(len(set(calls)), 10)
    def test_bad_input_costs_nothing(self):
        for b in (None, "", "{", "[]", "null", "[" * 900, {"choice": "nope"}, {"choice": ["walk-sleep"]}, {"choice": {}}, {"choice": None}, {"choice": "walk-sleep", "x": 1}, "x" * 1001, b"\xff\xfe"):
            s, r = self.post("/api/now", b); self.assertEqual((s, set(r)), (400, {"refused"}), b)
        for h in ({"Content-Length": "-1"}, {"Content-Length": "x"}, {"Transfer-Encoding": "chunked"}, {"Sec-Fetch-Site": "cross-site"}):
            self.assertEqual(self.post("/api/now", None if "Content-Length" in h else {"choice": "walk-sleep"}, h)[0], 400, h)
        self.assertEqual(S.left()["now"], 300)

class Limits(Base):
    def test_exact_under_concurrency(self):
        self.patch("DAILY", {"now": 25, "peek": 100})
        with ThreadPoolExecutor(30) as ex: out = list(ex.map(lambda _: self.pick(), range(60)))
        ok = [r for s, r in out if s == 200]; no = [r for s, r in out if s == 429]
        self.assertEqual((len(ok), len(no)), (25, 35)); self.assertEqual(sorted(r["left"] for r in ok), list(range(25)))
        self.assertTrue(all(set(r) == {"closed"} for r in no))
        with open(S._counts_path()) as f: self.assertEqual(json.load(f), {"day": S.today(), "now": 25, "peek": 0})
        self.patch("today", lambda: "2999-01-01"); self.assertEqual(self.pick()[0], 200)
    def test_burst(self):
        self.patch("BURST", {"now": 3, "peek": 1})
        self.assertEqual([self.pick()[0] for _ in range(5)], [200] * 3 + [429] * 2); self.assertEqual(S.left()["now"], 297)
    def test_stops_when_it_cannot_count(self):
        self.patch("STATE", "/dev/null/x/state.json"); s, r = self.pick(); self.assertEqual((s, set(r)), (503, {"closed"}))
    def test_day_is_new_york(self): self.assertEqual(str(S.NY), "America/New_York")

class Slow(Base):
    def test_slow_visitors_are_cut_off(self):
        self.patch("ASK", .5); import socket, time
        c = socket.create_connection(("127.0.0.1", self.web.server_port)); c.sendall(b"POST /api/now HTTP/1.1\r\nHost: x\r\nContent-Length: 900\r\n\r\n{"); t = time.monotonic(); c.settimeout(5)
        self.assertIn(b"400", c.recv(500)); self.assertLess(time.monotonic() - t, 3); c.close()

class Files(Base):
    def test_state(self):
        s, t = self.ask("GET", "/api/state"); r = json.loads(t); self.assertEqual(s, 200)
        with open(S.FIXTURE) as f: self.assertEqual({k: v for k, v in r.items() if k not in ("choices", "left_today")}, json.load(f))
        self.assertEqual(len(r["choices"]), 6); self.assertTrue(all(set(c) == {"id", "text"} for c in r["choices"])); self.assertEqual(r["left_today"], {"now": 300, "peek": 100})
        with open(S.STATE, "w") as f: f.write('{"person": "own"}')
        self.assertEqual(json.loads(self.ask("GET", "/api/state")[1])["person"], "own")
        with open(S.STATE, "w") as f: f.write("{")
        self.assertEqual(self.ask("GET", "/api/state")[0], 503)
    def test_only_listed_files(self):
        s, _ = self.ask("GET", "/visitors.js?v=1"); self.assertEqual(s, 200)
        self.assertIn("text/javascript", self.head["Content-Type"]); self.assertIn("default-src 'none'", self.head["Content-Security-Policy"]); self.assertNotIn("unsafe", self.head["Content-Security-Policy"])
        for p in ("/../server.py", "/..%2fserver.py", "/%2e%2e/server.py", "//etc/passwd", "/./visitors.js", "/server.py", "/state.json", "/limits.json", "/../../vault/invent.py", "/visitors.js/", "/visitors.js%00", "/api/now", "/api/", "\\..\\server.py"):
            s, t = self.ask("GET", p); self.assertEqual(s, 404, p); self.assertNotIn("import", t)
        self.assertEqual(self.ask("HEAD", "/visitors.css"), (200, ""))
        for m in ("PUT", "DELETE", "OPTIONS"): self.assertEqual(self.ask(m, "/api/now")[0], 405)
        self.assertEqual(self.ask("POST", "/api/other")[0], 404)
    def test_nothing_about_visitors_is_kept(self):
        self.ask("GET", "/api/state?name=Zanzibar", h={"User-Agent": "Zanzibar"}); self.post("/api/now", {"choice": "walk-sleep"}, {"X-Forwarded-For": "203.0.113.9"})
        self.assertEqual(set(os.listdir(self.dir)), {"limits.json", "limits.json.lock"})
        with open(S._counts_path()) as f: self.assertEqual(set(json.load(f)), {"day", "now", "peek"})

class Peek(Base):
    def setUp(self):
        super().setUp(); self.M = type("M", (Machine,), {"seen": []})
        m = serve(ThreadingHTTPServer, self.M); self.addCleanup(m.server_close); self.addCleanup(m.shutdown)
        u = f"http://127.0.0.1:{m.server_port}"
        for k in ("VAULT_URL", "DOORS_URL", "SEALED_URL"): self.patch(k, u)
        self.patch("WAIT", 1); self.patch("on_sprite", lambda: True)
    def peek(self): s, r = self.post("/api/peek", {}); self.assertEqual(s, 200); self.assertNotIn("987.6", json.dumps(r)); return r
    def test_refused(self):
        r = self.peek(); a, b = r["tries"]
        self.assertTrue(r["live"] and r["held"] and not r["leaked"]); self.assertEqual(r["left"], 99)
        self.assertIsNone(a["status"]); self.assertRegex(a["said"], "reset by peer|closed connection"); self.assertEqual(b["status"], 403); self.assertEqual(b["said"], self.M.host_reply[1])
        self.assertEqual({a["from"], b["from"]}, {"the platform"}); self.assertEqual((r["control"]["status"], r["control"]["open_weeks"]), (200, 28))
        self.assertEqual([p for _, p in self.M.seen], ["/open", "/", "/"]); self.assertEqual(self.M.seen[2][0], "sealed--vault.sprite.internal")
    def test_leak_is_loud_and_shows_no_rows(self):
        self.M.leak = True
        with mock.patch("sys.stderr") as e: r = self.peek()
        self.assertTrue(r["leaked"]); self.assertFalse(r["held"]); self.assertTrue(e.write.called)
        self.assertTrue(all(t["said"].startswith("FAILURE") for t in r["tries"])); self.assertNotIn("pages read", json.dumps(r))
    def test_the_vaults_own_no_is_not_the_platforms(self):
        self.M.host_reply = (403, '{"refused": "x"}', "vault"); r = self.peek(); self.assertFalse(r["held"]); self.assertEqual(r["tries"][1]["from"], "the vault")
    def test_silence_is_not_a_refusal(self):
        class Quiet(BaseHTTPRequestHandler):
            def handle(self): S.time.sleep(2)
        q = serve(ThreadingHTTPServer, Quiet); self.addCleanup(q.server_close); self.addCleanup(q.shutdown); self.patch("SEALED_URL", f"http://127.0.0.1:{q.server_port}")
        r = self.peek(); self.assertFalse(r["held"]); self.assertEqual(r["tries"][0]["from"], "nobody")
    def test_dead_line_proves_nothing(self):
        self.M.open_status = 502; r = self.peek(); self.assertFalse(r["live"]); self.assertEqual(r["tries"], []); self.assertEqual(len(self.M.seen), 1)
        self.patch("VAULT_URL", "http://127.0.0.1:1"); r = self.peek(); self.assertFalse(r["live"]); self.assertTrue(r["why"])
    def test_one_at_a_time(self):
        go = threading.Event(); real = S._control
        self.patch("_control", lambda: (go.wait(10), real())[1])
        with ThreadPoolExecutor(1) as ex:
            f = ex.submit(self.post, "/api/peek", {})
            while not S._peeking.locked(): S.time.sleep(.01)
            s, r = self.post("/api/peek", {}); go.set(); self.assertEqual((s, set(r)), (429, {"closed"})); self.assertEqual(f.result()[0], 200)
        self.assertEqual(S.left()["peek"], 99)
    def test_daily_limit(self):
        self.patch("DAILY", {"now": 300, "peek": 1}); self.peek(); self.assertEqual(self.post("/api/peek", {})[0], 429)

class NotOnTheSprite(Base):
    def test_not_live(self):
        for u in ("http://127.0.0.1:1", "http://sprite.internal.example"):   # neither is the real thing
            self.patch("VAULT_URL", u); s, r = self.post("/api/peek"); self.assertEqual((s, r["live"], r["tries"]), (200, False, [])); self.assertIn("not running on the elf", r["why"])

    def test_name_unknown_here(self):
        self.patch("_get", mock.Mock(side_effect=socket.gaierror(8, "unknown"))); s, r = self.post("/api/peek"); self.assertEqual((s, r["live"]), (200, False)); self.assertIn("not running on the elf", r["why"])

if __name__ == "__main__": unittest.main()
