/* Scrollytelling 3D map of NYCHA no-heat outages.
   Works with Mapbox GL (token in config.js) or MapLibre GL (no token). */
const gl = window.mapboxgl || window.maplibregl;
const USING_MAPBOX = !!window.mapboxgl;
const TOUCH = window.matchMedia("(pointer: coarse)").matches;
if (USING_MAPBOX) gl.accessToken = window.MAPBOX_TOKEN;

const STYLE = USING_MAPBOX ? window.MAPBOX_STYLE : "https://tiles.openfreemap.org/styles/positron";
const SEASONS = STATS.seasons;
// Each no-heat outage is one slab stacked on the building's footprint: count the slabs to count the outages.
// One color for every building; buildings that never lost heat are flat footprints in the same color
const INK = { slab: "#c9201b", slab5: "#8f1010", faded: "#ecc4c0", faded5: "#e0aaa5", flat: "#c9201b", flatFaded: "#ecc4c0", away: "#f1f1f2" };
const SLAB = 6, GAP = 1.5;            // meters per outage, and the gap that separates slabs
let currentFade = false;
const fmt = n => n.toLocaleString("en-US");

// Full history per building (stored once per building in the data)
const HISTORY = {};
FOOTPRINTS.features.forEach(f => { if (f.properties.dates) HISTORY[f.properties.id] = f.properties; });

// ---------- Fill in numbers in the text ----------
document.querySelectorAll("[data-stat]").forEach(el => el.textContent = fmt(STATS[el.dataset.stat]));
document.querySelectorAll("[data-stat-text]").forEach(el => el.textContent = STATS[el.dataset.statText]);
{
  const stack = n => Array.from({ length: n }, (_, i) =>
    `<rect x="0" y="${46 - (i + 1) * 9}" width="18" height="7" fill="${i % 5 === 4 ? INK.slab5 : INK.slab}"/>`).join("");
  document.getElementById("legend").innerHTML = `<b>No-heat outages per building</b>
    <div class="key">
      <svg width="18" height="46" aria-hidden="true">${stack(5)}</svg><span>Each slab is one outage;<br>every fifth is darker</span>
      <svg width="18" height="46" aria-hidden="true"><rect x="0" y="41" width="18" height="5" fill="${INK.flat}"/></svg><span>Flat footprint:<br>no outages</span>
    </div>
    <span class="legend-note" id="heightNote">Stacks drawn taller at this zoom</span>`;
}

// ---------- Borough table (in the story) ----------
const BOROS = STATS.boroughs;
const maxWO = Math.max(...BOROS.map(b => b.work_orders));
document.getElementById("boroTable").innerHTML =
  `<span class="h">Borough</span><span class="h">Work orders</span><span class="h">Buildings hit</span>` +
  BOROS.map(b => `<span class="name">${b.name}</span>
    <span class="bar"><i style="width:${Math.max(b.work_orders / maxWO * 100, 0.6)}%"></i>${fmt(b.work_orders)}</span>
    <span class="pct">${Math.round(b.hit / b.buildings * 100)}%</span>`).join("");

// ---------- Build the slab stacks from the footprints ----------
const SLABS = { type: "FeatureCollection", features: [] };
FOOTPRINTS.features.forEach(f => {
  const p = f.properties;
  for (let i = 0; i < p.n; i++) {
    SLABS.features.push({ type: "Feature", geometry: f.geometry,
      properties: { id: p.id, dev: p.dev, bldg: p.bldg, n: p.n, hood: p.hood, i } });
  }
});

// Stacks are exaggerated when zoomed out so they read from across the city; true scale from zoom 15
// (zoom must sit in a top-level interpolate, with the per-slab math at each stop)
const scaled = x => ["interpolate", ["linear"], ["zoom"], 10.5, ["*", 5, x], 13, ["*", 2.5, x], 15, x];
const BASE = scaled(["*", ["get", "i"], SLAB + GAP]);
const TOP = scaled(["+", ["*", ["get", "i"], SLAB + GAP], SLAB]);

let currentHood = "", currentIds = [];
const inHood = hood => ["==", ["slice", ["coalesce", ["get", "hood"], ""], 0, hood.length], hood];
const isNamed = () => ["in", ["get", "id"], ["literal", currentIds]];
function slabColor() {
  const fifth = ["==", ["%", ["get", "i"], 5], 4];
  const full = ["case", fifth, INK.slab5, INK.slab], faded = ["case", fifth, INK.faded5, INK.faded];
  const parts = ["case"];
  if (currentHood) parts.push(["!", inHood(currentHood)], INK.away);
  if (currentFade) parts.push(["!", isNamed()], faded);
  parts.push(full);
  return parts.length > 2 ? parts : full;
}
function flatColor() {
  const parts = ["case"];
  if (currentHood) parts.push(["!", inHood(currentHood)], INK.away);
  if (currentFade) parts.push(["!", isNamed()], INK.flatFaded);
  parts.push(INK.flat);
  return parts.length > 2 ? parts : INK.flat;
}
function repaint() {
  map.setPaintProperty("stack", "fill-extrusion-color", slabColor());
  map.setPaintProperty("fp", "fill-extrusion-color", flatColor());
}

const map = new gl.Map({
  container: "map", style: STYLE, center: [-73.93, 40.74], zoom: 10.9, pitch: 0, bearing: 0,
  interactive: true, attributionControl: true, maxZoom: 18.5, minZoom: 9,
});
setInteractive(false);

map.on("zoom", () => { document.getElementById("heightNote").hidden = map.getZoom() >= 15; });
map.on("load", () => {
  map.addSource("fp", { type: "geojson", data: FOOTPRINTS });

  map.addSource("slabs", { type: "geojson", data: SLABS });
  // Every NYCHA building as a flat footprint
  map.addLayer({ id: "fp", type: "fill-extrusion", source: "fp",
    paint: { "fill-extrusion-color": flatColor(), "fill-extrusion-height": 1, "fill-extrusion-base": 0 } });
  // One slab per outage, stacked
  map.addLayer({ id: "stack", type: "fill-extrusion", source: "slabs",
    paint: { "fill-extrusion-color": slabColor(), "fill-extrusion-base": BASE, "fill-extrusion-height": TOP, "fill-extrusion-opacity": 0.95 } });

  setupHover(); setupClick(); setupScroll(); setupExplore();
});

// ---------- Interaction on/off (off while reading the story) ----------
function setInteractive(on) {
  // Mouse: the map can always be dragged and rotated (right-drag or ctrl-drag); the wheel keeps scrolling the page.
  // Touch screens: one-finger drags scroll the story, so the map only takes drags in explore mode.
  on = on || !TOUCH;
  map.scrollZoom.disable();
  ["dragPan", "dragRotate", "doubleClickZoom", "touchZoomRotate", "keyboard"].forEach(h => map[h] && (on ? map[h].enable() : map[h].disable()));
}

// ---------- Hover tooltip ----------
function setupHover() {
  const tip = new gl.Popup({ closeButton: false, closeOnClick: false, className: "tip", offset: 10 });
  ["fp", "stack"].forEach(layer => {
    map.on("mousemove", layer, e => {
      const p = e.features[0].properties;
      map.getCanvas().style.cursor = "pointer";
      tip.setLngLat(e.lngLat).setHTML(`<b>${p.dev}</b>, building ${p.bldg}<br>${p.n ? `${p.n} no-heat outage${p.n > 1 ? "s" : ""}` : "No outages in the records"}`).addTo(map);
    });
    map.on("mouseleave", layer, () => { map.getCanvas().style.cursor = ""; tip.remove(); });
  });
}

// ---------- Click: building history card ----------
const card = document.getElementById("card");
function showCard(id, fallback) {
  const p = HISTORY[id];
  if (!p) {
    card.innerHTML = `<button class="close" aria-label="Close">×</button><h3>${fallback.dev}, building ${fallback.bldg}</h3>
      <div class="sub">${fallback.addr || ""}</div><p>No building-wide no-heat outages in the records (Oct 2020 – Nov 2025).</p>`;
  } else {
    const max = Math.max(...p.seasons, 1);
    card.innerHTML = `<button class="close" aria-label="Close">×</button>
      <h3>${p.dev}, building ${p.bldg}</h3>
      <div class="sub">${p.addr}<br>${p.hood ? p.hood + ", " : ""}${p.boro}<br>${fmt(p.units)} apartments</div>
      <div class="count"><strong>${p.n}</strong> no-heat outage${p.n > 1 ? "s" : ""}</div>
      <h4>By heat season</h4>
      <div class="bars">${p.seasons.map(v => `<div style="height:${(v / max) * 100}%"><span>${v || ""}</span></div>`).join("")}</div>
      <div class="lbl">${SEASONS.map(s => `<span>${s.slice(2)}</span>`).join("")}</div>
      <div class="dates">${p.dates.join("<br>")}</div>`;
  }
  openCard();
}
function openCard() {
  card.hidden = false;
  card.querySelector(".close").onclick = () => { card.hidden = true; };
}
function showBorough(b) {
  card.innerHTML = `<button class="close" aria-label="Close">×</button>
    <h3>${b.name}</h3>
    <div class="sub">${fmt(b.buildings)} NYCHA buildings on the city list</div>
    <div class="count"><strong>${fmt(b.work_orders)}</strong> outage work orders</div>
    <div class="dates" style="columns:1">
      ${fmt(b.hit)} buildings (${Math.round(b.hit / b.buildings * 100)}%) lost heat at least once<br>
      ${fmt(b.repeat5)} lost heat five times or more<br>
      ${fmt(b.apt_outages)} apartment outages in all</div>
    ${b.top.length ? `<h4>Most outage work orders</h4><ul class="tops">${b.top.map(t => `<li><span>${t.dev}</span><b>${t.n}</b></li>`).join("")}</ul>` : ""}`;
  openCard();
}
function setupClick() {
  ["fp", "stack"].forEach(layer => map.on("click", layer, e => {
    const p = e.features[0].properties;
    showCard(p.id, p);
  }));
}

// ---------- Scroll steps ----------
let currentMin = 1;
function applyMin(min) {
  currentMin = min;
  map.setFilter("stack", [">=", ["get", "n"], min]);
  document.querySelectorAll(".chips button").forEach(b => b.classList.toggle("on", +b.dataset.min === min));
}
function activateStep(element) {
  if (activeStep === element) return;
  activeStep = element;
  document.querySelectorAll(".step").forEach(s => s.classList.toggle("is-active", s === element));
  const d = element.dataset;
  const [lon, lat] = d.center.split(",").map(Number);
  // Close-ups: frame the buildings to the right of the centered text so they aren't hidden behind it
  const W = window.innerWidth, closeUp = +d.zoom >= 13 && W > 900;
  const padding = { top: 0, bottom: 0, right: 0, left: closeUp ? Math.round((W + 560) / 2) - 40 : 0 };
  map.flyTo({ center: [lon, lat], zoom: +d.zoom, pitch: +d.pitch, bearing: +d.bearing, padding, duration: 1800, essential: true });
  currentHood = d.hood || "";
  applyMin(+d.min);
  currentIds = d.highlight ? d.highlight.split(",") : [];
  currentFade = currentIds.length > 0;   // a step about specific buildings fades all the others
  repaint();
  const explore = d.explore === "true";
  document.getElementById("exploreBar").hidden = !explore;
  nav._container.style.display = (explore || !TOUCH) ? "" : "none";
  setInteractive(explore);
  if (!explore) card.hidden = true;
}
let activeStep = null;
const nav = new gl.NavigationControl({ visualizePitch: true });
function setupScroll() {
  map.addControl(nav, "top-right");
  nav._container.style.display = TOUCH ? "none" : "";
  // The active step is the last one whose top has passed 80% of the screen height (robust to fast scrolling)
  const steps = [...document.querySelectorAll(".step")];
  let ticking = false;
  const pick = () => {
    ticking = false;
    const line = window.innerHeight * 0.8;
    let current = null;
    steps.forEach(el => { if (el.getBoundingClientRect().top < line) current = el; });
    if (current) activateStep(current);
    else if (activeStep) {
      activeStep = null;
      steps.forEach(s => s.classList.remove("is-active"));
      map.flyTo({ center: [-73.93, 40.74], zoom: 10.9, pitch: 0, bearing: 0, padding: { top: 0, bottom: 0, left: 0, right: 0 }, duration: 1400 });
    }
  };
  window.addEventListener("scroll", () => { if (!ticking) { ticking = true; requestAnimationFrame(pick); } }, { passive: true });
  window.addEventListener("resize", pick);
  pick();
}

// ---------- Explore mode: search, filter, 2D/3D ----------
function setupExplore() {
  const list = document.getElementById("devList");
  list.innerHTML = DEVELOPMENTS.sort((a, b) => a.name.localeCompare(b.name)).map(d => `<option value="${d.name}">`).join("");
  document.getElementById("search").addEventListener("change", e => {
    const d = DEVELOPMENTS.find(x => x.name.toLowerCase() === e.target.value.trim().toLowerCase());
    if (d) map.flyTo({ center: d.center, zoom: 16, pitch: 55, padding: { top: 0, bottom: 0, left: 0, right: 0 }, duration: 2200 });
  });
  document.querySelectorAll(".chips button").forEach(b => b.onclick = () => applyMin(+b.dataset.min));
  const short = { "Brooklyn": "BK", "Manhattan": "MN", "Bronx": "BX", "Queens": "QN", "Staten Island": "SI" };
  const bb = document.getElementById("boroBtns");
  bb.innerHTML = BOROS.map((b, i) => `<button data-i="${i}" title="${b.name}">${short[b.name] || b.name}</button>`).join("");
  bb.querySelectorAll("button").forEach(btn => btn.onclick = () => {
    const b = BOROS[+btn.dataset.i];
    bb.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === btn));
    map.flyTo({ padding: { top: 0, bottom: 0, left: 0, right: 0 }, center: b.center, zoom: b.name === "Staten Island" ? 11.6 : 11.4, pitch: 40, bearing: 0, duration: 2000 });
    showBorough(b);
  });
}
