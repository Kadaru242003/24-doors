"""One page, no scripts, no outside files. Holds verdicts only: no weeks, no dates of weeks, no records."""
from html import escape

CSS = """body{margin:0;background:#f7f0e1;color:#2b2622;font:17px/1.5 Georgia,serif}
main{max-width:640px;margin:auto;padding:28px 20px 40px}
.tag{display:inline-block;border:1px solid #2b2622;border-radius:3px;padding:1px 9px;font-size:14px}
h1{font-size:30px;line-height:1.2;margin:18px 0 6px}h2{font-size:18px;margin:28px 0 6px}p{margin:6px 0}
.small{font-size:15px;color:#5d5349}.v{font-size:34px;font-weight:bold;margin:16px 0 0}
ol.d{list-style:none;padding:0;margin:20px 0;display:grid;grid-template-columns:repeat(8,1fr);gap:6px}
.d li{height:58px;border-radius:5px 5px 2px 2px;display:flex;align-items:center;justify-content:center;font:bold 12px/1 sans-serif}
.YES{background:#2f5d43;color:#fff}.NO{background:#a4322b;color:#fff}.BLANK{border:1px dashed #5d5349;box-sizing:border-box;color:#5d5349}
table{border-collapse:collapse;width:100%;font-size:15px}td,th{text-align:left;padding:6px 8px 6px 0;border-top:1px solid #d8ccb4;vertical-align:top}
@media(max-width:460px){.d li{height:46px;font-size:10px}}@media print{body{background:#fff}.d li{print-color-adjust:exact;-webkit-print-color-adjust:exact}}"""

def words(b): return escape(f"{b['habit']}, then {b['direction']} {b['outcome']}" + (", the next day" if b["timing"] == "next day" else ", the same day"))
def verdict(b): return ("PROVEN" if b["survived"] else "NOT PROVEN") if "doors" in b else "No result: the test was cut short"
def when(b): return escape(b["locked"] or "time not noted")

def render(bets, invented):
    """bets: ledger entries, oldest first, each with `locked`. The last finished one is the front of the page."""
    b = [x for x in bets if "doors" in x][-1]; count = {k: b["doors"].count(k) for k in ("YES", "NO", "BLANK")}
    label = "Invented data. Pip is not a real person, and neither is Pip's year." if invented else "Records read from the owner's Box file."
    doors = "".join(f'<li class="{d}">{d}</li>' for d in b["doors"] if d in count)
    log = "".join(f"<tr><td>{words(x['bet'])}</td><td>{when(x)}</td><td>{str(x['yes']) + ' of 24' if 'doors' in x else ''}</td><td>{verdict(x)}</td></tr>" for x in reversed(bets))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>24 Doors: {verdict(b)}</title><style>{CSS}</style></head><body><main>
<span class="tag">{label}</span>
<h1>The bet: {words(b['bet'])}</h1>
<p class="small">Locked before any door opened: {when(b)}</p>
<p class="v">{verdict(b)}</p>
<p>{b['yes']} of 24 sealed weeks said yes. {b['needed']} needed.</p>
<ol class="d">{doors}</ol>
<p class="small">{count['YES']} yes, {count['NO']} no, {count['BLANK']} blank. A blank week could not answer, and it does not count as a yes. The doors are in random order.</p>
<h2>What this does and does not say</h2>
<p>PROVEN means the pattern repeats in weeks nobody had looked at. It does not mean that one thing causes the other.</p>
<p>NOT PROVEN does not mean false. A real pattern can miss the mark: in our own test, 372 of 500 planted patterns passed.</p>
<h2>Every bet so far</h2>
<table><tr><th>Bet</th><th>Locked</th><th>Yes</th><th>Verdict</th></tr>{log}</table>
<p class="small">Each set of 24 doors takes 5 bets, and each bet gets one try.</p>
</main></body></html>
"""
