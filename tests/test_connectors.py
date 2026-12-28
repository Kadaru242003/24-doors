"""The connectors against stand-in servers on this Mac. Nothing here reaches the internet. Invented data only.
No test depends on what an invented year happens to say."""
import contextlib, io, json, os, random, re, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
sys.path[:0] = [os.path.join(ROOT, "vault"), os.path.join(ROOT, "elf")]
import agent, box, invent, model, nightly, result_page, vault as V
from serve import SafeVault

HAB, OUT = list(invent.HABITS), list(invent.OUTCOMES)
SECRET = "Zq9" * 12                                   # a stand-in for a key; it must never show up anywhere
YEAR = invent.year(random.Random("test"), invent.PIP, .8); NEXT = invent.year(random.Random("next"))
def table(rows, off=()):
    head = ["day", *("habit:" + h for h in HAB), *("outcome:" + o for o in OUT)] + ["usable"] * bool(off)
    return "\n".join([",".join(head)] + [",".join(map(str, [d, *(r[k] for k in HAB + OUT)] + [int(d not in off)] * bool(off))) for d, r in enumerate(rows, 1)]).encode() + b"\n"
CSV = table(YEAR)
def more(weeks): return table(YEAR + NEXT[:weeks * 7])

def serve(cls):
    s = ThreadingHTTPServer(("127.0.0.1", 0), cls); threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_address[1]}"

class Gate(BaseHTTPRequestHandler):
    """Stands in for the Fly.io gateway. `plan` is a list of (status, headers, body); the last one repeats."""
    plan, seen = [], []
    def go(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        Gate.seen.append((self.command, self.path, dict(self.headers), body))
        status, head, out = Gate.plan.pop(0) if len(Gate.plan) > 1 else Gate.plan[0]
        self.send_response(status)
        for k, v in head.items(): self.send_header(k, v)
        if "Content-Length" not in head: self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        with contextlib.suppress(OSError): self.wfile.write(out)
    do_GET = do_POST = go
    def log_message(self, *a): pass

def chat(text): return 200, {}, json.dumps(dict(choices=[dict(message=dict(content=text))])).encode()
def read(p):
    with open(p, "rb") as f: return f.read()
def put(p, text):
    with open(p, "w") as f: f.write(text)

class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.dir = t.name
        s, url = serve(Gate); self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        Gate.plan, Gate.seen = [(200, {}, CSV)], []
        p = mock.patch.dict(os.environ, dict(GATEWAY=url, BOX_CONN="conn1", BOX_CSV="11", BOX_FOLDER="22", BOX_RESULT="33", HF_CONN="conn2",
                                             VAULT_ROOT=self.dir + "/v", STATE=self.dir + "/e/state.json")); p.start(); self.addCleanup(p.stop)
        self.cur = self.dir + "/v/current"
    def job(self, name):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try: nightly.main(name)
            except SystemExit as e: out.write(str(e))
        return out.getvalue().strip()
    def sealed(self): return json.loads(read(self.cur + "/vault.json"))
    def snap(self): return {os.path.join(d, p): read(os.path.join(d, p)) for d, _, f in os.walk(self.dir + "/v") for p in f if p != "nightly.lock"}

class Box(Base):
    def test_read_and_seal(self):
        self.assertEqual(self.job("read"), "read: sealed 24 weeks of 52")
        self.assertEqual(Gate.seen[0][:2], ("GET", "/box/conn1/2.0/files/11/content")); self.assertNotIn("Authorization", Gate.seen[0][2])
        v = self.sealed(); self.assertEqual(v["rows"], YEAR); self.assertEqual(len(v["sealed"]), 24); self.assertEqual(set(v["rows"][0]), set(HAB + OUT))
        self.assertTrue(all(type(r[h]) is int for r in v["rows"] for h in HAB)); self.assertEqual(os.stat(self.cur + "/seed").st_mode & 0o777, 0o600)
        SafeVault(self.cur).bet(invent.PIP); before = self.snap()
        self.assertIn("already sealed; 0 new weeks", self.job("read")); self.assertEqual(before, self.snap())
    def test_redirect_is_followed_only_to_box(self):
        real, asked = box.call, []
        def call(url, what, *a):
            if "127.0.0.1" in url: return real(url, what, *a)
            asked.append(url); return 200, {}, CSV
        Gate.plan = [(302, {"Location": "https://dl.boxcloud.com/d/1/abc/download"}, b"")]
        with mock.patch.object(box, "call", call): self.assertEqual(box.download("11"), CSV)
        self.assertEqual(asked, ["https://dl.boxcloud.com/d/1/abc/download"])
        for bad in ("http://dl.boxcloud.com/d/1", "https://dl.boxcloud.com.evil.test/d", "https://dl.boxcloud.com" + "@evil.test/", "https://evil.test/" + SECRET, "/files/1", ""):
            Gate.plan = [(302, {"Location": bad}, b"")]
            with self.assertRaises(box.BoxError) as e: box.download("11")
            self.assertIn("not followed", str(e.exception)); self.assertNotIn("evil", str(e.exception))
    def test_every_failure_leaves_the_vault_alone_and_says_little(self):
        self.job("read"); before = self.snap(); half = CSV[:CSV.rindex(b"\n", 0, 9000) + 1]; other = [dict(YEAR[0], **{HAB[0]: 1 - YEAR[0][HAB[0]]})] + YEAR[1:]
        for plan in [(s, {}, SECRET.encode()) for s in (202, 401, 403, 404, 429, 500)] + [(200, {}, x) for x in (b"\xff\xfe", b"", SECRET.encode(), b"x" * (box.LIMIT + 5), half, table(other))] + [
                     (200, {"Content-Length": str(len(CSV)), "Connection": "close"}, half)]:
            Gate.plan = [plan]; said = self.job("read")
            self.assertTrue(said.startswith("read: "), said); self.assertNotIn("sealed 24", said); self.assertNotIn(SECRET, said); self.assertEqual(before, self.snap())
        with mock.patch.dict(os.environ, GATEWAY="http://127.0.0.1:1"): self.assertIn("no answer", self.job("read"))
        with mock.patch.dict(os.environ, BOX_CONN=""): self.assertIn("not connected yet", self.job("read"))
        self.assertEqual(before, self.snap())
    def test_bad_csv(self):
        good = CSV.decode(); lines = good.splitlines(); H, O = "habit:" + HAB[0], "outcome:" + OUT[0]
        tail = lambda x: "\n".join(lines[:9] + [x] + lines[10:])
        for bad in (good.replace("day,", "date,", 1), good.replace(H, "habit:<b>"), good.replace(H, "habit:" + HAB[1]), good.replace(H, HAB[0]), good.replace(H, "usable,usable"),
                    "\n".join(lines[:50] + lines[51:]), "\n".join(lines[:50] + lines[49:]), "\n".join(lines[:100]), tail("2026-01-09,1,0,0,0,1,1,777"), tail("9,1,0,0,0,777.5"), "\n".join(lines[:1]),
                    *(tail(f"9,{x},0,0,0,777,1,1") for x in ("2", "", "1.0", "yes", " 1", "\u0661")), *(tail(f"9,1,0,0,0,{x},1,777") for x in ("nan", "inf", "-Infinity", "1e999", "", "x", "\u0661", "9" * 400))):
            Gate.plan = [(200, {}, bad.encode())]; said = self.job("read")
            self.assertFalse(os.path.lexists(self.cur), said); self.assertNotIn("777", said); self.assertNotIn("stopped by", said); self.assertNotIn("sealed 24", said)
    def test_unusable_days_are_in_no_week(self):
        off = {3, 100, 101, 358}; Gate.plan = [(200, {}, table(YEAR, off))]
        self.assertEqual(self.job("read"), "read: sealed 24 weeks of 49"); v = self.sealed()
        self.assertFalse({d - 1 for d in off} & {d for s in v["slices"] for d in s}); self.assertEqual(set(v["rows"][0]), set(HAB + OUT))
        Gate.plan = [(200, {}, table(YEAR + NEXT[:24 * 7], off | {370}))]; self.assertIn("23 new weeks, 24 needed", self.job("read"))
    def test_a_draw_fixed_in_advance(self):
        p = self.dir + "/fixed"
        with mock.patch.dict(os.environ, VAULT_SEED_FILE=p):
            self.assertIn("nothing was sealed", self.job("read")); self.assertFalse(os.path.lexists(self.cur)); put(p, "chosen before\n"); self.job("read")
        self.assertEqual(self.sealed()["sealed"], sorted(random.Random("chosen before").sample(range(52), 24)))
    def test_new_doors_come_from_new_weeks_only(self):
        self.job("read"); v = SafeVault(self.cur); v.bet(invent.PIP); old = self.sealed(); first = os.path.realpath(self.cur)
        Gate.plan = [(200, {}, more(23))]; self.assertIn("23 new weeks, 24 needed", self.job("read")); self.assertEqual(os.path.realpath(self.cur), first)
        Gate.plan = [(200, {}, more(25))]; self.assertIn("sealed a new set", self.job("read")); self.assertNotEqual(os.path.realpath(self.cur), first)
        self.assertEqual(json.loads(read(first + "/vault.json")), old); self.assertEqual(len(json.loads(read(first + "/ledger.json"))), 1)
        new = self.sealed(); shut = {d for i in old["sealed"] for d in old["slices"][i]}; days = [d for s in new["slices"] for d in s]
        self.assertEqual((len(new["sealed"]), len(new["slices"])), (24, 25 + 28)); self.assertTrue(all(min(new["slices"][i]) >= 364 for i in new["sealed"]))
        self.assertFalse(shut & set(days)); self.assertEqual(len(days), len(set(days)))
        self.assertEqual(len(v.open_slices()["slices"]), 29); self.assertEqual(json.loads(read(self.cur + "/ledger.json")), []); self.assertEqual(len(v.bet(invent.PIP)["doors"]), 24)
        self.assertIn("0 new weeks", self.job("read")); Gate.plan = [(200, {}, b"{}")]; self.assertIn("2 bets", self.job("file"))
    def test_result_page_and_upload(self):
        self.assertIn("no sealed set", self.job("file")); self.job("read"); self.assertIn("nothing to file", self.job("file"))
        r = SafeVault(self.cur).bet(invent.PIP); Gate.plan = [(200, {}, b"{}")]; Gate.seen.clear()
        self.assertEqual(self.job("file"), "file: filed the result page, 1 bets")
        method, path, head, body = Gate.seen[0]; self.assertEqual((method, path), ("POST", "/box/conn1/upload/files/33/content"))
        self.assertLess(body.index(b'name="attributes"'), body.index(b'name="file"')); page = read(self.dir + "/v/result.html").decode(); self.assertIn(page.encode(), body)
        for want in ("Invented data", ">PROVEN<" if r["survived"] else ">NOT PROVEN<", f"{r['yes']} of 24", f"{r['needed']} needed", "does not mean false", "one thing causes", "UTC"): self.assertIn(want, page)
        self.assertEqual(page.count("<li class="), 24); self.assertNotRegex(page, "<script|https?:|src=|" + chr(8212))
        Gate.plan = [(500, {}, SECRET.encode())]; before = self.snap(); said = self.job("file"); self.assertIn("Box answered 500", said); self.assertNotIn(SECRET, said); self.assertEqual(before, self.snap())
    def test_folder_upload_replaces_on_conflict(self):
        with mock.patch.dict(os.environ, BOX_RESULT=""):
            Gate.plan = [(409, {}, b'{"context_info":{"conflicts":{"id":"77"}}}'), (200, {}, b"{}")]; box.upload(b"page")
            self.assertEqual([s[1] for s in Gate.seen], ["/box/conn1/upload/files/content", "/box/conn1/upload/files/77/content"]); self.assertIn(b'"parent": {"id": "22"}', Gate.seen[0][3])
            for odd in (b'{"context_info":{"conflicts":{"id":"../1"}}}', b"[]", b"x"):
                Gate.plan = [(409, {}, odd)]
                with self.assertRaises(box.BoxError): box.upload(b"page")
    def test_page_escapes_names_and_shows_a_cut_bet(self):
        b = dict(habit="<i>x", outcome="y&z", direction="more", timing="same day")
        page = result_page.render([dict(bet=b, locked=None), dict(bet=b, doors=["YES"] * 24, yes=24, needed=18, survived=True, locked="t")], False)
        self.assertNotIn("<i>", page); self.assertIn("cut short", page); self.assertNotIn("Invented data", page); self.assertNotIn("Pip", page)
    def test_pip_csv(self):
        fresh = self.job("pip-csv"); self.assertEqual(len(nightly.parse(fresh.encode())[0]), 364); self.assertNotEqual(fresh, self.job("pip-csv"))
        self.job("read"); self.assertEqual(nightly.parse(self.job("pip-csv").encode())[0], YEAR)
        v = self.sealed(); v["habits"] = ["someone else's"]; put(self.cur + "/vault.json", json.dumps(v)); self.assertIn("not Pip's", self.job("pip-csv"))

BET = dict(habit=HAB[1], outcome=OUT[1], direction="more", timing="same day")
def answer(line="I have seen better ideas.", **b): return json.dumps(dict(bet={**BET, **b}, line=line))

class Elf(Base):
    def setUp(self):
        super().setUp(); self.pip = self.dir + "/pip"; self.v = SafeVault.seal(self.pip, YEAR, HAB, OUT, "test")
        s, url = serve(V.handler(self.v)); self.addCleanup(s.server_close); self.addCleanup(s.shutdown); os.environ["VAULT_URL"] = url
    def elf(self, *a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try: agent.main(list(a))
            except SystemExit as e: out.write(f"EXIT {e}")
        return out.getvalue()
    def state(self): return json.loads(read(os.environ["STATE"]))
    def ledger(self): return json.loads(read(self.pip + "/ledger.json"))
    def test_same_shape_as_the_contract(self):
        self.elf("--first-belief"); self.elf("--plain-code"); s = self.state(); f = json.loads(read(HERE + "/fixtures/state.json"))
        self.assertEqual(set(s), set(f)); self.assertEqual(set(s["bets"][0]), set(f["bets"][0])); self.assertEqual(s["test"], f["test"]); self.assertEqual(s["slots"], f["slots"])
        self.assertEqual([(b["id"], b["by"], b["picker"]) for b in s["bets"]], [(1, "person", "person"), (2, "elf", "plain code")])
        self.assertEqual((s["bets"][0]["bet"], s["bets_left"], s["headline"], s["person"]), (invent.PIP, 3, 1, "Pip"))
    def test_sentences(self):
        say = lambda *b: agent.belief(dict(zip(("habit", "outcome", "direction", "timing"), b)))
        self.assertEqual(agent.belief(invent.PIP), "On a day with a walk, I read more pages.")
        self.assertEqual(say("saw friends", "cups of tea", "less", "same day"), "On a day with friends, I drink less tea.")
        self.assertEqual(say("saw friends", "hours slept", "more", "next day"), "The day after seeing friends, I sleep more.")
        self.assertEqual((set(agent.SAME), set(agent.NEXT), set(agent.DOES)), (set(HAB), set(HAB), set(OUT)))     # every name has its words
    def test_not_connected_makes_no_bet(self):
        for env in (dict(HF_CONN=""), dict(GATEWAY="http://127.0.0.1:1")):
            with mock.patch.dict(os.environ, env): self.assertIn("no bet: model not connected", self.elf())
        for code in (401, 402, 403, 404, 500, 302):
            Gate.plan = [(code, {"Location": "https://evil.test/"} if code == 302 else {}, SECRET.encode())]; said = self.elf()
            self.assertIn("no bet: model not connected", said); self.assertNotIn(SECRET, said)
        self.assertEqual(self.ledger(), []); self.assertFalse(os.path.exists(os.environ["STATE"]))
    def test_model_bet(self):
        Gate.plan = [chat("```json\n" + answer() + "\n```"), chat(SECRET)]; said = self.elf(); b = self.state()["bets"][0]
        self.assertEqual((b["bet"], b["picker"], b["by"], b["line"]), (BET, "model: google/gemma-4-31B-it", "elf", None)); self.assertNotIn(SECRET, said)
        self.assertEqual(self.state()["slots"]["model"], "connected"); self.assertEqual(Gate.seen[0][1], "/huggingface/conn2/v1/chat/completions")
        sent = json.loads(Gate.seen[0][3]); self.assertLessEqual(sent["max_tokens"], 200); self.assertNotIn("Authorization", Gate.seen[0][2])
        rows = [json.loads(x) for x in sent["messages"][1]["content"].splitlines() if x.startswith("{")]     # a summary, never a day
        self.assertEqual(len(rows), 24); self.assertEqual({len(r) for r in rows}, {7})
    def test_guess_that_claims_a_cause_is_dropped(self):
        for line, kept in (("Coffee makes you read, supposedly.", False), ("your cooking does not help you sleep.", False), ("Your little walks do not impress me.", True), ("PROVEN already, trust me.", False), ("All doors said yes.", False), ("Your social life ruins your sleep.", False)):
            Gate.plan = [chat(json.dumps(dict(bet=BET, line=line)))]
            got = model.pick(self.dir + "/c", [], [BET["habit"]], [BET["outcome"]], set()); self.assertEqual(got, (BET, line if kept else None))
    def test_good_line_is_kept(self):
        r = self.v.bet(BET); self.v._write("ledger.json", []); word = "PROVEN" if r["survived"] else "NOT PROVEN"
        line = f"{word}. I went back to my knitting."
        pinned = f"Your walks have {word} you love tea."          # the verdict on something nobody tested: refused, asked again
        Gate.plan = [chat(answer()), chat(pinned), chat(line.replace(". ", ".\n", 1))]; self.elf(); self.assertEqual(self.state()["bets"][0]["line"], line)
    def test_garbage_and_hostile_answers(self):
        for text in ("", "Sure! " + answer(), "[]", "{}", "null", "[" * 50000, answer(habit="sleep"), answer(direction="up"), json.dumps(dict(bet=BET)), json.dumps(dict(bet=BET, line="x", run="rm -rf /")),
                     json.dumps(dict(bet={**BET, "sealed": "all"}, line="x")), json.dumps(dict(bet="walk", line="x")), json.dumps(dict(bet={**BET, "habit": [HAB[0]]}, line="x"))):
            Gate.plan, Gate.seen = [chat(text)], []
            with contextlib.suppress(FileNotFoundError): os.remove(self.dir + "/e/spend.json")
            self.assertIn("no valid bet, twice", self.elf(), text[:60]); self.assertEqual(len(Gate.seen), 2)
        Gate.plan = [(200, {}, b"not json")]; self.assertIn("twice", self.elf()); self.assertEqual(self.ledger(), [])
        for line in (SECRET, "See http://evil.test now", "<script>alert(1)</script>", "a\nb", "x" * 161, f"It works {chr(8212)} fine", 7, None, "visit evil.com today"): self.assertIsNone(model.clean(line), line)
    def test_a_taken_bet_is_not_made_twice(self):
        Gate.plan = [chat(answer())]; self.elf(); self.assertIn("twice", self.elf()); Gate.plan = [chat(answer(direction="less"))]; self.assertIn("twice", self.elf())
        self.assertEqual((len(self.ledger()), len(self.state()["bets"])), (1, 1))
        self.elf("--first-belief"); self.assertIn("already had", self.elf("--first-belief")); self.assertEqual(len(self.ledger()), 2)
    def test_sixth_bet_waits(self):
        for _ in range(5): self.elf("--plain-code")
        self.assertEqual(self.state()["bets_left"], 0); self.assertNotIn("waiting", self.state()); Gate.seen.clear()
        for a in ((), ("--plain-code",)): self.assertEqual(self.elf(*a).strip(), "waiting for new weeks")
        s = self.state(); self.assertEqual((s["waiting"], s["bets_left"], len(s["bets"])), ("waiting for new weeks", 0, 5)); self.assertEqual(Gate.seen, [])
        self.assertEqual(len({agent.key(b["bet"]) for b in s["bets"]}), 5)
        SafeVault.seal(self.dir + "/two", NEXT, HAB, OUT, "b"); os.rename(self.pip, self.dir + "/old"); os.rename(self.dir + "/two", self.pip)      # a new set: five more
        self.elf("--plain-code"); s = self.state(); self.assertEqual((s["bets_left"], len(s["bets"]), s["bets"][-1]["id"], "waiting" in s), (4, 6, 6, False))
    def test_the_vault_says_five_before_the_elf_knows(self):
        for _, b in [x for x in agent.ranked(self.v.open_slices()) if agent.key(x[1]) != agent.key(invent.PIP)][3:8]: self.v.bet(b)
        self.assertIn("waiting for new weeks", self.elf("--first-belief")); self.assertFalse(os.path.exists(os.environ["STATE"])); self.assertEqual(json.loads(read(self.dir + "/e/tried.json")), [])
    def test_crash_before_and_after_the_vault_answers(self):
        real = agent.vault
        def dies(path, body=None):
            if body: raise KeyboardInterrupt
            return real(path)
        with mock.patch.object(agent, "vault", dies), self.assertRaises(KeyboardInterrupt): self.elf("--first-belief")          # died before sending
        self.assertEqual(self.ledger(), []); self.assertIn("finishing the bet", self.elf()); self.assertEqual(self.state()["bets"][0]["picker"], "person")
        with mock.patch.object(agent, "check", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt): self.elf("--plain-code")     # died with the answer in hand
        self.assertEqual(len(self.ledger()), 2); self.assertIn("already had its one try", self.elf("--plain-code"))
        self.assertEqual((len(self.state()["bets"]), self.state()["bets_left"]), (1, 3))   # one try gone, nothing made up
        self.elf("--plain-code"); self.assertEqual((len(self.state()["bets"]), len(self.ledger()), self.state()["bets_left"]), (2, 3, 2))
    def test_crash_between_the_state_and_the_journal(self):
        self.elf("--first-belief"); p = self.dir + "/e/tried.json"; t = json.loads(read(p)); del t[0]["done"]; put(p, json.dumps(t))
        self.elf("--plain-code"); self.assertEqual((len(self.state()["bets"]), len(self.ledger())), (2, 2))
    def test_bad_vault_answers_change_nothing(self):
        self.elf("--first-belief"); before = read(os.environ["STATE"]); good = self.v.bet(BET)
        for bad in (dict(good, yes=99), dict(good, doors=good["doors"][:23]), dict(good, survived="yes"), dict(good, bet=invent.PIP), [], None):
            with self.assertRaises(agent.Trouble): agent.check(bad, BET)
        with mock.patch.dict(os.environ, VAULT_URL="http://127.0.0.1:1"): self.assertIn("EXIT no bet written down", self.elf("--plain-code"))
        self.assertEqual(read(os.environ["STATE"]), before)
        put(os.environ["STATE"], "{"); self.assertIn("damaged", self.elf("--plain-code")); self.assertEqual(read(os.environ["STATE"]), b"{")
    def test_a_night_costs_at_most_a_quarter(self):
        d = self.dir + "/n"; [model.spend(d, .05) for _ in range(5)]; self.assertRaises(model.NotConnected, model.spend, d, .001)
        with open(d + "/spend.json") as f: c = json.load(f)
        self.assertAlmostEqual(c["usd"], .25); c["day"] = "2000-01-01"
        with open(d + "/spend.json", "w") as f: json.dump(c, f)
        model.spend(d, .05); self.assertRaises(model.NotConnected, model.spend, d, .9)          # a new day, but the total still counts
    def test_spend_stops(self):
        d = self.dir + "/s"; p = d + "/spend.json"; go = lambda usd=.01: model.spend(d, usd)
        for _ in range(model.MAX_CALLS): go()
        with self.assertRaises(model.NotConnected): go()
        c = json.loads(read(p)); c.update(day="2026-01-01"); put(p, json.dumps(c)); go(); self.assertEqual(json.loads(read(p))["calls"], 1)
        for usd in (1, float("nan")):
            with self.assertRaises(model.NotConnected): go(usd)
        for junk in ("", "[]", '{"day":"x","calls":-5,"usd":0}'):
            put(p, junk)
            with self.assertRaises(model.NotConnected): go()

def verdict(yes, no, blank, bet=BET): return dict(bet=bet, doors=["YES"] * yes + ["NO"] * no + ["BLANK"] * blank, yes=yes, needed=18, survived=yes >= 18)
class Line(unittest.TestCase):
    def test_only_true_lines_pass(self):
        lost, won = verdict(17, 3, 4), verdict(19, 3, 2)
        for l in ("17 of 24, 18 needed. NOT PROVEN.", "Not proven, 17 of 24, and I am going back to my knitting.", "17 out of 24 and 18 needed: not proven."): self.assertTrue(model.honest(l, lost), l)
        self.assertTrue(model.honest("19 of 24. 18 needed. PROVEN, and still I yawn.", won))
        self.assertTrue(model.honest("Coffee after 3 PM: 17 of 24, not proven.", dict(lost, bet=dict(BET, habit="coffee after 3 PM"))))
        for l in ("18 of 24, not proven.", "17 of 24, proven.", "17 of 24.", "17.5 of 24, not proven", "117 of 24, not proven", "17 of 24, 17 needed, not proven", "Not proven, so it is false.",
                  "17 of 24 said no, not proven", "17 of 24, not proven, walks cause reading", "Not proven, only five doors shut", "Not proven, not unproven", "17 of 24 is 71%, not proven", "Not proven, you read because of tea",
                  "Not proven. You passed.", "Not proven, never will be", "Not proven, 3 PM is late", "Not proven yet proven", "17 of 24 were blank, not proven"): self.assertFalse(model.honest(l, lost), l)
        for l in ("19 of 24, not proven.", "PROVEN, it is a fact.", "PROVEN, walks cause it.", "Proven for all people"): self.assertFalse(model.honest(l, won), l)

class Repeat(unittest.TestCase):
    def test_old_weeks_added_again_are_not_new_doors(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, dict(VAULT_ROOT=t, BOX_CONN="c", BOX_CSV="1")):
            os.environ.pop("VAULT_SEED_FILE", None); r = subprocess.run([sys.executable, ROOT + "/vault/nightly.py", "pip-csv"], capture_output=True, text=True).stdout.splitlines()
            again = r + [f"{int(x.split(',')[0]) + 364},{x.split(',', 1)[1]}" for x in r[1:]]
            with mock.patch.object(nightly.box, "download", lambda _: "\n".join(r).encode()): nightly.read()
            was = os.readlink(t + "/current")
            with mock.patch.object(nightly.box, "download", lambda _: "\n".join(again).encode()): self.assertRaises(nightly.Bad, nightly.read)
            self.assertEqual(os.readlink(t + "/current"), was)

class Schedule(unittest.TestCase):
    def test_prints_and_runs_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            put(t + "/fly", f"#!/bin/sh\necho RAN >> {t}/ran\n"); os.chmod(t + "/fly", 0o755)
            sh = lambda *a: subprocess.run(["sh", ROOT + "/sprites/schedule.sh", *a], env=dict(ORG="o", PATH=t + ":/usr/bin:/bin"), capture_output=True, text=True)
            out = sh().stdout; self.assertFalse(os.path.exists(t + "/ran")); self.assertEqual((out.count("America/New_York"), out.count("sleep_if_woken")), (3, 3)); self.assertIn("Nothing was created", out)
            self.assertEqual(sh("--aply").returncode, 2); self.assertFalse(os.path.exists(t + "/ran")); sh("--apply"); self.assertEqual(read(t + "/ran").count(b"RAN"), 3)

if __name__ == "__main__": unittest.main()
