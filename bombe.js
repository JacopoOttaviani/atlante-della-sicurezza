/* Dove esplodono le bombe a Roma: la mappa, l'elenco, i filtri e i grafici dell'approfondimento approfondimenti/bombe-a-roma.html
   (e del suo gemello inglese). È la mappa nata su jacopoottaviani.com/bombe-a-roma, portata nell'atlante con la stessa logica:
   episodi dalla cronaca, uno per riga in data/bombe/episodi.json, quelli della provincia in data/bombe/provincia.json.
   Gira accanto a vc.js, che sulla pagina disegna solo testata, ricerca e schede: per questo ogni id e ogni classe qui
   comincia con bb- (vc.js usa già #map, #tip, .chips, .bar). Il tema segue quello dell'atlante, senza pulsante. */
(async function () {
  const root = document.querySelector("[data-bb]");  // la sezione della mappa: data-bb è la cartella dei dati, relativa alla pagina
  if (!root) return;
  const $ = id => document.getElementById(id);
  const DATA = root.dataset.bb || "../data/bombe/";
  const YEARS = [];  // dal 2023 all'anno in cui finisce la linea del tempo: si riempie quando arrivano i dati (vedi «months» sotto)
  const CATS = ["Negozio o locale", "Palazzo o androne", "Abitazione privata", "Auto", "Sede politica, sociale o religiosa", "Istituzioni", "Altro"];
  /* lingua: <html lang> sceglie le frasi e i dati; la pagina inglese legge l'edizione inglese dei dati e la riporta sugli
     stessi campi. Categorie e precisione restano codici italiani dentro lo script. */
  const EN = document.documentElement.lang === "en";
  const CAT_EN = { "Negozio o locale": "Shop or venue", "Palazzo o androne": "Building or entrance hall", "Abitazione privata": "Private home",
    "Auto": "Car", "Sede politica, sociale o religiosa": "Political, social or religious premises", "Istituzioni": "Institutions", "Altro": "Other" };
  const PREC_EN = { civico: "street number", incrocio: "junction", luogo: "place", via: "street", stimato: "estimated", zona: "area" };
  const T = EN ? {
    data: "episodes-en.json", provData: "provincia-en.json",
    prov: "Province", provTitle: "Also show the episodes in the rest of the province of Rome", provSuffix: " · province of Rome",
    months: ["January","February","March","April","May","June","July","August","September","October","November","December"],
    mon: ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"],
    days: ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"],
    prec: {
      civico: "Point at the street number given.",
      incrocio: "Point at the junction given by the sources.",
      luogo: "Point at the place given by the sources.",
      via: "Approximate point on the street: the number is not reported, not on the map, or it is a private home.",
      stimato: "Point estimated between nearby street numbers in OpenStreetMap: it may be a few hundred metres out.",
      zona: "Approximate area: the sources do not give the street."
    },
    cat: CAT_EN,
    loadError: "The data could not be loaded.",
    reset: "Back to the starting view", resetLabel: "Back to the starting view: the whole of Rome",
    nameField: "name:en",
    one: "episode", many: "episodes",
    devices: (n, what) => `${n} devices (${what})`, devicesShort: n => `${n} devices`,
    injured: n => `${n} injured`, noInjured: "no one injured", dead: n => `${n} dead`,
    dateNote: " Date: ", openCard: ". Open the card", openMap: ". Show on the map",
    clusterLabel: (eps, years) => `Group of ${eps} close together (${years}). Zoom in`,
    clusterTip: (eps, years) => `<b>${eps}</b> close together<br>${years}<br>click to zoom in`,
    group: "Group", groupTitle: "Group episodes that are close together",
    all: "All", last6: "Last 6 months", none: "no episodes",
    last12: "In the last 12 months", last12Title: "Show only the episodes of the last 12 months (click again for the whole period)",
    play: "Play the episodes month by month", pause: "Pause",
    geo: "municipi.json", chAll: "All years",
    chSubAll: (e, upd) => `${e} from 2023 to ${upd}`, chSubYear: (e, y) => `${e} in ${y}`, chSubLast: (e, y, upTo) => `${e} in ${y}, up to ${upTo}`,
    chLegend: ["no episodes", "1–2", "3–7", "8 or more"],
    chLast12: "Last 12 months", chSub12: (e, from, to) => `${e} in the last 12 months, ${from} to ${to}`,
    chEmpty12: "No neighbourhood with two or more episodes in the last 12 months.",
    chEmpty: y => `No neighbourhood with two or more episodes in ${y}.`, chSingles: n => `${n} ${n === 1 ? "neighbourhood" : "neighbourhoods"} with a single episode not shown.`,
    chMapLabel: "Map of the 15 municipi of Rome with the number of episodes in each: ", chMunLabel: "Episodes by municipio: ",
    chQLabel: "Neighbourhoods with at least two episodes: "
  } : {
    data: "episodi.json", provData: "provincia.json",
    prov: "Provincia", provTitle: "Mostra anche gli episodi negli altri comuni della provincia di Roma", provSuffix: " · provincia di Roma",
    months: ["gennaio","febbraio","marzo","aprile","maggio","giugno","luglio","agosto","settembre","ottobre","novembre","dicembre"],
    mon: ["gen","feb","mar","apr","mag","giu","lug","ago","set","ott","nov","dic"],
    days: ["dom","lun","mar","mer","gio","ven","sab"],
    prec: {
      civico: "Punto al numero civico indicato.",
      incrocio: "Punto all'incrocio indicato dalle fonti.",
      luogo: "Punto sul luogo indicato dalle fonti.",
      via: "Punto indicativo sulla via: il civico non è riportato, non è nella mappa, o si tratta di un'abitazione privata.",
      stimato: "Punto stimato tra i numeri civici vicini presenti in OpenStreetMap: può spostarsi di qualche centinaio di metri.",
      zona: "Zona approssimativa: le fonti non indicano la via."
    },
    cat: {},
    loadError: "Non è stato possibile caricare i dati.",
    reset: "Torna alla vista iniziale", resetLabel: "Torna alla vista iniziale: tutta Roma",
    nameField: "name:it",
    one: "episodio", many: "episodi",
    devices: (n, what) => `${n} ordigni (${what})`, devicesShort: n => `${n} ordigni`,
    injured: n => `${n} ${n === 1 ? "ferito" : "feriti"}`, noInjured: "nessun ferito", dead: n => `${n} ${n === 1 ? "morto" : "morti"}`,
    dateNote: " Data: ", openCard: ". Apri la scheda", openMap: ". Apri sulla mappa",
    clusterLabel: (eps, years) => `Gruppo di ${eps} vicini (${years}). Ingrandisci`,
    clusterTip: (eps, years) => `<b>${eps}</b> vicini<br>${years}<br>clic per ingrandire`,
    group: "Raggruppa", groupTitle: "Raggruppa gli episodi vicini",
    all: "Tutto", last6: "Ultimi 6 mesi", none: "nessun episodio",
    last12: "Negli ultimi 12 mesi", last12Title: "Mostra solo gli episodi degli ultimi 12 mesi (un altro clic torna a tutto il periodo)",
    play: "Riproduci gli episodi mese per mese", pause: "Metti in pausa",
    geo: "municipi.json", chAll: "Tutti gli anni",
    chSubAll: (e, upd) => `${e} dal 2023 al ${upd}`, chSubYear: (e, y) => `${e} nel ${y}`, chSubLast: (e, y, upTo) => `${e} nel ${y}, fino al ${upTo}`,
    chLegend: ["nessun episodio", "1–2", "3–7", "8 o più"],
    chLast12: "Ultimi 12 mesi", chSub12: (e, from, to) => `${e} negli ultimi 12 mesi, da ${from} a ${to}`,
    chEmpty12: "Nessun quartiere con due o più episodi negli ultimi 12 mesi.",
    chEmpty: y => `Nessun quartiere con due o più episodi nel ${y}.`, chSingles: n => `${n} ${n === 1 ? "quartiere" : "quartieri"} con un unico episodio non ${n === 1 ? "visualizzato" : "visualizzati"}.`,
    chMapLabel: "Mappa dei 15 municipi di Roma con il numero di episodi in ciascuno: ", chMunLabel: "Episodi per municipio: ",
    chQLabel: "Quartieri con almeno due episodi: "
  };
  const CAT_CODE = Object.fromEntries(Object.entries(CAT_EN).map(([k, v]) => [v, k]));
  const PREC_CODE = Object.fromEntries(Object.entries(PREC_EN).map(([k, v]) => [v, k]));
  const fromEN = d => ({ id: d.id, data: d.date, ora: d.time, nota_data: d.date_note, quartiere: d.neighbourhood, municipio: d.municipio,
    indirizzo: d.address, precisione: PREC_CODE[d.precision], lat: d.lat, lon: d.lon, categoria: CAT_CODE[d.category], bersaglio: d.target,
    ordigno: d.device, ordigni: d.devices, feriti: d.injured, morti: d.killed, sintesi: d.summary,
    fonti: d.sources.map(f => ({ testata: f.outlet, titolo: f.title, data: f.date, url: f.url })) });
  const MESI = T.months, MES = T.mon, GIORNI = T.days, PREC = T.prec;
  const col = y => `var(--bb-y${y}, var(--ink-2))`;  // un anno senza colore resta grigio invece di sparire
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmtDate = (iso, long) => {
    const [y, m, d] = iso.split("-").map(Number);
    if (!d) return long ? `${MESI[m - 1]} ${y}` : `${MES[m - 1]} ${y}`;  // "AAAA-MM": le fonti danno il mese, non il giorno
    const dt = new Date(Date.UTC(y, m - 1, d));
    return long ? `${GIORNI[dt.getUTCDay()]} ${d} ${MESI[m - 1]} ${y}` : `${d} ${MES[m - 1]} ${y}`;
  };

  let data;
  try {
    data = await (await fetch(DATA + T.data, { cache: "no-cache" })).json();
    if (EN) data = data.map(fromEN);
  } catch (e) {
    $("bb-list").innerHTML = `<li class="bb-err">${T.loadError}</li>`;
    return;
  }
  /* la provincia: gli episodi negli altri comuni della provincia di Roma, sulla mappa quando il pulsante «Provincia» è acceso.
     cityData tiene su Roma la vista iniziale e i grafici per municipio. */
  const cityData = data.slice();
  try {
    let pv = await (await fetch(DATA + T.provData, { cache: "no-cache" })).json();
    if (EN) pv = pv.map(fromEN);
    pv.forEach(d => { d.prov = true; data.push(d); });
  } catch (e) {}
  data.forEach(d => { d.anno = +d.data.slice(0, 4); });

  /* i mesi da gennaio 2023 al più recente tra la data di aggiornamento (data-date di #bb-upd) e l'ultimo episodio: il filtro
     del periodo lavora sul loro indice, e YEARS li segue, così un episodio del dicembre 2026 o del 2027 compare invece di
     restare nascosto (come in 05a1a41 del progetto originale). */
  const updISO = $("bb-upd")?.dataset.date || "";
  const END = [updISO.slice(0, 7), ...data.map(d => d.data.slice(0, 7))].filter(s => /^\d{4}-\d{2}$/.test(s)).sort().pop();
  const [endY, endM] = END.split("-").map(Number);
  const months = [];
  for (let y = 2023; y <= endY; y++) {
    YEARS.push(y);
    for (let m = 1; m <= (y === endY ? endM : 12); m++) months.push(`${y}-${String(m).padStart(2, "0")}`);
  }
  const LAST = months.length - 1, LASTY = endY;
  /* la scala degli anni si allunga con loro: dal grigio chiaro del primo (--bb-lo) al nero dell'ultimo (--bb-hi), al contrario
     col tema scuro, a passi uguali; il numero dentro un segno è chiaro sui grigi scuri. Con i quattro anni dal 2023 al 2026
     sono gli stessi colori di bombe.css; un quinto anno li ridistribuisce, invece di chiedere un colore più scuro del nero. */
  YEARS.forEach((y, i) => {
    const f = YEARS.length > 1 ? i / (YEARS.length - 1) : 1;
    document.documentElement.style.setProperty(`--bb-y${y}`, `color-mix(in srgb, var(--bb-hi) ${(100 * f).toFixed(1)}%, var(--bb-lo))`);
    document.documentElement.style.setProperty(`--bb-t${y}`, f > 0.3 ? "var(--bb-thi)" : "var(--bb-tlo)");
  });
  const lgYears = root.querySelector(".bb-lg-years");  // la legenda della mappa elenca gli anni della linea del tempo
  if (lgYears) lgYears.innerHTML = YEARS.map(y => `<i style="--c:${col(y)}"></i>${y}`).join(" ");
  data.forEach(d => { d.mi = months.indexOf(d.data.slice(0, 7)); });

  const state = { lo: 0, hi: LAST, cats: new Set(CATS), cluster: true, prov: /[?&]provincia=1\b/.test(location.search) && data.some(d => d.prov) };
  const inLayer = d => state.prov || !d.prov;
  const inTime = d => d.mi >= state.lo && d.mi <= state.hi;
  const visible = d => inLayer(d) && inTime(d) && state.cats.has(d.categoria);

  /* ── la mappa: MapLibre + OpenFreeMap (senza chiave), positron col tema chiaro, dark col tema scuro ── */
  const dark = matchMedia("(prefers-color-scheme: dark)");
  const isDark = () => document.documentElement.dataset.theme === "dark" || (document.documentElement.dataset.theme !== "light" && dark.matches);
  const styleURL = () => `https://tiles.openfreemap.org/styles/${isDark() ? "dark" : "positron"}`;
  const lons = cityData.map(d => d.lon), lats = cityData.map(d => d.lat);
  const provBounds = [[Math.min(...data.map(d => d.lon)), Math.min(...data.map(d => d.lat))], [Math.max(...data.map(d => d.lon)), Math.max(...data.map(d => d.lat))]];
  const map = new maplibregl.Map({
    container: "bb-map", style: styleURL(),
    bounds: [[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]],
    fitBoundsOptions: { padding: 40 }, minZoom: 8, maxZoom: 18, dragRotate: false, pitchWithRotate: false, scrollZoom: false,
    attributionControl: { compact: true }
  });
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-left");
  map.getContainer().append($("bb-legend"));
  new ResizeObserver(() => map.resize()).observe(map.getContainer());
  // la vista iniziale: tutta la città con tutti gli episodi
  const homeBounds = [[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]];
  map.addControl({
    onAdd() {
      const c = document.createElement("div");
      c.className = "maplibregl-ctrl maplibregl-ctrl-group bb-zoomreset";
      c.innerHTML = `<button type="button" title="${T.reset}" aria-label="${T.resetLabel}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/><circle cx="12" cy="12" r="2.4"/></svg></button>`;
      c.querySelector("button").addEventListener("click", () => {
        card.remove(); tt.remove();
        map.fitBounds(state.prov ? provBounds : homeBounds, { padding: 40, duration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 700 });
      });
      return c;
    },
    onRemove() {}
  }, "top-left");
  // il tema del sistema (o data-theme) cambia la base; diff:false ricarica lo stile, e «style.load» qui sotto rimette gli episodi
  let styleNow = styleURL();
  const restyle = () => { if (styleURL() !== styleNow) { styleNow = styleURL(); map.setStyle(styleNow, { diff: false }); } };
  dark.addEventListener("change", restyle);
  new MutationObserver(restyle).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  // i nomi dei luoghi nella lingua della pagina, dove OpenStreetMap li ha (lo stile li dà in latino o in inglese)
  map.on("styledata", () => {
    for (const l of map.getStyle().layers) {
      if (l.type !== "symbol") continue;
      if (/^label_country/.test(l.id) && map.getLayoutProperty(l.id, "visibility") !== "none") { map.setLayoutProperty(l.id, "visibility", "none"); continue; }  // «Città del Vaticano» coprirebbe «Roma»
      const tf = map.getLayoutProperty(l.id, "text-field");
      if (tf && JSON.stringify(tf).includes("name") && !JSON.stringify(tf).includes(T.nameField)) {
        map.setLayoutProperty(l.id, "text-field", ["coalesce", ["get", T.nameField], ["get", "name"]]);
      }
    }
  });
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const narrow = () => innerWidth <= 920;
  const plural = n => `${n} ${n === 1 ? T.one : T.many}`;

  // un segno per luogo: gli episodi nello stesso punto lo condividono
  const places = new Map();
  data.forEach(d => {
    const k = d.lat.toFixed(5) + "," + d.lon.toFixed(5);
    if (!places.has(k)) places.set(k, []);
    places.get(k).push(d);
  });

  const popupHTML = eps => eps.slice().sort((a, b) => b.data.localeCompare(a.data)).map(d => {
    const meta = [d.ordigni > 1 ? T.devices(d.ordigni, esc(d.ordigno)) : esc(d.ordigno)];
    meta.push(d.feriti ? T.injured(d.feriti) : T.noInjured);
    if (d.morti) meta.push(T.dead(d.morti));
    const src = d.fonti.map(f => `<li><a href="${esc(f.url)}" target="_blank" rel="noopener"><b>${esc(f.testata)}</b> · <span lang="it">${esc(f.titolo)}</span></a> <time datetime="${esc(f.data)}">${fmtDate(f.data)}</time></li>`).join("");
    return `<article class="bb-pop">
      <p class="bb-pd">${fmtDate(d.data, true)}${d.ora ? " · " + esc(d.ora) : ""}${d.nota_data ? ` <span title="${esc(d.nota_data)}">*</span>` : ""}</p>
      <h3>${esc(d.bersaglio)}</h3>
      <p class="bb-pl">${esc(d.indirizzo)} — ${esc(d.quartiere)}${d.municipio ? " · " + esc(d.municipio) : ""}${d.prov ? T.provSuffix : ""}</p>
      <p class="bb-pm"><span>${meta.join("</span><span>")}</span></p>
      <p class="bb-px">${esc(d.sintesi)}</p>
      <p class="bb-pp">${PREC[d.precisione] || ""}${d.nota_data ? T.dateNote + esc(d.nota_data) + "." : ""}</p>
      <ul class="bb-src">${src}</ul>
    </article>`;
  }).join("");

  const card = new maplibregl.Popup({ className: "bb-card", offset: 14, maxWidth: "320px", focusAfterOpen: false });
  const tt = new maplibregl.Popup({ className: "bb-tt", offset: 14, closeButton: false, closeOnClick: false });
  const showTip = (lngLat, html) => { if (!card.isOpen() || !card.getLngLat().equals(lngLat)) tt.setLngLat(lngLat).setHTML(html).addTo(map); };

  /* i segni dei luoghi: fatti una volta, messi sulla mappa dal raggruppamento qui sotto quando il luogo non è dentro un gruppo */
  const markers = [], byKey = new Map();
  places.forEach((eps, key) => {
    const btn = document.createElement("button");
    btn.type = "button"; btn.className = "bb-mkb";
    const m = new maplibregl.Marker({ element: btn }).setLngLat([eps[0].lon, eps[0].lat]);
    const shownEps = () => eps.filter(visible).sort((a, b) => b.data.localeCompare(a.data));
    const label = () => shownEps().map(d => `${fmtDate(d.data)} · ${d.quartiere} · ${d.bersaglio}`);
    m.eps = eps; m.key = key;
    m.open = moved => {
      tt.remove();
      if (narrow() && !moved) {  // sul telefono il punto sale nella parte alta della mappa, così la scheda ci sta sotto
        map.once("moveend", () => m.open(true));
        map.easeTo({ center: m.getLngLat(), offset: [0, -map.getContainer().clientHeight * 0.32], duration: reduced.matches ? 0 : 400 });
        return;
      }
      card.setLngLat(m.getLngLat()).setHTML(popupHTML(shownEps())).addTo(map);
    };
    m.refresh = () => {
      const shown = shownEps(), n = shown.length;
      const top = shown[0] || eps[0];
      const cls = ["bb-mk", n > 1 ? "is-multi" : "", eps[0].precisione === "zona" ? "is-zone" : "", eps[0].prov ? "is-prov" : ""].join(" ");
      btn.innerHTML = `<span class="${cls}" style="--c:${col(top.anno)};--tc:var(--bb-t${top.anno})">${n > 1 ? n : ""}</span>`;
      btn.dataset.label = label().join("; ") + T.openCard;
      btn.setAttribute("aria-label", btn.dataset.label);
      btn.style.zIndex = eps[0].prov ? 11 : top.anno - 2020;  // gli anni più recenti sopra i più vecchi; gruppi a 10, quadrati della provincia a 11, schede a 20
    };
    btn.addEventListener("click", e => { e.stopPropagation(); m.open(); });
    btn.addEventListener("mouseenter", () => showTip(m.getLngLat(), label().map(esc).join("<br>")));
    btn.addEventListener("mouseleave", () => tt.remove());
    markers.push(m); byKey.set(key, m);
  });

  /* ── raggruppamento: MapLibre raggruppa i luoghi visibili; gruppi e luoghi sono segni HTML ── */
  const CLUSTER_MAX = 14;  // dallo zoom 15 ogni luogo ha il suo segno
  const geojson = () => ({
    type: "FeatureCollection",
    features: [...places].filter(([key, eps]) => !eps[0].prov).map(([key, eps]) => {  // i luoghi della provincia non entrano nei gruppi di Roma
      const shown = eps.filter(visible), props = { key, n: shown.length };
      YEARS.forEach(y => { props["y" + y] = shown.filter(d => d.anno === y).length; });
      return { type: "Feature", geometry: { type: "Point", coordinates: [eps[0].lon, eps[0].lat] }, properties: props };
    }).filter(f => f.properties.n)
  });
  const clusterProps = { n: ["+", ["get", "n"]] };
  YEARS.forEach(y => { clusterProps["y" + y] = ["+", ["get", "y" + y]]; });
  let clusterCache = new Map(), onMap = new Map();
  map.on("style.load", () => {
    if (map.getSource("ep")) return;
    onMap.forEach((m, id) => { if (id[0] === "c") { m.remove(); onMap.delete(id); } });  // dopo un cambio di stile gli id dei gruppi ripartono
    clusterCache = new Map();
    map.addSource("ep", { type: "geojson", data: geojson(), cluster: true, clusterRadius: 42, clusterMaxZoom: CLUSTER_MAX, clusterProperties: clusterProps });
    map.addLayer({ id: "ep-anchor", type: "circle", source: "ep", paint: { "circle-radius": 0, "circle-opacity": 0, "circle-stroke-opacity": 0 } });  // tiene la fonte caricata
  });

  function clusterMarker(p, coords) {
    const btn = document.createElement("button");
    btn.type = "button"; btn.className = "bb-clb";
    const n = p.n, size = Math.round(Math.min(58, 24 + 7 * Math.sqrt(n)));
    let acc = 0;
    const stops = YEARS.filter(y => p["y" + y]).map(y => { const a = acc; acc += p["y" + y] / n * 100; return `${col(y)} ${a.toFixed(1)}% ${acc.toFixed(1)}%`; });
    btn.innerHTML = `<span class="bb-cl" style="--s:${size}px;background:conic-gradient(${stops.join(",")})"><b>${n}</b></span>`;
    const byYear = YEARS.slice().reverse().filter(y => p["y" + y]).map(y => `${y}: ${p["y" + y]}`).join(" · ");
    const m = new maplibregl.Marker({ element: btn }).setLngLat(coords);
    btn.dataset.label = T.clusterLabel(plural(n), byYear);
    btn.addEventListener("click", async e => {
      e.stopPropagation(); tt.remove();
      let z = map.getZoom() + 2;
      try { z = await map.getSource("ep").getClusterExpansionZoom(p.cluster_id); } catch (err) {}
      map.easeTo({ center: coords, zoom: Math.min(z + 0.3, 17), duration: reduced.matches ? 0 : 500 });
    });
    btn.addEventListener("mouseenter", () => showTip(m.getLngLat(), T.clusterTip(plural(n), byYear)));
    btn.addEventListener("mouseleave", () => tt.remove());
    return m;
  }
  function drawMarkers() {
    const next = new Map();
    if (!state.cluster) {
      markers.forEach(m => { if (m.eps.some(visible)) next.set("p" + m.key, m); });
    } else {
      if (!map.getSource("ep") || !map.isSourceLoaded("ep")) return;
      for (const f of map.querySourceFeatures("ep")) {
        const p = f.properties;
        if (p.cluster) {
          const id = "c" + p.cluster_id;
          if (next.has(id)) continue;
          if (!clusterCache.has(id)) clusterCache.set(id, clusterMarker(p, f.geometry.coordinates));
          next.set(id, clusterCache.get(id));
        } else if (byKey.has(p.key) && !next.has("p" + p.key)) {
          next.set("p" + p.key, byKey.get(p.key));
        }
      }
      markers.forEach(m => { if (m.eps[0].prov && m.eps.some(visible)) next.set("p" + m.key, m); });  // i luoghi della provincia: sempre da soli
    }
    for (const [id, m] of onMap) if (!next.has(id)) m.remove();
    for (const [id, m] of next) if (!onMap.has(id)) {
      m.addTo(map);
      m.getElement().setAttribute("aria-label", m.getElement().dataset.label);  // addTo lo riporta a «Map marker»
    }
    onMap = next;
  }
  map.on("render", drawMarkers);
  // «Negli ultimi 12 mesi», in cima ai pulsanti della mappa (lo stesso blocco di «Raggruppa» e «Provincia»): acceso, il filtro
  // del periodo salta agli ultimi dodici mesi della linea del tempo; un altro clic torna a tutto il periodo. È premuto ogni
  // volta che il periodo è esattamente quei dodici mesi, comunque ci si arrivi (lo tiene allineato renderTime). Come
  // nell'originale (6de211c del sito personale).
  const L12 = [Math.max(0, LAST - 11), LAST];
  let last12Btn = null;
  map.addControl({
    onAdd() {
      const c = document.createElement("div");
      c.className = "maplibregl-ctrl maplibregl-ctrl-group bb-cltoggle bb-lasttoggle";
      c.innerHTML = `<button type="button" aria-pressed="false" title="${T.last12Title}"><svg class="bb-lastico" viewBox="0 0 20 18" aria-hidden="true" style="--yl:${col(LASTY)}"><rect x="1.6" y="2.6" width="16.8" height="14.4" rx="1.6" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M1.6 6.9h16.8" stroke="currentColor" stroke-width="1.8"/><path d="M6 .9v3.4M14 .9v3.4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><text x="10" y="15.3" text-anchor="middle">12</text></svg>${T.last12}</button>`;
      last12Btn = c.querySelector("button");
      last12Btn.addEventListener("click", () => {
        stopPlay();
        const on = state.lo === L12[0] && state.hi === L12[1];
        setRange(...(on ? [0, LAST] : L12));
      });
      return c;
    },
    onRemove() {}
  }, "top-right");
  // un comando sulla mappa per accendere e spegnere il raggruppamento
  map.addControl({
    onAdd() {
      const c = document.createElement("div");
      c.className = "maplibregl-ctrl maplibregl-ctrl-group bb-cltoggle";
      c.innerHTML = `<button type="button" aria-pressed="true" title="${T.groupTitle}"><span class="bb-cld" aria-hidden="true"><b></b></span>${T.group}</button>`;
      const b = c.querySelector("button");
      b.addEventListener("click", () => {
        state.cluster = !state.cluster;
        b.setAttribute("aria-pressed", state.cluster);
        tt.remove(); drawMarkers();
      });
      return c;
    },
    onRemove() {}
  }, "top-right");
  // il pulsante della provincia, unito a «Raggruppa» sotto di lui: acceso, la mappa aggiunge i quadrati e si allarga per mostrarli
  if (data.some(d => d.prov)) {
    map.addControl({
      onAdd() {
        const c = document.createElement("div");
        c.className = "maplibregl-ctrl maplibregl-ctrl-group bb-cltoggle bb-provtoggle";
        c.innerHTML = `<button type="button" aria-pressed="${state.prov}" title="${T.provTitle}"><svg class="bb-provico" viewBox="0 0 20 18" aria-hidden="true"><circle cx="8" cy="8" r="6.6" fill="none" stroke="currentColor" stroke-width="2.1" stroke-dasharray="2.8 2"/><circle cx="8" cy="8" r="2.4" fill="currentColor"/><rect x="11.6" y="9.6" width="7.6" height="7.6" rx="1.2" fill="var(--bb-y2025)" stroke="var(--surface)" stroke-width="1.2"/></svg>${T.prov}</button>`;
        const b = c.querySelector("button");
        b.addEventListener("click", () => {
          state.prov = !state.prov;
          b.setAttribute("aria-pressed", state.prov);
          root.classList.toggle("bb-show-prov", state.prov);
          update();
          map.fitBounds(state.prov ? provBounds : homeBounds, { padding: 40, duration: reduced.matches ? 0 : 700 });
        });
        return c;
      },
      onRemove() {}
    }, "top-right");
    root.classList.toggle("bb-show-prov", state.prov);
    if (state.prov) map.once("load", () => map.fitBounds(provBounds, { padding: 40, duration: 0 }));
  }
  function refreshClusters() {
    const src = map.getSource("ep");
    if (!src) return;
    onMap.forEach((m, id) => { if (id[0] === "c") { m.remove(); onMap.delete(id); } });
    clusterCache = new Map();
    src.setData(geojson());
  }

  /* ── cosa è stato colpito ── */
  const catsEl = $("bb-cats");
  const chip = (label, n, on, onclick) => {
    const b = document.createElement("button");
    b.className = "bb-chip"; b.type = "button"; b.setAttribute("aria-pressed", on);
    b.innerHTML = `<span>${esc(label)}</span><span class="bb-n">${n}</span>`;
    b.addEventListener("click", onclick);
    return b;
  };
  const toggle = (set, v, all) => {
    // il primo clic isola un valore; poi i clic aggiungono o tolgono; svuotando si torna a tutti
    if (set.size === all.length) { set.clear(); set.add(v); }
    else if (set.has(v)) { set.delete(v); if (!set.size) all.forEach(x => set.add(x)); }
    else set.add(v);
  };
  function renderChips() {
    catsEl.innerHTML = "";
    CATS.filter(c => data.some(d => d.categoria === c)).forEach(c => catsEl.append(chip(T.cat[c] || c, data.filter(d => d.categoria === c && inTime(d) && inLayer(d)).length, state.cats.has(c), () => { toggle(state.cats, c, CATS); update(); })));
  }

  /* ── il periodo: istogramma dei mesi con due maniglie ── */
  const track = $("bb-tf-track"), hist = $("bb-tf-hist"), tip = $("bb-tf-tip");
  const loIn = $("bb-tf-lo"), hiIn = $("bb-tf-hi");
  [loIn, hiIn].forEach(i => { i.max = LAST; });
  const TW = 16, HB = 62;  // larghezza della maniglia (il suo centro va da TW/2 a larghezza-TW/2), altezza delle barre
  const monthName = i => { const [y, m] = months[i].split("-").map(Number); return `${MESI[m - 1]} ${y}`; };
  const PRESETS = [[T.all, 0, LAST], ...YEARS.map(y => [String(y), months.indexOf(`${y}-01`), y === LASTY ? LAST : months.indexOf(`${y}-12`)]), [T.last6, LAST - 5, LAST]];
  const presetsEl = $("bb-tf-presets");
  PRESETS.forEach(([label, lo, hi]) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = label; b.dataset.lo = lo; b.dataset.hi = hi;
    b.addEventListener("click", () => { stopPlay(); setRange(lo, hi); });
    presetsEl.append(b);
  });
  function setRange(lo, hi) {
    state.lo = Math.max(0, Math.min(lo, hi)); state.hi = Math.min(LAST, Math.max(lo, hi));
    update();
  }
  loIn.addEventListener("input", () => { stopPlay(); if (+loIn.value > state.hi) loIn.value = state.hi; setRange(+loIn.value, state.hi); });
  hiIn.addEventListener("input", () => { stopPlay(); if (+hiIn.value < state.lo) hiIn.value = state.lo; setRange(state.lo, +hiIn.value); });
  [loIn, hiIn].forEach(i => {
    i.addEventListener("focus", () => hist.querySelector(i === loIn ? ".hb-lo" : ".hb-hi")?.classList.add("is-focus"));
    i.addEventListener("blur", () => hist.querySelectorAll(".hb-handle").forEach(h => h.classList.remove("is-focus")));
  });
  function renderTime() {
    const W = track.clientWidth, step = Math.max(0, (W - TW) / LAST), bw = Math.max(2, step - 2);  // la traccia può misurare 0 mentre l'impaginazione cambia
    const x = i => TW / 2 + i * step;
    const counts = months.map((k, i) => data.filter(d => d.mi === i && state.cats.has(d.categoria) && inLayer(d)).length);
    const max = Math.max(1, ...counts);
    let s = `<rect class="hb-sel" x="${x(state.lo) - step / 2}" y="0" width="${(state.hi - state.lo + 1) * step}" height="${HB}"/>`;
    YEARS.forEach(y => { const i = months.indexOf(`${y}-01`); s += `<line class="hb-tick" x1="${x(i) - step / 2}" x2="${x(i) - step / 2}" y1="0" y2="${HB + 4}"/><text class="hb-axis" x="${x(i) - step / 2 + 3}" y="${HB + 15}">${y}</text>`; });
    months.forEach((k, i) => {
      const h = counts[i] ? Math.max(3, counts[i] / max * (HB - 6)) : 0, y = +k.slice(0, 4);
      const fill = i >= state.lo && i <= state.hi ? col(y) : "var(--bb-off)";
      if (h) s += `<rect class="hb-bar" x="${(x(i) - bw / 2).toFixed(1)}" y="${(HB - h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" fill="${fill}"/>`;
    });
    s += `<line class="hb-base" x1="0" x2="${W}" y1="${HB + .5}" y2="${HB + .5}"/>`;
    [["hb-lo", state.lo, -1], ["hb-hi", state.hi, 1]].forEach(([c, i, side]) => {
      const hx = x(i) + side * step / 2;
      const focused = document.activeElement === (c === "hb-lo" ? loIn : hiIn) ? " is-focus" : "";
      s += `<g class="hb-handle ${c}${focused}"><line x1="${hx}" x2="${hx}" y1="0" y2="${HB}"/><rect x="${hx - 4}" y="${HB / 2 - 9}" width="8" height="18" rx="1"/></g>`;
    });
    months.forEach((k, i) => { s += `<rect class="hb-hit" data-i="${i}" x="${x(i) - step / 2}" y="0" width="${step}" height="${HB}"/>`; });
    hist.setAttribute("viewBox", `0 0 ${W} ${track.clientHeight}`);
    hist.innerHTML = s;
    loIn.value = state.lo; hiIn.value = state.hi;
    loIn.style.zIndex = state.lo >= LAST - 1 ? 3 : 2; hiIn.style.zIndex = state.lo >= LAST - 1 ? 2 : 3;  // tutte e due le maniglie restano afferrabili agli estremi
    loIn.setAttribute("aria-valuetext", monthName(state.lo)); hiIn.setAttribute("aria-valuetext", monthName(state.hi));
    hist.querySelectorAll(".hb-hit").forEach(r => {
      const i = +r.dataset.i;
      r.addEventListener("mouseenter", () => {
        tip.innerHTML = `${monthName(i)} · <b>${counts[i]}</b> ${counts[i] === 1 ? T.one : T.many}`;
        tip.style.left = Math.min(W - 80, Math.max(80, x(i))) + "px"; tip.style.top = "-6px"; tip.style.display = "block";
      });
      r.addEventListener("mouseleave", () => { tip.style.display = "none"; });
      r.addEventListener("click", () => { stopPlay(); setRange(i, i); });  // un clic su un mese sceglie quel mese
    });
    const n = data.filter(visible).length;
    $("bb-tf-range").innerHTML = (state.lo === state.hi ? monthName(state.lo) : `${monthName(state.lo)} – ${monthName(state.hi)}`) + `<small>${plural(n)}</small>`;
    presetsEl.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", +b.dataset.lo === state.lo && +b.dataset.hi === state.hi));
    last12Btn?.setAttribute("aria-pressed", state.lo === L12[0] && state.hi === L12[1]);
  }
  addEventListener("resize", renderTime);

  /* ── riproduci: il periodo cresce mese per mese dal suo inizio; gli episodi di ogni mese esplodono sulla mappa ── */
  const playBtn = $("bb-tf-play");
  const PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3.5v17l14-8.5z"/></svg>';
  const PAUSE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3.5h5v17H5zM14 3.5h5v17h-5z"/></svg>';
  const STAR = "M0,-12 L2.6,-4.2 L10.4,-6 L5,0 L10.4,6 L2.6,4.2 L0,12 L-2.6,4.2 L-10.4,6 L-5,0 L-10.4,-6 L-2.6,-4.2Z";
  const playMonth = document.createElement("div");
  playMonth.className = "bb-playm"; playMonth.setAttribute("aria-hidden", "true");
  map.getContainer().append(playMonth);
  let timer = null, playEnd = LAST;
  playBtn.innerHTML = PLAY;
  function boom(d) {
    const el = document.createElement("div");
    el.className = "bb-boom"; el.style.setProperty("--c", col(d.anno));
    el.innerHTML = `<span class="bb-ring"></span><svg viewBox="-13 -13 26 26"><path d="${STAR}"/></svg>`;
    const m = new maplibregl.Marker({ element: el }).setLngLat([d.lon, d.lat]).addTo(map);
    el.removeAttribute("aria-label"); el.setAttribute("aria-hidden", "true");
    setTimeout(() => m.remove(), reduced.matches ? 700 : 1500);
  }
  function showMonth(i) {
    const eps = data.filter(d => d.mi === i && state.cats.has(d.categoria) && inLayer(d));
    playMonth.innerHTML = `${monthName(i)}<small>${eps.length ? plural(eps.length) : T.none}</small>`;
    playMonth.classList.add("is-on");
    eps.forEach(boom);
  }
  function stopPlay() {
    if (!timer) return;
    clearInterval(timer); timer = null;
    playBtn.innerHTML = PLAY; playBtn.setAttribute("aria-pressed", "false"); playBtn.setAttribute("aria-label", T.play);
    setTimeout(() => { if (!timer) playMonth.classList.remove("is-on"); }, 1200);
  }
  function startPlay() {
    // riproduce il periodo scelto dal suo primo mese (tutto il periodo se è scelto un solo mese)
    const start = state.lo === state.hi ? 0 : state.lo;
    playEnd = state.lo === state.hi ? LAST : state.hi;
    playBtn.innerHTML = PAUSE; playBtn.setAttribute("aria-pressed", "true"); playBtn.setAttribute("aria-label", T.pause);
    setRange(start, start); showMonth(start);
    timer = setInterval(() => {
      if (state.hi >= playEnd) { stopPlay(); return; }
      setRange(state.lo, state.hi + 1); showMonth(state.hi);
    }, 650);
  }
  playBtn.addEventListener("click", () => (timer ? stopPlay() : startPlay()));

  /* ── l'elenco ── */
  const listEl = $("bb-list");
  // «Tor Bella Monaca (Torre Gaia)»: il nome principale grande, il dettaglio tra parentesi su una riga più piccola
  const quartiereHTML = q => { const m = q.match(/^(.*?)\s*\((.+)\)$/); return m ? `${esc(m[1])}<small>${esc(m[2])}</small>` : esc(q); };
  function renderList(shown) {
    $("bb-list-n").textContent = plural(shown.length);
    listEl.innerHTML = shown.slice().sort((a, b) => (b.data + (b.ora || "")).localeCompare(a.data + (a.ora || ""))).map(d =>
      `<li class="bb-item" data-id="${d.id}"><button type="button" aria-label="${esc(fmtDate(d.data, true) + ", " + d.quartiere + ": " + d.bersaglio + T.openMap)}">
        <span class="bb-sw${d.prov ? " is-sq" : ""}" style="--c:${col(d.anno)}"></span><span class="bb-d">${fmtDate(d.data)}</span>
        <span class="bb-q">${quartiereHTML(d.quartiere)}</span>
        <span class="bb-t">${esc(d.bersaglio)}</span><span class="bb-s">${esc(d.indirizzo)} · ${esc(d.ordigni > 1 ? T.devicesShort(d.ordigni) : d.ordigno)}</span>
      </button></li>`).join("");
  }
  listEl.addEventListener("click", e => {
    const li = e.target.closest(".bb-item"); if (!li) return;
    const m = markers.find(m => m.eps.some(d => d.id === li.dataset.id)); if (!m) return;
    listEl.querySelectorAll(".bb-item.is-on").forEach(x => x.classList.remove("is-on")); li.classList.add("is-on");
    if (narrow()) $("bb-map").scrollIntoView({ behavior: reduced.matches ? "auto" : "smooth", block: "start" });
    map.once("moveend", () => m.open(true));
    map.flyTo({ center: m.getLngLat(), zoom: Math.max(map.getZoom(), CLUSTER_MAX + 1.2), offset: [0, narrow() ? -map.getContainer().clientHeight * 0.32 : 0], duration: reduced.matches ? 0 : 900, essential: false });
  });

  /* ── il contatore: da zero all'apertura, poi scorre a ogni nuovo valore ── */
  function countTo(el, to) {
    const from = el.dataset.v === undefined ? 0 : +el.dataset.v, first = el.dataset.v === undefined;
    el.dataset.v = to;
    cancelAnimationFrame(el._raf);
    if (reduced.matches || from === to) { el.textContent = to; return; }
    const dur = first ? 1600 : 450, t0 = performance.now();
    const step = t => {
      const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3);  // ease-out
      el.textContent = Math.round(from + (to - from) * e);
      if (k < 1) el._raf = requestAnimationFrame(step);
    };
    el._raf = requestAnimationFrame(step);
  }

  /* ── aggiorna ── */
  function update() {
    const shown = data.filter(visible);
    card.remove(); tt.remove();
    markers.forEach(m => m.refresh());
    refreshClusters();
    countTo($("bb-n"), shown.length);
    renderChips(); renderTime(); renderList(shown);
  }
  update();

  /* ── i grafici per municipio e per quartiere, con i loro pulsanti degli anni (un anno alla volta, indipendenti dai filtri
     della mappa). I nomi dei quartieri sono quelli dei dati, senza la parte tra parentesi («Acilia (San Giorgio)» conta
     come Acilia; «Tuscolano (Don Bosco)» come Don Bosco). Le scale delle barre restano quelle di tutti gli anni, così gli
     anni si confrontano. ── */
  const sec = $("bb-grafici");
  if (!sec) return;
  const ROM = "I II III IV V VI VII VIII IX X XI XII XIII XIV XV".split(" ");
  const NS = "http://www.w3.org/2000/svg";
  const el = (t, a, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  const epN = n => `${n} ${n === 1 ? T.one : T.many}`;
  const qName = q => q === "Tuscolano (Don Bosco)" ? "Don Bosco" : q.replace(/\s*\(.*\)$/, "");
  const upd = ($("bb-upd")?.textContent || "").trim();
  // «Ultimi 12 mesi» (sel "12") conta gli episodi degli stessi dodici mesi del tasto sulla mappa, L12; per le barre impilate
  // restano divisi per anno, con le chiavi "w2025", "w2026"…, mentre le scale restano quelle di tutti gli anni
  let sel = "all";
  const act = () => sel === "all" ? YEARS : sel === "12" ? YEARS.map(y => "w" + y) : [+sel];
  const inL12 = d => d.mi >= L12[0] && d.mi <= L12[1];
  const yearOf = k => String(k).replace("w", "");
  const cnt = o => act().reduce((s, y) => s + (o[y] || 0), 0);
  const all = o => YEARS.reduce((s, y) => s + (o[y] || 0), 0);
  const byM = Object.fromEntries(ROM.map(r => [r, {}])), byQ = new Map(), perYear = {};
  for (const d of cityData) {
    const r = String(d.municipio).replace("Municipio ", ""), q = qName(d.quartiere);
    if (!byQ.has(q)) byQ.set(q, { q, r });
    const o = byQ.get(q);
    for (const k of inL12(d) ? [d.anno, "w" + d.anno] : [d.anno]) {
      perYear[k] = (perYear[k] || 0) + 1;
      if (byM[r]) byM[r][k] = (byM[r][k] || 0) + 1;
      o[k] = (o[k] || 0) + 1;
    }
  }
  const nice = v => { for (const s of [1, 2, 3, 5, 10, 20, 50]) { const m = Math.max(s, Math.ceil(v / s) * s); if (m / s <= 6) return [m, s]; } return [v, v]; };
  const [munMax, munStep] = nice(Math.max(...ROM.map(r => all(byM[r]))));
  const [qMax, qStep] = nice(Math.max(...[...byQ.values()].map(all)));

  const chTip = document.createElement("div"); chTip.className = "bb-chtip"; document.body.append(chTip);
  const show = (e, html) => {
    chTip.innerHTML = html; chTip.style.display = "block";
    const w = chTip.offsetWidth, h = chTip.offsetHeight; let x = e.clientX + 14, y = e.clientY + 14;
    if (x + w > innerWidth - 8) x = e.clientX - w - 14; if (y + h > innerHeight - 8) y = e.clientY - h - 14;
    chTip.style.left = x + "px"; chTip.style.top = y + "px";
  };
  const hide = () => { chTip.style.display = "none"; };
  const yrs = o => {
    if (sel !== "all" && sel !== "12") return "";
    const p = sel === "12" ? "w" : "";
    return "<br>" + YEARS.filter(y => o[p + y]).map(y => `${y}: ${o[p + y]}`).join(" · ");
  };

  const yb = $("bb-ch-years");
  const CAL = `<svg class="bb-lastico" viewBox="0 0 20 18" aria-hidden="true" style="--yl:${col(LASTY)}"><rect x="1.6" y="2.6" width="16.8" height="14.4" rx="1.6" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M1.6 6.9h16.8" stroke="currentColor" stroke-width="1.8"/><path d="M6 .9v3.4M14 .9v3.4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><text x="10" y="15.3" text-anchor="middle">12</text></svg>`;
  yb.innerHTML = [["all", T.chAll, cityData.length], ...YEARS.map(y => [String(y), String(y), perYear[y] || 0]), ["12", T.chLast12, YEARS.reduce((s, y) => s + (perYear["w" + y] || 0), 0)]]
    .map(([k, l, n]) => `<button type="button" class="bb-ych" data-y="${k}" aria-pressed="${k === "all"}">${k === "all" ? "" : k === "12" ? CAL : `<span class="bb-sw" style="--c:${col(k)}"></span>`}${l} <span class="bb-n">${n}</span></button>`).join("");
  yb.addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; sel = b.dataset.y; render(); });

  /* la carta dei municipi: grigio per numero di episodi (0, 1-2, 3-7, 8 o più), un punto per episodio nel colore del suo anno;
     data/bombe/municipi.json viene da pipeline/make_municipi_svg.py del progetto originale, con la proiezione usata qui sotto.
     Testi, punti e bordi si ridimensionano per tenere la loro misura in pixel. */
  const bin = n => n === 0 ? 0 : n <= 2 ? 1 : n <= 7 ? 2 : 3;
  $("bb-ch-legend").innerHTML = T.chLegend.map((l, i) => `<span><i style="--c:var(--bb-m${i})"></i>${l}</span>`).join("");
  let geo = null;
  try { geo = await (await fetch(DATA + T.geo, { cache: "no-cache" })).json(); } catch (e) { $("bb-ch-map-cell").hidden = true; }
  const mapSvg = $("bb-ch-map"), M = {};
  if (geo) {
    mapSvg.setAttribute("viewBox", `0 0 ${geo.w} ${geo.h}`);
    const P = geo.proj, xy = d => [P.pad + (d.lon - P.minlon) * P.c * P.k, P.pad + (P.maxlat - d.lat) * P.k];
    const g = el("g", {}, mapSvg);
    for (const r of ROM) {
      const a = el("g", { class: "bb-chm", tabindex: 0 }, g);
      const p = el("path", { d: geo.municipi[r].d }, a);
      const html = () => {
        const o = byM[r], n = cnt(o), qs = [...byQ.values()].filter(q => q.r === r && cnt(q)).map(q => esc(q.q));
        return `<b>Municipio ${r}</b><br>${epN(n)}${n ? yrs(o) + `<br><span class="bb-chq">${qs.join(", ")}</span>` : ""}`;
      };
      a.addEventListener("mousemove", e => show(e, html())); a.addEventListener("mouseleave", hide);
      M[r] = { a, p };
    }
    const pg = el("g", {}, mapSvg);
    M.pts = cityData.filter(d => isFinite(d.lat) && isFinite(d.lon)).map(d => { const [x, y] = xy(d); return { y: d.anno, w: inL12(d), c: el("circle", { class: "bb-chpt", cx: x.toFixed(1), cy: y.toFixed(1), fill: col(d.anno) }, pg) }; });
    const lg = el("g", {}, mapSvg);
    for (const r of ROM) {
      const m = geo.municipi[r], t = el("text", { class: "bb-chlab", x: m.lx, y: m.ly }, lg);
      t.append(r + " "); M[r].n = el("tspan", { class: "bb-n" }, t); M[r].t = t;
    }
  }
  function scaleMap() {
    if (!geo) return;
    const w = mapSvg.getBoundingClientRect().width; if (!w) return;
    const s = geo.w / w;
    for (const r of ROM) {
      const m = M[r];
      m.p.setAttribute("stroke-width", 1.2 * s);
      m.t.setAttribute("font-size", 12 * s); m.t.setAttribute("stroke-width", 3 * s); m.t.setAttribute("y", geo.municipi[r].ly + 4 * s);
    }
    M.pts.forEach(p => { p.c.setAttribute("r", 3.4 * s); p.c.setAttribute("stroke-width", 1.2 * s); });
  }

  /* barre orizzontali impilate per anno, disegnate alla larghezza della loro cella; la colonna delle etichette si misura dalle etichette */
  function bars(svg, rows, max, step, withSub, label) {
    svg.innerHTML = "";
    svg.style.display = rows.length ? "" : "none";
    if (!rows.length) return;
    const W = Math.max(260, Math.round(svg.parentNode.getBoundingClientRect().width)), bh = 18, gap = 10, top = 22, R = 30;
    const H = top + rows.length * (bh + gap);
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("width", W); svg.setAttribute("height", H);
    svg.setAttribute("aria-label", label + rows.map(r => `${r.label} ${cnt(r)}`).join(", "));
    const grid = el("g", {}, svg);
    const R_ = rows.map((r, i) => {
      const y = top + i * (bh + gap), g = el("g", { class: "bb-chrow" }, svg);
      el("rect", { class: "bb-chbg", x: -6, y: y - gap / 2, width: W + 6, height: bh + gap, fill: "transparent" }, g);
      const t = el("text", { class: "bb-chax", y: y + bh / 2 + 4 }, g); t.textContent = r.label;
      let s = null; if (withSub) { s = el("text", { class: "bb-chax is-m", y: y + bh / 2 + 4, "text-anchor": "end" }, g); s.textContent = r.sub; }
      return { r, y, g, t, s };
    });
    const lw = Math.max(...R_.map(o => o.t.getComputedTextLength()));
    const sw = withSub ? Math.max(...R_.map(o => o.s.getComputedTextLength())) : 0;
    const L = Math.ceil(lw + (withSub ? sw + 16 : 0) + 10), sc = (W - L - R) / max;
    for (let v = 0; v <= max; v += step) {
      const x = L + v * sc;
      el("line", { class: "bb-chgl", x1: x, x2: x, y1: top - 6, y2: H }, grid);
      const t = el("text", { class: "bb-chax", x, y: 12, "text-anchor": "middle" }, grid); t.textContent = v;
    }
    R_.forEach(({ r, y, g, t, s }, i) => {
      if (withSub) { t.setAttribute("x", 0); s.setAttribute("x", L - 10); } else { t.setAttribute("x", L - 10); t.setAttribute("text-anchor", "end"); }
      const n = cnt(r);
      if (n) {
        const w = n * sc, id = `${svg.id}-c${i}`, cp = el("clipPath", { id }, g);
        el("path", { d: `M${L},${y}h${w - 3}a3,3 0 0 1 3,3v${bh - 6}a3,3 0 0 1 -3,3h${-(w - 3)}z` }, cp);
        const bg = el("g", { "clip-path": `url(#${id})` }, g), ys = act().filter(k => r[k]);
        let x = L;
        ys.forEach((k, j) => { const ww = r[k] * sc; el("rect", { x, y, width: Math.max(0, ww - (j < ys.length - 1 ? 2 : 0)), height: bh, fill: col(yearOf(k)) }, bg); x += ww; });
      }
      const tt = el("text", { class: "bb-chtot", x: L + n * sc + 6, y: y + bh / 2 + 4 }, g); tt.textContent = n;
      g.addEventListener("mousemove", e => show(e, `<b>${esc(r.full)}</b><br>${epN(n)}${n ? yrs(r) : ""}`)); g.addEventListener("mouseleave", hide);
    });
  }

  function draw() {
    scaleMap();
    const mrows = ROM.map(r => ({ ...byM[r], r, label: "Municipio " + r, full: "Municipio " + r })).sort((a, b) => cnt(b) - cnt(a) || ROM.indexOf(a.r) - ROM.indexOf(b.r));
    bars($("bb-ch-mun"), mrows, munMax, munStep, false, T.chMunLabel);
    const q2 = [...byQ.values()].filter(q => cnt(q) >= 2).sort((a, b) => cnt(b) - cnt(a) || a.q.localeCompare(b.q, "it")).map(q => ({ ...q, label: q.q, sub: q.r, full: `${q.q} (Municipio ${q.r})` }));
    bars($("bb-ch-q"), q2, qMax, qStep, true, T.chQLabel);
    const em = $("bb-ch-q-empty"); em.hidden = q2.length > 0; em.textContent = sel === "12" ? T.chEmpty12 : T.chEmpty(sel);
    // il sottotitolo del grafico dice quanti quartieri con un solo episodio restano fuori, dopo la sua frase (quella dell'HTML)
    const ones = [...byQ.values()].filter(q => cnt(q) === 1).length;
    const qn = $("bb-ch-q-note"); qn.dataset.base = qn.dataset.base || qn.textContent;
    qn.textContent = qn.dataset.base + (ones ? " " + T.chSingles(ones) : "");
  }
  function render() {
    yb.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.y === sel));
    const e = epN(act().reduce((s, y) => s + (perYear[y] || 0), 0));
    $("bb-ch-sub").textContent = sel === "all" ? T.chSubAll(e, upd) : sel === "12" ? T.chSub12(e, monthName(L12[0]), monthName(L12[1]))
      : +sel === LASTY && upd ? T.chSubLast(e, sel, upd.replace(/\s*\d{4}$/, "")) : T.chSubYear(e, sel);
    if (geo) {
      for (const r of ROM) { const k = cnt(byM[r]); M[r].p.setAttribute("fill", `var(--bb-m${bin(k)})`); M[r].n.textContent = k; M[r].a.setAttribute("aria-label", `Municipio ${r}: ${epN(k)}`); }
      const on = new Set(act()); M.pts.forEach(p => { p.c.style.display = (sel === "12" ? p.w : on.has(p.y)) ? "" : "none"; });
      mapSvg.setAttribute("aria-label", T.chMapLabel + ROM.map(r => `${r} ${cnt(byM[r])}`).join(", "));
    }
    draw();
  }
  render();
  let lastW = 0;
  new ResizeObserver(() => { const w = sec.clientWidth; if (w !== lastW) { lastW = w; draw(); } }).observe(sec);
})();
