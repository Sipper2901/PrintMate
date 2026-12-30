/** Dyser og plader: hvad der sidder i printeren, og hvor længe det har kørt. */
import { say } from "./text.js";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const KINDS = ["nozzle", "plate", "other"]; // de samme som i parts.py
const ICON = { nozzle: "🔩", plate: "⬛", other: "🔧" };

export const withParts = (Base) => class extends Base {
  partHours(p) {
    const n = this.num(p.hours, p.hours < 10 ? 1 : 0);
    return p.limit ? this.t("partOf", { n, limit: this.num(p.limit, 0) }) : this.t("partRan", { n });
  }

  /** Under printeren: det, der sidder i, og det, der ligger klar. */
  partsView(printer) {
    const rows = this.data.parts.filter((p) => p.printer === printer.id);
    const one = (p) => `<button data-act="edit-part" data-id="${esc(p.id)}"><span aria-hidden="true">${ICON[p.kind]}</span><span>${esc(p.name)}<br><small class="${p.on && p.worn ? "warn" : ""}">${p.on ? "" : `${this.t("partOff")} · `}${p.on && p.worn ? `⚠️ ${this.t("partWorn")} · ` : ""}${esc(this.partHours(p))}</small></span></button>`;
    return `<div class="slots">${rows.map(one).join("")}<button data-act="new-part" data-id="${esc(printer.id)}">＋ ${this.t("addPart")}</button></div>`;
  }

  partForm(p) {
    if (!p) return;
    const isNew = !p.id;
    const kinds = KINDS.map((k) => [k, say(this.lang, `p_${k}`)]);
    const others = (kind) => this.data.parts.filter((x) => x.printer === p.printer && x.kind === kind && x.on && x.id !== p.id);
    this.open(`${this.head(this.t(isNew ? "addPart" : "editPart"))}<form>
      <label>${this.t("partKind")}<select name="kind">${this.options(kinds, p.kind || "nozzle")}</select></label>
      <label>${this.t("partName")}<input name="name" maxlength="80" required value="${esc(p.name)}" placeholder="${this.t("partExample")}"></label>
      <div class="two"><label>${this.t("partHours")}<input name="hours" inputmode="decimal" value="${esc(this.plain(p.hours || 0, 1))}"></label><label>${this.t("partLimit")}<input name="limit" inputmode="decimal" value="${p.limit ? esc(this.plain(p.limit, 0)) : ""}"></label></div><small>${this.t("partHint")}</small>
      <label class="check"><input type="checkbox" name="on" ${isNew || p.on ? "checked" : ""}>${this.t("partOn")}</label>
      <label class="check" id="swap"><input type="checkbox" name="swap" ${isNew || !p.on ? "checked" : ""}><span></span></label>
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button>${isNew ? "" : `<button class="btn" type="button" data-act="fresh_part" data-id="${esc(p.id)}">🔄 ${this.t("partFresh")}</button><button class="btn bad" type="button" data-act="remove_part" data-id="${esc(p.id)}">${this.t("remove")}</button>`}</div></form>`);
    const form = this.dialog.querySelector("form"), f = form.elements;
    // Kun når der sidder en anden af samme slags i, for printeren kan have flere hoveder
    const show = () => {
      const names = others(f.kind.value).map((x) => x.name).join(", ");
      const box = this.dialog.querySelector("#swap");
      box.hidden = !names || !f.on.checked;
      box.querySelector("span").textContent = say(this.lang, "partSwap", { name: names });
    };
    form.addEventListener("change", show);
    show();
    this.onSave = async (data) => {
      const part = { ...Object.fromEntries(data), id: p.id || "", printer: p.printer, on: f.on.checked, swap: f.swap.checked };
      if (Math.abs(this.plainNumber(part.hours) - (p.hours || 0)) < 0.05 && !isNew) delete part.hours; // feltet viser kun én decimal
      if (await this.do("part", { part })) this.dialog.close();
    };
  }

  plainNumber(text) {
    return parseFloat(String(text || 0).replace(",", "."));
  }
};
