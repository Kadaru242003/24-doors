"use strict";
(() => {
  // ---------- knitting ----------
  // A chart is a list of equal-length strings. Each character is one stitch.
  const WOOL = { r: "#c8102e", g: "#0a7d38", c: "#fff6df", y: "#ffd21f", p: "#ff5fa8", o: "#ff7a1a", k: "#2a1420", t: "#1fb5a8", d: "#7d0820" };
  const shade = (hex, f) => "#" + [1, 3, 5].map(i => Math.round(parseInt(hex.substr(i, 2), 16) * f).toString(16).padStart(2, "0")).join("");
  const NS = "http://www.w3.org/2000/svg";

  function knit(rows, { sw = 10, sh = 9, wrap = false, clear = "" } = {}) {
    const w = rows[0].length, h = rows.length, back = {}, legs = {}, shine = {};
    for (let y = wrap ? -1 : 0; y < h + (wrap ? 1 : 0); y++) for (let x = 0; x < w; x++) {
      const c = rows[(y + h) % h][x], X = x * sw, Y = y * sh;
      if (c === clear) continue;
      back[c] = (back[c] || "") + `M${X} ${Y}h${sw}v${sh}h-${sw}z`;
      legs[c] = (legs[c] || "") + `M${X + sw * .2} ${Y + 1}L${X + sw * .4} ${Y + sh}M${X + sw * .8} ${Y + 1}L${X + sw * .6} ${Y + sh}`;
      shine[c] = (shine[c] || "") + `M${X + sw * .14} ${Y + 1.5}l${sw * .12} ${sh * .55}M${X + sw * .74} ${Y + 1.5}l-${sw * .1} ${sh * .55}`;
    }
    const all = (o, f) => Object.keys(o).map(c => f(c, o[c])).join("");
    return `<svg xmlns="${NS}" width="${w * sw}" height="${h * sh}" viewBox="0 0 ${w * sw} ${h * sh}" preserveAspectRatio="none">` +
      all(back, (c, d) => `<path fill="${shade(WOOL[c], .58)}" d="${d}"/>`) +
      `<g fill="none" stroke-linecap="round" stroke-width="${sw * .37}">` + all(legs, (c, d) => `<path stroke="${WOOL[c]}" d="${d}"/>`) + "</g>" +
      `<g fill="none" stroke="#fff" stroke-opacity=".3" stroke-linecap="round" stroke-width="${sw * .09}">` + all(shine, (c, d) => `<path d="${d}"/>`) + "</g></svg>";
  }
  const url = svg => `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;

  // Fair-isle bands, 24 stitches wide.
  const wide = s => s.repeat(24 / s.length);
  const plain = (c, n) => Array(n).fill(wide(c));
  const JUMPER = [
    ...plain("r", 2), ...["rrcrrrrr", "rcccrrrr", "rrcrrrgr"].map(wide), ...plain("r", 1),
    ...["gp", "pg"].map(wide), ...plain("y", 1),
    ...["ggggcggggggg", "gcggcggcgggg", "ggcgcgcggggp", "gggcccgggppp", "gcccccccgggp", "gggcccgggppp", "ggcgcgcggggp", "gcggcggcgggg", "ggggcggggggg"].map(wide),
    ...plain("y", 1), ...["pg", "gp"].map(wide), ...plain("r", 2),
    ...["roooorrr", "orrrrorr", "rryyrrro", "rrrrrroo"].map(wide), ...plain("r", 1),
    ...["ccck", "ckcc"].map(wide), ...plain("t", 1),
    ...["prrrrr", "pprrrp", "ppprpp", "pppppp"].map(wide), ...plain("t", 1), ...["ckcc", "ccck"].map(wide),
  ];
  const PAGE = ["gggggggg", "gcgggggg", "gggggggg", "gggggggg", "gggggrgg", "ggggrrrg", "gggggrgg", "gggggggg"].map(wide);

  // ---------- 24 doors: 11 stitches by 14, a picture and a knitted number ----------
  const DIGIT = { 0: "###|#.#|#.#|#.#|###", 1: ".#.|##.|.#.|.#.|###", 2: "###|..#|###|#..|###", 3: "###|..#|.##|..#|###", 4: "#.#|#.#|###|..#|..#", 5: "###|#..|###|..#|###", 6: "###|#..|###|#.#|###", 7: "###|..#|..#|.#.|.#.", 8: "###|#.#|###|#.#|###", 9: "###|#.#|###|..#|###" };
  const PICS = [
    "....A....|...AAA...|..AABAA..|...AAA...|..ABAAA..|.AAAAABA.|....B....",           // tree
    "....A....|.A..A..A.|..A.A.A..|AAAABAAAA|..A.A.A..|.A..A..A.|....A....",           // snowflake
    ".........|.AA...AA.|AABA.AAAA|AAAAAAAAA|.AAAAAAA.|...AAA...|....A....",           // heart
    "...AAAA..|...BBBB..|...AAAA..|...BBBB..|.AAAAAA..|AAAAAAA..|.AAAAA...",           // sock
    "....B....|...BBB...|..AAAAA..|.ABABABA.|.AAAAAAA.|.ABABABA.|..AAAAA..",           // bauble
    "...AABB..|..BB..AA.|..A....B.|.......A.|.......B.|.......A.|.......B.",           // stick
    "....A....|....A....|.AAAAAAA.|..AABAA..|...AAA...|..AA.AA..|..A...A..",           // star
    ".AA...AA.|...A.A...|BBBBABBBB|BBBBABBBB|AAAAAAAAA|BBBBABBBB|BBBBABBBB",           // parcel
  ];
  const WOOLS = ["gyrc", "rcgy", "pgrc", "ykcg", "tryk", "orgc", "cgpr", "dypc"]; // ground, picture, second, number patch
  const rand = (i, a, b) => { const v = Math.sin(i * 91.7 + a * 13.1) * 9973; return a + (v - Math.floor(v)) * (b - a); };

  function doorFace(i) {
    const [bg, A, B, patch] = WOOLS[(i * 3 + (i / 8 | 0)) % 8], ink = "yct".includes(patch) || patch === "p" ? "k" : "c";
    const rows = PICS[(i + (i / 8 | 0) * 3) % 8].split("|").map(r => bg + r.replace(/\./g, bg).replace(/[AB]/g, m => m === "A" ? A : B) + bg);
    const n = String(i + 1).split("").map(d => DIGIT[d].split("|"));
    const num = [0, 1, 2, 3, 4].map(y => n.map(d => d[y]).join("."));
    const blank = patch.repeat(11), mid = num.map(r => { const l = (11 - r.length) >> 1; return patch.repeat(l) + r.replace(/\./g, patch).replace(/#/g, ink) + patch.repeat(11 - l - r.length); });
    return url(knit([...rows, blank, ...mid, blank], { sw: 10, sh: 10 }));
  }

  // ---------- small helpers. Data only ever goes in as text. ----------
  const h = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k != null)); return e; };
  const SHAPE = {
    YES: '<circle cx="12" cy="12" r="11" fill="#0a7d38"/><path d="M6 12.5l4.3 4.3L18 8" fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>',
    NO: '<path d="M12 0l12 12-12 12L0 12z" fill="#c8102e"/><path d="M8 8l8 8M16 8l-8 8" stroke="#fff" stroke-width="3.6" stroke-linecap="round"/>',
    BLANK: '<rect x="2" y="2" width="20" height="20" rx="3" fill="none" stroke="#3f3038" stroke-width="3" stroke-dasharray="4 3.2"/>',
  };
  const word = v => SHAPE[v] ? v : "BLANK";
  const shape = v => { const s = document.createElementNS(NS, "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true"); s.innerHTML = SHAPE[word(v)]; return s; };
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- window.Doors ----------
  const running = new WeakMap();

  function draw(el, total = 24) {
    const ol = h("ol", { className: "doors" });
    ol.setAttribute("role", "list");
    for (let i = 0; i < total; i++) {
      const leaf = h("span", { className: "leaf" }), li = h("li", { className: "door" },
        h("span", { className: "sr", textContent: `Door ${i + 1}: closed` }), h("span", { className: "hole" }), leaf);
      li.lastChild.setAttribute("aria-hidden", "true"); li.children[1].setAttribute("aria-hidden", "true");
      leaf.style.backgroundImage = doorFace(i % 24);
      li.style.setProperty("--tilt", rand(i, -2.6, 2.6).toFixed(2) + "deg");
      li.style.setProperty("--wonk", [1, 2, 3, 4].map(k => (5 + rand(i * 7 + k, 0, 9)).toFixed(1) + "px").join(" "));
      ol.append(li);
    }
    el.replaceChildren(ol);
    return ol;
  }

  // Draws closed doors in el, opens them over `seconds`, and resolves with the result.
  // The promise also has skip(), which opens the rest at once. each(opened, yes, answer) runs per door.
  function show(el, result, { seconds = 15, each } = {}) {
    running.get(el)?.();
    const doors = result.doors.map(word), ol = draw(el, doors.length);
    if (still()) seconds = 0;
    let i = 0, yes = 0, timer, finish;
    const promise = new Promise(r => { finish = r; });
    const one = () => {
      const li = ol.children[i], v = doors[i], hole = li.children[1];
      li.classList.add("open"); hole.classList.add("is-" + v.toLowerCase());
      hole.append(shape(v), h("b", { textContent: v }));
      li.firstChild.textContent = `Door ${i + 1}: ${v}`;
      i++; if (v === "YES") yes++;
      each?.(i, yes, v);
    };
    const skip = () => { clearTimeout(timer); while (i < doors.length) one(); running.delete(el); finish(result); };
    promise.skip = skip;
    running.set(el, () => { clearTimeout(timer); finish(result); });
    if (!(seconds > 0)) { skip(); return promise; }
    ol.classList.add("moving");
    // The last four doors take twice as long as the others.
    const weight = k => k >= doors.length - 4 ? 2 : 1, sum = doors.reduce((s, _, k) => s + weight(k), 0);
    const next = () => {
      timer = setTimeout(() => { one(); if (i < doors.length) next(); else timer = setTimeout(skip, 500); }, seconds * 1000 * weight(i) / sum);
    };
    next();
    return promise;
  }
  window.Doors = { show, draw };

  // ---------- the page ----------
  const $ = id => document.getElementById(id);
  const root = document.documentElement.style;
  root.setProperty("--knit-jumper", url(knit(JUMPER, { sw: 11, sh: 9, wrap: true })));
  root.setProperty("--knit-page", url(knit(PAGE, { sw: 14, sh: 12, wrap: true })));

  const LETTER = { 2: "####.|...##|...##|.###.|##...|##...|#####", 4: "##.##|##.##|##.##|#####|...##|...##|...##", D: "####.|##.##|##.##|##.##|##.##|##.##|####.", O: ".###.|##.##|##.##|##.##|##.##|##.##|.###.", R: "####.|##.##|##.##|####.|##.##|##.##|##.##", S: ".####|##...|##...|.###.|...##|...##|####." };
  function title() {
    const ls = [..."24 DOORS"], rows = [0, 1, 2, 3, 4, 5, 6].map(y => "k" + ls.map((c, i) => c === " " ? "kk" : LETTER[c].split("|")[y].replace(/#/g, "ycp"[i % 3]).replace(/\./g, "k")).join("k") + "k");
    const edge = "k".repeat(rows[0].length);
    $("title").innerHTML = knit([edge, ...rows, edge], { sw: 10, sh: 11 });
    $("title").firstChild.setAttribute("aria-hidden", "true");
  }
  function fluff(one, two, size) {
    let d = "", e = "";
    for (let i = 0; i < 90; i++) { const a = i * 2.4, r = size + (i * 7 % 6), p = `M0 0L${(Math.cos(a) * r).toFixed(1)} ${(Math.sin(a) * r).toFixed(1)}`; if (i % 3) d += p; else e += p; }
    return `<path d="${d}" stroke="${one}" stroke-width="2.4"/><path d="${e}" stroke="${two}" stroke-width="2.4"/>`;
  }
  root.setProperty("--pom", url(`<svg xmlns="${NS}" viewBox="0 0 68 34">` + [["#c8102e", "#ff5fa8", 17], ["#ffd21f", "#ff7a1a", 51]].map(([a, b, x]) => `<g transform="translate(${x} 17)">${fluff(a, b, 11)}</g>`).join("") + "</svg>"));
  title(); document.querySelectorAll(".bobble").forEach(g => { g.innerHTML = fluff("#c8102e", "#ff5fa8", 9); });
  draw($("doors"));

  const off = s => !s || s === "not connected";
  const verdict = b => b.survived ? "PROVEN" : "NOT PROVEN";
  const when = s => { const d = new Date(s); return isNaN(d) ? "" : d.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZone: "America/New_York" }) + " New York time"; };

  const said = (line, who) => h("figure", { className: "said" }, h("blockquote", { className: "line", textContent: line }), h("figcaption", { textContent: who }));

  function hero(s) {
    const b = s.bets.find(x => x.id === s.headline) || s.bets[s.bets.length - 1];
    if (!b) { $("belief").textContent = "No bet yet."; return; }
    const total = b.doors.length, act = $("act"), btn = $("open"), count = $("count"), out = $("verdict");
    $("who").textContent = b.by === "person" ? `${s.person} believes:` : `The elf bets, about ${s.person}:`;
    $("belief").textContent = b.belief;
    $("rule").textContent = `Each door hides one week of ${s.person}'s records, on a computer the elf is locked out of. YES means that week's records agree. `;
    $("rule").append(h("strong", { textContent: `${b.needed} of ${total} must say YES. No second try.` }));
    if (!s.real) { $("invented").textContent = `Demo: ${s.person} is invented`; $("invented").title = s.invented_note || ""; $("invented").hidden = false; }
    draw($("doors"), total);
    let run = null;
    const go = async seconds => {
      act.dataset.now = "opening"; $("hero").className = "hero opening";
      out.replaceChildren(); count.hidden = false; btn.textContent = "Skip to the end";
      const tell = (n, yes) => count.replaceChildren(h("b", { textContent: `${yes} YES` }), `Door ${n} of ${total}`);
      tell(0, 0);
      run = Doors.show($("doors"), b, { seconds, each: tell });
      await run; run = null;
      act.dataset.now = "done"; $("hero").className = "hero done";
      count.hidden = true; btn.textContent = "Watch again"; log(s, true);
      out.replaceChildren(
        h("p", { className: "stamp" + (b.survived ? " yes" : ""), textContent: verdict(b) }),
        h("p", { className: "score", textContent: `${b.yes} of ${total}. ${b.by === "person" ? s.person : "The elf"} needed ${b.needed}.` }),
        h("p", { className: "rest", textContent: `${b.no} said NO. ${b.blank} ${b.blank === 1 ? "was" : "were"} BLANK: too little to compare.` }));
      if (b.line) out.append(said(b.line, "The elf, in its own words. Written by an AI model."));
    };
    btn.disabled = false;
    btn.onclick = () => {
      if (run) return run.skip();
      go(15);
      act.scrollIntoView({ block: "nearest", behavior: still() ? "auto" : "smooth" }); // short screens
    };
    if (new URLSearchParams(location.search).has("done")) go(0);
  }

  const cell = v => h("span", { className: "cell is-" + word(v).toLowerCase() }, shape(v));

  // Until the doors have been opened on this page, the log keeps quiet about that bet.
  function log(s, opened) {
    const top = s.bets.find(x => x.id === s.headline) || s.bets[s.bets.length - 1];
    const n = s.bets_left;
    $("left").textContent = n > 0 ? `${n} ${n === 1 ? "bet" : "bets"} left on these doors.` : "All five bets on these 24 doors are used. The elf has to wait for new weeks.";
    $("key").replaceChildren(...[["YES", "the week agrees"], ["NO", "the week disagrees"], ["BLANK", "too little to compare"]].map(([v, t]) => h("span", {}, cell(v), `${v}: ${t}`)));
    $("bets").replaceChildren(...[...s.bets].reverse().map(b => {
      const hush = b === top && !opened;
      const strip = h("div", { className: "strip" }, ...b.doors.map(cell));
      strip.setAttribute("role", "img");
      strip.setAttribute("aria-label", "Doors in order: " + b.doors.map(word).join(", "));
      const how = b.picker === "person" ? `Picked by ${s.person}.`
        : b.picker === "plain code" ? "Picked by simple code" + (off(s.slots?.model) ? ". The AI model is not connected yet." : ".")
        : `Picked by ${b.picker.replace(/^model: */, "a model, ")}.`;
      const t = when(b.locked_at);
      return h("li", {},
        h("p", { className: "who", textContent: b.by === "person" ? `Bet ${b.id}: ${s.person}'s own` : `Bet ${b.id}: the elf's, about ${s.person}` }),
        h("h3", { textContent: b.belief }),
        h("p", { className: "how", textContent: how + (t ? ` Locked ${t}.` : "") }),
        hush ? h("p", { className: "tally", textContent: "Open the doors to see how it went." }) : h("p", { className: "tally" }, h("em", { className: b.survived ? "yes" : "", textContent: verdict(b) }), `${b.yes} YES, ${b.no} NO, ${b.blank} BLANK. Needed ${b.needed}.`),
        b.before ? said(b.before, "The elf guessing, before the doors opened") : null,
        hush ? null : strip,
        b.line && !hush ? said(b.line, "The elf, after") : null);
    }));
  }

  // What the Sprites did by themselves. Always about Pip, whoever is at the top of the page.
  function night(b) {
    if (!b) return;
    const last = Date.now() - new Date(b.locked_at) < 30 * 3600e3, day = new Date(b.locked_at).toLocaleDateString("en-US", { month: "long", day: "numeric", timeZone: "America/New_York" });
    $("night").replaceChildren(
      h("h2", { textContent: `${last ? "Last night" : "The night of " + day}, while nobody was watching` }),
      h("p", { className: "tag", textContent: "Demo: Pip is invented" }),
      h("p", { textContent: "The computers woke up, drew 24 weeks of Pip's year again, and the elf made a bet of his own:" }),
      h("h3", { textContent: b.belief }),
      h("p", { className: "tally" }, h("em", { className: b.survived ? "yes" : "", textContent: verdict(b) }), `${b.yes} of 24. Needed ${b.needed}.`),
      b.line ? said(b.line, "The elf, in its own words. Written by an AI model.") : "");
    $("night").hidden = false;
  }

  function wrong(t) {
    if (!t) return;
    const bar = (n, of, mark, label) => {
      const i = h("i"), u = h("u", { className: mark / of < .2 ? "near" : "" }, h("span", { textContent: label }));
      i.style.width = 100 * n / of + "%"; u.style.left = 100 * mark / of + "%";
      const b = h("div", { className: "bar" }, i, u); b.setAttribute("aria-hidden", "true"); return b;
    };
    $("plain").textContent = `He is hard to fool, but he misses things. We tested the rule on ${t.planted + t.none} made-up years. About ${Math.round(4 * (t.planted - t.planted_survived) / t.planted)} in 4 real habits got NOT PROVEN.`;
    const kept = t.planted_survived >= t.planted_mark, clean = t.false_survived <= t.false_mark;
    $("test").replaceChildren(
      h("div", { className: "trial" },
        h("h3", { textContent: `${t.planted} invented years with a real habit planted` }),
        bar(t.planted_survived, t.planted, t.planted_mark, `mark: ${t.planted_mark}`),
        h("p", { textContent: `${t.planted_survived} got PROVEN. ${t.planted - t.planted_survived} were missed.` }),
        h("p", { className: "mark", textContent: kept ? `We wanted ${t.planted_mark}. It passed.` : `We wanted ${t.planted_mark}. It FAILED that mark, and we did not make the test easier to fix it.` })),
      h("div", { className: "trial" },
        h("h3", { textContent: `${t.none} invented years with nothing planted` }),
        bar(t.false_survived, t.none, t.false_mark, `mark: at most ${t.false_mark}`),
        h("p", { textContent: `${t.false_survived} of ${t.none} got PROVEN by luck, with one bet a year.` }),
        h("p", { className: "mark", textContent: clean ? `At most ${t.false_mark} were allowed. It passed.` : `At most ${t.false_mark} were allowed. It FAILED.` }),
        h("p", { textContent: `With five bets a year, ${t.any_of_5} of ${t.none} years had a lucky PROVEN. We set no mark for that.` })));
  }

  // A sleeping Sprite needs a few seconds. Keep asking for up to a minute before giving up.
  const until = Date.now() + 45000;
  const load = async () => {
    try {
      const r = await fetch("/api/state", { signal: AbortSignal.timeout(15000) });
      if (!r.ok) throw new Error(r.status);
      return await r.json();
    } catch (e) {
      if (Date.now() > until) throw e;
      $("rule").textContent = "He is asleep. This can take a few seconds.";
      await new Promise(done => setTimeout(done, 3000));
      return load();
    }
  };
  load().then(s => {
    hero(s); log(s); wrong(s.test); night(s.night);
    document.querySelector(".voice").hidden = off(s.slots?.voice);
    $("hear-why").textContent = off(s.slots?.voice) ? "The voice is not connected yet." : `Voice: ${s.slots.voice}.`;
  }).catch(e => {
    console.error(e);
    $("belief").textContent = "The elf is not answering.";
    $("rule").textContent = "Reload the page in a minute.";
  });
})();
