import { openPlanner } from "./planner.js";
// PrintMates side og kort. Al data kommer fra Home Assistant; her bliver det kun vist.
import { dress, follow, lookCss, lookTitle, openLook, wear } from "./look.js";
import { hubTitle, offerUndo, openHub } from "./hub.js";
import { averageWatts, price, reprints } from "./calc.js";
import { estimate, paint, readAny } from "./model.js";
import { withLabels } from "./labels.js";
import { withOrders } from "./orders.js";
import { withParts } from "./parts.js";
import { withQuote } from "./quote.js";
import { DENSITY, TEXT, say } from "./text.js";

const REASONS = ["loose", "spaghetti", "clog", "runout", "warp", "shift", "stopped", "other"]; // de samme som i book.py
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const toNumber = (v) => parseFloat(String(v ?? "").replace(",", "."));
const CSS = `
:host { display: block; color: var(--primary-text-color); font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif); --pm: #3f5fa8; --pm-soft: color-mix(in srgb, var(--pm) 14%, transparent); --line: var(--divider-color, #ddd); --card: var(--ha-card-background, var(--card-background-color, #fff)); }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
button, input, select, textarea { font: inherit; color: inherit; }
button { cursor: pointer; }
:focus-visible { outline: 2px solid var(--pm); outline-offset: 2px; }
.page { min-height: 100vh; background: var(--primary-background-color, #f4f4f4); padding-bottom: 40px; }
header { position: sticky; top: 0; z-index: 2; display: flex; align-items: center; gap: 8px; padding: 10px 12px; padding-top: max(10px, env(safe-area-inset-top)); background: var(--pm); color: var(--on, #fff); }
header h1 { margin: 0; font-size: 1.2rem; flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
@media (max-width: 420px) { header { gap: 0; padding-inline: 6px; } header h1 { font-size: 1.05rem; padding-left: 4px; } }
header button { width: 44px; height: 44px; border: 0; border-radius: 12px; background: transparent; font-size: 1.3rem; }
nav { display: flex; gap: 8px; padding: 12px; max-width: 900px; margin: 0 auto; }
nav button { flex: 1; min-height: 44px; border: 1px solid var(--line); border-radius: 14px; background: var(--card); }
nav button.on { background: var(--pm); border-color: var(--pm); color: var(--on, #fff); font-weight: 600; }
main { max-width: 900px; margin: 0 auto; padding: 0 12px; }
h2 { font-size: 1rem; margin: 22px 2px 8px; }
h3 { font-size: .95rem; margin: 18px 0 6px; }
.stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.stat, .row, .tile, .empty { background: var(--card); border: 1px solid var(--line); border-radius: 16px; }
.stat { padding: 12px; text-align: center; }
.stat b { display: block; font-size: 1.4rem; }
small, .sub { color: var(--secondary-text-color); font-size: .85rem; }
.row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 12px; margin-bottom: 8px; }
.row.late { border-color: #d9822b; }
.row .t { flex: 1 1 60%; min-width: 0; overflow-wrap: anywhere; }
.row .t b { display: block; }
.queue { flex-wrap: nowrap; }
.queue .t { flex: 1 1 0; }
.queue .t small { display: block; }
.queue .x { flex: none; }
.link { min-height: 44px; border: 0; background: none; padding: 0; text-align: left; }
.ico { font-size: 1.6rem; }
.btn { min-height: 44px; padding: 8px 14px; border-radius: 12px; border: 1px solid var(--line); background: var(--card); }
.btn.go { background: var(--pm); border-color: var(--pm); color: var(--on, #fff); font-weight: 600; }
.btn.bad { color: color-mix(in srgb, #b3261e 62%, var(--primary-text-color, #222)); }
.btn:disabled { opacity: .5; }
.acts { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; }
.tile { padding: 12px; text-align: left; overflow-wrap: anywhere; }
.tile b, .tile small { display: block; }
.tile .late { color: color-mix(in srgb, #b35c00 62%, var(--primary-text-color, #222)); font-weight: 600; }
.cover { padding: 12px; margin: 10px 0; border-radius: 14px; background: var(--pm-soft); line-height: 1.7; }
.cover .warn { color: color-mix(in srgb, #b35c00 62%, var(--primary-text-color, #222)); font-weight: 600; }
.cover .old { opacity: .65; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 0; }
.chips button { min-height: 40px; padding: 4px 12px; border-radius: 20px; border: 1px solid var(--line); background: var(--card); }
.chips button.on { background: var(--pm); border-color: var(--pm); color: var(--on, #fff); }
.pick { max-height: 40vh; overflow-y: auto; margin-top: 8px; padding: 0 10px; border: 1px solid var(--line); border-radius: 12px; }
.pick label.check { border-bottom: 1px solid var(--line); padding: 4px 0; }
.pick label.check:last-child { border: 0; }
.pick span { min-width: 0; overflow-wrap: anywhere; }
.pick small { display: block; }
.file { position: relative; display: inline-flex; align-items: center; margin-top: 10px; color: inherit; font-size: 1rem; }
.file input { position: absolute; inset: 0; width: 100%; height: 100%; min-height: 0; margin: 0; padding: 0; opacity: 0; cursor: pointer; }
.empty { padding: 24px 16px; text-align: center; }
dialog { width: min(560px, 100%); max-width: 100%; max-height: 92%; border: 0; border-radius: 20px; padding: 0; background: var(--card); color: inherit; }
dialog::backdrop { background: #0008; }
.box { padding: 18px 16px; }
.head { display: flex; align-items: center; gap: 10px; }
.head h2 { flex: 1; margin: 0; font-size: 1.15rem; overflow-wrap: anywhere; }
.x { width: 44px; height: 44px; border: 0; background: none; font-size: 1.3rem; }
label { display: block; margin-top: 10px; font-size: .85rem; color: var(--secondary-text-color); }
label > input, label > select, label > textarea, .search { display: block; width: 100%; min-height: 44px; margin-top: 4px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 12px; background: var(--primary-background-color, #fff); color: var(--primary-text-color); font-size: 16px; }
label.check { display: flex; gap: 10px; align-items: center; min-height: 44px; margin: 0; color: inherit; font-size: 1rem; }
label.check input { width: 22px; min-height: 22px; margin: 0; flex: none; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.facts { margin: 10px 0; line-height: 1.6; overflow-wrap: anywhere; }
.err { min-height: 1.4em; margin: 8px 0 0; color: color-mix(in srgb, #b3261e 62%, var(--primary-text-color, #222)); }
summary { min-height: 44px; display: flex; align-items: center; cursor: pointer; margin-top: 8px; }
summary::before { content: "▸"; margin-right: 8px; }
details[open] > summary::before { content: "▾"; }
#toast { position: fixed; inset: auto; left: 50%; bottom: 88px; transform: translateX(-50%); margin: 0; padding: 12px 18px; border: 0; border-radius: 12px; background: #222; color: #fff; z-index: 9; max-width: 90vw; width: max-content; }
#toast:empty { display: none; }
.badge { padding: 4px 12px; border-radius: 20px; color: #fff; font-weight: 600; white-space: nowrap; }
.best { margin-top: 10px; padding: 10px 12px; border-radius: 12px; background: var(--pm-soft); line-height: 1.6; }
.row .t small b { display: inline; }
.row .x { width: auto; min-width: 44px; color: color-mix(in srgb, #b3261e 62%, var(--primary-text-color, #222)); }
.card { padding: 14px; margin-bottom: 10px; border-radius: 16px; border: 1px solid var(--line); background: var(--card); }
.card .top { display: flex; align-items: center; gap: 10px; }
.card .top .t { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.card .top b { display: block; }
.bar { height: 10px; margin-top: 10px; border-radius: 5px; background: var(--pm-soft); overflow: hidden; }
.bar i { display: block; height: 100%; border-radius: 5px; background: var(--pm); }
.dot { flex: none; display: inline-block; width: 18px; height: 18px; border-radius: 50%; border: 1px solid color-mix(in srgb, var(--primary-text-color, #222) 45%, transparent); vertical-align: -4px; }
.slots { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.slots button { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 4px 12px; border-radius: 22px; border: 1px solid var(--line); background: none; text-align: left; }
.acts .file { margin-top: 0; }
.score { margin-top: 12px; }
.score > div:first-child { display: flex; justify-content: space-between; gap: 10px; }
.score .bar { margin-top: 4px; }
.score .bar i, .budget.bad .bar i { background: #c0392b; }
.budget { margin: 0 0 12px; }
.photo { display: block; width: 100%; min-height: 80px; margin-top: 14px; border-radius: 14px; background: var(--pm-soft); }
.warn { color: color-mix(in srgb, #b35c00 62%, var(--primary-text-color, #222)); font-weight: 600; }
.bad-text { color: color-mix(in srgb, #b3261e 62%, var(--primary-text-color, #222)); }
.line { display: grid; grid-template-columns: 1fr 100px 44px; gap: 8px; align-items: end; }
.cam { display: block; width: 100%; max-height: 320px; object-fit: cover; border-radius: 14px; margin-top: 10px; background: #0002; }
.box table, .card table { width: 100%; border-collapse: collapse; }
td, th { padding: 6px 0; text-align: left; border-bottom: 1px solid var(--line); }
td:last-child, th:last-child { text-align: right; }
.big { font-size: 1.15rem; }
input[type=color] { padding: 4px !important; }
.model { display: flex; flex-wrap: wrap; gap: 4px 14px; }
.model canvas { width: 160px; height: 160px; margin: 0 auto; }
.model > div { flex: 1 1 200px; min-width: 0; }
.model p { margin: 0 0 6px; }
ha-card { padding: 14px; }
ha-card .row { border: 0; padding: 8px 0; margin: 0; border-radius: 0; }
`;

/** Et stort foto gøres mindre, før det bliver sendt. */
async function shrink(file) {
  if (file.size < 600000) return file;
  try {
    const image = await createImageBitmap(file);
    const scale = Math.min(1, 1600 / Math.max(image.width, image.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(image.width * scale);
    canvas.height = Math.round(image.height * scale);
    canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
    const small = await new Promise((done) => canvas.toBlob(done, "image/jpeg", 0.85));
    return small && small.size < file.size ? small : file;
  } catch {
    return file; // kan billedet ikke tegnes, sendes det, som det er
  }
}

/** Fælles for siden og kortet: forbindelsen, teksterne og knapperne. */
class Base extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `<style>${CSS}${lookCss("--pm")}</style><div id="main"></div><dialog></dialog><div id="toast" role="status" popover="manual"></div>`;
    this.main = this.shadowRoot.getElementById("main");
    this.dialog = this.shadowRoot.querySelector("dialog");
    this.shadowRoot.addEventListener("click", (e) => {
      const el = e.target.closest("[data-act]");
      if (el) this.act(el.dataset.act, el.dataset, el);
    });
    this.shadowRoot.addEventListener("submit", (e) => {
      e.preventDefault();
      if (this.onSave) this.onSave(new FormData(e.target), e.target);
    });
    this.dialog.addEventListener("close", () => {
      this.view = null;
      this.onSave = null;
    });
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this.connect();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    this.connect();
  }

  disconnectedCallback() {
    if (this.link) this.link.removeEventListener("ready", this.reopen);
    this.link = null;
    this.hangUp();
  }

  hangUp() {
    clearTimeout(this.retry);
    if (this.stop) this.stop.then((stop) => stop()).catch(() => {});
    this.stop = null;
  }

  /** Efter en genstart er Home Assistant klar, før PrintMate er det. Derfor åbner siden selv igen. */
  reopen = () => {
    this.hangUp();
    this.connect();
  };

  connect() {
    if (!this._hass || !this.isConnected || this.stop) return;
    wear(this, "printmate", this._hass, (look) => dress(this, look, "--pm"));
    this.draw();
    if (!this.link) {
      this.link = this._hass.connection;
      this.link.addEventListener("ready", this.reopen);
    }
    const stop = (this.stop = follow(this.link, (data) => {
      this.data = data;
      this.draw();
      if (this.view) this.view();
    }, { type: "printmate/subscribe" }));
    stop.catch(() => {
      if (this.stop !== stop) return; // en nyere er i gang
      // Home Assistant er måske ved at starte
      this.stop = null;
      this.failed = true;
      this.draw();
      this.retry = setTimeout(() => this.connect(), 5000);
    });
  }

  get lang() {
    return (this._hass.language || "en").startsWith("da") ? 0 : 1;
  }

  t(key, values) {
    return esc(say(this.lang, key, values));
  }

  /** "i dag kl. 13.15", "i morgen kl. 02.00" eller en dato */
  time(iso) {
    const at = new Date(iso);
    const clock = this.clock(iso);
    const day = (d) => d.toLocaleDateString("sv", this.zone());
    const now = new Date();
    if (day(at) === day(now)) return say(this.lang, "today", { clock });
    return `${at.toLocaleDateString(this._hass.language || "en", { day: "numeric", month: "short", ...this.zone() })} ${clock}`;
  }

  /** Hjemmets tidszone, også når telefonen er på rejse. */
  zone() {
    const zone = this._hass.config && this._hass.config.time_zone;
    return zone ? { timeZone: zone } : {};
  }

  clock(iso) {
    return new Date(iso).toLocaleTimeString(this._hass.language || "en", { hour: "2-digit", minute: "2-digit", ...this.zone() });
  }

  num(n, digits = 2) {
    return n.toLocaleString(this._hass.language || "en", { maximumFractionDigits: digits });
  }

  /** Et tal til et felt, uden punktum ved tusinder. Ellers bliver 1.000 læst som 1. */
  plain(n, digits = 2) {
    return n.toLocaleString(this._hass.language || "en", { maximumFractionDigits: digits, useGrouping: false });
  }

  money(n) {
    const currency = (this._hass.config && this._hass.config.currency) || "DKK";
    return n.toLocaleString(this._hass.language || "en", { style: "currency", currency, minimumFractionDigits: 2 });
  }

  toast(text) {
    const el = this.shadowRoot.getElementById("toast");
    if (el.showPopover && this.isConnected) {
      // Øverst, også over et åbent vindue
      if (el.matches(":popover-open")) el.hidePopover();
      el.showPopover();
    }
    el.textContent = text;
    clearTimeout(this.toasting);
    this.toasting = setTimeout(() => {
      el.textContent = "";
      if (el.hidePopover && el.matches(":popover-open")) el.hidePopover();
    }, 3500);
  }

  problem(err) {
    const code = `e_${(err && err.code) || "failed"}`;
    return say(this.lang, TEXT[code] ? code : "e_failed");
  }

  async do(action, data = {}) {
    try {
      const answer = (await this._hass.connection.sendMessagePromise({ type: "printmate/do", action, data })) || {};
      if (answer.undo) offerUndo(this._hass, "printmate", answer.undo);
      return answer;
    } catch (err) {
      const text = this.problem(err);
      const place = this.dialog.open && this.dialog.querySelector(".err");
      if (place) place.textContent = text;
      else this.toast(text);
      return null;
    }
  }

  open(html, view = null) {
    this.dialog.innerHTML = `<div class="box">${html}</div>`;
    this.view = view;
    this.onSave = null;
    if (!this.dialog.open && this.isConnected) this.dialog.showModal(); // siden kan være forladt imens
  }

  head(title) {
    return `<div class="head"><h2>${title}</h2><button class="x" type="button" data-act="close" aria-label="${this.t("close")}">✕</button></div>`;
  }

  /** Slet kræver to tryk på den samme knap. */
  armed(el) {
    if (el.dataset.armed) return true;
    el.dataset.armed = "1";
    const text = el.textContent;
    el.textContent = say(this.lang, "sure");
    setTimeout(() => {
      delete el.dataset.armed;
      el.textContent = text;
    }, 4000);
    return false;
  }

  spool(id) {
    return this.data.spools.find((s) => s.id === id);
  }

  /** Ruller, der har ligget åbent for længe. */
  damp(spools) {
    if (!this.data.settings.dry) return [];
    const today = this.today();
    return spools.filter((s) => s.dry_day && s.dry_day <= today);
  }

  /** Datoen i dag, hvor hjemmet er. */
  today() {
    return new Date().toLocaleDateString("sv", this.zone());
  }

  dot(spool) {
    return `<span class="dot" style="background:${esc(spool ? spool.color : "transparent")}"></span>`;
  }

  g(n) {
    return `${this.num(n, n < 100 ? 1 : 0)} g`;
  }

  /** En printer med det, den laver nu, og de ruller, der sidder i. */
  printerCard(p, slots = true) {
    const { run } = p;
    const state = run ? this.t(run.state === "paused" ? "paused" : "printing") : this.t("ready");
    const share = run && run.progress !== null ? Math.max(0, Math.min(100, run.progress)) : null;
    return `<div class="card"><div class="top"><span class="ico" aria-hidden="true">🖨️</span><div class="t"><b>${esc(p.name)}</b><small>${state}${share === null ? "" : ` · ${esc(this.num(share, 0))} %`}</small></div>
        ${slots && this.admin ? `<button class="x" data-act="edit-printer" data-id="${esc(p.id)}" aria-label="${this.t("editPrinter")}">✏️</button>` : ""}</div>
      ${run ? `<div style="margin-top:8px;overflow-wrap:anywhere"><b>${esc(run.name || say(this.lang, "unnamed"))}</b><br><small>${this.t("startedAt", { time: this.time(run.start) })}${run.kwh ? ` · ${esc(this.num(run.kwh))} kWh` : ""}</small></div>${share === null ? "" : `<div class="bar" role="progressbar" aria-valuenow="${Math.round(share)}" aria-valuemin="0" aria-valuemax="100" aria-label="${this.t("progress")}"><i style="width:${share}%"></i></div>`}` : ""}
      ${this.seen(p)}
      ${p.short.map((x) => `<p class="warn" style="margin:10px 0 0">⚠️ ${this.t("short", { spool: (this.spool(x.spool) || {}).name || "", grams: this.num(x.grams, 0) })}</p>`).join("")}
      ${slots ? `<div class="slots">${p.slots.map((id, i) => {
        const s = this.spool(id);
        return `<button data-act="load" data-id="${esc(p.id)}" data-slot="${i}" aria-label="${this.t("slot", { n: i + 1 })}: ${esc(s ? s.name : say(this.lang, "emptySlot"))}">${this.dot(s)}<span>${s ? `${esc(s.name)}<br><small>${this.t("left", { n: this.num(s.left, 0) })}</small>` : this.t("emptySlot")}</span></button>`;
      }).join("")}</div>${this.partsView(p)}` : ""}</div>`;
  }

  /** Kameraet og knapperne, mens der printes. */
  seen(p) {
    if (!p.run) return "";
    const camera = p.camera && this._hass.states[p.camera];
    const url = camera && camera.state !== "unavailable" && camera.attributes.entity_picture;
    const held = p.run.state === "paused";
    const button = held ? p.resume : p.hold;
    return `${url ? `<img class="cam" src="${esc(this._hass.hassUrl ? this._hass.hassUrl(url) : url)}&t=${Math.floor(Date.now() / 15e3)}" alt="${this.t("camera")}" loading="lazy" onerror="this.remove()">` : ""}
      ${button ? `<div class="acts" style="margin-top:10px"><button class="btn" data-act="steer" data-id="${esc(p.id)}" data-what="${held ? "go" : "hold"}">${held ? `▶️ ${this.t("goOn")}` : `⏸️ ${this.t("holdOn")}`}</button></div>` : ""}`;
  }

  get admin() {
    return !!(this._hass.user && this._hass.user.is_admin);
  }

  act(act, data, el) {
    if (act === "close") this.dialog.close();
    else if (act === "steer") this.do("steer", { id: data.id, what: data.what });
    else return false;
    return el !== null;
  }
}

const Page = withQuote(withParts(withOrders(withLabels(Base))));

class PrintMatePanel extends Page {
  tab = "now";

  set narrow(value) {
    this._narrow = value;
    if (this._hass) this.draw();
  }

  draw() {
    if (!this._hass) return;
    this.follow();
    // Beregneren bliver ikke tegnet om, mens der bliver skrevet i den
    if (this.tab === "calc" && this.data && this.main.querySelector("#calc")) {
      this.drawJobs(); // men en fil, der lige er husket, skal kunne ses
      return;
    }
    const search = this.shadowRoot.activeElement && this.shadowRoot.activeElement.id === "search";
    const body = !this.data ? `<div class="empty">${this.t(this.failed ? "off" : "loading")}</div>` : { now: () => this.overview(), filament: () => this.shelf(), prints: () => this.history(), calc: () => this.calcView() }[this.tab]();
    this.main.innerHTML = `<div class="page"><header>
        <button data-act="menu" aria-label="${this.t("menu")}">☰</button><h1>🖨️ PrintMate</h1>
        <button data-act="planner" ${this.data ? "" : "disabled"} aria-label="${this.lang ? "Print check" : "Printtjek"}" title="${this.lang ? "Print check" : "Printtjek"}">📋</button>
        <button data-act="hub" aria-label="${esc(hubTitle(this._hass))}" title="${esc(hubTitle(this._hass))}">✨</button>
        <button data-act="look" aria-label="${esc(lookTitle(this._hass))}" title="${esc(lookTitle(this._hass))}">🎨</button>
        ${this.data && this.admin ? `<button data-act="settings" aria-label="${this.t("settings")}">⚙️</button>` : ""}</header>
      <nav>${["now", "filament", "prints", "calc"].map((k) => `<button class="${this.tab === k ? "on" : ""}" data-act="tab" data-id="${k}" aria-pressed="${this.tab === k}">${this.t(k)}</button>`).join("")}</nav>
      <main>${body}</main></div>`;
    const field = this.main.querySelector("#search");
    if (field) {
      field.addEventListener("input", () => {
        this.query = field.value;
        this.main.querySelector("#tiles").innerHTML = this.tiles();
      });
      if (search) {
        field.focus();
        field.setSelectionRange(field.value.length, field.value.length);
      }
    }
    if (this.tab === "calc" && this.data) this.wireCalc();
  }

  /** /printmate?new=PLA sort åbner en ny rulle, fx fra en pakke i PostMate, og ?spool=id viser en. */
  follow() {
    const ask = this.data && location.pathname.startsWith("/printmate") && new URLSearchParams(location.search);
    if (!ask || !(ask.has("new") || ask.has("spool"))) return;
    history.replaceState(history.state, "", location.pathname);
    if (ask.has("spool")) {
      const id = ask.get("spool");
      if (this.spool(id)) setTimeout(() => this.spoolSheet(id));
      return;
    }
    const name = ask.get("new").slice(0, 80);
    const material = Object.keys(DENSITY).find((m) => new RegExp(`\\b${m}\\b`, "i").test(name));
    setTimeout(() => this.spoolForm({ name, material }));
  }

  // --- nu ---

  overview() {
    const { printers, spools, prints, month } = this.data;
    const add = this.admin ? `<button class="btn go" data-act="new-printer">＋ ${this.t("addPrinter")}</button>` : `<p class="sub">${this.t("askAdmin")}</p>`;
    const addSpool = `<button class="btn" data-act="new-spool">＋ ${this.t("addSpool")}</button>`;
    if (!printers.length && !spools.length) return `<div class="empty"><div class="ico">🧵</div><p>${this.t("empty")}</p><div class="acts" style="justify-content:center">${add}${addSpool}</div></div>`;
    const missing = prints.filter((p) => !p.use.length).slice(0, 5);
    const low = spools.filter((s) => s.left <= s.low);
    const damp = this.damp(spools);
    const { waiting } = this.data;
    return `${printers.map((p) => this.printerCard(p)).join("")}
      ${waiting.length ? `<h2>${this.t("waitTitle")}</h2>${waiting.map((w) => `<div class="row"><span class="ico" aria-hidden="true">⚡</span><div class="t"><b>${esc(w.name || say(this.lang, "unnamed"))}</b><small>${esc(this.time(w.at))}</small></div><button class="btn" data-act="stop_wait" data-id="${esc(w.id)}">${this.t("cancel")}</button></div>`).join("")}` : ""}
      ${this.queueView()}
      ${this.ordersView()}
      ${missing.length ? `<h2>${this.t("missing")}</h2><p class="sub">${this.t("missingHint")}</p>${missing.map((p) => `<div class="row"><div class="t"><b>${esc(p.name || say(this.lang, "unnamed"))}</b><small>${esc(this.time(p.start))}</small></div><button class="btn go" data-act="edit-print" data-id="${esc(p.id)}">${this.t("enter")}</button></div>`).join("")}` : ""}
      ${damp.length ? `<h2>💧 ${this.t("drySpools")}</h2>${damp.map((s) => `<div class="row">${this.dot(s)}<button class="link t" data-act="edit-spool" data-id="${esc(s.id)}"><b>${esc(s.name)}</b><small>${esc(s.material)}${s.how[0] ? ` · ${this.t("dryHow", { heat: s.how[0], hours: s.how[1] })}` : ""}</small></button><button class="btn" data-act="dried" data-id="${esc(s.id)}" aria-label="${this.t("dryDid")}: ${esc(s.name)}">✓ ${this.t("dryDid")}</button></div>`).join("")}` : ""}
      ${low.length ? `<h2>${this.t("lowSpools")}</h2>${low.map((s) => `<div class="row">${this.dot(s)}<button class="link t" data-act="edit-spool" data-id="${esc(s.id)}"><b>${esc(s.name)}</b><small>${esc([s.material, s.brand].filter(Boolean).join(" · "))} · ${this.t("left", { n: this.num(s.left, 0) })}</small></button>${this.data.can_shop ? `<button class="btn" data-act="shop" data-id="${esc(s.id)}">${s.shopped ? `✓ ${this.t("onList")}` : `🛒 ${this.t("shopAdd")}`}</button>` : ""}</div>`).join("")}` : ""}
      <h2>${this.t("month")}</h2><div class="stats"><div class="stat"><b>${month.prints}</b><small>${this.t("mPrints")}</small></div><div class="stat"><b>${esc(this.money(month.cost))}</b><small>${this.t("mCost")}</small></div><div class="stat"><b>${esc(this.g(month.grams))}</b><small>${this.t("mGrams")}</small></div></div>
      ${this.budget(month.cost)}${month.failed ? `<p class="sub">${this.t("mFailed", { n: month.failed, cost: this.money(month.lost) })}</p>` : ""}
      <div class="acts">${add}${addSpool}</div>`;
  }

  /** Printkøen: hvad der er det næste, på hvilken printer, med hvilken rulle og hvornår. */
  queueView() {
    const { queue, printers } = this.data;
    if (!printers.length) return "";
    return `<h2>${this.t("queue")}</h2>${queue.length ? "" : `<p class="sub">${this.t("queueHint")}</p>`}${queue.map((q, i) => {
      const s = this.spool(q.spool);
      const p = printers.find((x) => x.id === q.printer);
      const where = [s && s.name, printers.length > 1 && p && p.name].filter(Boolean).join(" · ");
      const when = q.told ? this.t("startNow") : q.why ? `⚠️ ${this.t(`why_${q.why}`, { grams: this.num(q.grams, 0), material: q.material })}` : q.at ? esc(this.time(q.at)) : "";
      return `<div class="row queue">${s ? this.dot(s) : `<span class="ico" aria-hidden="true">🖨️</span>`}<div class="t"><b>${esc(q.name)}</b><small class="${q.told || q.why ? "warn" : ""}">${when}</small><small>${esc(where)}${where ? " · " : ""}${esc(this.g(q.grams))} · ${esc(this.hours(q.hours))}</small></div>${i ? `<button class="x" data-act="first" data-id="${esc(q.id)}" aria-label="${this.t("toFront")}" title="${this.t("toFront")}">⬆️</button>` : ""}<button class="x" data-act="unqueue" data-id="${esc(q.id)}" aria-label="${this.t("remove")}">✕</button></div>`;
    }).join("")}<div class="acts"><button class="btn" data-act="enqueue">＋ ${this.t("enqueue")}</button></div>`;
  }

  queueForm(row) {
    const { jobs, spools } = this.data;
    const kinds = Object.keys(DENSITY).filter((k) => k !== "Other").map((k) => [k, k]);
    const usual = (spools.find((s) => s.left > s.low) || spools[0] || {}).material || "PLA";
    const colors = [...new Map(spools.map((s) => [s.color, s.name])).entries()];
    this.open(`${this.head(this.t("enqueue"))}<form>
      ${jobs.length && !row.file ? `<label>${this.t("knownFile")}<select name="job">${this.options([["", say(this.lang, "none")], ...jobs.map((j) => [j.id, j.name])], "")}</select></label>` : ""}
      ${this.field("name", row.name, 'maxlength="200" required')}
      <div class="two">${this.field("grams", row.grams ? this.plain(row.grams, 1) : "", 'inputmode="decimal" required')}${this.field("hours", row.hours ? this.plain(row.hours) : "", 'inputmode="decimal" required')}</div>
      <div class="two"><label>${this.t("material")}<select name="material">${this.options([...kinds, ["Other", say(this.lang, "other_material")]], usual)}</select></label><label>${this.t("color")}<select name="color">${this.options([["", say(this.lang, "anyColor")], ...colors], "")}</select></label></div>
      <small>${this.t("enqueueHint")}</small>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("enqueue")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div></form>`);
    const f = this.dialog.querySelector("form").elements;
    if (f.job) {
      f.job.addEventListener("change", () => {
        const job = jobs.find((j) => j.id === f.job.value);
        if (!job) return;
        f.name.value = job.name;
        f.grams.value = this.plain(job.grams.reduce((a, b) => a + b, 0), 1);
        if (job.seconds) f.hours.value = this.plain(job.seconds / 3600);
      });
    }
    this.onSave = async (data) => {
      const { job, ...print } = Object.fromEntries(data);
      if (row.file) await this.saveJob(); // så PrintMate også kender filen, når den starter
      if (await this.do("enqueue", { print: { ...print, order: row.order || "" } })) {
        this.dialog.close();
        this.toast(say(this.lang, "enqueued"));
      }
    };
  }

  loadForm(id, slot) {
    const p = this.data.printers.find((x) => x.id === id);
    if (!p) return;
    const now = p.slots[slot];
    const rows = [...this.data.spools].sort((a, b) => (b.id === now) - (a.id === now) || (b.left > 0) - (a.left > 0));
    this.open(`${this.head(`${esc(p.name)} · ${this.t("slot", { n: slot + 1 })}`)}<p>${this.t("loadTitle")}</p>
      ${rows.map((s) => `<button class="row link" style="width:100%;border:1px solid var(--line);padding:12px" data-act="set-spool" data-id="${esc(p.id)}" data-slot="${slot}" data-spool="${esc(s.id)}">${this.dot(s)}<span class="t"><b>${esc(s.name)}${s.id === now ? " ✓" : ""}</b><small>${esc([s.material, s.brand].filter(Boolean).join(" · "))} · ${this.t("left", { n: this.num(s.left, 0) })}</small></span></button>`).join("") || `<p class="sub">${this.t("noSpools")}</p>`}
      <p class="err" role="alert"></p><div class="acts">${now ? `<button class="btn" data-act="set-spool" data-id="${esc(p.id)}" data-slot="${slot}" data-spool="">${this.t("takeOut")}</button>` : ""}<button class="btn" data-act="new-spool">＋ ${this.t("addSpool")}</button></div>`);
  }

  // --- filament ---

  shelf() {
    return `${this.data.spools.length ? `<input class="search" id="search" type="search" placeholder="${this.t("search")}" aria-label="${this.t("search")}" value="${esc(this.query || "")}">` : ""}<div id="tiles">${this.tiles()}</div>
      <div class="acts"><button class="btn go" data-act="new-spool">＋ ${this.t("addSpool")}</button>${this.data.spools.length ? `<button class="btn" data-act="labels">🏷️ ${this.t("labels")}</button>` : ""}</div>`;
  }

  /** Rullerne, der passer til det, man søger efter. */
  matching() {
    const words = (this.query || "").toLowerCase().split(/\s+/).filter(Boolean);
    return this.data.spools.filter((s) => words.every((w) => [s.name, s.brand, s.material, s.note].join(" ").toLowerCase().includes(w)));
  }

  tiles() {
    const { spools, printers } = this.data;
    if (!spools.length) return `<div class="empty">🧵 ${this.t("noSpools")}</div>`;
    const rows = this.matching();
    if (!rows.length) return `<p class="sub">${this.t("nothing")}</p>`;
    return [...new Set(rows.map((s) => s.material))].map((m) => `<h2>${esc(m === "Other" ? say(this.lang, "other_material") : m)}</h2>${rows.filter((s) => s.material === m).map((s) => {
      const at = printers.find((p) => p.slots.includes(s.id));
      const share = Math.min(100, (s.left / s.net) * 100);
      return `<button class="card link" style="display:block;width:100%;padding:14px;border:1px solid var(--line);background:var(--card)" data-act="edit-spool" data-id="${esc(s.id)}"><div class="top">${this.dot(s)}<div class="t"><b>${esc(s.name)}</b><small>${esc(s.brand)}${s.brand ? " · " : ""}${this.t("perKg", { cost: this.money((s.price / s.net) * 1000) })}${at ? `<br>${this.t("loadedIn", { printer: at.name })}` : ""}</small></div><b class="${s.left <= s.low ? "warn" : ""}">${esc(this.g(s.left))}</b></div><div class="bar"><i style="width:${share.toFixed(1)}%"></i></div></button>`;
    }).join("")}`).join("");
  }

  spoolForm(s) {
    if (!s) return;
    const isNew = !s.id;
    const last = isNew && this.data.spools.length ? this.data.spools[this.data.spools.length - 1] : {};
    const fits = isNew ? [] : reprints(s, this.data.spools, this.data.prints);
    const kinds = Object.keys(DENSITY).map((k) => [k, k === "Other" ? say(this.lang, "other_material") : k]);
    this.open(`${this.head(this.t(isNew ? "addSpool" : "editSpool"))}<form>
      ${this.field("name", s.name, 'maxlength="80" required')}
      <div class="two"><label>${this.t("material")}<select name="material">${this.options(kinds, s.material || last.material || "PLA")}</select></label><label>${this.t("color")}<input type="color" name="color" value="${esc(s.color || "#d33f3f")}"></label></div>
      <div class="two">${this.field("spoolPrice", s.price ?? last.price ?? "", 'inputmode="decimal"')}${this.field("net", s.net ?? last.net ?? 1000, 'inputmode="decimal"')}</div>
      <div class="two">${this.field("leftNow", Math.round((s.left ?? last.net ?? 1000) * 10) / 10, 'inputmode="decimal"')}${isNew ? this.field("more", 1, 'type="number" min="1" max="50"') : this.field("low", s.low, 'inputmode="decimal"')}</div>
      ${fits.length ? `<details><summary>🧵 ${this.t("fits")}</summary><p class="sub">${this.t("fitsHint")}</p><ul>${fits.map(([name, grams]) => `<li>${esc(name)} · ${this.num(grams, 1)} g</li>`).join("")}</ul></details>` : ""}
      <details><summary>⚖️ ${this.t("weigh")}</summary><div class="two">${this.field("gross", "", 'inputmode="decimal"')}${this.field("emptyWeight", 200, 'inputmode="decimal"')}</div><small>${this.t("weighHint")}</small></details>
      <details><summary>${this.t("advanced")}</summary>${this.field("brand", s.brand ?? last.brand ?? "", 'maxlength="80"')}${isNew ? this.field("low", 100, 'inputmode="decimal"') : ""}
        <div class="two">${this.field("density", s.density ?? "", 'inputmode="decimal"')}${this.field("diameter", s.diameter ?? last.diameter ?? 1.75, 'inputmode="decimal"')}</div>
        <label>${this.t("note")}<textarea name="note" rows="2" maxlength="500">${esc(s.note)}</textarea></label></details>
      <details><summary>💧 ${this.t("drying")}</summary><div class="two">${this.field("opened", s.opened, 'type="date"')}${this.field("dried", s.dried, 'type="date"')}</div>${this.field("dry", s.dry, 'inputmode="numeric"')}<small>${this.t("dryHint")}</small></details>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button>${isNew ? "" : `<button class="btn" type="button" data-act="label" data-id="${esc(s.id)}">🏷️ ${this.t("label")}</button><button class="btn bad" type="button" data-act="remove_spool" data-id="${esc(s.id)}">${this.t("remove")}</button>`}</div></form>`);
    const form = this.dialog.querySelector("form");
    const f = form.elements;
    let leftWritten = !isNew;
    form.addEventListener("input", (e) => {
      const { name } = e.target;
      if (name === "leftNow") leftWritten = true;
      if (name === "net" && !leftWritten) f.leftNow.value = f.net.value;
      if (name === "material") f.density.value = DENSITY[f.material.value];
      if ((name === "gross" || name === "emptyWeight") && f.gross.value) {
        leftWritten = true;
        f.leftNow.value = Math.max(0, Math.round((toNumber(f.gross.value) - toNumber(f.emptyWeight.value)) * 10) / 10);
      }
    });
    this.onSave = async (data) => {
      const get = (k) => data.get(k);
      const spool = { id: s.id || "", name: get("name"), material: get("material"), color: get("color"), price: get("spoolPrice"), net: get("net"), left: get("leftNow"), low: get("low"), brand: get("brand"), density: get("density"), diameter: get("diameter"), note: get("note"), opened: get("opened"), dried: get("dried"), dry: get("dry") };
      if (await this.do("spool", { spool, more: isNew ? Math.max(0, Math.min(49, (parseInt(get("more"), 10) || 1) - 1)) : 0 })) this.dialog.close();
    };
  }

  // --- prints ---

  history() {
    const { prints } = this.data;
    return `<div class="acts" style="margin:0 0 12px"><button class="btn go" data-act="new-print">＋ ${this.t("addPrint")}</button></div>${this.statsView()}${prints.map((p) => {
      const hours = (new Date(p.end) - new Date(p.start)) / 36e5;
      const sum = p.use.reduce((n, u) => n + u.grams, 0);
      return `<button class="card link" style="display:block;width:100%;padding:14px;border:1px solid var(--line);background:var(--card)" data-act="edit-print" data-id="${esc(p.id)}"><div class="top"><div class="t"><b>${p.outcome === "failed" ? "❌ " : ""}${p.photo ? "📷 " : ""}${esc(p.name || say(this.lang, "unnamed"))}</b><small>${esc([this.time(p.start), p.printer_name, this.hours(hours)].filter(Boolean).join(" · "))}</small></div><b>${esc(this.money(p.cost))}</b></div>
        ${p.outcome === "failed" ? `<small>${p.reason ? this.t(`r_${p.reason}`) : `❔ ${this.t("whyAsk")}`}</small>` : ""}
        <div style="margin-top:8px">${p.use.map((u) => `${this.dot(u)} ${esc(u.name || say(this.lang, "noSpool"))} ${esc(this.g(u.grams))}`).join(" &nbsp; ") || `<span class="warn">${this.t("missing")}</span>`}</div>
        <small>${this.t("split", { filament: this.money(p.use.reduce((n, u) => n + u.cost, 0)), power: `${this.money(p.power)}${p.measured || !p.power ? "" : ` (${say(this.lang, "guessed")})`}`, wear: this.money(p.wear) })}${sum && p.use.length > 1 ? ` · ${esc(this.g(sum))}` : ""}</small></button>`;
    }).join("") || `<div class="empty">${this.t("noPrints")}</div>`}`;
  }

  /** Hvor tit det går galt, for hvert materiale og hver printer. */
  statsView() {
    const { materials, printers, reasons } = this.data.stats;
    if (!materials.length && !printers.length && !reasons.length) return "";
    const most = Math.max(1, ...reasons.map((r) => r.count));
    const known = reasons.filter((r) => r.reason);
    const tip = known.length && TEXT[`h_${known[0].reason}`] ? `<p>💡 ${this.t(`h_${known[0].reason}`)}</p>` : "";
    // Er der ikke valgt en årsag på noget endnu, er der ikke noget at sammenligne
    const why = !reasons.length ? "" : `<h3>${this.t("why")}</h3>${known.length ? reasons.map((r) => `<div class="score"><div><b>${this.t(r.reason ? `r_${r.reason}` : "whyNone")}</b><span>${this.t(r.count === 1 ? "whyOnce" : "whyTimes", { n: r.count, cost: this.money(r.lost) })}</span></div><div class="bar" aria-hidden="true"><i style="width:${Math.round((r.count / most) * 100)}%"></i></div></div>`).join("") + tip : `<p>${this.t("whyAsk")}</p>`}`;
    const list = (rows) => rows.map((r) => {
      const share = Math.round((r.failed / r.runs) * 100);
      return `<div class="score"><div><b>${esc(r.name)}</b><span>${this.t(r.runs === 1 ? "stRun" : "stRuns", { n: r.runs })}</span></div><div class="bar" role="img" aria-label="${this.t("stFailed", { n: r.failed, share })}"><i style="width:${share}%"></i></div><small>${r.failed ? `${this.t("stFailed", { n: r.failed, share })}${r.grams ? ` · ${this.t("stLost", { grams: this.g(r.grams), cost: this.money(r.lost) })}` : ""}` : this.t("stGood")}</small></div>`;
    }).join("");
    return `<details class="card" style="padding:4px 14px 10px" ${this.statsOpen ? "open" : ""}><summary data-act="stats">📊 ${this.t("stats")}</summary>${materials.length ? `<h3>${this.t("material")}</h3>${list(materials)}` : ""}${printers.length > 1 ? `<h3>${this.t("printer")}</h3>${list(printers)}` : ""}${why}</details>`;
  }

  hours(n) {
    const minutes = Math.round(n * 60);
    return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
  }

  /** En linje med en rulle og gram. Bruges til prints og i beregneren. */
  useLine(spool = "", grams = "", name = "") {
    const rows = this.data.spools.map((s) => [s.id, `${s.name} (${s.material}, ${this.num(s.left, 0)} g)`]);
    if (spool && !rows.some(([id]) => id === spool)) {
      // Rullen er slettet, men et gammelt print husker den
      if (name) rows.push([spool, name]);
      else spool = "";
    }
    return `<div class="line"><label>${this.t("spool")}<select name="spool">${this.options([["", say(this.lang, "noSpool")], ...rows], spool)}</select></label><label>${this.t("grams")}<input name="grams" inputmode="decimal" value="${esc(grams)}"></label><button class="x" type="button" data-act="drop-line" aria-label="${this.t("remove")}">✕</button></div>`;
  }

  lines(data) {
    const grams = data.getAll("grams");
    return data.getAll("spool").map((spool, i) => ({ spool, grams: grams[i] })).filter((x) => x.grams !== "");
  }

  printForm(p) {
    if (!p) return;
    const isNew = !p.id;
    const loaded = (id) => ((this.data.printers.find((x) => x.id === id) || {}).slots || []).find(Boolean) || "";
    const first = this.data.printers[0] ? this.data.printers[0].id : "";
    const use = p.use && p.use.length ? p.use : [{ spool: loaded(isNew ? first : p.printer), grams: "" }];
    const local = (at) => new Date(at - new Date(at).getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
    this.open(`${this.head(this.t(isNew ? "addPrint" : "editPrint"))}<form>
      ${this.field("name", p.name, 'maxlength="200"')}
      ${isNew ? `<label>${this.t("printer")}<select name="printer">${this.options([["", say(this.lang, "none")], ...this.data.printers.map((x) => [x.id, x.name])], first)}</select></label><div class="two">${this.field("started", local(Date.now()), 'type="datetime-local" required')}${this.field("hours", "", 'inputmode="decimal"')}</div>` : ""}
      <label>${this.t("outcome")}<select name="outcome">${this.options([["done", say(this.lang, "done")], ["failed", say(this.lang, "failed")]], p.outcome || "done")}</select></label>
      <label id="why" ${p.outcome === "failed" ? "" : "hidden"}>${this.t("why")}<select name="reason">${this.options([["", say(this.lang, "whyNone")], ...REASONS.map((r) => [r, say(this.lang, `r_${r}`)])], p.reason || "")}</select></label>
      ${this.orderPick(p.order)}
      <h3>${this.t("usedFilament")}</h3><div class="lines">${use.map((u) => this.useLine(u.spool, u.grams, u.name)).join("")}</div><button class="btn" type="button" data-act="add-line" style="margin-top:8px">＋ ${this.t("addLine")}</button>
      ${isNew ? "" : `<div id="photo"></div>`}<p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button></div>
      ${isNew ? "" : `<div class="acts"><button class="btn bad" type="button" data-act="remove_print" data-id="${esc(p.id)}" data-back="1">${this.t("removeBack")}</button><button class="btn bad" type="button" data-act="remove_print" data-id="${esc(p.id)}">${this.t("removeKeep")}</button></div>`}</form>`, isNew ? null : () => this.drawPhoto(p.id));
    if (!isNew) this.drawPhoto(p.id);
    const { outcome } = this.dialog.querySelector("form").elements;
    outcome.addEventListener("change", () => (this.dialog.querySelector("#why").hidden = outcome.value !== "failed"));
    if (isNew) {
      // Printet er lige blevet færdigt, indtil man selv vælger en anden start
      const { started, hours } = this.dialog.querySelector("form").elements;
      let chosen = false;
      started.addEventListener("input", () => (chosen = true));
      hours.addEventListener("input", () => {
        const n = toNumber(hours.value) || 0;
        if (!chosen && n >= 0 && n <= 1440) started.value = local(Date.now() - n * 36e5);
      });
    }
    this.onSave = async (data) => {
      const row = { name: data.get("name"), outcome: data.get("outcome"), reason: data.get("reason"), use: this.lines(data) };
      if (data.has("order")) row.order = data.get("order");
      let ok;
      if (isNew) {
        const start = new Date(data.get("started"));
        if (Number.isNaN(+start)) return this.note("e_time");
        const end = new Date(+start + (toNumber(data.get("hours")) || 0) * 36e5);
        ok = await this.do("add_print", { print: { ...row, printer: data.get("printer"), start: start.toISOString(), end: end.toISOString() } });
      } else ok = await this.do("fix_print", { print: { ...row, id: p.id } });
      if (ok) this.dialog.close();
      return undefined;
    };
  }

  /** Billedet af printet. Linket er underskrevet og virker kun kort. */
  async drawPhoto(id) {
    const place = this.dialog.querySelector("#photo"), p = this.data.prints.find((x) => x.id === id);
    if (!place || !p || place.dataset.photo === (p.photo || "")) return; // det samme som før
    place.dataset.photo = p.photo || "";
    place.innerHTML = `${p.photo ? `<img class="photo" alt="${esc(p.name || say(this.lang, "unnamed"))}">` : ""}<div class="acts"><label class="btn file">📷 ${this.t(p.photo ? "newPhoto" : "addPhoto")}<input type="file" accept="image/jpeg,image/png,image/webp"></label>${p.photo ? `<button class="btn bad" type="button" data-act="remove_photo" data-id="${esc(id)}">${this.t("dropPhoto")}</button>` : ""}</div>`;
    place.querySelector("input").addEventListener("change", (e) => this.sendPhoto(id, e.target));
    if (!p.photo) return;
    const img = place.querySelector("img");
    try {
      const { path } = await this._hass.callWS({ type: "auth/sign_path", path: `/api/printmate/photo/${p.photo}`, expires: 60 });
      img.src = this._hass.hassUrl ? this._hass.hassUrl(path) : path;
    } catch {
      img.hidden = true;
    }
  }

  async sendPhoto(id, input) {
    const file = input.files[0];
    if (!file) return;
    input.disabled = true;
    this.note("sending");
    let answer = null;
    try {
      answer = await this._hass.fetchWithAuth(`/api/printmate/photo?print=${encodeURIComponent(id)}`, { method: "POST", body: await shrink(file) });
    } catch {
      // siges herunder
    }
    if (!input.isConnected) return;
    input.disabled = false;
    input.value = "";
    if (answer && answer.ok) return this.note("");
    const found = answer ? await answer.json().catch(() => ({})) : {};
    this.note(TEXT[`e_${found.message}`] ? `e_${found.message}` : "e_failed");
  }

  // --- beregneren ---

  calcView() {
    const s = this.data.settings;
    const printer = this.data.printers[0];
    return `<form id="calc"><label class="btn go file" style="margin-top:0">📄 ${this.t("pickFile")}<input type="file"></label><br><small>${this.t("fileHint")}</small><p id="calc-err" role="status" style="overflow-wrap:anywhere"></p><div id="plates"></div><div id="model"></div>
      <label>${this.t("printer")}<select name="printer">${this.options([["", say(this.lang, "none")], ...this.data.printers.map((x) => [x.id, x.name])], printer ? printer.id : "")}</select></label>
      <div class="lines">${this.useLine(printer ? printer.slots.find(Boolean) || "" : "")}</div><button class="btn" type="button" data-act="add-line" style="margin-top:8px">＋ ${this.t("addLine")}</button>
      <div class="two">${this.field("hours", "", 'inputmode="decimal"')}${this.field("count", 1, 'type="number" min="1" max="10000"')}</div>
      <details><summary>${this.t("business")}</summary><div class="two">${["labour", "minutes", "profit", "waste", "vat"].map((k) => this.field(k, this.plain(s[k]), 'inputmode="decimal"')).join("")}</div>${this.admin ? `<button class="btn" type="button" data-act="remember" style="margin-top:10px">${this.t("remember")}</button>` : ""}</details>
      <div class="card" id="result" style="margin-top:14px"></div>
      <div class="acts"><button class="btn" type="button" data-act="price-order">📦 ${this.t("orderFrom")}</button><button class="btn" type="button" data-act="price-quote">📄 ${this.t("quote")}</button></div>
      <div id="cheap"></div>
      <div id="keep" hidden><button class="btn go" type="button" data-act="save-job">${this.t("saveJob")}</button><br><small>${this.t("saveJobHint")}</small>${this.data.printers.length ? `<br><button class="btn" type="button" data-act="enqueue-file" style="margin-top:10px">🖨️ ${this.t("enqueue")}</button>` : ""}</div></form>
      <div id="jobs">${(this.jobsHtml = this.jobs())}</div>`;
  }

  drawJobs() {
    const place = this.main.querySelector("#jobs");
    const html = this.jobs();
    if (html === this.jobsHtml) return;
    place.innerHTML = this.jobsHtml = html;
  }

  jobs() {
    return `${this.data.jobs.length ? `<h2>${this.t("jobs")}</h2>${this.data.jobs.slice(0, 20).map((j) => `<div class="row" style="flex-wrap:nowrap"><button class="link t" data-act="use-job" data-id="${esc(j.id)}"><b>${esc(j.name)}</b><small>${esc(this.g(j.grams.reduce((a, b) => a + b, 0)))}${j.seconds ? ` · ${esc(this.hours(j.seconds / 3600))}` : ""}</small></button><button class="x" data-act="remove_job" data-id="${esc(j.id)}" aria-label="${this.t("remove")}">✕</button></div>`).join("")}` : ""}`;
  }

  wireCalc() {
    const form = this.main.querySelector("#calc");
    form.addEventListener("input", (e) => {
      const { name } = e.target;
      const first = form.querySelector(".lines select");
      if (this.model && (["infill", "scale"].includes(name) || e.target === first)) this.weighModel();
      if (this.model && e.target === first) this.paintModel();
      this.calculate();
    });
    form.querySelector("input[type=file]").addEventListener("change", async (e) => {
      const place = form.querySelector("#calc-err");
      const input = e.target;
      const file = input.files[0];
      if (!file) return;
      form.querySelector("#plates").innerHTML = "";
      place.classList.remove("bad-text");
      place.textContent = say(this.lang, "reading");
      try {
        const found = await readAny(file);
        place.textContent = "";
        if (!form.isConnected) return;
        if (found.model) this.showModel(found);
        else {
          this.fill(found);
          this.showPlates(found);
        }
      } catch (err) {
        const key = `f_${err.message}`;
        place.textContent = say(this.lang, TEXT[key] ? key : "f_format");
        place.classList.add("bad-text");
        this.model = null;
        form.querySelector("#model").innerHTML = "";
      }
      input.value = "";
    });
    form.elements.printer.addEventListener("change", () => {
      if (!this.sliced) return;
      // En anden printer har andre ruller. Er filen ny, kan den stadig huskes
      const hidden = form.querySelector("#keep").hidden;
      this.fill(this.sliced);
      form.querySelector("#keep").hidden = hidden;
    });
    this.sliced = null;
    this.model = null;
    this.calculate();
  }

  /** Er der flere plader i filen, kan man regne på dem alle eller på én. Kun én plade ad gangen kan huskes, for det er det, printeren printer. */
  showPlates({ name, plates, ...all }) {
    if (!plates) return;
    const form = this.main.querySelector("#calc");
    form.querySelector("#keep").hidden = true;
    form.querySelector("#plates").innerHTML = `<label>${this.t("plate")}<select name="plate">${this.options([["", say(this.lang, "allPlates", { n: plates.length })], ...plates.map((p, i) => [String(i), say(this.lang, "plateNo", { n: p.index })])], "")}</select></label><small>${this.t("plateHint")}</small>`;
    form.elements.plate.addEventListener("change", (e) => {
      const p = plates[e.target.value];
      // Plade 1 hedder det samme som filen, og de andre får nummeret på, som Bambu Studio gør
      this.fill(p ? { ...p, name: p.index > 1 ? name.replace(/(\.gcode)?\.3mf$/i, "") + `_plate_${p.index}` : name } : { ...all, name });
      form.querySelector("#keep").hidden = !p;
    });
  }

  /** En model, der ikke er slicet: billede, mål og et skøn. Skønnet kan ikke huskes, for det passer ikke til printerens fil. */
  showModel({ name, model }) {
    const form = this.main.querySelector("#calc");
    this.sliced = null;
    this.model = model;
    form.querySelector("#calc-err").textContent = name;
    form.querySelector("#keep").hidden = true;
    const first = form.querySelector(".lines select");
    const p = this.data.printers.find((x) => x.id === form.elements.printer.value);
    form.querySelector(".lines").innerHTML = this.useLine((first && first.value) || (p && p.slots.find(Boolean)) || "");
    form.elements.hours.value = "";
    form.querySelector("#model").innerHTML = `<div class="card model"><canvas width="320" height="320" role="img" aria-label="${this.t("modelPicture")}"></canvas><div><p id="model-facts"></p>
      ${model.open ? `<p class="warn">⚠️ ${this.t("modelOpen")}</p>` : ""}<div class="two">${this.field("scale", 100, 'inputmode="decimal"')}${this.field("infill", 15, 'inputmode="decimal"')}</div><small>${this.t("modelHint")}</small></div></div>`;
    this.paintModel();
    this.weighModel();
    this.calculate();
  }

  paintModel() {
    const canvas = this.main.querySelector("#model canvas");
    const s = this.spool(this.main.querySelector("#calc .lines select")?.value);
    const picture = new ImageData(paint(this.model.meshes, canvas.width, s ? s.color : undefined), canvas.width);
    canvas.getContext("2d").putImageData(picture, 0, 0);
  }

  /** Regn skønnet ud, og sæt det ind som gram på den første linje. */
  weighModel() {
    const form = this.main.querySelector("#calc");
    const { size, volume, count } = this.model;
    const scale = Math.max(0, toNumber(form.elements.scale.value) || 0);
    const line = form.querySelector(".lines .line");
    const s = line && this.spool(line.querySelector("select").value);
    const grams = estimate(this.model, { scale, infill: toNumber(form.elements.infill.value) || 0, density: s ? s.density : undefined });
    const mm = size.map((n) => this.num((n * scale) / 100, 1)).join(" × ");
    form.querySelector("#model-facts").innerHTML = `<b>${this.t(count > 1 ? "modelBiggest" : "modelSize", { size: mm })}</b><br>${count > 1 ? `${this.t("modelCount", { n: count })}<br>` : ""}${this.t("modelVolume", { n: this.num((volume * (scale / 100) ** 3) / 1000, 1) })}<br>${this.t("modelGrams", { grams: this.g(grams) })}`;
    if (line) line.querySelector("input").value = this.plain(grams, 1);
  }

  /** Sæt en fils tal ind. Plads 1 i sliceren er den første rulle i printeren. */
  fill(found) {
    const form = this.main.querySelector("#calc");
    const p = this.data.printers.find((x) => x.id === form.elements.printer.value);
    this.model = null;
    form.querySelector("#model").innerHTML = "";
    const used = found.grams.map((g, i) => [i, g]).filter(([, g]) => g > 0);
    const slots = p ? p.slots : [];
    const only = used.length === 1 && slots.filter(Boolean).length === 1 ? slots.find(Boolean) : "";
    form.querySelector(".lines").innerHTML = used.map(([i, g]) => this.useLine(only || slots[(found.slots || [])[i] ?? i] || "", g)).join("");
    form.elements.hours.value = found.seconds ? this.plain(found.seconds / 3600) : "";
    this.sliced = { name: found.name, seconds: found.seconds, grams: found.grams, slots: found.slots, order: used.map(([i]) => i) };
    form.querySelector("#calc-err").textContent = found.name;
    form.querySelector("#keep").hidden = false;
    this.calculate();
  }

  calculate() {
    const form = this.main.querySelector("#calc");
    const data = new FormData(form);
    const get = (k) => toNumber(data.get(k)) || 0;
    const p = this.data.printers.find((x) => x.id === data.get("printer"));
    const watts = p ? averageWatts(this.data.prints, p.id) ?? p.average : 0;
    const use = this.lines(data).map((x) => {
      const s = this.spool(x.spool);
      return { grams: toNumber(x.grams) || 0, rate: s ? s.price / s.net : 0 };
    });
    const c = price({ use, hours: get("hours"), watts, kwh: this.data.rate, wear: p ? p.wear : 0, count: get("count") }, { labour: get("labour"), minutes: get("minutes"), profit: get("profit"), waste: get("waste"), vat: get("vat") });
    this.sale = c.sale;
    const row = (k, n) => `<tr><td>${this.t(`c_${k}`)}</td><td>${esc(this.money(n))}</td></tr>`;
    form.querySelector("#result").innerHTML = `<table>${["filament", "power", "wear", "waste", "labour"].filter((k) => c[k] || k === "filament").map((k) => row(k, c[k])).join("")}<tr><th>${this.t("c_cost")}</th><th>${esc(this.money(c.cost))}</th></tr>${row("profit", c.profit)}${row("vat", c.vat)}<tr class="big"><th>${this.t("c_sale")}</th><th>${esc(this.money(c.sale))}</th></tr></table>${get("count") > 1 ? `<p style="margin:10px 0 0"><b>${this.t("each", { cost: this.money(c.each) })}</b></p>` : ""}`;
    this.cheapest(get("hours"), (watts / 1000) * get("hours"));
  }

  /** Hvornår er strømmen billigst til printet? Kun når WattMate er her og kender priserne. */
  cheapest(hours, kwh) {
    const place = this.main.querySelector("#cheap");
    clearTimeout(this.asking);
    this.cheap = null;
    place.innerHTML = "";
    if (!this.data.mates.wattmate || hours < 0.5 || hours > 96) return;
    this.asking = setTimeout(async () => {
      let found = null;
      try {
        found = await this._hass.connection.sendMessagePromise({ type: "printmate/do", action: "best", data: { hours, kwh: kwh || hours * 0.1 } });
      } catch {
        // uden svar bliver der bare ikke vist noget
      }
      if (!found || !place.isConnected || this.main.querySelector("#calc").elements.hours.value === "") return;
      const save = kwh && found.now !== null ? found.now - found.cost : 0;
      if (new Date(found.start) - Date.now() < 9e5) place.innerHTML = `<div class="best">⚡ <b>${this.t("cheapNow")}</b></div>`;
      else {
        this.cheap = found.start;
        place.innerHTML = `<div class="best">⚡ <b>${this.t("cheapAt", { time: this.time(found.start) })}</b>${save >= 0.01 ? `<br>${this.t("cheapSave", { cost: this.money(save) })}` : ""}<div class="acts"><button class="btn" type="button" data-act="wait">🔔 ${this.t("waitTell")}</button></div></div>`;
      }
    }, 500);
  }

  async wait() {
    const name = (this.sliced && this.sliced.name) || "";
    if (!this.cheap || !(await this.do("wait", { at: this.cheap, name }))) return;
    this.main.querySelector("#cheap").innerHTML = "";
    this.toast(say(this.lang, this.data.settings.phones.length ? "waitOk" : "waitNoPhone"));
  }

  async saveJob() {
    const form = this.main.querySelector("#calc");
    const data = new FormData(form);
    const p = this.data.printers.find((x) => x.id === data.get("printer"));
    const { name, seconds, grams, order } = this.sliced;
    // Er der valgt en rulle, som sidder på en anden plads, huskes den plads
    const slots = grams.map((_, i) => i);
    data.getAll("spool").forEach((id, n) => {
      const at = p && id ? p.slots.indexOf(id) : -1;
      if (at >= 0 && order[n] !== undefined) slots[order[n]] = at;
    });
    if (!(await this.do("job", { job: { name, seconds, grams, slots } }))) return;
    this.toast(say(this.lang, "jobSaved"));
    form.querySelector("#keep").hidden = true;
  }

  async remember() {
    const data = new FormData(this.main.querySelector("#calc"));
    const settings = Object.fromEntries(["labour", "minutes", "profit", "waste", "vat"].map((k) => [k, data.get(k)]));
    if (await this.do("settings", { settings })) this.toast(say(this.lang, "saved"));
  }

  // --- tryk ---

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    const { id } = data;
    if (act === "menu") this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
    else if (act === "tab") {
      this.main.innerHTML = "";
      this.tab = id;
      this.draw();
    } else if (act === "settings") this.settings();
    else if (act === "planner") openPlanner(this);
    else if (act === "hub") openHub(this._hass);
    else if (act === "enqueue") this.queueForm({});
    else if (act === "enqueue-file") this.queueForm({ name: this.sliced.name, hours: this.sliced.seconds / 3600, grams: this.sliced.grams.reduce((a, b) => a + b, 0), file: true });
    else if (act === "unqueue" || act === "first" || act === "dried") this.do(act, { id });
    else if (act === "look") openLook(this._hass, "printmate", { accent: "#3f5fa8" });
    else if (act === "new-printer") this.findPrinter();
    else if (act === "pick-printer") this.printerForm(id ? this.found[Number(id)] : {});
    else if (act === "edit-printer") this.printerForm(this.data.printers.find((p) => p.id === id));
    else if (act === "load") this.loadForm(id, Number(data.slot));
    else if (act === "set-spool") this.do("load", { id, slot: Number(data.slot), spool: data.spool }).then((ok) => ok && this.dialog.close());
    else if (act === "new-spool") this.spoolForm({});
    else if (act === "edit-spool") this.spoolForm(this.spool(id));
    else if (act === "label") this.label(id);
    else if (act === "labels") this.printLabels(this.matching());
    else if (act === "print-label") this.printLabels([this.spool(id)].filter(Boolean));
    else if (act === "new-part") this.partForm({ printer: id });
    else if (act === "edit-part") this.partForm(this.data.parts.find((p) => p.id === id));
    else if (act === "fresh_part") {
      if (this.armed(el)) this.do(act, { id }).then((ok) => ok && this.dialog.close());
    } else if (act === "new-order") this.orderForm({});
    else if (act === "edit-order") this.orderForm(this.data.orders.find((o) => o.id === id));
    else if (act === "order-next") this.do("order_state", { id, state: data.what });
    else if (act === "order-paid") this.do("order_paid", { id, paid: true });
    else if (act === "old-orders") this.oldOpen = !this.oldOpen;
    else if (act === "quote") this.quoteForm(this.data.orders.find((o) => o.id === id));
    else if (act === "price-order" || act === "price-quote") {
      const count = Math.max(1, parseInt(this.main.querySelector("#calc").elements.count.value, 10) || 1);
      const file = this.sliced ? this.sliced.name : this.model ? this.main.querySelector("#calc-err").textContent : "";
      const order = { name: file.replace(/(\.(gcode|bgcode|gco|3mf|stl))+$/i, ""), count, price: this.sale ? Math.round(this.sale * 100) / 100 : null };
      if (act === "price-order") this.orderForm(order);
      else this.quoteForm(order, this.modelImage());
    } else if (act === "queue-order") this.queueForm({ order: id, name: (this.data.orders.find((o) => o.id === id) || {}).name });
    else if (act === "new-print") this.printForm({});
    else if (act === "stats") this.statsOpen = !this.statsOpen; // så den bliver åben, når der tegnes igen
    else if (act === "remove_photo") {
      if (this.armed(el)) this.do(act, { id });
    }
    else if (act === "edit-print") this.printForm(this.data.prints.find((p) => p.id === id));
    else if (act === "add-line") el.closest("form").querySelector(".lines").insertAdjacentHTML("beforeend", this.useLine());
    else if (act === "drop-line") {
      const form = el.closest("form");
      el.closest(".line").remove();
      if (form.id === "calc") {
        form.querySelector("#keep").hidden = true; // linjerne passer ikke længere til filen
        this.sliced = null;
        this.calculate();
      }
    } else if (act === "save-job") this.saveJob();
    else if (act === "wait") this.wait();
    else if (act === "stop_wait") this.do("stop_wait", { id });
    else if (act === "shop") this.do("shop", { id }).then((ok) => ok && this.toast(say(this.lang, "shopped")));
    else if (act === "remember") this.remember();
    else if (act === "use-job") {
      const job = this.data.jobs.find((j) => j.id === id);
      if (!job) return; // slettet på en anden skærm
      this.main.querySelector("#plates").innerHTML = "";
      this.fill(job);
      this.main.querySelector("#keep").hidden = true;
      scrollTo({ top: 0, behavior: "smooth" });
    } else if (act === "test") this.test(el);
    else if (act === "backup") this.backup();
    else if (act === "export") this.download("/api/printmate/backup");
    else if (act === "import" && (id === "add" || this.armed(el))) this.useBackup(id, el);
    else if (["remove_spool", "remove_printer", "remove_print", "remove_job", "remove_order", "remove_part"].includes(act) && this.armed(el)) {
      this.do(act, { id, back: !!data.back }).then((ok) => {
        if (ok && this.dialog.open) this.dialog.close();
      });
    }
    return true;
  }

  // --- backup og filer ---

  note(key) {
    const place = this.dialog.querySelector(".err");
    if (place) place.textContent = key ? say(this.lang, key) : "";
  }

  /** Et link med underskrift, der kun virker kort, så filen kan hentes uden at logge ind igen. */
  async download(path) {
    try {
      const signed = await this._hass.callWS({ type: "auth/sign_path", path, expires: 60 });
      const link = document.createElement("a");
      link.href = this._hass.hassUrl ? this._hass.hassUrl(signed.path) : signed.path;
      link.download = "";
      link.rel = "noopener";
      document.body.append(link);
      link.click();
      link.remove();
    } catch (err) {
      this.toast(this.problem(err));
    }
  }

  // --- backup ---

  backup() {
    this.open(`${this.head(`💾 ${this.t("backup")}`)}<p>${this.t("backupHint")}</p>
      <div class="acts"><button class="btn go" data-act="export">⬇️ ${this.t("export")}</button><label class="btn file" style="margin:0">⬆️ ${this.t("import")}<input type="file" accept=".json,application/json"></label></div>
      <p class="err" role="status"></p>`);
    this.dialog.querySelector("input[type=file]").addEventListener("change", async (e) => {
      const input = e.target;
      const box = input.closest(".box");
      input.disabled = true;
      this.note("loading");
      let answer = null;
      let found = {};
      try {
        answer = await this._hass.fetchWithAuth("/api/printmate/backup", { method: "POST", body: input.files[0] });
        found = await answer.json().catch(() => ({}));
      } catch {
        // siges herunder
      }
      if (!box.isConnected) return;
      input.disabled = false;
      input.value = "";
      if (!answer || !answer.ok) return this.note(TEXT[`e_${found.message}`] ? `e_${found.message}` : "e_failed");
      return this.chooseBackup(found);
    });
  }

  chooseBackup(found) {
    const day = this.time(found.made);
    this.open(`${this.head(`💾 ${this.t("backup")}`)}<div class="best"><b>${this.t("backupFrom", { day })}</b><br>${this.t("backupHas", { spools: found.spools, prints: found.prints })}</div>
      <p>${this.t("backupNow", { spools: this.data.spools.length })}</p>
      <div class="acts"><button class="btn go" data-act="import" data-id="add">${this.t("importAdd")}</button><button class="btn bad" data-act="import" data-id="replace">${this.t("importReplace")}</button></div>
      <small>${this.t("importHint")}</small><p class="err" role="status"></p>`);
  }

  async useBackup(how, el) {
    el.disabled = true;
    if (await this.do("import", { how })) {
      this.dialog.close();
      this.toast(say(this.lang, "imported"));
    } else el.disabled = false;
  }

  options(rows, chosen) {
    return rows.map(([v, name]) => `<option value="${esc(v)}" ${v === chosen ? "selected" : ""}>${esc(name)}</option>`).join("");
  }

  field(name, value, extra = "") {
    return `<label>${this.t(name)}<input name="${name}" value="${esc(value)}" ${extra}></label>`;
  }

  /** Enheder af bestemte slags. Den valgte er altid med, også når den mangler lige nu. */
  entities(chosen, keep) {
    const rows = Object.values(this._hass.states).filter((s) => keep(s)).map((s) => [s.entity_id, `${s.attributes.friendly_name || s.entity_id}${s.attributes.unit_of_measurement ? ` (${s.attributes.unit_of_measurement})` : ""}`]).sort((a, b) => a[1].localeCompare(b[1]));
    if (chosen && !rows.some(([id]) => id === chosen)) rows.unshift([chosen, chosen]);
    return rows;
  }

  // --- en printer ---

  async findPrinter() {
    this.open(`${this.head(this.t("addPrinter"))}<p>${this.t("looking")}</p><p class="err"></p>`);
    const box = this.dialog.querySelector(".box");
    const answer = await this.do("find");
    if (!box.isConnected || !this.dialog.open) return;
    const taken = new Set(this.data.printers.map((p) => p.device).filter(Boolean));
    this.found = ((answer && answer.printers) || []).filter((p) => !taken.has(p.device));
    this.open(`${this.head(this.t("addPrinter"))}${this.found.length ? `<h3>${this.t("find")}</h3><p class="sub">${this.t("findHint")}</p>${this.found.map((p, i) => `<button class="btn go" style="display:block;width:100%;margin-top:8px;text-align:left" data-act="pick-printer" data-id="${i}">🖨️ ${esc(p.name)}</button>`).join("")}` : ""}
      <button class="btn" style="display:block;width:100%;margin-top:14px;text-align:left" data-act="pick-printer" data-id="">${this.t("other")}</button><small>${this.t("otherHint")}</small>`);
  }

  printerForm(p) {
    if (!p) return;
    const isNew = !p.id;
    const unit = (s) => s.attributes.unit_of_measurement;
    const sensors = (chosen, keep) => this.options([["", say(this.lang, "none")], ...this.entities(chosen, (s) => s.entity_id.startsWith("sensor.") && keep(s))], chosen || "");
    const watts = this.entities("", (s) => s.entity_id.startsWith("sensor.") && ["W", "kW", "MW"].includes(unit(s)));
    const kwh = this.entities("", (s) => s.entity_id.startsWith("sensor.") && ["Wh", "kWh", "MWh"].includes(unit(s)));
    const lost = p.meter && ![...watts, ...kwh].some(([id]) => id === p.meter) ? [[p.meter, p.meter]] : [];
    const slots = p.slots || [""];
    this.open(`${this.head(this.t(isNew ? "addPrinter" : "editPrinter"))}<form>
      ${this.field("name", p.name, 'maxlength="80" required')}
      <label>${this.t("slots")}<input name="slots" type="number" min="1" max="32" value="${slots.length}" required></label><small>${this.t("slotsHint")}</small>
      <label>📟 ${this.t("meter")}<select name="meter">${this.options([["", say(this.lang, "noMeter")], ...lost], p.meter || "")}<optgroup label="${this.t("byWatts")}">${this.options(watts, p.meter)}</optgroup><optgroup label="${this.t("byKwh")}">${this.options(kwh, p.meter)}</optgroup></select></label>
      <div class="two"><label id="average">${this.t("average")}<input name="average" inputmode="decimal" value="${esc(p.average || "")}"></label>${this.field("wear", p.wear || "", 'inputmode="decimal"')}</div><small>${this.t("wearHint")}</small>
      <label class="check"><input type="checkbox" name="tell" ${isNew || p.tell ? "checked" : ""}>${this.t("tell")}</label>
      <details ${isNew && !p.status && !p.progress ? "open" : ""}><summary>${this.t("sensors")}</summary>
        <label>${this.t("status")}<select name="status">${sensors(p.status, (s) => !unit(s))}</select></label>
        <label>${this.t("progress")}<select name="progress">${sensors(p.progress, (s) => unit(s) === "%")}</select></label>
        <label>${this.t("file")}<select name="file">${sensors(p.file, (s) => !unit(s))}</select></label>
        <label>${this.t("usage")}<select name="usage">${sensors(p.usage, (s) => ["g", "kg", "mm", "cm", "m"].includes(unit(s)))}</select></label>
        ${[["camera", ["camera", "image"]], ["hold", ["button"]], ["resume", ["button"]]].map(([k, kinds]) => `<label>${this.t(k)}<select name="${k}">${this.options([["", say(this.lang, "none")], ...this.entities(p[k], (s) => kinds.includes(s.entity_id.split(".")[0]))], p[k] || "")}</select></label>`).join("")}
        <div class="two">${this.field("watts", p.watts || 40, 'inputmode="numeric"')}${this.field("pause", p.pause || 10, 'inputmode="numeric"')}</div><small>${this.t("wattsHint")}</small></details>
      <p class="warn" id="manual">${this.t("noAuto")}</p>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button>${isNew ? "" : `<button class="btn bad" type="button" data-act="remove_printer" data-id="${esc(p.id)}">${this.t("remove")}</button>`}</div></form>`);
    const form = this.dialog.querySelector("form");
    const f = form.elements;
    const show = () => {
      this.dialog.querySelector("#average").hidden = !!f.meter.value;
      this.dialog.querySelector("#manual").hidden = !!(f.status.value || f.progress.value || f.meter.value);
    };
    form.addEventListener("change", show);
    show();
    this.onSave = async (data) => {
      const row = Object.fromEntries(data);
      const count = Math.max(1, Math.min(32, parseInt(row.slots, 10) || 1));
      row.slots = Array.from({ length: count }, (_, i) => slots[i] || "");
      if (await this.do("printer", { printer: { ...row, tell: !!row.tell, id: p.id || "", device: p.device || "" } })) this.dialog.close();
    };
  }

  /** Månedens budget som en linje. Rød, når det er brugt. */
  budget(cost) {
    const most = this.data.settings.budget;
    if (!most) return "";
    const left = Math.round((most - cost) * 100) / 100;
    return `<div class="budget${left < 0 ? " bad" : ""}"><div class="bar"><i style="width:${Math.min(100, Math.max(0, (cost / most) * 100))}%"></i></div><small>${this.t(left < 0 ? "budgetOver" : "budgetLeft", { cost: this.money(Math.abs(left)), limit: this.money(most) })}</small></div>`;
  }

  // --- indstillinger ---

  settings() {
    const s = this.data.settings;
    const phones = Object.keys((this._hass.services || {}).notify || {}).filter((n) => n.startsWith("mobile_app_"));
    for (const p of s.phones) if (!phones.includes(p)) phones.push(p);
    const prices = this.entities(s.price, (x) => x.entity_id.startsWith("sensor.") && /\/(k|M)Wh$/i.test(x.attributes.unit_of_measurement || ""));
    this.open(`${this.head(this.t("settings"))}<form>
      <label>⚡ ${this.t("power")}<select name="price">${this.options([["", say(this.lang, "fixedRate")], ...prices], s.price)}</select></label>${this.data.mates.wattmate ? `<small>${this.t("powerHint")}</small>` : ""}
      ${this.field("kwh", this.plain(s.kwh, 4), 'inputmode="decimal"')}
      ${this.field("budget", s.budget ? this.plain(s.budget) : "", 'inputmode="decimal"')}<small>${this.t("budgetHint")}</small>
      <h3>${this.t("phones")}</h3>${phones.map((p) => `<label class="check"><input type="checkbox" name="phone" value="${esc(p)}" ${s.phones.includes(p) ? "checked" : ""}>${esc(p.replace("mobile_app_", "").replaceAll("_", " "))}</label>`).join("") || `<p class="sub">${this.t("noPhones")}</p>`}
      ${this.data.can_shop ? `<input type="hidden" name="has_shop" value="1"><label class="check"><input type="checkbox" name="auto_shop" ${s.auto_shop ? "checked" : ""}>${this.t("autoShop")}</label>` : ""}
      <label class="check"><input type="checkbox" name="dry" ${s.dry ? "checked" : ""}>${this.t("dryTell")}</label>
      <label class="check"><input type="checkbox" name="photos" ${s.photos ? "checked" : ""}>${this.t("photos")}</label><small>${this.t("photosHint")}</small>
      <label class="check"><input type="checkbox" name="voice" ${s.voice ? "checked" : ""}>${this.t("voice")}</label><small>${this.t("voiceHint")}</small>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="test">${this.t("test")}</button></div></form>
      <h3>${this.t("backup")}</h3><button class="btn" data-act="backup">💾 ${this.t("backupOpen")}</button>`);
    this.onSave = async (data) => {
      if (await this.saveSettings(data)) this.dialog.close();
    };
  }

  saveSettings(data) {
    return this.do("settings", { settings: { price: data.get("price"), kwh: data.get("kwh"), budget: data.get("budget"), phones: data.getAll("phone"), voice: data.has("voice"), photos: data.has("photos"), dry: data.has("dry"), ...(data.has("has_shop") && { auto_shop: data.has("auto_shop") }) } });
  }

  /** Testen gemmer først, så den går til de telefoner, der er sat hak ved. */
  async test(el) {
    if (!(await this.saveSettings(new FormData(el.closest("form"))))) return;
    const answer = await this.do("test");
    const place = this.dialog.querySelector(".err");
    if (answer && place) place.textContent = say(this.lang, "sent", { n: answer.sent });
  }
}

class PrintMateCard extends Base {
  setConfig(config) {
    this.config = config || {};
    if (this._hass) this.draw();
  }

  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    const lang = ((document.querySelector("home-assistant") || {}).hass || {}).language || "en";
    return { schema: [{ name: "title", selector: { text: {} } }], computeLabel: () => TEXT.cardTitle[lang.startsWith("da") ? 0 : 1] };
  }

  getCardSize() {
    return 4;
  }

  draw() {
    if (!this._hass) return;
    const body = this.data && this.data.printers.slice(0, 4).map((p) => this.printerCard(p, false)).join("");
    this.main.innerHTML = `<ha-card><h2 style="margin:0 0 6px"><button class="link" data-act="page">🖨️ ${esc((this.config || {}).title || "PrintMate")}</button></h2>${body || this.t(this.failed ? "off" : "loading")}</ha-card>`;
  }

  act(act, data, el) {
    if (super.act(act, data, el)) return true;
    if (act === "page") {
      history.pushState(null, "", "/printmate");
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
    }
    return true;
  }
}

const register = () => {
  if (customElements.get("printmate-panel")) return;
  customElements.define("printmate-panel", PrintMatePanel);
  customElements.define("printmate-card", PrintMateCard);
};
// Home Assistant skifter sin liste over elementer ud, mens siden starter. Et kort, der melder sig
// før det, er væk igen ("Konfigurationsfejl"), så vi venter, til siden er klar.
const ready = (left) => {
  if (!customElements.get("home-assistant") && left > 0) setTimeout(ready, 40, left - 1);
  else register();
};
ready(250);
window.customCards = window.customCards || [];
window.customCards.push({ type: "printmate-card", name: "PrintMate", description: "Hvad dine 3D-printere laver nu / What your 3D printers are doing now", preview: true });
