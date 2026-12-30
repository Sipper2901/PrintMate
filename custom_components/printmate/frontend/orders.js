/** Bestillinger: hvem der skal have et print, prisen, fristen, og om det er betalt. */
import { say } from "./text.js";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const NEXT = { new: "printed", printed: "delivered" };

export const withOrders = (Base) => class extends Base {
  /** Datoen i dag, hvor hjemmet er. */
  today() {
    return new Date().toLocaleDateString("sv", this.zone());
  }

  dueDay(iso) {
    return new Date(`${iso}T12:00:00`).toLocaleDateString(this._hass.language || "en", { weekday: "short", day: "numeric", month: "short" });
  }

  /** Hvad der er tilbage, når printene er betalt. Først når der er et print på. */
  orderSum(o) {
    if (!o.runs) return "";
    const cost = this.t("orderCost", { cost: this.money(o.cost), n: o.runs });
    return o.price ? `${cost} · ${this.t(o.price < o.cost ? "orderLoss" : "orderProfit", { cost: this.money(Math.abs(o.price - o.cost)) })}` : cost;
  }

  /** Vælg, hvilken bestilling et print hører til. */
  orderPick(chosen) {
    const rows = this.data.orders.filter((o) => !o.done || o.id === chosen);
    if (!rows.length) return "";
    const name = (o) => [o.name, o.who].filter(Boolean).join(" · ");
    const known = !chosen || rows.some((o) => o.id === chosen);
    return `<label>${this.t("orderFor")}<select name="order">${this.options([["", say(this.lang, "none")], ...(known ? [] : [[chosen, say(this.lang, "orderGone")]]), ...rows.map((o) => [o.id, name(o)])], chosen || "")}</select></label>`;
  }

  orderRow(o) {
    const late = !o.done && o.state !== "delivered" && o.due && o.due < this.today();
    const due = o.due && o.state !== "delivered" ? this.t(late ? "orderLate" : "orderDue", { day: this.dueDay(o.due) }) : "";
    const price = o.price ? `${esc(this.money(o.price))} ${o.paid ? `· ✓ ${this.t("orderPaid")}` : ""}` : "";
    const next = NEXT[o.state];
    return `<div class="row${late ? " late" : ""}"><span class="ico" aria-hidden="true">📦</span><button class="link t" data-act="edit-order" data-id="${esc(o.id)}"><b>${o.count > 1 ? `${esc(this.num(o.count, 0))} × ` : ""}${esc(o.name)}</b><small>${[esc(o.who), this.t(`o_${o.state}`), due].filter(Boolean).join(" · ")}</small>${price ? `<br><small>${price}</small>` : ""}${o.runs ? `<br><small>${this.orderSum(o)}</small>` : ""}</button>
      ${next ? `<button class="btn" data-act="order-next" data-id="${esc(o.id)}" data-what="${next}">✓ ${this.t(`o_${next}`)}</button>` : ""}${o.price && !o.paid ? `<button class="btn" data-act="order-paid" data-id="${esc(o.id)}">💰 ${this.t("orderPaid")}</button>` : ""}</div>`;
  }

  /** På forsiden. De færdige er foldet sammen. */
  ordersView() {
    const { orders, owed, earned, profit } = this.data;
    const add = `<div class="acts"><button class="btn" data-act="new-order">＋ ${this.t("addOrder")}</button></div>`;
    const open = orders.filter((o) => !o.done);
    const done = orders.filter((o) => o.done);
    const sums = [owed && this.t("orderOwed", { cost: this.money(owed) }), earned && this.t("orderEarned", { cost: this.money(earned) }), profit > 0 && this.t("orderYear", { cost: this.money(profit) })].filter(Boolean).join(" · ");
    return `<h2>${this.t("orders")}</h2>${orders.length ? "" : `<p class="sub">${this.t("ordersHint")}</p>`}${open.map((o) => this.orderRow(o)).join("")}
      ${sums ? `<p class="sub">💰 ${sums}</p>` : ""}${done.length ? `<details ${this.oldOpen ? "open" : ""}><summary data-act="old-orders">${this.t("ordersDone", { n: done.length })}</summary>${done.map((o) => this.orderRow(o)).join("")}</details>` : ""}${add}`;
  }

  orderForm(o) {
    if (!o) return;
    const isNew = !o.id;
    const steps = ["new", "printed", "delivered"].map((k) => [k, say(this.lang, `o_${k}`)]);
    this.open(`${this.head(this.t(isNew ? "addOrder" : "editOrder"))}<form>
      <label>${this.t("orderName")}<input name="name" maxlength="200" required value="${esc(o.name)}"></label>
      <label>${this.t("orderWho")}<input name="who" maxlength="80" autocomplete="off" value="${esc(o.who)}"></label>
      <div class="two"><label>${this.t("orderCount")}<input name="count" inputmode="numeric" value="${esc(o.count || 1)}"></label><label>${this.t("orderPrice")}<input name="price" inputmode="decimal" value="${o.price === null || o.price === undefined ? "" : esc(this.plain(o.price))}"></label></div>
      <label>${this.t("orderUntil")}<input type="date" name="due" value="${esc(o.due)}"></label><small>${this.t("orderUntilHint")}</small>
      <label>${this.t("note")}<textarea name="note" rows="2" maxlength="500">${esc(o.note)}</textarea></label>
      ${isNew ? "" : `<p class="cover">💰 ${o.runs ? this.orderSum(o) : this.t("orderNoRuns")}</p><label>${this.t("orderState")}<select name="state">${this.options(steps, o.state)}</select></label><label class="check"><input type="checkbox" name="paid" ${o.paid ? "checked" : ""}>${this.t("orderPaid")}</label>`}
      <p class="err" role="alert"></p><div class="acts"><button class="btn go">${this.t("save")}</button><button class="btn" type="button" data-act="close">${this.t("cancel")}</button>${isNew ? "" : `${this.data.printers.length && o.state === "new" ? `<button class="btn" type="button" data-act="queue-order" data-id="${esc(o.id)}">🖨️ ${this.t("enqueue")}</button>` : ""}<button class="btn bad" type="button" data-act="remove_order" data-id="${esc(o.id)}">${this.t("remove")}</button>`}</div></form>`);
    this.onSave = async (data) => {
      const { state, paid, ...order } = Object.fromEntries(data);
      if (!(await this.do("order", { order: { ...order, id: o.id || "" } }))) return;
      if (!isNew && state !== o.state && !(await this.do("order_state", { id: o.id, state }))) return;
      if (!isNew && !!paid !== !!o.paid && !(await this.do("order_paid", { id: o.id, paid: !!paid }))) return;
      this.dialog.close();
    };
  }
};
