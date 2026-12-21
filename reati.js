/* «Reato per reato» (reati/): la ricerca dei reati e la scheda di un reato, accanto a vc.js (testata, ricerca dei comuni,
   piè di pagina). Legge data/reati/index.json e data/reati/<id>.json (scripts/build_reati.py), più data/vc.json per
   l'indice e data/italia.topo.json per la carta. Classi e id cominciano per rt-. Le pagine in en/reati/ hanno <html lang="en">:
   lì le frasi sono quelle inglesi (ln(it, en)), i numeri all'inglese e le parole dei dati vengono dal blocco "en" del JSON. */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const DATA = new URL("data/", document.currentScript.src).href;
  // i JSON della sezione con la stessa ?v= di questo file: una versione nuova dello script non legge dati vecchi dalla cache
  const QV = "?v=" + (new URL(document.currentScript.src).searchParams.get("v") || "0");
  const EN = /^en\b/i.test(document.documentElement.lang);
  const ln = (it, en) => (EN ? en : it);
  const LOCALE = EN ? "en-GB" : "it-IT";
  const nf0 = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0, useGrouping: "always" });
  const nf1 = new Intl.NumberFormat(LOCALE, { minimumFractionDigits: 1, maximumFractionDigits: 1, useGrouping: "always" });
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const pct = (v, d = 0) => (d ? nf1 : nf0).format(v) + "%";
  const chg = (a, b) => (a && b != null ? (100 * (b - a)) / a : null);
  // «il 30%» ma «l’8%», «l’11%», «l’1%»: l'articolo davanti a un numero letto con la vocale
  const il = (t) => (/^(8|11?(?=[,%]|$))/.test(t) ? "l’" : "il ") + t;
  const sgn = (v) => (Math.round(Math.abs(v)) === 0 ? "" : v > 0 ? "+" : "−") + nf0.format(Math.abs(v)) + "%";
  // 1st, 2nd, 3rd, 11th: la posizione in classifica nelle frasi inglesi
  const ord = (n) => n + ((n % 100 >= 11 && n % 100 <= 13) ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th"));
  const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

  // ------------------------------------------------------------------ tooltip (lo stesso aspetto di quello di vc.js)
  const tip = $("#rt-tip");
  function showTip(html, ev) {
    tip.innerHTML = html;
    tip.classList.add("on");
    const pad = 14, r = tip.getBoundingClientRect();
    let x = ev.clientX + pad, y = ev.clientY + pad;
    if (x + r.width > innerWidth - 8) x = ev.clientX - r.width - pad;
    if (y + r.height > innerHeight - 8) y = ev.clientY - r.height - pad;
    tip.style.left = Math.max(8, x) + "px";
    tip.style.top = Math.max(8, y) + "px";
  }
  const hideTip = () => tip.classList.remove("on");
  const tipBig = (name, v, unit, extra) => `<span class="tt-n">${esc(name)}</span><span class="tt-v">${v}</span>${unit ? `<span class="tt-u">${esc(unit)}</span>` : ""}${extra ? `<span class="tt-x">${extra}</span>` : ""}`;

  // ------------------------------------------------------------------ la ricerca dei reati
  let INDEX = null;
  const loadIndex = () => (INDEX ||= fetch(DATA + "reati/index.json" + QV).then((r) => r.json()));

  const lista = (a) => (a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + ln(" e ", " and ") + a[a.length - 1]);
  const STOP = new Set(["di", "del", "della", "dei", "delle", "da", "in", "a", "al", "alla", "con", "per", "su", "il", "la", "lo", "le", "i", "gli", "un", "una", "e",
    "of", "the", "an", "on", "for", "from", "to", "and", "with", "by", "at"]);
  // un reato dell'indice nella lingua della pagina; in inglese si cercano anche le parole italiane
  const lab = (r) => (EN ? r.en.label : r.label), grp = (r) => (EN ? r.en.group : r.group);
  const tag = (r) => (!r.dentro ? null : EN ? `On the ${r.en.dentro} page` : `Nella scheda ${r.dentro.toLowerCase()}`);
  function searchBox(root) {
    const input = $("input", root), list = $("ul", root);
    let opts = [], cur = -1;
    const go = (o) => { if (o && o.id) location.href = new URL(`${o.id}.html`, location.href.replace(/[^/]*$/, "")).href; };
    const render = () => {
      const q = norm(input.value);
      if (!q) { list.hidden = true; input.setAttribute("aria-expanded", "false"); return; }
      loadIndex().then((idx) => {
        // parole vuote via; «rapina» trova «rapine» e «truffe» trova «truffa» (si toglie l'ultima lettera)
        const all = q.split(" "), kept = all.filter((w) => !STOP.has(w)), words = (kept.length ? kept : all).map((w) => (w.length >= 5 ? w.slice(0, -1) : w));
        opts = idx.reati.map((r) => {
          const cerca = EN ? [...r.en.cerca, ...r.cerca] : r.cerca;
          const hay = norm([lab(r), grp(r), ...cerca].join(" "));
          const ok = words.every((w) => hay.includes(w));
          const starts = norm(lab(r)).startsWith(q) || cerca.some((c) => norm(c).startsWith(q));
          return ok ? { r, s: (r.id ? 0 : 2) + (starts ? 0 : 1) } : null;
        }).filter(Boolean).sort((a, b) => a.s - b.s).map((x) => x.r).slice(0, 8);
        cur = opts.findIndex((o) => o.id);
        list.innerHTML = opts.length
          ? opts.map((o, i) => `<li role="option" id="rt-opt-${i}" ${o.id ? "" : 'aria-disabled="true"'} aria-selected="${i === cur}"><span class="o-name">${esc(lab(o))}</span><span class="o-meta">${esc(grp(o))}</span><span class="o-tag ${o.id ? "rt-ready" : ""}">${esc(tag(o) || (o.id ? ln("Apri la scheda", "Open the page") : ln("In arrivo", "Coming soon")))}</span></li>`).join("")
          : `<li class="o-none">${ln("Nessun reato con questo nome. Prova «furto», «truffa», «droga».", "No crime with this name. Try «theft», «fraud», «drugs».")}</li>`;
        list.hidden = false;
        input.setAttribute("aria-expanded", "true");
        if (cur >= 0) input.setAttribute("aria-activedescendant", `rt-opt-${cur}`); else input.removeAttribute("aria-activedescendant");
        list.querySelectorAll("li[role=option]").forEach((li, i) => li.addEventListener("mousedown", (e) => { e.preventDefault(); go(opts[i]); }));
      });
    };
    const move = (d) => {
      if (!opts.length) return;
      for (let k = 1; k <= opts.length; k++) {
        const j = (cur + d * k + opts.length * 4) % opts.length;
        if (opts[j].id) { cur = j; break; }
      }
      list.querySelectorAll("li[role=option]").forEach((li, i) => li.setAttribute("aria-selected", i === cur));
      input.setAttribute("aria-activedescendant", `rt-opt-${cur}`);
    };
    input.addEventListener("input", render);
    input.addEventListener("focus", render);
    input.addEventListener("blur", () => setTimeout(() => { list.hidden = true; input.setAttribute("aria-expanded", "false"); }, 120));
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { e.preventDefault(); move(1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
      else if (e.key === "Enter") { e.preventDefault(); go(opts[cur]); }
      else if (e.key === "Escape") { input.value = ""; render(); }
    });
  }
  document.querySelectorAll(".rt-search").forEach(searchBox);

  // ------------------------------------------------------------------ mattoni dei grafici

  function svgFor(el, h, label) {
    const w = Math.max(240, el.clientWidth);
    const svg = d3.select(el).selectAll("svg").data([0]).join("svg").attr("viewBox", `0 0 ${w} ${h}`).attr("width", w).attr("height", h)
      .attr("role", "img").attr("aria-label", label || "");
    svg.selectAll("*").remove();
    return { svg, w, h };
  }
  function axes(svg, x, y, m, w, h, o = {}) {
    const ya = svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`)
      .call(d3.axisLeft(y).ticks(o.yTicks || 4).tickSize(-(w - m.l - m.r)).tickFormat(o.yFmt || ((v) => nf0.format(v))));
    ya.select(".domain").remove();
    ya.selectAll(".tick line").style("stroke", "var(--grid)");
    if (x) {
      const xa = svg.append("g").attr("class", "axis").attr("transform", `translate(0,${h - m.b})`)
        .call(d3.axisBottom(x).tickValues(o.xTicks).tickFormat(o.xFmt || d3.format("d")).tickSize(4));
      xa.select(".domain").style("stroke", "var(--rule)");
    }
  }
  const yearTicks = (a, b, w) => (w < 420 ? [a, Math.round((a + b) / 2), b] : [a, ...d3.range(Math.ceil((a + 3) / 5) * 5, b - 2, 5), b]);
  function covid(svg, x, m, h, yrs) {
    if (!yrs.includes(2020) || !yrs.includes(2021)) return;
    const step = x(2021) - x(2020);
    svg.append("rect").attr("x", x(2020) - step / 2).attr("width", step * 2).attr("y", m.t).attr("height", h - m.t - m.b).style("fill", "var(--covid)");
    svg.append("text").attr("class", "lbl").attr("x", x(2020.5)).attr("y", m.t + 10).attr("text-anchor", "middle").text("Covid");
  }

  // Una serie nel tempo: linea di 2px con l'area sfumata, i punti segnati (o.marks) e il crosshair.
  function lineChart(el, o) {
    const yrs = o.years;
    const { svg, w, h } = svgFor(el, o.height || (el.clientWidth < 480 ? 220 : 270), o.label);
    const m = { t: 18, r: 16, b: 24, l: o.ml || 50 };
    const vals = o.values.filter((v) => v != null);
    const x = d3.scaleLinear([yrs[0], yrs[yrs.length - 1]], [m.l, w - m.r]);
    const y = d3.scaleLinear([0, o.yMax || d3.max(vals) * 1.12], [h - m.b, m.t]).nice(4);
    if (o.covid !== false) covid(svg, x, m, h, yrs);
    axes(svg, x, y, m, w, h, { xTicks: o.xTicks || yearTicks(yrs[0], yrs[yrs.length - 1], w), yFmt: o.yFmt });
    const pts = yrs.map((yr, i) => [yr, o.values[i]]).filter((d) => d[1] != null);
    const color = o.color || "var(--ink)";
    const gid = "rtg-" + (el.id || Math.random().toString(36).slice(2));
    const grad = svg.append("defs").append("linearGradient").attr("id", gid).attr("gradientUnits", "userSpaceOnUse").attr("x1", 0).attr("x2", 0)
      .attr("y1", d3.min(pts, (d) => y(d[1]))).attr("y2", y(0));
    grad.append("stop").attr("offset", 0).style("stop-color", color).style("stop-opacity", 0.16);
    grad.append("stop").attr("offset", 1).style("stop-color", color).style("stop-opacity", 0.02);
    svg.append("path").attr("d", d3.area().x((d) => x(d[0])).y0(y(0)).y1((d) => y(d[1]))(pts)).style("fill", `url(#${gid})`);
    if (o.ref) {
      svg.append("path").attr("d", d3.line().defined((d) => d != null).x((_, i) => x(yrs[i])).y((d) => y(d))(o.ref.values))
        .style("fill", "none").style("stroke", "var(--muted)").style("stroke-width", 1.5).style("stroke-dasharray", "6 4");
    }
    svg.append("path").attr("d", d3.line().x((d) => x(d[0])).y((d) => y(d[1]))(pts)).style("fill", "none").style("stroke", color)
      .style("stroke-width", 2).style("stroke-linejoin", "round").style("stroke-linecap", "round");
    (o.marks || []).forEach((mk) => {
      const i = yrs.indexOf(mk.year), v = o.values[i];
      if (v == null) return;
      svg.append("circle").attr("cx", x(mk.year)).attr("cy", y(v)).attr("r", 4).style("fill", color).style("stroke", "var(--surface)").style("stroke-width", 2);
      const anchor = mk.anchor || (i === 0 ? "start" : i === yrs.length - 1 ? "end" : "middle");
      svg.append("text").attr("class", (mk.strong ? "lbl-strong" : "lbl") + " halo").attr("x", x(mk.year) + (mk.dx || 0)).attr("y", y(v) + (mk.dy ?? -10))
        .attr("text-anchor", anchor).text(mk.text);
    });
    const guide = svg.append("line").attr("y1", m.t).attr("y2", h - m.b).style("stroke", "var(--rule)").style("display", "none");
    const dot = svg.append("circle").attr("r", 4.5).style("fill", color).style("stroke", "var(--surface)").style("stroke-width", 2).style("display", "none");
    svg.append("rect").attr("x", m.l - 6).attr("y", 0).attr("width", w - m.l - m.r + 12).attr("height", h).style("fill", "transparent")
      .on("pointermove", (ev) => {
        const yr = Math.round(x.invert(d3.pointer(ev)[0])), i = yrs.indexOf(yr);
        if (i < 0 || o.values[i] == null) { guide.style("display", "none"); dot.style("display", "none"); hideTip(); return; }
        guide.style("display", null).attr("x1", x(yr)).attr("x2", x(yr));
        dot.style("display", null).attr("cx", x(yr)).attr("cy", y(o.values[i]));
        showTip(o.tip(i), ev);
      })
      .on("pointerleave", () => { guide.style("display", "none"); dot.style("display", "none"); hideTip(); });
  }

  // Colonne su anni o classi: una serie (o.values) o due impilate (o.stack = [{values, color, name}], dal basso).
  function columns(el, o) {
    const { svg, w, h } = svgFor(el, o.height || 220, o.label);
    const m = { t: 20, r: 6, b: o.mb || 24, l: o.ml || 44 };
    const cats = o.cats;
    const stack = o.stack || [{ values: o.values, color: o.color || "var(--ink)", name: o.name }];
    const tot = cats.map((_, i) => stack.reduce((s, sr) => s + (sr.values[i] || 0), 0));
    const x = d3.scaleBand(cats, [m.l, w - m.r]).paddingInner(0.18).paddingOuter(0.05);
    // etichette ruotate solo se non ci stanno dritte; i gruppi («mesi», «anni») sotto le etichette
    const rot = o.rotate && x.bandwidth() < 36;
    if (rot) m.b = 38;
    if (o.groups) m.b += 22;
    const y = d3.scaleLinear([0, d3.max(tot) * 1.12], [h - m.b, m.t]).nice(4);
    axes(svg, null, y, m, w, h, { yFmt: o.yFmt });
    const bw = Math.min(24, x.bandwidth()), off = (x.bandwidth() - bw) / 2;
    const r = 4;
    // una serie «hatch» (tratteggio a 45°) per un totale che non si può dividere
    let hatchId = null;
    if (stack.some((s) => s.hatch)) {
      hatchId = "rt-h" + Math.random().toString(36).slice(2, 8);
      svg.append("defs").append("pattern").attr("id", hatchId).attr("patternUnits", "userSpaceOnUse").attr("width", 5).attr("height", 5).attr("patternTransform", "rotate(45)")
        .append("rect").attr("width", 2).attr("height", 5).style("fill", "var(--mid)");
    }
    cats.forEach((c, i) => {
      let base = 0;
      const n = stack.filter((s) => s.values[i]).length;
      stack.forEach((s) => {
        const v = s.values[i];
        if (!v) return;
        const y0 = y(base), y1 = y(base + v);
        const top = base + v === tot[i] || n === 1;
        const hh = Math.max(0, y0 - y1 - (base > 0 ? 2 : 0));
        const bx = x(c) + off, by = y1;
        // gli estremi in alto arrotondati (4px), la base dritta; tra due segmenti 2px del fondo
        const p = top && hh > r
          ? `M${bx},${by + hh} V${by + r} Q${bx},${by} ${bx + r},${by} H${bx + bw - r} Q${bx + bw},${by} ${bx + bw},${by + r} V${by + hh} Z`
          : `M${bx},${by + hh} V${by} H${bx + bw} V${by + hh} Z`;
        const pa = svg.append("path").attr("d", p).style("fill", s.hatch ? `url(#${hatchId})` : s.color);
        if (s.hatch) pa.style("stroke", "var(--mid)").style("stroke-width", 1);
        base += v;
      });
      if (o.hl && o.hl(i)) {
        svg.append("text").attr("class", "lbl-strong").attr("x", x(c) + x.bandwidth() / 2).attr("y", y(tot[i]) - 6).attr("text-anchor", "middle").text(o.hl(i));
      }
    });
    const xa = svg.append("g").attr("class", "axis").attr("transform", `translate(0,${h - m.b})`)
      .call(d3.axisBottom(x).tickValues(o.xTicks || cats).tickFormat(o.xFmt || ((d) => d)).tickSize(0).tickPadding(6));
    xa.select(".domain").style("stroke", "var(--rule)");
    if (rot) xa.selectAll("text").attr("text-anchor", "end").attr("transform", "rotate(-35)").attr("dx", "-0.2em").attr("dy", "0.5em");
    (o.groups || []).forEach((g) => {
      const x0 = x(cats[g.from]) + off, x1 = x(cats[g.to]) + off + bw, yy = h - m.b + 24;
      svg.append("path").attr("d", `M${x0},${yy - 4} V${yy} H${x1} V${yy - 4}`).style("fill", "none").style("stroke", "var(--rule)");
      svg.append("text").attr("x", (x0 + x1) / 2).attr("y", yy + 13).attr("text-anchor", "middle").style("fill", "var(--ink-2)").style("font-size", "11px").text(g.label);
    });
    cats.forEach((c, i) => {
      svg.append("rect").attr("x", x(c)).attr("y", m.t).attr("width", x.bandwidth()).attr("height", h - m.t - m.b).style("fill", "transparent")
        .on("pointermove", (ev) => showTip(o.tip(i), ev)).on("pointerleave", hideTip);
    });
  }

  // Piccola linea senza assi, per i riquadri dei numeri e i tipi di reato.
  function spark(el, yrs, vals, o = {}) {
    const w = Math.max(120, el.clientWidth || 200), h = o.h || 38;
    const svg = d3.select(el).append("svg").attr("viewBox", `0 0 ${w} ${h}`).attr("width", w).attr("height", h).attr("aria-hidden", "true");
    const ok = vals.filter((v) => v != null);
    const x = d3.scaleLinear([yrs[0], yrs[yrs.length - 1]], [3, w - 4]);
    const y = d3.scaleLinear([o.zero === false ? d3.min(ok) * 0.92 : 0, d3.max(ok) * 1.05], [h - 3, 4]);
    const line = d3.line().defined((d) => d != null).x((_, i) => x(yrs[i])).y((d) => y(d));
    svg.append("line").attr("x1", 3).attr("x2", w - 4).attr("y1", y(y.domain()[0])).attr("y2", y(y.domain()[0])).style("stroke", "var(--rule)");
    svg.append("path").attr("d", line(vals)).style("fill", "none").style("stroke", "var(--muted)").style("stroke-width", 1.5).style("stroke-linejoin", "round");
    let li = vals.length - 1;
    while (li > 0 && vals[li] == null) li--;
    svg.append("circle").attr("cx", x(yrs[li])).attr("cy", y(vals[li])).attr("r", 3.5).style("fill", "var(--ink)").style("stroke", "var(--surface)").style("stroke-width", 1.5);
    return { svg, x, y, w, h };
  }

  // Tabella sotto un grafico: chi non vede il grafico legge gli stessi numeri.
  function table(host, title, head, rows) {
    const d = document.createElement("details");
    d.className = "full";
    d.innerHTML = `<summary>${esc(title)}</summary><div class="tablewrap"><table><thead><tr>${head.map((x) => `<th scope="col">${esc(x)}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c, i) => (i ? `<td class="num">${c}</td>` : `<th scope="row">${c}</th>`)).join("")}</tr>`).join("")}</tbody></table></div>`;
    host.appendChild(d);
  }

  // Classifica a barre con il riferimento dell'Italia (tratteggio).
  function rank(ol, rows, o) {
    const max = o.max || d3.max(rows, (r) => r.v) || 1;
    ol.innerHTML = rows.map((r) => `<li${r.key ? ` data-k="${esc(r.key)}"` : ""}><span class="nm" title="${esc(r.name)}">${esc(r.name)}${r.sub ? ` <small>${esc(r.sub)}</small>` : ""}</span><span class="br" aria-hidden="true"><i style="width:${(100 * r.v) / max}%;${r.color ? `background:${r.color}` : ""}"></i>${o.ref != null && o.ref <= max ? `<b style="left:${(100 * o.ref) / max}%"></b>` : ""}</span><span class="vl">${o.fmt(r.v)}${r.few ? '<span class="few">*</span>' : ""}</span></li>`).join("");
    if (o.tip) ol.querySelectorAll("li").forEach((li, i) => { li.addEventListener("pointermove", (ev) => showTip(o.tip(rows[i]), ev)); li.addEventListener("pointerleave", hideTip); });
  }

  // ------------------------------------------------------------------ la scheda di un reato

  const dash = $("#rt-dash");
  if (dash) {
    Promise.all([fetch(DATA + `reati/${dash.dataset.reato}.json` + QV).then((r) => r.json()), fetch(DATA + "italia.topo.json").then((r) => r.json())])
      .then(([D, topo]) => {
        const draw = () => { hideTip(); renderAll(D, topo); };
        draw();
        let wPrev = innerWidth, t;
        addEventListener("resize", () => { if (innerWidth === wPrev) return; wPrev = innerWidth; clearTimeout(t); t = setTimeout(draw, 160); });
      })
      .catch((e) => { dash.insertAdjacentHTML("afterbegin", `<p class="loading wrap">${ln("Non riesco a caricare i dati", "Could not load the data")} (${esc(e.message)}). ${ln("Ricarica la pagina.", "Reload the page.")}</p>`); throw e; });
  }

  function renderAll(D, topo) {
    document.querySelectorAll("#rt-dash details.full").forEach((d) => d.remove());
    const T = D.tempo, Y = T.anni, L = Y.length - 1, nm = D.nome.toLowerCase(), sing = D.singolare || nm;
    const F = D.genere !== "m", g = (f, m) => (F ? f : m);          // le frasi si accordano con il reato
    const art = D.art || g("le", "i"), un = D.un || g("una", "un"), den = g("denunciate", "denunciati");
    const peak = d3.maxIndex(T.n), low = d3.minIndex(T.n);
    const up = (x) => x.charAt(0).toUpperCase() + x.slice(1);
    const cambio = (x, su, giu) => `${x < 0 ? giu : su} ${ln("del", "by")} ${nf0.format(Math.abs(x))}%`;
    // in inglese: il nome nelle frasi («robberies», «cases of sexual violence»), «for robbery», «a robbery», «reported»
    const X = D.en || {}, ce = X.conta, pe = X.per, de = X.den;
    const SOTTO = EN ? T.sotto.map((s) => ({ ...s, label: X.sotto[s.id][0], frase: X.sotto[s.id][1] })) : T.sotto;
    const ALTRO = EN && T.altro ? { label: X.altro[0], note: X.altro[1] } : T.altro;
    const CITATI = EN ? (T.citati || []).map((c, i) => ({ ...c, frase: X.citati[i][0], label: X.citati[i][1] })) : (T.citati || []);
    const fr = (v) => (Math.abs(v) < 100 ? nf1 : nf0).format(v);      // tassi: un decimale finché sono piccoli
    // grafici che crescono fino all'altezza del testo accanto (o dello spazio libero nel riquadro), senza buchi
    const fills = [];
    const fit = (el, def, draw, cap = 1.7) => { draw(def); fills.push({ el, def, draw, cap }); };

    // ---- dove: la carta delle province (uno o più anni in media)
    const S = D.spazio, SL = S.anni.length - 1, KM = S.anni_mappa || 1;
    const periodo = KM > 1 ? `${S.anni[SL - KM + 1]}–${S.anni[SL]}` : String(S.anni[SL]);
    const unita = EN ? (KM > 1 ? `${ce} a year per 100,000 residents, ${periodo} average` : `${ce} per 100,000 residents, ${periodo}`)
      : KM > 1 ? `${nm} l’anno ogni 100.000 abitanti, media ${periodo}` : `${nm} ogni 100.000 abitanti, ${periodo}`;
    const itv = S.it != null ? S.it : T.rate[L];
    const mapEl = $("#rt-map");
    if (mapEl) {
      const obj = topo.objects.provinces, groups = new Map();
      obj.geometries.forEach((gm) => { const k = S.topo2prov[gm.properties.prov_istat_code]; if (!k) return; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(gm); });
      const land = topojson.feature(topo, obj);
      const w = Math.max(260, mapEl.clientWidth), h = Math.round(Math.min(w * (w < 480 ? 1.3 : 1.15), 620));
      const proj = d3.geoConicConformal().parallels([38, 46]).rotate([-12.5, 0]).fitExtent([[4, 4], [w - 4, h - 4]], land);
      const path = d3.geoPath(proj);
      const svg = d3.select(mapEl).selectAll("svg").data([0]).join("svg").attr("viewBox", `0 0 ${w} ${h}`).attr("width", w).attr("height", h)
        .attr("role", "img").attr("aria-label", ln(`${D.nome} ${den} per provincia, ${unita}`, `${X.nome} ${de} by province, ${unita}`));
      svg.selectAll("*").remove();
      const vals = [...groups.keys()].map((k) => S.prov[k].v).filter((v) => v != null).sort(d3.ascending);
      const q = d3.quantile(vals, 0.97), step = Math.pow(10, Math.floor(Math.log10(q))) / 2;
      const hi = Math.ceil(q / step) * step, lo = 0;
      const col = d3.scaleSequentialSqrt(d3.interpolateLab(css("--land"), css("--fall"))).domain([lo, hi]).clamp(true);
      svg.append("g").selectAll("path").data([...groups.entries()]).join("path").attr("class", "pv")
        .attr("d", ([, gs]) => path(topojson.merge(topo, gs)))
        .style("fill", ([k]) => (S.prov[k].v == null ? "var(--land)" : col(S.prov[k].v)))
        .on("pointerenter", function () { d3.select(this).raise().classed("hot", true); })
        .on("pointermove", (ev, [k]) => {
          const p = S.prov[k];
          showTip(tipBig(p.name, p.v == null ? "–" : fr(p.v), unita, `${p.region}. ${ln("Media italiana", "Italian average")} ${fr(itv)}`), ev);
        })
        .on("pointerleave", function () { d3.select(this).classed("hot", false); hideTip(); });
      svg.append("path").attr("class", "coast").attr("d", path(topojson.mesh(topo, obj, (a, b) => a === b)));
      const bar = `linear-gradient(to right, ${[0, 0.25, 0.5, 0.75, 1].map((t) => col(lo + t * t * (hi - lo))).join(", ")})`;
      $("#rt-map-legend").innerHTML = `<div><div>${esc(up(unita))}</div><div class="lg-bar" style="background:${bar}"></div><div class="lg-ticks"><span>0</span><span>${(hi >= 10 ? nf0 : nf1).format(hi / 4)}</span><span>${(hi >= 10 ? nf0 : nf1).format(hi)} ${ln("e più", "or more")}</span></div></div>`;

      const pr = Object.entries(S.prov).filter(([, p]) => p.v != null).map(([k, p]) => ({ key: k, name: p.name, sub: p.region, v: p.v }))
        .sort((a, b) => b.v - a.v);
      const provTip = (r) => tipBig(r.name, fr(r.v), unita, `${ln("Media italiana", "Italian average")} ${fr(itv)}`);
      rank($("#rt-prov-top"), pr.slice(0, 10), { fmt: fr, max: pr[0].v, ref: itv, tip: provTip });
      rank($("#rt-prov-bot"), pr.slice(-10).reverse(), { fmt: fr, max: pr[0].v, ref: itv, tip: provTip });
      const b3 = pr.slice(-3).reverse().map((r) => r.name);
      const soglia = pr[pr.length - 3].v, sv = soglia < 10 ? Math.ceil(soglia * 10) / 10 : Math.ceil(soglia);
      const quanto = EN ? (KM > 1 ? `an average of <strong>${fr(pr[0].v)} ${ce} ${de} a year per 100,000 residents</strong> (${periodo})` : `<strong>${fr(pr[0].v)} ${ce} ${de} per 100,000 residents</strong>`)
        : KM > 1 ? `in media <strong>${fr(pr[0].v)} ${nm} l’anno ogni 100.000 abitanti</strong> (${periodo})` : `<strong>${fr(pr[0].v)} ${nm} ogni 100.000 abitanti</strong>`;
      const verbo = $("#rt-dash").dataset.verbo || "si denunciano";
      $("#rt-map-say").innerHTML = EN
        ? `The province of ${esc(pr[0].name)} has ${quanto}, ${nf1.format(pr[0].v / itv)} times the Italian average (${fr(itv)}). Next come ${lista(pr.slice(1, 3).map((r) => esc(r.name)))}. The provinces with the fewest ${ce} are ${lista(b3.map(esc))}, with fewer than ${fr(sv)} per 100,000 residents.`
        : `In provincia di ${esc(pr[0].name)} ${verbo} ${quanto}, ${nf1.format(pr[0].v / itv)} volte la media italiana (${fr(itv)}). Seguono ${lista(pr.slice(1, 3).map((r) => esc(r.name)))}. Le province con meno ${nm} sono ${lista(b3.map(esc))}, con meno di ${fr(sv)} ogni 100.000 abitanti.`;
      table(mapEl.closest(".rt-card"), ln("Tabella: tutte le province", "Table: all provinces"), [ln("Provincia", "Province"), ln("Regione", "Region"), up(unita)], pr.map((r) => [esc(r.name), esc(r.sub), fr(r.v)]));
    }

    // ---- negli anni
    const citati = CITATI.filter((c) => c.n[0] != null && c.n[L] != null)
      .map((c) => ln(` ${c.frase} sono passati da ${nf0.format(c.n[0])} nel ${Y[0]} a ${nf0.format(c.n[L])} nel ${Y[L]}.`, ` ${c.frase} went from ${nf0.format(c.n[0])} in ${Y[0]} to ${nf0.format(c.n[L])} in ${Y[L]}.`)).join("");
    const haSotto = T.sotto && T.sotto.length > 0;
    const tr = $("#rt-trend");
    if (tr) {
      const iPre = Y.indexOf(2019), c0 = chg(T.n[0], T.n[L]);
      const minimi = Y.filter((_, i) => T.n[i] === T.n[low]);
      let t = ln(`Nel ${Y[L]} sono ${g("state", "stati")} ${den} <strong>${nf0.format(T.n[L])} ${nm}</strong>, ${fr(T.rate[L])} ogni 100.000 abitanti.`,
        `In ${Y[L]} the police ${de} <strong>${nf0.format(T.n[L])} ${ce}</strong>, ${fr(T.rate[L])} per 100,000 residents.`);
      if (peak >= L - 3 && c0 > 20) {
        t += ln(` Dal ${Y[0]}, quando erano ${nf0.format(T.n[0])}, sono ${cambio(c0, g("aumentate", "aumentati"), g("calate", "calati"))}.`,
          ` Since ${Y[0]}, when there were ${nf0.format(T.n[0])}, they have ${cambio(c0, "risen", "fallen")}.`);
        if (peak < L) t += ln(` Il numero più alto è del ${Y[peak]}, con ${nf0.format(T.n[peak])}.`, ` The highest number was in ${Y[peak]}, with ${nf0.format(T.n[peak])}.`);
      } else if (peak < L) {
        t += ln(` Il numero più alto è stato nel ${Y[peak]}, con ${nf0.format(T.n[peak])}, e da allora è ${cambio(chg(T.n[peak], T.n[L]), "salito", "sceso")}.`,
          ` The highest number was in ${Y[peak]}, with ${nf0.format(T.n[peak])}, and since then it has ${cambio(chg(T.n[peak], T.n[L]), "risen", "fallen")}.`);
      }
      if (T.n[L] === T.n[low]) {
        const altri = minimi.filter((y) => y !== Y[L]);
        t += ln(` Il ${Y[L]} è l’anno con meno denunce${altri.length ? `, insieme al ${lista(altri.map(String))}` : ""}.`,
          ` This is the lowest number in the series${altri.length ? `, the same as in ${lista(altri.map(String))}` : ""}.`);
      } else if (low > peak && low < L) {
        t += ln(` Dal ${Y[low]}, l’anno con meno denunce, è ${cambio(chg(T.n[low], T.n[L]), "risalito", "sceso")}`,
          ` Since ${Y[low]}, the year with the fewest reports, the number has ${cambio(chg(T.n[low], T.n[L]), "risen", "fallen")}`);
        t += Y[low] >= 2020 && iPre >= 0 && T.n[L] > T.n[iPre] ? ln(`, e il ${Y[L]} ha superato anche il ${Y[iPre]}, l’ultimo anno prima del Covid.`, `, and ${Y[L]} also passed ${Y[iPre]}, the last year before Covid.`) : ".";
      }
      if (!haSotto) t += citati;
      $("#rt-trend-say").innerHTML = t;
      // il picco e l'ultimo anno vicini: il picco a sinistra del punto, l'ultimo sotto la linea
      const vicini = peak !== L && L - peak <= 2;
      fit(tr, 220, (h) => lineChart(tr, {
        years: Y, values: T.n, height: h, label: ln(`${D.nome} ${den} in Italia, ${Y[0]}–${Y[L]}`, `${X.nome} ${de} in Italy, ${Y[0]}–${Y[L]}`),
        marks: [{ year: Y[peak], text: nf0.format(T.n[peak]), strong: true, ...(vicini ? { anchor: "end", dx: -7, dy: -6 } : {}) }, ...(low !== L && low !== peak ? [{ year: Y[low], text: nf0.format(T.n[low]), dy: 18 }] : []), ...(peak !== L ? [{ year: Y[L], text: nf0.format(T.n[L]), strong: true, ...(vicini ? { dy: 20 } : {}) }] : [])],
        tip: (i) => tipBig(String(Y[i]), nf0.format(T.n[i]), ln(`${nm} ${den}`, `${ce} ${de}`), `${fr(T.rate[i])} ${ln("ogni 100.000 abitanti", "per 100,000 residents")}`),
      }));
      table(tr.closest(".rt-card"), ln("Tabella: anno per anno", "Table: year by year"), [ln("Anno", "Year"), ln("Denunce", "Reports"), ln("Ogni 100.000 ab.", "Per 100,000 res."), ...SOTTO.map((s) => s.label), ...CITATI.map((c) => c.label)],
        Y.map((yr, i) => [yr, nf0.format(T.n[i]), fr(T.rate[i]), ...SOTTO.map((s) => (s.n[i] == null ? "–" : nf0.format(s.n[i]))), ...CITATI.map((c) => (c.n[i] == null ? "–" : nf0.format(c.n[i])))]));
    }

    // ---- negli anni: le voci interne del reato
    const sm = $("#rt-sub");
    if (sm && haSotto) {
      const items = SOTTO.map((s) => ({ label: s.label, n: s.n }));
      if (ALTRO) items.push({ label: ALTRO.label, n: Y.map((_, i) => T.n[i] - d3.sum(T.sotto, (s) => s.n[i] || 0)), note: ALTRO.note });
      sm.classList.toggle("c4", items.length > 6);
      sm.innerHTML = items.map((s) => {
        const c = chg(s.n[0], s.n[L]);
        const share = (100 * s.n[L]) / T.n[L];
        return `<div><h4>${esc(s.label)} <span>${pct(share, share < 1 ? 1 : 0)} ${ln("del totale", "of the total")}</span></h4><div class="rt-smv">${nf0.format(s.n[L])}</div><div class="rt-smd">${ln("nel", "in")} ${Y[L]}, <span class="${Math.round(Math.abs(c)) === 0 ? "" : c < 0 ? "down" : "up"}">${sgn(c)}</span> ${ln("dal", "since")} ${Y[0]} (${nf0.format(s.n[0])})</div><div class="rt-smc"></div></div>`;
      }).join("");
      sm.querySelectorAll(".rt-smc").forEach((el, k) => {
        const s = items[k];
        const sp = spark(el, Y, s.n, { h: 48 });
        sp.svg.append("rect").attr("width", sp.w).attr("height", sp.h).style("fill", "transparent")
          .on("pointermove", (ev) => { const i = Math.max(0, Math.min(L, Math.round(sp.x.invert(d3.pointer(ev)[0]) - Y[0]))); showTip(tipBig(`${s.label}, ${Y[i]}`, nf0.format(s.n[i]), ln(`${nm} ${den}`, `${ce} ${de}`), s.note ? esc(s.note) : ""), ev); })
          .on("pointerleave", hideTip);
      });
      // tre frasi dai dati: la voce più grande, il calo più forte, l'aumento più grande dall'anno più basso
      const sub = SOTTO.filter((s) => s.n[0] != null && s.n[L] != null);
      const big = sub[d3.maxIndex(sub, (s) => s.n[L])];
      const fall = sub[d3.minIndex(sub, (s) => chg(s.n[0], s.n[L]))];
      let t = ln(`Nel ${Y[L]} ${big.frase} sono ${il(pct((100 * big.n[L]) / T.n[L]))} del totale.`, `In ${Y[L]} ${big.frase} made up ${pct((100 * big.n[L]) / T.n[L])} of the total.`);
      if (chg(fall.n[0], fall.n[L]) < -40) t += ln(` Il calo più forte riguarda ${fall.frase}, da ${nf0.format(fall.n[0])} nel ${Y[0]} a ${nf0.format(fall.n[L])} nel ${Y[L]}.`, ` The steepest fall is in ${fall.frase}, from ${nf0.format(fall.n[0])} in ${Y[0]} to ${nf0.format(fall.n[L])} in ${Y[L]}.`);
      if (low > 0 && low < L && T.n[L] > T.n[low]) {
        const rise = sub[d3.maxIndex(sub, (s) => s.n[L] - (s.n[low] || 0))];
        t += ln(` Dal ${Y[low]}, l’anno con meno denunce, l’aumento più grande riguarda ${rise.frase}, con ${nf0.format(rise.n[L] - rise.n[low])} casi in più (${sgn(chg(rise.n[low], rise.n[L]))}).`,
          ` Since ${Y[low]}, the year with the fewest reports, the biggest rise is in ${rise.frase}, with ${nf0.format(rise.n[L] - rise.n[low])} more cases (${sgn(chg(rise.n[low], rise.n[L]))}).`);
      }
      $("#rt-sub-say").innerHTML = t + citati;
    }

    // ---- negli anni: le vittime
    const V = D.vittime;
    if (V && $("#rt-vitt")) {
      const k = V.anni.length - 1, tot = (i) => V.donne[i] + V.uomini[i];
      $("#rt-vitt-big").innerHTML = `${pct((100 * V.donne[k]) / tot(k))}<small>${ln("donne tra le vittime", "women among the victims")}, ${V.anni[k]}</small>`;
      $("#rt-vitt-say").innerHTML = EN
        ? `In ${V.anni[k]} the police recorded ${nf0.format(tot(k))} victims of ${pe}, <strong>${nf0.format(V.donne[k])} women</strong> and ${nf0.format(V.uomini[k])} men. Of these, ${nf0.format(V.minori[k])} were under 18 and ${nf0.format(V.under14[k])} under 14. In ${V.anni[0]} there were ${nf0.format(V.donne[0])} women among ${nf0.format(tot(0))} victims, ${pct((100 * V.donne[0]) / tot(0))}.`
        : `Nel ${V.anni[k]} le vittime di ${sing} registrate dalle forze di polizia sono state ${nf0.format(tot(k))}, <strong>${nf0.format(V.donne[k])} donne</strong> e ${nf0.format(V.uomini[k])} uomini. Le vittime minorenni erano ${nf0.format(V.minori[k])}, e ${nf0.format(V.under14[k])} di loro avevano meno di 14 anni. Nel ${V.anni[0]} le donne erano ${nf0.format(V.donne[0])} su ${nf0.format(tot(0))}, ${il(pct((100 * V.donne[0]) / tot(0)))}.`;
      fit($("#rt-vitt"), 210, (h) => columns($("#rt-vitt"), {
        cats: V.anni, label: ln(`Vittime di ${sing}, donne e uomini`, `Victims of ${pe}, women and men`), height: h,
        stack: [
          { values: V.donne, color: "var(--fall)", name: ln("donne", "women") },
          { values: V.uomini, color: "var(--mid)", name: ln("uomini", "men") },
        ],
        xTicks: V.anni.filter((_, i) => i % 3 === 0 || i === k), xFmt: (d) => String(d),
        tip: (i) => tipBig(String(V.anni[i]), nf0.format(tot(i)), ln("vittime", "victims"), `${ln("donne", "women")} ${nf0.format(V.donne[i])} (${pct((100 * V.donne[i]) / tot(i))}), ${ln("minorenni", "under 18")} ${nf0.format(V.minori[i])}`),
      }));
      table($("#rt-vitt").closest(".rt-card"), ln("Tabella: le vittime anno per anno", "Table: victims year by year"), [ln("Anno", "Year"), ln("Donne", "Women"), ln("Uomini", "Men"), ln("Meno di 18 anni", "Under 18"), ln("Meno di 14 anni", "Under 14")],
        V.anni.map((y, i) => [y, nf0.format(V.donne[i]), nf0.format(V.uomini[i]), nf0.format(V.minori[i]), nf0.format(V.under14[i])]));
    }

    // ---- le pene: le condanne
    const Cd = D.condanne;
    if ($("#rt-pena")) {
      const k = Cd.anni.length - 1, yr = Cd.anni[k], rec = Cd.reclusione[k];
      const CLASSI_EN = { M_UN1: "up to 1 month", "M1D1-3": "1–3 months", "M3D1-6": "3–6 months", "M6D1-12": "6 months to 1 year", "Y1D1-2": "1–2 years", "Y2D1-3": "2–3 years", "Y3D1-5": "3–5 years", "Y5D1-10": "5–10 years", Y_GE10D1: "over 10 years" };
      const cl = Cd.classi.map((c) => ({ label: EN ? CLASSI_EN[c.id] || c.label : c.label, v: c.n[k] }));
      // quattro fasce, con percentuali arrotondate in modo che sommino 100 (il resto più grande prende il punto)
      const fasce = [[ln("a meno di un anno", "to less than a year"), 0, 4], [ln("da 1 a 3 anni", "to 1–3 years"), 4, 6], [ln("da 3 a 10 anni", "to 3–10 years"), 6, 8], [ln("a più di 10 anni", "to more than 10 years"), 8, 9]]
        .map(([t, a, b]) => ({ t, v: d3.sum(cl.slice(a, b), (c) => c.v) }));
      fasce.forEach((f) => { f.q = (100 * f.v) / rec; f.p = Math.floor(f.q); });
      let resto = 100 - d3.sum(fasce, (f) => f.p);
      [...fasce].sort((a, b) => (b.q - b.p) - (a.q - a.p)).forEach((f) => { if (resto > 0) { f.p++; resto--; } });
      const vis = fasce.filter((f) => f.p >= 1), top = d3.maxIndex(vis, (f) => f.v);
      const TENT = EN ? X.tent : D.tent;
      const tentate = TENT && Cd.tentate ? `, ${TENT[0]} (${nf0.format(Cd.tentate[k])} ${TENT[1]})` : "";
      const fl = (f, i) => (EN ? `${f.p}% ${f.t}` : `${il(f.p + "%")} ${f.t}`);
      $("#rt-pena-big").innerHTML = `${nf0.format(Cd.n[k])}<small>${ln("persone condannate", "people convicted")}, ${yr}</small>`;
      $("#rt-pena-say").innerHTML = EN
        ? `In ${yr}, ${nf0.format(Cd.n[k])} people had a final conviction for ${pe}${tentate}. ${rec === Cd.n[k] ? "In ISTAT’s table all of them were sentenced to prison" : `Of these, ${nf0.format(rec)} were sentenced to prison`}: ${lista(vis.map((f, i) => (i === top ? `<strong>${fl(f)}</strong>` : fl(f))))}.`
        : `Nel ${yr} sono diventate definitive le condanne di ${nf0.format(Cd.n[k])} persone per ${sing}${tentate}. ${rec === Cd.n[k] ? "Nella tavola dell’ISTAT sono tutte condanne alla reclusione" : `Di queste, ${nf0.format(rec)} sono state condannate alla reclusione`}: ${lista(vis.map((f, i) => (i === top ? `<strong>${il(f.p + "%")} ${f.t}</strong>` : `${il(f.p + "%")} ${f.t}`)))}.`;
      const short = ["≤1", "1–3", "3–6", "6–12", "1–2", "2–3", "3–5", "5–10", ">10"];
      fit($("#rt-pena"), 220, (h) => columns($("#rt-pena"), { cats: short, values: cl.map((c) => c.v), height: h, label: ln(`Persone condannate alla reclusione per durata della pena, ${yr}`, `People sentenced to prison, by length of sentence, ${yr}`),
        groups: [{ from: 0, to: 3, label: ln("mesi", "months") }, { from: 4, to: 8, label: ln("anni", "years") }],
        tip: (i) => tipBig(cl[i].label, nf0.format(cl[i].v), ln(`persone condannate alla reclusione, ${yr}`, `people sentenced to prison, ${yr}`), pct((100 * cl[i].v) / rec, 1) + ln(" del totale", " of the total")) }));
      table($("#rt-pena").closest(".rt-card"), ln("Tabella: condanne anno per anno", "Table: convictions year by year"), [ln("Anno", "Year"), ln("Persone condannate", "People convicted"), ...(tentate ? [TENT[1]] : []), ln("alla reclusione", "sentenced to prison")],
        Cd.anni.map((y, i) => [y, nf0.format(Cd.n[i]), ...(tentate ? [nf0.format(Cd.tentate[i])] : []), nf0.format(Cd.reclusione[i])]));
    }

    // ---- le pene: il carcere
    const C = D.carcere;
    if ($("#rt-carc")) {
      const k = C.anni.length - 1;
      $("#rt-carc-big").innerHTML = `${nf0.format(C.n[k])}<small>${ln(`persone, fine ${C.anni[k]}`, `people, end of ${C.anni[k]}`)}</small>`;
      $("#rt-carc-say").innerHTML = EN
        ? `At the end of ${C.anni[k]}, ${nf0.format(C.n[k])} adults were in prison with at least ${X.uno} among the offences they were held for, awaiting trial or already convicted. They were <strong>${pct(C.pct[k], 1)} of all people in prison</strong>; in ${C.anni[0]} there were ${nf0.format(C.n[0])}. People held for several offences count under each one, so the percentages for different crimes cannot be added up.`
        : `A fine ${C.anni[k]} erano in carcere ${nf0.format(C.n[k])} adulti con almeno ${un} ${sing} tra i reati per cui sono detenuti, in attesa di giudizio o già condannati. Sono <strong>${il(pct(C.pct[k], 1))} di tutti i detenuti</strong>; nel ${C.anni[0]} erano ${nf0.format(C.n[0])}. Chi è in carcere per più reati conta in ognuno, così le percentuali dei diversi reati non si possono sommare.`;
      fit($("#rt-carc"), 190, (h) => lineChart($("#rt-carc"), { years: C.anni, values: C.n, height: h, ml: 46, label: ln(`Detenuti con almeno ${un} ${sing} tra i reati`, `People in prison with at least ${X.uno} among their offences`),
        marks: [{ year: C.anni[k], text: nf0.format(C.n[k]), strong: true }],
        tip: (i) => tipBig(ln(`Fine ${C.anni[i]}`, `End of ${C.anni[i]}`), nf0.format(C.n[i]), ln("detenuti", "people in prison"), ln(`${il(pct(C.pct[i], 1))} dei ${nf0.format(C.tutti[i])} detenuti adulti`, `${pct(C.pct[i], 1)} of the ${nf0.format(C.tutti[i])} adults in prison`)) }));
    }

    // ---- dalla denuncia al processo
    const N = D.noto;
    if ($("#rt-noto")) {
      const nL = N.pct.length - 1;
      $("#rt-noto-big").innerHTML = `${nf1.format(N.pct[nL])}<small>% ${ln("nel", "in")} ${N.anni[nL]}</small>`;
      $("#rt-noto-say").innerHTML = EN
        ? `Of every 100 ${ce} ${de} in ${N.anni[nL]}, the offender was known for ${Math.round(N.pct[nL])}, straight away or by the end of the year. In ${N.anni[0]} it was ${Math.round(N.pct[0])}. A known offender is a suspect; whether they are guilty is for a judge to decide.`
        : `Su 100 ${nm} ${den} nel ${N.anni[nL]}, di ${Math.round(N.pct[nL])} si conosceva l’autore, subito o entro la fine dell’anno. Nel ${N.anni[0]} erano ${Math.round(N.pct[0])}. Un autore conosciuto è un sospettato, e se sia colpevole lo decide un giudice.`;
      fit($("#rt-noto"), 170, (h) => lineChart($("#rt-noto"), { years: N.anni, values: N.pct, height: h, yMax: Math.max(50, Math.ceil(d3.max(N.pct) / 10) * 10), yFmt: (v) => v + "%", ml: 38, label: ln("Quota di delitti di cui si conosce l’autore", "Share of crimes with a known offender"),
        marks: [{ year: N.anni[nL], text: pct(N.pct[nL], 1), strong: true }],
        tip: (i) => tipBig(String(N.anni[i]), pct(N.pct[i], 1), ln("con l’autore conosciuto", "with a known offender")) }), 1.5);
    }
    const SG = D.segnalazioni;
    if ($("#rt-segn")) {
      const sL = SG.anni.length - 1;
      const mi = SG.minori_n, my = SG.minori_anni, iM = my.length - 1;
      // il confronto parte dall'anno con meno denunce del reato, se c'è, altrimenti dall'anno con meno minorenni
      const i0 = my.indexOf(Y[low]) >= 0 && my.indexOf(Y[low]) < iM ? my.indexOf(Y[low]) : d3.minIndex(mi.slice(0, -1));
      const yM = my[iM], tM = SG.n[SG.anni.indexOf(yM)];
      const r = mi[iM] / mi[i0];
      const basso = my[i0] === Y[low] ? ln(", l’anno con meno denunce,", ", the year with the fewest reports,") : "";
      const conf = EN ? (r >= 2 && mi[i0] >= 100 ? `That is more than twice as many as in ${my[i0]}${basso || ","} when there were ${nf0.format(mi[i0])}.` : `In ${my[i0]}${basso} there were ${nf0.format(mi[i0])}.`)
        : r >= 2 && mi[i0] >= 100 ? `Sono più del doppio del ${my[i0]}${basso || ","} quando erano ${nf0.format(mi[i0])}.` : `Nel ${my[i0]}${basso} erano ${nf0.format(mi[i0])}.`;
      $("#rt-segn-big").innerHTML = `${nf0.format(SG.n[sL])}<small>${ln("persone nel", "people in")} ${SG.anni[sL]}</small>`;
      $("#rt-segn-say").innerHTML = EN
        ? `These are the people reported or arrested for ${pe} during the year. Someone reported for different offences appears once for each. In ${yM} there were ${nf0.format(mi[iM])} <strong>minors</strong>, ${pct((100 * mi[iM]) / tM)} of the total. ${conf}`
        : `Sono le persone denunciate o arrestate per ${sing} nell’anno. Chi è denunciato per reati diversi compare una volta per ciascuno. Nel ${yM} i <strong>minorenni</strong> erano ${nf0.format(mi[iM])}, ${il(pct((100 * mi[iM]) / tM))} del totale. ${conf}`;
      const cats = SG.anni;
      fit($("#rt-segn"), 210, (h) => columns($("#rt-segn"), {
        cats, label: ln("Persone denunciate o arrestate, minorenni e maggiorenni", "People reported or arrested, minors and adults"), height: h,
        stack: [
          { values: SG.minori.map((v) => v), color: "var(--fall)", name: ln("minorenni", "minors") },
          { values: SG.n.map((v, i) => (SG.minori[i] == null ? null : v - SG.minori[i])), color: "var(--mid)", name: ln("maggiorenni", "adults") },
          { values: SG.n.map((v, i) => (SG.minori[i] == null ? v : null)), hatch: true, name: ln("tutte, senza divisione per età", "all, not split by age") },
        ],
        xTicks: cats.filter((_, i) => i % 2 === 0 || i === cats.length - 1), xFmt: (d) => String(d),
        tip: (i) => tipBig(String(cats[i]), nf0.format(SG.n[i]), ln("persone denunciate o arrestate", "people reported or arrested"), SG.minori[i] == null ? ln("c’è solo il totale, perché i minorenni non sono ancora pubblicati", "only the total, because the figures for minors are not yet published") : `${ln("di cui minorenni", "of whom minors")} ${nf0.format(SG.minori[i])} (${pct((100 * SG.minori[i]) / SG.n[i], 1)})`),
      }));
      table($("#rt-segn").closest(".rt-card"), ln("Tabella: persone denunciate o arrestate", "Table: people reported or arrested"), [ln("Anno", "Year"), ln("Tutte", "All"), ln("Minorenni", "Minors")], cats.map((yr, i) => [yr, nf0.format(SG.n[i]), SG.minori[i] == null ? "–" : nf0.format(SG.minori[i])]));
    }

    const P = D.procure, I = D.imputati;
    if ($("#rt-proc")) {
      const k = P.anni.length - 1, tot = P.all_know[k], yr = P.anni[k];
      const parts = [
        { n: P.remj[k], name: ln("Richiesta di processo, con udienza preliminare", "Request for trial, with a preliminary hearing"), c: "var(--ink)", lt: false },
        { n: P.altp[k], name: ln("Rito alternativo, più rapido", "Faster alternative procedure"), c: "var(--ink-2)", lt: false },
        { n: P.immj[k], name: ln("Giudizio direttissimo, di solito dopo un arresto in flagranza", "Direct trial, usually after an arrest in the act"), c: "var(--muted)", lt: false },
        { n: P.sumj[k] + P.penor[k], name: ln("Citazione a giudizio o decreto penale", "Summons to trial or penal decree"), c: "var(--mid)", lt: true },
        { n: P.arch[k], name: ln("Archiviazione (il caso si chiude)", "Dismissal (the case is closed)"), c: "var(--land)", lt: true, sub: [[ln("il fatto è lieve, non è reato o la notizia è infondata", "the offence is minor, is not a crime or the report is unfounded"), P.reqarc[k]], [ln("mancano le condizioni per procedere", "the conditions to prosecute are not met"), P.lcond[k]], [ln("il reato è prescritto", "the offence is time-barred"), P.expt[k]], [ln("altri motivi", "other reasons"), P.aroth[k]]] },
      ];
      const iL = I ? I.anni.length - 1 : -1;
      $("#rt-proc-big").innerHTML = `${pct((100 * P.pros[k]) / tot)}<small>${ln("davanti a un giudice", "before a judge")}, ${yr}</small>`;
      $("#rt-proc-say").innerHTML = EN
        ? `In ${yr} public prosecutors closed their investigations into <strong>${nf0.format(tot)} cases of ${pe}</strong> with a suspect. In ${nf0.format(P.pros[k])} they took the case before a judge, with a trial or a faster procedure. In the other ${nf0.format(P.arch[k])} they asked for dismissal, that is, to close the case without a trial.`
          + (I && I.anni[iL] === yr ? ` In all, ${nf0.format(I.n[iL])} people were brought before a judge; ${pct((100 * d3.sum(I.eta.slice(0, 2), (e) => e[1] || 0)) / I.n[iL])} were under 30 and ${pct((100 * I.donne[iL]) / I.n[iL])} were women.` : "")
        : `Nel ${yr} i pubblici ministeri hanno chiuso le indagini su <strong>${nf0.format(tot)} casi di ${sing}</strong> con un indagato. In ${nf0.format(P.pros[k])} hanno portato il caso davanti a un giudice, con un processo o con un rito più rapido. Negli altri ${nf0.format(P.arch[k])} hanno chiesto l’archiviazione, cioè di chiudere il caso senza processo.`
        + (I && I.anni[iL] === yr ? ` Le persone portate davanti a un giudice sono state ${nf0.format(I.n[iL])}: ${il(pct((100 * d3.sum(I.eta.slice(0, 2), (e) => e[1] || 0)) / I.n[iL]))} aveva meno di 30 anni, ${il(pct((100 * I.donne[iL]) / I.n[iL]))} erano donne.` : "");
      $("#rt-proc").innerHTML = `<div class="rt-seg" role="img" aria-label="${ln("Decisioni del pubblico ministero", "Prosecutors’ decisions")}, ${yr}">${parts.map((p) => {
        const sh = (100 * p.n) / tot;
        return `<span class="${p.lt ? "lt" : ""}" style="flex:${p.n} 1 0;background:${p.c}" data-n="${esc(p.name)}" data-v="${p.n}">${sh >= 9 ? pct(sh) : ""}</span>`;
      }).join("")}</div><ul class="rt-seglegend">${parts.map((p) => `<li><span class="k"><i style="background:${p.c}${p.lt ? ";box-shadow:inset 0 0 0 1px var(--rule)" : ""}"></i>${esc(p.name)}</span><span class="v">${nf0.format(p.n)}</span></li>${(p.sub || []).map(([s, v]) => `<li class="sub"><span class="k">${esc(s)}</span><span class="v">${nf0.format(v)}</span></li>`).join("")}`).join("")}</ul>`;
      $("#rt-proc").querySelectorAll(".rt-seg span").forEach((sp) => {
        sp.addEventListener("pointermove", (ev) => showTip(tipBig(sp.dataset.n, nf0.format(+sp.dataset.v), `${ln("casi", "cases")}, ${yr}`, pct((100 * sp.dataset.v) / tot, 1) + ln(" del totale", " of the total")), ev));
        sp.addEventListener("pointerleave", hideTip);
      });
    }

    // ---- in Europa
    const E = D.europa;
    if (E && $("#rt-eu-rank")) {
      const ue = E.ue.filter((c) => E.last[c] != null).map((c) => ({ key: c, name: (EN ? E.nomi_en : E.nomi)[c], v: E.last[c], color: c === "IT" ? "var(--fall)" : "var(--mid)" })).sort((a, b) => b.v - a.v);
      const EL = E.anni.length - 1;
      rank($("#rt-eu-rank"), ue, { fmt: fr, ref: E.med[EL], tip: (r) => tipBig(r.name, fr(r.v), ln(`${nm} ogni 100.000 abitanti, ${E.anno}`, `${ce} per 100,000 residents, ${E.anno}`), `${ln("Metà classifica UE", "EU median")} ${fr(E.med[EL])}`) });
      $("#rt-eu-rank").querySelector('[data-k="IT"]').classList.add("hot");
      const ahead = ue.slice(0, E.pos - 1).map((r) => r.name);
      const posto = EN ? (E.pos === 1 ? "<strong>first</strong>, with the highest rate" : E.pos === E.di ? "<strong>last</strong>, with the lowest rate"
        : `<strong>${ord(E.pos)}</strong>, ${ahead.length <= 5 ? `after ${lista(ahead)}` : E.last.IT > E.med[EL] ? "above the median" : "below the median"}`)
        : E.pos === 1 ? "<strong>prima</strong>, con il valore più alto" : E.pos === E.di ? "<strong>ultima</strong>, con il valore più basso"
        : `<strong>${E.pos}ª</strong>, ${ahead.length <= 5 ? `dopo ${lista(ahead)}` : E.last.IT > E.med[EL] ? "sopra la metà classifica" : "sotto la metà classifica"}`;
      const v0 = E.it[0] / E.med[0], v1 = E.it[EL] / E.med[EL];
      // «a 1,6 volte il valore di metà classifica», «all’81% del valore di metà classifica»; la seconda volta solo il numero
      const al = (t) => (il(t).startsWith("l’") ? "al" + il(t) : "al " + t);
      const quota = EN ? (v, corto) => (v >= 1 ? `at ${nf1.format(v)}${corto ? "" : " times the median"}` : `at ${pct(100 * v)}${corto ? "" : " of the median"}`) : (v, corto) => (v >= 1 ? `a ${nf1.format(v)}${corto ? "" : " volte il valore di metà classifica"}` : `${al(pct(100 * v))}${corto ? "" : " del valore di metà classifica"}`);
      $("#rt-eu-say").innerHTML = EN
        ? `In ${E.anno} the police in Italy recorded ${fr(E.last.IT)} ${ce} per 100,000 residents. Among the ${E.di} EU countries with data, Italy is ${posto}. Since ${E.anni[0]} ${ce} in Italy have ${cambio(chg(E.it[0], E.it[EL]), "risen", "fallen")}, while the median has ${cambio(chg(E.med[0], E.med[EL]), "risen", "fallen")}. In ${E.anni[0]} Italy was ${quota(v0)}, in ${E.anno} ${quota(v1, (v0 >= 1) === (v1 >= 1))}.`
        : `Nel ${E.anno} in Italia la polizia ha registrato ${fr(E.last.IT)} ${nm} ogni 100.000 abitanti. Tra i ${E.di} paesi dell’Unione con il dato l’Italia è ${posto}. Dal ${E.anni[0]} ${art} ${nm} in Italia sono ${cambio(chg(E.it[0], E.it[EL]), g("aumentate", "aumentati"), g("calate", "calati"))}, mentre il valore di metà classifica è ${cambio(chg(E.med[0], E.med[EL]), "salito", "sceso")}. Nel ${E.anni[0]} l’Italia era ${quota(v0)}, nel ${E.anno} ${quota(v1, (v0 >= 1) === (v1 >= 1))}.`;
      table($("#rt-eu-rank").closest(".rt-card"), ln("Tabella: i paesi", "Table: the countries"), [ln("Paese", "Country"), ln(`ogni 100.000 ab., ${E.anno}`, `per 100,000 res., ${E.anno}`)], ue.map((r) => [esc(r.name), fr(r.v)]));
    }

    const libero = (el) => {
      const box = el.parentElement;
      if (box.classList.contains("rt-side-grid")) {
        if (getComputedStyle(box).gridTemplateColumns.split(" ").length < 2) return 0;   // sul telefono: una colonna
        const txt = [...box.children].find((c) => c !== el);
        return txt.getBoundingClientRect().height - el.getBoundingClientRect().height;
      }
      if (el.classList.contains("rt-foot")) {
        const prev = el.previousElementSibling;
        return el.getBoundingClientRect().top - prev.getBoundingClientRect().bottom - parseFloat(getComputedStyle(prev).marginBottom) - 6;
      }
      return 0;
    };
    const riempi = () => {
      fills.forEach((f) => f.draw(f.def));
      const alt = fills.map((f) => Math.round(Math.min(f.def * f.cap, f.def + Math.max(0, libero(f.el)))));
      fills.forEach((f, i) => { if (alt[i] > f.def + 6) f.draw(alt[i]); });
    };
    riempi();
    if (document.fonts && document.fonts.status !== "loaded") document.fonts.ready.then(riempi);
  }

  // ------------------------------------------------------------------ l'indice dei reati
  const tiles = $("#rt-tiles");
  if (tiles) {
    Promise.all([loadIndex(), fetch(DATA + "vc.json").then((r) => r.json())]).then(([idx, vc]) => {
      const Y = vc.meta.years, L = Y.length - 1;
      const groups = d3.groups(idx.reati, grp);
      tiles.innerHTML = groups.map(([g, rs]) => `<section><h2>${esc(g)}</h2><div class="rt-tiles">${rs.map((r) => {
        const n = vc.italy.n[r.vc];
        const inner = `<span class="tg">${esc(tag(r) || (r.id ? ln("Scheda", "Page ready") : ln("In arrivo", "Coming soon")))}</span><span class="tn">${esc(lab(r))}</span><span class="tv">${nf0.format(n[L])}</span><span class="tu">${ln(`denunce nel ${Y[L]}, ${sgn(chg(n[0], n[L]))} dal ${Y[0]}`, `reports in ${Y[L]}, ${sgn(chg(n[0], n[L]))} since ${Y[0]}`)}</span><span class="tsp" data-vc="${r.vc}"></span>`;
        return r.id ? `<a class="rt-tile ready" href="${r.id}.html">${inner}</a>` : `<div class="rt-tile" aria-disabled="true">${inner}</div>`;
      }).join("")}</div></section>`).join("");
      tiles.querySelectorAll(".tsp").forEach((el) => spark(el, Y, vc.italy.n[el.dataset.vc], { h: 34 }));
    });
  }
})();
