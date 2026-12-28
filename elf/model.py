"""The open model, through the Fly.io gateway to Hugging Face. No key here, only a connector id.
It sees the elf's own summary of the OPEN weeks, and later the count from the vault. Never a record."""
import fcntl, json, os, re, time, urllib.error, urllib.request

# An open model that answers without a hidden thinking phase, so small token limits work.
# In December 2026 its dearest listed provider asked $1.15 per million tokens; we count $2, on purpose.
MODEL = os.environ.get("HF_MODEL", "google/gemma-4-31B-it:cheapest")
PRICE = float(os.environ.get("HF_PRICE", "2")) / 1e6
MAX_USD = float(os.environ.get("HF_MAX_USD", "1"))
DAY_USD = float(os.environ.get("HF_DAY_USD", "0.25"))      # a UTC day
MAX_CALLS = int(os.environ.get("HF_MAX_CALLS", "12"))     # a UTC day
FORM = {"habit", "outcome", "direction", "timing"}

class NotConnected(Exception): pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None
WEB = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)

def spend(folder, usd):
    """Counts the worst case BEFORE the call and never gives any back. A counter it cannot read means no call."""
    folder = os.environ.get("HF_SPEND") or folder         # one counter for every run, wherever its notes are
    os.makedirs(folder, exist_ok=True); p = os.path.join(folder, "spend.json"); day = time.strftime("%Y-%m-%d", time.gmtime())
    with open(p + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            with open(p) as f: c = json.load(f)
            c = dict(day=str(c["day"]), calls=int(c["calls"]), usd=float(c["usd"]), today=float(c.get("today", 0)))
            if not (c["calls"] >= 0 and c["usd"] >= 0 and c["today"] >= 0): raise ValueError
        except FileNotFoundError: c = dict(day=day, calls=0, usd=0.0, today=0.0)
        except (ValueError, KeyError, TypeError): raise NotConnected("the spend counter is unreadable, so no calls are made") from None
        if c["day"] != day: c.update(day=day, calls=0, today=0.0)
        if c["calls"] >= MAX_CALLS: raise NotConnected(f"today's {MAX_CALLS} model calls are used")
        if not c["usd"] + usd <= MAX_USD: raise NotConnected(f"the ${MAX_USD:g} limit for the model is reached")
        if not c["today"] + usd <= DAY_USD: raise NotConnected(f"today's ${DAY_USD:g} for the model is used")
        c.update(calls=c["calls"] + 1, today=round(c["today"] + usd, 6), usd=round(c["usd"] + usd, 6))
        with open(p + ".tmp", "w") as f: json.dump(c, f); f.flush(); os.fsync(f.fileno())
        os.replace(p + ".tmp", p)

def ask(folder, system, user, tokens):
    conn = os.environ.get("HF_CONN", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", conn): raise NotConnected("HF_CONN is not set")
    # HF_PATH follows Hugging Face's own router. The connector's page has the last word: see docs/SIGNINS.md.
    url = os.environ.get("GATEWAY", "http://sprite.internal/v1/gateway").rstrip("/") + f"/huggingface/{conn}" + os.environ.get("HF_PATH", "/v1/chat/completions")
    body = json.dumps(dict(model=MODEL, max_tokens=tokens, temperature=.7, stream=False,
                           messages=[dict(role="system", content=system), dict(role="user", content=user)])).encode()
    spend(folder, (len(body) + 200 + tokens) * PRICE)    # a token is at least one byte, so this is the most it can be
    try:
        with WEB.open(urllib.request.Request(url, body, {"Content-Type": "application/json"}), timeout=60) as r: raw = r.read(200000)
    except urllib.error.HTTPError as e:
        why = {401: "sign in again", 402: "no credits left on Hugging Face", 403: "the connector's policy says no", 404: "wrong path or model"}.get(e.code, "try later")
        e.close(); raise NotConnected(f"the model answered {e.code}: {why}") from None
    except Exception as e: raise NotConnected(f"no answer from the model ({type(e).__name__})") from None
    try: text = json.loads(raw)["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError, RecursionError): return ""
    return text if isinstance(text, str) else ""

def clean(line):
    """One short plain sentence, or None. No links, markup, code, long random strings or em dashes."""
    if not isinstance(line, str): return None
    line = line.strip()
    ok = 0 < len(line) <= 160 and re.fullmatch(r"[A-Za-z0-9 ,.'!?;:()-]+", line.replace("\u2019", "'"))
    if not ok or "--" in line or re.search(r"[^\s]{25,}|https?:|www\.|\w\.\w{2,}|\b(hf|sk|fo1|conn)[_-]", line, re.I): return None
    return line

VOICE = "You are a small knitted elf who tests what people believe about themselves. You are never impressed. Plain words, no em dashes."

def pick(folder, summary, habits, outcomes, taken):
    """-> (bet, sentence), or None if two answers in a row were not a valid new bet."""
    system = VOICE + (" Choose ONE bet you think will repeat in weeks nobody has seen. Answer with JSON only, exactly: "
        '{"bet": {"habit": "...", "outcome": "...", "direction": "more" or "less", "timing": "same day" or "next day"}, "line": "one short unimpressed sentence with no numbers"}')
    user = "Habits: %s\nOutcomes: %s\nOpen weeks, one row per possible bet (diff is days with the habit minus days without, z is its strength):\n%s" % (
        json.dumps(habits), json.dumps(outcomes), "\n".join(json.dumps(r) for r in summary))
    for _ in range(2):
        text = ask(folder, system, user, 160).strip()
        m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
        try: a = json.loads(m[1] if m else text)
        except (ValueError, RecursionError): continue
        if not isinstance(a, dict) or set(a) != {"bet", "line"}: continue
        b = a["bet"]
        if not isinstance(b, dict) or set(b) != FORM or not all(isinstance(x, str) for x in b.values()): continue
        if b["habit"] not in habits or b["outcome"] not in outcomes or b["direction"] not in ("more", "less") or b["timing"] not in ("same day", "next day"): continue
        if (b["habit"], b["outcome"], b["timing"]) in taken: continue
        line = clean(a["line"]); return b, None if line is None or re.search(r"\d", line) or re.search(rf"\b(?:proven|{CLAIMS}|{COUNTS}|{WIN})\b", line, re.I | re.X) else line
    return None

# Anything that claims more than the two verdicts, or counts in words, is thrown away.
CLAIMS = r"""prove|proof|proves|disprov\w*|unproven|false\w*|true|truth\w*|wrong|right|correct|myth|lie[sd]?|debunk\w*|refut\w*|caus\w*|because|
 makes?|made|keeps?|kept|helps?|helped|improv\w*|affects?|gives?|ruin\w*|boost\w*|drives?|drove|turns?|turned|cheat\w*|vault|leads?|due|confirm\w*|certain\w*|definite\w*|always|never|guarantee\w*|real|fact|facts|science|scientific\w*|significan\w*|sure|clearly|must|will|should"""
COUNTS = r"""zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|twenty\S*|half|dozen|all|none|no|every|each|most|
 few|many|blanks?|yes|empty|closed|shut|majority|minority|third|thirds|quarter\w*|percent|almost|nearly|barely|exactly"""
WIN, LOSE = r"pass\w*|surviv\w*|held|holds?|won|wins?|success\w*|enough", r"fail\w*|lost|loses?|short|miss\w*|not|didn't|doesn't"

def honest(line, r):
    """True only if every number is used rightly and the claim is exactly the verdict."""
    s = " ".join(line.lower().replace("\u2019", "'").split())
    said = re.findall(r"\bnot proven\b|\bproven\b", s)
    if said != ["proven" if r["survived"] else "not proven"]: return False
    for name in ("not proven", "proven", *(r["bet"][k].lower() for k in ("habit", "outcome"))):     # "after 3 PM" is a name, not a count
        s = re.sub(rf"\b{re.escape(name)}(?!\w)", " ", s)
    no, blank = r["doors"].count("NO"), r["doors"].count("BLANK")
    for n in (rf"{r['yes']} (?:out )?of 24(?: said yes| doors| weeks)?", rf"{r['yes']} yes", rf"{no} no", rf"{blank} blank",
              rf"{r['needed']} (?:were |was )?needed", rf"needed {r['needed']}", rf"needs {r['needed']}"):
        s = re.sub(rf"(?<![\w.,-]){n}(?![\w-]|[.,]\d)", " ", s)
    s = s.replace("not enough", " " if not r["survived"] else "not enough")
    bad = "|".join((CLAIMS, COUNTS, LOSE if r["survived"] else WIN))
    return not re.search(r"\d|%", s) and not re.search(rf"\b(?:{bad})\b", s, re.X)

def verdict_line(folder, belief, r):
    """One sentence about the real verdict, checked by code. Six tries, then None: nothing is written for it."""
    word = "PROVEN" if r["survived"] else "NOT PROVEN"
    system = VOICE + (f' The doors are open and the score is already on the page, so do not repeat it. Answer with exactly two short sentences. The first is "{word}." and nothing else. '
        "The second, 5 to 12 words, is a dry remark to the person about this exact habit or outcome, one that would fit no other bet. Be specific and a little funny. Tease, never insult. "
        "It is a remark, not a finding: never explain the result, never say what one thing does to another, and never call the belief true, false, right or wrong. "
        "Do not use the word proven in it, and no numbers or counting words such as one, all, every, no or none. Answer with the two sentences only.")
    for _ in range(6):
        line = clean(" ".join(ask(folder, system, f"The bet: {belief}\nThe verdict: {word}.", 60).split()).strip('"'))
        # The verdict stands alone, so it can never be pinned on something nobody tested.
        if line and line.startswith(word + ". ") and honest(line, r): return line
    return None
