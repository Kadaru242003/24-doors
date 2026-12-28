"""Checks the whole repo on every merge. Parts that are not merged yet are simply not there to check.
Run: python3 tests/test_review.py"""
import ast, getpass, hashlib, os, re, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ME = "tests/test_review.py"
def run(*a): return subprocess.run(a, cwd=ROOT, capture_output=True, text=True, errors="replace").stdout
# Tracked files, and new ones that git would add.
def data(f):
    with open(os.path.join(ROOT, f), "rb") as x: return x.read()
FILES = [f for f in sorted(set(run("git", "ls-files", "-co", "--exclude-standard", "-z").split("\0"))) if f and os.path.isfile(os.path.join(ROOT, f))]
TEXT = {}
for f in FILES:
    raw = data(f)
    if b"\0" not in raw[:4096]: TEXT[f] = raw.decode("utf-8", "replace")

KEYS = re.compile(r"""\b(?:sk-[\w-]{16,}|hf_[A-Za-z0-9]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|(?:AKIA|ASIA)[A-Z0-9]{16}|xox[abeprs]-[\w-]{10,}
    |AIza[\w-]{30,}|eyJ[\w-]{10,}\.[\w-]{10,}\.|fm[12]_[\w+/=]{16,}|FlyV1\s+\S{16,})|-----BEGIN[ A-Z]*PRIVATE\ KEY
    |(?i:token|secret|passw(?:or)?d|api_?key|bearer)["']?\s*[=:]?\s*["']?(?=[\w+/-]*\d)[A-Za-z0-9_+/-]{24,}""", re.X)
MAIL = re.compile(r"[\w.+-]+@(?!localhost\b|example\.(?:com|org)\b)[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}", re.I)
HOME = re.compile(r"/(?:Users|home)/(?!sprite\b)[\w.-]+|C:\\Users\\", re.I)
# Addresses and numbers that point at one person's Fly.io account.
ACCOUNT = re.compile(r"[\w-]+\.sprites\.app|org-id\W{1,4}\d+", re.I)
DASH = re.compile("\u2014|&mdash;|&#8212;|&#x2014;|\\\\u2014", re.I)
OUT = r"(?:https?:|wss?:)?//[\w.-]+\.[a-z]{2,}"
LOADS = re.compile(rf"""<(?:script|link|img|iframe|source|video|audio|embed|object|use|image)\b[^>]*?(?:src|srcset|href|data|poster)\s*=\s*["']?{OUT}
    |url\(\s*["']?{OUT}|@import\s+["']{OUT}|(?:fetch|import|importScripts|open|Worker|WebSocket|EventSource|sendBeacon)\s*\(\s*["'`]{OUT}
    |\bfrom\s+["']{OUT}|\.(?:src|href)\s*=\s*["'`]{OUT}""", re.I | re.X)
DEAD = re.compile(r"""\b(?:is|was|are|were|be|been|it's|that's|proven|proved|proves|turned\ out|called?|verdict:?|belief:?)\s+(?:\w+\s+)?(?:false|untrue|disproved|disproven|debunked|busted)\b
    |\b(?:false|untrue|debunked|busted)\s+(?:belief|habit|pattern)|\b(?:disprove[sdn]?|debunk(?:s|ed)?)\b""", re.I | re.X)
CAUSE = re.compile(r"\bcaus(?:e|es|ed|ing)\b|\bmakes?\s+(?:you|me|him|her|them|pip)\b(?!\s+(?:<\w+>)?prove)|\bproves?\s+that\b", re.I)
DENIED = re.compile(r"\b(?:not|never|no|nor|neither|without|cannot|nothing)\b|n't\b", re.I)

def names():
    """The owner's names, read from this computer so that they are never written here."""
    full = run("id", "-F") if sys.platform == "darwin" else ""
    who = {getpass.getuser(), *full.split(), *run("git", "config", "--global", "user.name").split()}
    return {w.lower() for w in who if len(w) > 3 and w.isalpha()} - {"root", "sprite", "runner", "user", "admin", "doors"}
def named(text): return [n for n in names() if re.search(rf"(?<![a-z]){re.escape(n)}(?![a-z])", text, re.I)]
def hits(rx, files): return [f"{f}:{t.count(chr(10), 0, m.start()) + 1}" for f, t in files.items() for m in rx.finditer(t)]
def prose():
    """What a reader sees: documents and page files whole, and the strings inside Python code."""
    for f, t in TEXT.items():
        if f == ME or f.startswith(("tests/test_", "docs/RUN")): continue     # tests quote what they look for, and run logs are kept as they came out
        if f.endswith((".md", ".html", ".js", ".json", ".txt")): yield f, t
        elif f.endswith(".py"):
            for n in ast.walk(ast.parse(t)):
                if isinstance(n, ast.Constant) and isinstance(n.value, str): yield f"{f}:{n.lineno}", n.value
def said(rx):
    """Sentences that say it, except those that deny it."""
    return [f"{f}: {s.strip()[:90]}" for f, t in prose() for s in re.split(r"(?<=[.!?])\s|\n\s*\n|\n[-*|#]", t) if rx.search(s) and not DENIED.search(s)]

class Review(unittest.TestCase):
    maxDiff = None
    def none(self, found, why): self.assertEqual([], found, why)

    def test_the_checks_can_see(self):
        for rx, bad in ((KEYS, "hf_" + "a1B2" * 8), (KEYS, "API_KEY = '" + "a1b2" * 8 + "'"), (MAIL, "someone" + "@mail.net"), (HOME, "/Users" + "/someone/x"), (ACCOUNT, "x-1a.sprites" + ".app"), (DASH, "a\u2014b"),
                        (LOADS, '<script src="https:' + '//cdn.site.com/a.js">'), (LOADS, "url(//fonts" + ".site.com/x)"), (DEAD, "Your belief is false."), (CAUSE, "Late nights cause more videos.")):
            self.assertTrue(rx.search(bad), bad)
        for rx, good in ((KEYS, "the token is never stored in this repository at all"), (MAIL, "@flydotio"), (HOME, "/home/sprite/pip"), (LOADS, '<a href="https://example.com/">'), (LOADS, '<svg xmlns="http://www.w3.org/2000/svg">'), (DEAD, '{"survived": false}')):
            self.assertFalse(rx.search(good), good)

    def test_no_keys(self): self.none(hits(KEYS, TEXT), "looks like a key")
    def test_no_emails(self): self.none(hits(MAIL, TEXT), "email address")
    def test_no_home_folders(self): self.none(hits(HOME, TEXT), "home folder path")
    def test_no_account_addresses(self):
        page = "https://elf-bkdnk.sprites" + ".app"          # the one public address, and only the README may give it
        found = hits(ACCOUNT, {f: re.sub(re.escape(page) + r"(?![\w.-])", "", t) if f == "README.md" else t for f, t in TEXT.items()})
        self.none(found, "address or number of a real Fly.io account")
    def test_no_real_names(self): self.none([f for f, t in TEXT.items() if named(f + "\n" + t)], "holds the owner's name")   # files only, so the log stays clean

    def test_private_files_stay_out(self):
        bad = lambda fs: [f for f in fs if re.search(r"(^|/)(private/|\.env)|\.(csv|zip|pem|key)$|takeout|watch-history", f, re.I)]
        self.none(bad(FILES), "must not be in git")
        self.none(bad(set(run("git", "log", "--name-only", "--format=", "HEAD").split("\n"))), "is in an old commit")
        for f in ("private/x", "x.csv", ".env"): self.assertTrue(run("git", "check-ignore", f), f + " is not ignored")

    def test_no_em_dashes(self): self.none(hits(DASH, {f: t for f, t in TEXT.items() if f != ME}), "em dash")
    def test_page_loads_nothing_from_outside(self):
        self.none(hits(LOADS, {f: t for f, t in TEXT.items() if f.endswith((".html", ".css", ".js", ".svg")) or f == "vault/result_page.py"}), "loads from another site")

    def test_frozen_files(self):
        rows = dict(reversed(x.split()) for x in TEXT["tests/FROZEN.txt"].splitlines() if re.match(r"[0-9a-f]{64}\s", x))
        self.assertLessEqual({"tests/TEST.md", "tests/years.py", "vault/vault.py"}, set(rows))
        for f, h in rows.items(): self.assertEqual(h, hashlib.sha256(data(f)).hexdigest(), f + " changed after it was frozen")

    def test_standard_library_only(self):
        ours = {os.path.basename(f)[:-3] for f in FILES if f.endswith(".py")} | {f.split("/")[0] for f in FILES if "/" in f}; bad = []
        for f, t in TEXT.items():
            if not f.endswith(".py"): continue
            for n in ast.walk(ast.parse(t)):
                mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and not n.level else []
                bad += [f"{f}: {m}" for m in mods if m.split(".")[0] not in sys.stdlib_module_names | ours]
        self.none(bad, "not in the standard library")

    def test_dead_bets_are_not_proven(self): self.none(said(DEAD), 'say "not proven"')
    def test_no_claim_of_cause(self): self.none(said(CAUSE), "a pattern that repeats is not a cause")

if __name__ == "__main__": unittest.main()
