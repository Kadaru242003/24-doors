"""The page: python3 tests/test_page.py. Standard library only.
Static checks always run. The live checks use Chrome if it is installed, and skip if not."""
import functools, http.server, json, os, re, shutil, subprocess, tempfile, threading, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "elf", "page")
CHROME = next((c for c in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome"), shutil.which("chromium")) if c and os.path.exists(c)), None)

def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read()

def fixture(): return json.loads(read("tests", "fixtures", "state.json"))

class Handler(http.server.SimpleHTTPRequestHandler):
    state = None
    def do_GET(self):
        if self.path != "/api/state": return super().do_GET()
        body = json.dumps(self.state).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

def render(state, how="?done"):
    """The page's text and HTML after ?done, or untouched with how="", drawn by real Chrome from this state."""
    H = type("H", (Handler,), {"state": state})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=PAGE))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            html = subprocess.run([CHROME, "--headless=new", "--user-data-dir=" + d, "--no-first-run", "--disable-gpu",
                                   "--virtual-time-budget=4000", "--dump-dom", f"http://127.0.0.1:{srv.server_port}/{how}"],
                                  capture_output=True, text=True, timeout=50).stdout
    finally: srv.shutdown(); srv.server_close()
    return html, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))

class Static(unittest.TestCase):
    files = {n: read("elf", "page", n) for n in ("index.html", "style.css", "doors.js")}

    def test_no_em_dashes(self):
        for n, t in self.files.items(): self.assertNotRegex(t, "[" + chr(8211) + chr(8212) + "]|&[mn]" + "dash;", n)

    def test_nothing_from_outside(self):
        for n, t in self.files.items():
            t = t.replace("http://www.w3.org/2000/svg", "")  # a name, never fetched
            self.assertNotRegex(t, r"https?:|[\"'(]//|@import|@font-face", n)

    def test_no_claim_about_the_real_belief(self):
        for n, t in self.files.items(): self.assertNotRegex(t.lower(), "youtube|takeout|real year|my real", n)

    def test_no_hard_coded_results(self):
        t = fixture()["test"]
        numbers = [t["planted_survived"], t["planted"] - t["planted_survived"], t["planted_mark"]]
        for n in ("index.html", "doors.js"):
            for x in numbers: self.assertNotRegex(self.files[n], rf"\b{x}\b", n)
            self.assertNotRegex(self.files[n], r"\d+ of 24|needed \d|late night|videos", n)

    def test_ids_and_files(self):
        h = self.files["index.html"]
        for i in ("hero", "belief", "invented", "doors", "open", "verdict", "hear", "log", "bets", "wrong"):
            self.assertEqual(h.count(f'id="{i}"'), 1, i)
        self.assertIn('<section id="now-you"></section>', h); self.assertIn('<section id="peek"></section>', h)
        for f in ("style.css", "visitors.css", "doors.js", "visitors.js"): self.assertIn(f'"{f}"', h)
        self.assertLess(h.index('"doors.js"'), h.index('"visitors.js"'))
        self.assertRegex(h, r'id="verdict"[^>]*aria-live="polite"')

    def test_contract(self):
        for v in ("--red", "--green", "--cream", "--ink", "--gold"): self.assertIn(v + ":", self.files["style.css"])
        self.assertIn("window.Doors = { show", self.files["doors.js"])
        for f in ("style.css", "doors.js"): self.assertIn("prefers-reduced-motion", self.files[f])

@unittest.skipUnless(CHROME, "Chrome is not installed")
class Live(unittest.TestCase):
    def test_fixture(self):
        s = fixture(); html, text = render(s); b = s["bets"][0]
        self.assertIn(f"{'PROVEN' if b['survived'] else 'NOT PROVEN'} {b['yes']} of 24. Pip needed {b['needed']}.", text)
        self.assertIn("Pip is invented", text)
        for x in s["bets"]: self.assertIn(x["belief"], text)
        self.assertLess(text.rindex(s["bets"][-1]["belief"]), text.rindex(b["belief"]), "newest first")
        self.assertEqual(html.count('class="door open"'), 24)
        self.assertEqual(html.count('class="strip"'), len(s["bets"]))
        self.assertNotIn("<blockquote", html)  # no line, no quote
        self.assertIn("The voice is not connected yet.", text)
        self.assertIn("All five bets on these 24 doors are used", text)
        t = s["test"]
        self.assertIn(f"{t['planted_survived']} got PROVEN. {t['planted'] - t['planted_survived']} were missed.", text)
        self.assertIn("It FAILED that mark", text)

    def test_other_data(self):
        """Nothing on the page is remembered from the fixture, and data is never run as HTML."""
        s = fixture(); b = s["bets"][0]
        b.update(doors=["YES"] * 20 + ["NO"] * 3 + ["BLANK"], yes=20, no=3, blank=1, survived=True, belief="<img src=x id=bad> & socks", line="Hm.")
        s["bets"] = [b]; s["bets_left"] = 1; s["person"] = "Bo"; s["test"]["planted_survived"] = 450
        html, text = render(s)
        self.assertIn("20 of 24. Bo needed 18.", text); self.assertNotIn("NOT PROVEN", text.split("How often is he wrong?")[0])
        self.assertNotIn("<img", html); self.assertIn("1 was BLANK", text); self.assertIn("1 bet left", text)
        self.assertIn(">Hm.</blockquote>", html); self.assertNotIn("FAILED", text)

    def test_nothing_shows_before_the_button(self):
        """A win and a loss must look exactly the same until the doors are opened."""
        def shut(yes, no, line):
            s = fixture(); s["bets"][0].update(doors=["YES"] * yes + ["NO"] * no + ["BLANK"] * (24 - yes - no), yes=yes, no=no, blank=24 - yes - no, survived=yes >= 18, line=line); return render(s, "")
        win, loss = shut(24, 0, "PROVEN. Fine."), shut(2, 20, None)
        self.assertIn("Open the doors to see how it went.", win[1]); self.assertEqual(win[0], loss[0])

    def test_last_night(self):
        s = fixture(); self.assertRegex(render(s)[0], r'id="night"[^>]*hidden')
        s["night"] = dict(belief="On a day with friends, I sleep less.", yes=9, needed=18, survived=False, line="NOT PROVEN. Hm.", locked_at="2026-12-20T07:10:00Z")
        text = render(s)[1]; self.assertIn("The night of December 20, while nobody was watching Demo: Pip is invented", text); self.assertIn("NOT PROVEN 9 of 24. Needed 18.", text)

if __name__ == "__main__": unittest.main()
