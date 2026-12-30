/** Prisoverslaget til den, der har bestilt et print: et pænt ark eller en besked. */
import { say } from "./text.js";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const DAYS = 14; // så længe gælder prisen, til man vælger noget andet

/** "2026-12-30" og 14 bliver til "2027-01-13" */
export function later(iso, days) {
  const day = new Date(`${iso}T12:00:00Z`);
  day.setUTCDate(day.getUTCDate() + days);
  return day.toISOString().slice(0, 10);
}

/** Et beløb, som folk skriver det: "1.250,50", "1,250.50" og "1500". null = det er ikke et tal. */
export function amount(text) {
  let found = String(text ?? "").replace(/\s/g, "");
  if (/^[1-9]\d{0,2}(,\d{3})+(\.\d+)?$/.test(found)) found = found.replaceAll(",", "");
  else if (/^[1-9]\d{0,2}(\.\d{3})+(,\d+)?$/.test(found)) found = found.replaceAll(".", "");
  found = found.replace(",", ".");
  return /^\d+(\.\d+)?$/.test(found) ? Number(found) : null;
}

export const withQuote = (Base) => class extends Base {
  quoteDay(iso) {
    return new Date(`${iso}T12:00:00`).toLocaleDateString(this._hass.language || "en", { day: "numeric", month: "long", year: "numeric" });
  }

  /** Fra beregneren er o uden id, og picture er billedet af modellen. */
  quoteForm(o, picture = "") {
    if (!o) return;
    const { settings } = this.data;
    const value = (v) => (v === null || v === undefined || v === "" ? "" : esc(this.plain(v)));
    this.open(`${this.head(`📄 ${this.t("quote")}`)}<p class="sub">${this.t("quoteHint")}</p><form>
      <label>${this.t("orderName")}<input name="name" maxlength="200" required value="${esc(o.name)}"></label>
      <label>${this.t("orderWho")}<input name="who" maxlength="80" autocomplete="off" value="${esc(o.who)}"></label>
      <div class="two"><label>${this.t("orderCount")}<input name="count" inputmode="numeric" value="${esc(o.count || 1)}"></label><label>${this.t("orderPrice")}<input name="price" inputmode="decimal" required value="${value(o.price)}"></label></div>
      <div class="two"><label>${this.t("quoteReady")}<input type="date" name="due" value="${esc(o.due)}"></label><label>${this.t("quoteUntil")}<input type="date" name="until" value="${later(this.today(), DAYS)}"></label></div>
      <label>${this.t("quoteWords")}<textarea name="words" rows="3" maxlength="500" placeholder="${this.t("quoteExample")}">${esc(settings.quote)}</textarea></label>${this.admin ? `<label class="check"><input type="checkbox" name="keep" checked>${this.t("quoteKeep")}</label>` : ""}
      <label class="check"><input type="checkbox" name="vat">${this.t("quoteVat")}</label>
      ${picture ? `<label class="check"><input type="checkbox" name="picture" checked>${this.t("quotePicture")}</label>` : ""}
      <label class="check"><input type="checkbox" name="order" checked>${this.t(o.id ? "quoteChange" : "quoteOrder")}</label>
      <p class="err" role="alert"></p><textarea class="search" id="copy" rows="7" readonly hidden aria-label="${this.t("quote")}"></textarea><div class="acts"><button class="btn go" name="how" value="paper">🖨️ ${this.t("quotePrint")}</button><button class="btn" name="how" value="text">📋 ${this.t("quoteCopy")}</button>${o.id ? `<button class="btn" type="button" data-act="edit-order" data-id="${esc(o.id)}">${this.t("cancel")}</button>` : `<button class="btn" type="button" data-act="close">${this.t("cancel")}</button>`}</div></form>`);
    const form = this.dialog.querySelector("form");
    let how = "paper";
    for (const button of form.querySelectorAll("[name=how]")) button.addEventListener("click", () => (how = button.value));
    this.onSave = async (data) => {
      const count = amount(data.get("count") || "1"), price = amount(data.get("price"));
      if (price === null || !count || count % 1) return this.note("e_number");
      const row = { ...o, name: data.get("name").trim(), who: data.get("who").trim(), count, price, due: data.get("due") };
      const more = { until: data.get("until"), words: data.get("words").trim(), vat: data.has("vat"), picture: data.has("picture") ? picture : "" };
      // Vinduet og kopien skal laves med det samme, ellers siger browseren nej
      if (how === "paper" ? !this.quotePaper(row, more) : !(await this.quoteCopy(row, more))) return undefined;
      if (data.has("keep") && more.words !== (settings.quote || "")) await this.do("settings", { settings: { quote: more.words } });
      if (!data.has("order")) return undefined;
      const saved = await this.do("order", { order: { id: o.id || "", name: row.name, who: row.who, count, price: data.get("price"), due: row.due, note: o.note || "" } });
      if (saved && !o.id) o = { ...row, id: saved.id }; // et tryk mere må ikke give en bestilling mere
      return undefined;
    };
  }

  /** Linjerne, som både arket og beskeden bruger: [navn, værdi] */
  quoteFacts(o, { until }) {
    return [
      ["orderCount", o.count > 1 ? this.num(o.count, 0) : ""], ["quoteEach", o.count > 1 ? this.money(o.price / o.count) : ""],
      ["quoteReady", o.due && this.quoteDay(o.due)], ["quoteUntil", until && this.quoteDay(until)],
    ].filter(([, value]) => value).map(([key, value]) => [say(this.lang, key), value]);
  }

  quoteText(o, more) {
    const total = `${say(this.lang, "orderPrice")}: ${this.money(o.price)}${more.vat ? ` ${say(this.lang, "quoteWithVat")}` : ""}`;
    return [`${say(this.lang, "quote")}: ${o.name}`, total, ...this.quoteFacts(o, more).map((x) => x.join(": ")), more.words].filter(Boolean).join("\n");
  }

  async quoteCopy(o, more) {
    const text = this.quoteText(o, more);
    try {
      await navigator.clipboard.writeText(text);
      this.toast(say(this.lang, "quoteCopied"));
    } catch {
      // Uden https må siden ikke selv kopiere, så teksten bliver vist
      const box = this.dialog.querySelector("#copy");
      if (!box) return false;
      box.hidden = false;
      box.value = text;
      box.focus();
      box.select();
    }
    return true;
  }

  quotePaper(o, more) {
    const page = window.open("", "_blank");
    if (!page) {
      this.toast(say(this.lang, "noPrint"));
      return false;
    }
    const line = (k, v, big = "") => `<tr class="${big}"><td>${esc(k)}</td><td>${esc(v)}</td></tr>`;
    page.document.write(`<!doctype html><html lang="${this.lang ? "en" : "da"}"><meta charset="utf-8"><title>${this.t("quote")}: ${esc(o.name)}</title><style>body{font:14px system-ui;margin:16mm;color:#111;background:#fff;overflow-wrap:anywhere}h1{font-size:24px;margin:0 0 2mm}h2{font-size:18px;margin:10mm 0 2mm}table{width:100%;border-collapse:collapse}td{padding:3mm 0;border-bottom:1px solid #ccc}td:last-child{text-align:right}.big td{font-size:18px;font-weight:700;border:0;padding-top:5mm}img{display:block;width:60mm;margin:4mm auto}p{white-space:pre-line}small{color:#555}</style>
      <h1>${this.t("quote")}</h1><small>${esc(this.quoteDay(this.today()))}</small>${o.who ? `<p>${this.t("quoteTo", { who: o.who })}</p>` : ""}<h2>${esc(o.name)}</h2>${more.picture ? `<img src="${esc(more.picture)}" alt="">` : ""}
      <table>${this.quoteFacts(o, more).map(([k, v]) => line(k, v)).join("")}${line(say(this.lang, "orderPrice"), `${this.money(o.price)}${more.vat ? ` ${say(this.lang, "quoteWithVat")}` : ""}`, "big")}</table>
      ${more.words ? `<p>${esc(more.words)}</p>` : ""}<p><small>${this.t("quoteFoot")}</small></p></html>`);
    page.document.close();
    setTimeout(() => page.closed || page.print(), 300);
    return true;
  }

  /** Billedet af modellen i beregneren, når der er en. */
  modelImage() {
    const canvas = this.model && this.main.querySelector("#model canvas");
    return canvas ? canvas.toDataURL("image/png") : "";
  }
};
