// Fills "Now you" and "Let him peek". Server text only ever goes in through textContent.
(() => {
  const SECONDS = 6;
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  };
  const ask = async (path, body, seconds) => {
    const stop = new AbortController(), t = setTimeout(() => stop.abort(), seconds * 1000);
    try {
      const r = await fetch(path, body === undefined ? { signal: stop.signal } : {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: stop.signal });
      const j = await r.json();
      if (!r.ok) return { sorry: String(j.closed || j.refused || "The elf did not answer. Try again.") };
      return j;
    } catch { return { sorry: "The elf did not answer. Try again." }; }
    finally { clearTimeout(t); }
  };
  // aria-disabled keeps keyboard focus on the button while it waits.
  const lock = (btns, on) => btns.forEach(b => b.setAttribute("aria-disabled", String(on)));
  const locked = b => b.getAttribute("aria-disabled") === "true";

  const drawDoors = async (box, result) => {
    const wait = s => new Promise(done => setTimeout(done, s * 1000));
    try {
      if (!window.Doors || typeof window.Doors.show !== "function") return;
      await Promise.race([window.Doors.show(box, result, { seconds: SECONDS }), wait(SECONDS + 4)]);
    } catch { box.replaceChildren(); }      // the count below still tells the whole result
  };

  const truth = r => {
    if (r.planted && r.survived) return `We really did build this habit into ${r.person}'s year. The doors found it.`;
    if (r.planted) return `We really did build this habit into ${r.person}'s year. The doors missed it. That is why this says not proven, never false.`;
    if (r.survived) return `We built no such habit into ${r.person}'s year. This one got through by luck, which happens about 1 time in 100.`;
    return `We built no such habit into ${r.person}'s year. The doors did not fall for it.`;
  };

  function nowYou(root, state) {
    const h = el("h2", "", "Now you"); h.id = "now-you-title"; root.setAttribute("aria-labelledby", h.id);
    const intro = el("p", "v-lead", "Pick a habit. We invent a person and a year for them, then test it behind 24 doors.");
    const note = el("p", "v-note", "The person is invented. No sign-in, nothing kept.");
    const list = el("div", "v-choices"); list.setAttribute("role", "group"); list.setAttribute("aria-label", "Pick a habit to test");
    const out = el("div", "v-out"), said = el("div", "v-said"); said.setAttribute("aria-live", "polite");
    root.replaceChildren(h, intro, note, list, out, said);

    const choices = Array.isArray(state.choices) ? state.choices : [];
    if (!choices.length) { said.append(el("p", "", state.sorry || "The choices did not load. Refresh the page.")); return; }
    const btns = choices.map(c => {
      const b = el("button", "btn v-choice", c.text); b.type = "button";
      b.addEventListener("click", () => { if (!locked(b)) run(c, b); });
      return b;
    });
    list.append(...btns);

    async function run(c, b) {
      lock(btns, true); btns.forEach(x => x.classList.toggle("v-picked", x === b));
      out.replaceChildren(); said.replaceChildren(el("p", "v-note", "Inventing a person..."));
      const r = await ask("/api/now", { choice: c.id }, 20);
      if (r.sorry) { said.replaceChildren(el("p", "", r.sorry)); lock(btns, false); return; }
      const doors = el("div", "v-doors");
      out.append(el("p", "v-tag", "Invented person"), el("p", "v-belief", r.belief), doors);
      said.replaceChildren();
      const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
      out.scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
      await drawDoors(doors, r);
      const v = el("p", "v-verdict " + (r.survived ? "v-yes" : "v-no"), r.survived ? "PROVEN" : "NOT PROVEN");
      said.append(el("p", "v-count", `${r.yes} of ${r.doors.length} doors said yes. It needed ${r.needed}.`), v,
        el("p", "v-truth", truth(r)), el("p", "v-note", `Pick again for a new person. ${r.left} left today.`));
      lock(btns, false);
    }
  }

  function peek(root) {
    const h = el("h2", "", "Let him peek"); h.id = "peek-title"; root.setAttribute("aria-labelledby", h.id);
    const b = el("button", "btn", "Let him peek"); b.type = "button";
    const out = el("div", "v-said"); out.setAttribute("aria-live", "polite");
    root.replaceChildren(h, el("p", "v-lead", "Can the elf cheat? Press the button and he will really try to read a sealed week of invented Pip."), b, out);
    b.addEventListener("click", async () => {
      if (locked(b)) return;
      lock([b], true); out.replaceChildren(el("p", "v-note", "The elf is trying. A sleeping vault can take a few seconds to wake."));
      const r = await ask("/api/peek", {}, 60);
      lock([b], false);
      if (r.sorry) return out.replaceChildren(el("p", "", r.sorry));
      if (!r.live) return out.replaceChildren(el("p", "v-tag", "Not live here"), el("p", "", r.why));
      const items = (r.tries || []).map(t => {
        const d = el("div", "v-try");
        d.append(el("p", "", `He asked for ${t.asked}.`),
          el("p", "v-note", t.status == null ? "The computer hung up on him. Its exact words:" : `The answer came from ${t.from}: no (${t.status}). Its exact words:`), el("pre", "v-words", t.said));
        if (t.status == null && t.from === "nobody") d.children[1].textContent = "No answer came:";
        return d;
      });
      const last = r.leaked ? el("p", "v-fail", "FAILURE. The machine did not refuse. The lock is broken, and we are not showing what came back.")
        : r.held ? el("p", "v-truth", "REFUSED. The computer he runs on is not allowed in. He was not just told to behave.")
        : el("p", "v-truth", "He got nothing, but this was not a clean refusal from the computer. Do not count it as proof.");
      const ok = r.control ? [el("p", "v-note", `He can reach the vault: the ${r.control.open_weeks} weeks he may study came through fine. Only the 24 sealed ones are shut.`)] : [];
      out.replaceChildren(last, ...items, ...ok, el("p", "v-note", `${r.left} tries left today.`));
    });
  }

  const start = async () => {
    const n = document.getElementById("now-you"), p = document.getElementById("peek");
    if (p) peek(p);
    if (n) nowYou(n, await ask("/api/state", undefined, 20));
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
