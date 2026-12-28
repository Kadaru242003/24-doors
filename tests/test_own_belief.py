"""The owner's own belief, start to finish on this computer, with an invented year standing in for the records."""
import json, os, random, subprocess, sys, tempfile, threading, unittest
from http.server import ThreadingHTTPServer
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path[:0] = [R + "/vault"]
import invent; from serve import SafeVault; from vault import handler, Refused
class Own(unittest.TestCase):
    def test_result_is_only_on_the_page(self):
        bet = dict(habit="walk", outcome="cups of tea", direction="more", timing="next day")
        with tempfile.TemporaryDirectory() as t:
            v = SafeVault.seal(t + "/v", invent.year(random.Random(7), bet, .8), list(invent.HABITS), list(invent.OUTCOMES), "x")
            web = ThreadingHTTPServer(("127.0.0.1", 0), handler(v)); threading.Thread(target=web.serve_forever, daemon=True).start()
            with open(t + "/own.json", "w") as f: json.dump(dict(person="Sam", belief="Tea follows a walk.", bet=bet), f)
            env = dict(os.environ, STATE=t + "/s/state.json", VAULT_URL=f"http://127.0.0.1:{web.server_port}")
            say = [subprocess.run([sys.executable, R + "/elf/agent.py", "--belief", t + "/own.json"], env=env, capture_output=True, text=True) for _ in "ab"]
            # Another set of weeks belongs to someone else, so the elf must not bet on it under Sam's name.
            v2 = SafeVault.seal(t + "/v2", invent.year(random.Random(8), bet, .8), list(invent.HABITS), list(invent.OUTCOMES), "y")
            web2 = ThreadingHTTPServer(("127.0.0.1", 0), handler(v2)); threading.Thread(target=web2.serve_forever, daemon=True).start()
            other = subprocess.run([sys.executable, R + "/elf/agent.py", "--plain-code"], env=dict(env, VAULT_URL=f"http://127.0.0.1:{web2.server_port}"), capture_output=True, text=True)
            web2.shutdown(); web2.server_close(); self.assertIn("not from the person", other.stdout); self.assertEqual(v2._read("ledger.json"), [])
            seen = subprocess.run([sys.executable, "-c", "import server, json; print(json.dumps(server.state()))"], cwd=R + "/elf", env=env, capture_output=True, text=True).stdout
            self.assertIn("Sam", seen); self.assertNotIn("locked_at", seen); self.assertNotIn('"set"', seen)
            web.shutdown(); web.server_close()
            for r in say: self.assertEqual((r.returncode, r.stderr), (0, "")); self.assertNotRegex(r.stdout, r"PROVEN|YES|NO\b|of 24")
            with open(t + "/s/state.json") as f: s = json.load(f)
            self.assertIn("nothing was sent", say[1].stdout); self.assertEqual(len(v._read("ledger.json")), 1)
        self.assertTrue(s["real"]); self.assertEqual((s["person"], s["bets"][0]["belief"], s["bets"][0]["by"]), ("Sam", "Tea follows a walk.", "person"))
    def test_dropped_connection_keeps_the_name_and_the_secret(self):
        bet = dict(habit="walk", outcome="cups of tea", direction="more", timing="next day")
        with tempfile.TemporaryDirectory() as t:
            v = SafeVault.seal(t + "/v", invent.year(random.Random(7), bet, .8), list(invent.HABITS), list(invent.OUTCOMES), "x"); H = handler(v)
            class Drops(H):
                drop = True
                def do_POST(self):
                    if Drops.drop: Drops.drop = False; self.close_connection = True; return
                    super().do_POST()
                def finish(self): self.wfile.close(); self.rfile.close()
            web = ThreadingHTTPServer(("127.0.0.1", 0), Drops); threading.Thread(target=web.serve_forever, daemon=True).start()
            with open(t + "/own.json", "w") as f: json.dump(dict(person="Sam", belief="Tea follows a walk.", bet=bet), f)
            env = dict(os.environ, STATE=t + "/s/state.json", VAULT_URL=f"http://127.0.0.1:{web.server_port}")
            go = lambda *a: subprocess.run([sys.executable, R + "/elf/agent.py", *a], env=env, capture_output=True, text=True)
            first, second, third = go("--belief", t + "/own.json"), go("--plain-code"), go()
            web.shutdown(); web.server_close(); self.assertEqual(first.returncode, 1)
            for r in (first, second, third): self.assertNotRegex(r.stdout + r.stderr, r"PROVEN|of 24|Tea follows")
            self.assertIn("never shown to a model", third.stdout)
            with open(t + "/s/state.json") as f: s = json.load(f)
            self.assertEqual((s["real"], s["person"], s["bets"][0]["belief"], len(s["bets"])), (True, "Sam", "Tea follows a walk.", 1))
    def test_no_second_try_while_new_weeks_are_sealed(self):
        with tempfile.TemporaryDirectory() as t:
            cols = list(invent.HABITS), list(invent.OUTCOMES)
            for i in (1, 2): SafeVault.seal(f"{t}/set-{i}", invent.year(random.Random(i)), *cols, i)
            os.symlink(t + "/set-1", t + "/current"); v = SafeVault(t + "/current"); v.bet(dict(invent.PIP))
            real = SafeVault._read
            def swap(me, name):                       # the worst moment: right after the weeks are read
                got = real(me, name)
                if name == "vault.json" and os.readlink(t + "/current").endswith("set-1"): os.symlink(t + "/set-2", t + "/n"); os.replace(t + "/n", t + "/current")
                return got
            SafeVault._read = swap
            try: self.assertRaises(Refused, v.bet, dict(invent.PIP))
            finally: SafeVault._read = real
            self.assertEqual(SafeVault(t + "/set-2")._read("ledger.json"), [])
if __name__ == "__main__": unittest.main()
