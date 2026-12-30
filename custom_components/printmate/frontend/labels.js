/** Et QR-mærke til hver rulle. Scan det for at se resten eller skifte rulle. */
import { qrSvg } from "./qr.js";
import { say } from "./text.js";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

export const withLabels = (Base) => class extends Base {
  /** Teksten i mærket. Linket åbner Home Assistants app, også når man er ude. */
  tagUrl(id) {
    return `https://www.home-assistant.io/tag/printmate-${id}`;
  }

  kind(s) {
    return [s.material === "Other" ? say(this.lang, "other_material") : s.material, s.brand].filter(Boolean).join(" · ");
  }

  /** Det, man ser, når mærket er scannet: hvad der er tilbage, og hvor rullen kan sættes. */
  spoolSheet(id) {
    const s = this.spool(id);
    if (!s) {
      this.dialog.close();
      return;
    }
    const at = this.data.printers.find((p) => p.slots.includes(id));
    const share = Math.min(100, (s.left / s.net) * 100);
    const places = this.data.printers.flatMap((p) => p.slots.map((x, slot) => ({ p, x, slot }))).filter(({ x }) => x !== id);
    this.open(`${this.head(`${this.dot(s)} ${esc(s.name)}`)}<p class="sub">${esc(this.kind(s))}</p>
      <p style="font-size:1.4rem;margin:0"><b class="${s.left <= s.low ? "warn" : ""}">${this.t("left", { n: this.num(s.left, 0) })}</b></p><div class="bar"><i style="width:${share.toFixed(1)}%"></i></div>
      ${this.damp([s]).length ? `<p class="warn">💧 ${this.t("drySpools")}${s.how[0] ? `: ${this.t("dryHow", { heat: s.how[0], hours: s.how[1] })}` : ""}</p>` : ""}${s.note ? `<p style="overflow-wrap:anywhere">${esc(s.note)}</p>` : ""}
      ${at ? `<p>🖨️ ${this.t("loadedIn", { printer: at.name })}</p>` : ""}
      ${places.length ? `<h3>${this.t("putIn")}</h3>${places.map(({ p, x, slot }) => {
        const old = this.spool(x);
        return `<button class="row link" style="width:100%;border:1px solid var(--line);padding:12px" data-act="set-spool" data-id="${esc(p.id)}" data-slot="${slot}" data-spool="${esc(id)}"><span class="ico" aria-hidden="true">🖨️</span><span class="t"><b>${esc(p.name)}${p.slots.length > 1 ? ` · ${this.t("slot", { n: slot + 1 })}` : ""}</b><small>${old ? this.t("swapOut", { spool: old.name }) : this.t("slotFree")}</small></span></button>`;
      }).join("")}` : ""}
      <p class="err" role="alert"></p><div class="acts">${at ? `<button class="btn" data-act="set-spool" data-id="${esc(at.id)}" data-slot="${at.slots.indexOf(id)}" data-spool="">${this.t("takeOut")}</button>` : ""}${this.damp([s]).length ? `<button class="btn" data-act="dried" data-id="${esc(id)}">✓ ${this.t("dryDid")}</button>` : ""}<button class="btn" data-act="edit-spool" data-id="${esc(id)}">✏️ ${this.t("editSpool")}</button><button class="btn" data-act="label" data-id="${esc(id)}">🏷️ ${this.t("label")}</button></div>`, () => this.spoolSheet(id));
  }

  label(id) {
    const s = this.spool(id);
    if (!s) return;
    this.open(`${this.head(`🏷️ ${esc(s.name)}`)}<p>${this.t("labelHint")}</p>
      <div style="max-width:220px;margin:0 auto">${qrSvg(this.tagUrl(id), say(this.lang, "label"))}</div>
      <div class="acts" style="justify-content:center"><button class="btn go" data-act="print-label" data-id="${esc(id)}">🖨️ ${this.t("printLabel")}</button></div>
      <h3>NFC</h3><p>${this.t("nfcHint")}</p><p style="overflow-wrap:anywhere"><code>${esc(this.tagUrl(id))}</code></p>`);
  }

  /** Mærkerne på et ark, klar til at printe og klippe ud. */
  printLabels(spools) {
    if (!spools.length) return;
    const page = window.open("", "_blank");
    if (!page) {
      this.toast(say(this.lang, "noPrint"));
      return;
    }
    page.document.write(`<!doctype html><meta charset="utf-8"><title>PrintMate</title><style>body{font:14px system-ui;margin:10mm;display:flex;flex-wrap:wrap;gap:4mm}div{width:36mm;padding:2mm;border:1px dashed #999;text-align:center;break-inside:avoid}svg{width:32mm;height:32mm;display:block;margin:auto}b,small{display:block;overflow-wrap:anywhere}</style>${spools.map((s) => `<div>${qrSvg(this.tagUrl(s.id))}<b>${esc(s.name)}</b><small>${esc(this.kind(s))}</small></div>`).join("")}`);
    page.document.close();
    setTimeout(() => page.print(), 300);
  }
};
