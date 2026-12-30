"""Bestillinger: hvem der skal have et print, prisen, fristen, og om det er betalt."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from .fields import ROW_ID, BookError, date_of, new_id, number_of, plain, text_of, total

MAX_ORDERS = 500
OLD = 50  # så mange færdige kommer med på skærmen
STATES = ("new", "printed", "delivered")


def is_done(order: Mapping[str, Any]) -> bool:
    """Afleveret, og der mangler ingen penge."""
    return order["state"] == "delivered" and bool(order["paid"] or not order["price"])


class Orders:
    orders: dict[str, dict[str, Any]]
    prints: list[dict[str, Any]]

    def open_orders(self, data: Mapping[str, Any]) -> None:
        self.orders = data.get("orders") or {}

    def order(self, key: str) -> dict[str, Any]:
        if key not in self.orders:
            raise BookError("gone")
        return self.orders[key]

    def save_order(self, raw: Mapping[str, Any], today: date) -> str:
        key = str(raw.get("id") or "")
        old = self.order(key) if key else {}
        name = text_of(raw.get("name"), 200)
        if not name:
            raise BookError("name")
        due = date_of(raw.get("due"))
        price = number_of(plain(raw.get("price")), 0, 1_000_000)
        count = int(number_of(raw.get("count"), 1, 10_000) or 1)
        if not key:
            self._make_room()
        key = key or new_id()
        self.orders[key] = {
            "name": name,
            "who": text_of(raw.get("who")),
            "count": count,
            "price": None if price is None else round(price, 2),  # for det hele
            "due": due,
            "note": str(raw.get("note") or "").strip()[:500].strip(),
            "made": old.get("made") or today.isoformat(),
            "state": old.get("state", "new"),
            "paid": old.get("paid"),  # dagen, pengene kom
            "told": bool(old.get("told")) and due == old.get("due"),
        }
        return key

    def _make_room(self) -> None:
        """Er der fyldt op, ryger den ældste, der er afleveret og betalt."""
        if len(self.orders) < MAX_ORDERS:
            return
        done = [key for key, order in self.orders.items() if is_done(order)]
        if not done:
            raise BookError("full")
        del self.orders[min(done, key=lambda k: self.orders[k]["made"])]

    def order_state(self, key: str, state: str) -> None:
        if state not in STATES:
            raise BookError("invalid")
        self.order(key)["state"] = state

    def order_paid(self, key: str, paid: bool, today: date) -> None:
        order = self.order(key)
        order["paid"] = (order["paid"] or today.isoformat()) if paid else None

    def remove_order(self, key: str) -> None:
        self.order(key)
        del self.orders[key]

    def orders_due(self, today: date) -> list[str]:
        """Dem, der skal være færdige i morgen eller før og ikke er printet. Siges én gang."""
        soon = (today + timedelta(days=1)).isoformat()
        found = [
            key
            for key, order in self.orders.items()
            if order["state"] == "new"
            and not order["told"]
            and order["due"]
            and order["due"] <= soon
        ]
        for key in found:
            self.orders[key]["told"] = True
        return found

    def show_orders(self, today: date) -> dict[str, Any]:
        """Til skærmen: de åbne efter frist, så de nyeste færdige, og hvad der mangler betaling."""
        spent: dict[str, list[float]] = {}  # hvad printene til hver bestilling har kostet
        for row in self.prints:
            if row.get("order"):
                spent.setdefault(row["order"], []).append(total(row))
        rows = [
            {
                **{k: v for k, v in o.items() if k != "told"},
                "id": key,
                "done": is_done(o),
                "runs": len(spent.get(key, ())),
                "cost": round(sum(spent.get(key, ())), 2),
            }
            for key, o in self.orders.items()
        ]
        left = sorted((r for r in rows if not r["done"]), key=lambda r: r["due"] or "9999")
        done = sorted((r for r in rows if r["done"]), key=lambda r: r["made"], reverse=True)
        year = str(today.year)
        paid = [r for r in rows if r["price"] and (r["paid"] or "").startswith(year)]
        return {
            "orders": left + done[:OLD],
            "owed": round(sum(r["price"] or 0 for r in rows if not r["paid"]), 2),
            "earned": round(sum(r["price"] for r in paid), 2),
            # Kun dem, der har et print på, for ellers kendes udgiften ikke
            "profit": round(sum(r["price"] - r["cost"] for r in paid if r["runs"]), 2),
        }

    # --- backup ----------------------------------------------------------------------------

    def restore_orders(self, rows: Mapping[str, Any]) -> None:
        if len(rows) > MAX_ORDERS:
            raise BookError("backup")
        for key, raw in rows.items():
            made = date_of(raw["made"])
            if not ROW_ID.match(key) or not made or raw["state"] not in STATES:
                raise BookError("backup")
            new = self.orders.pop(self.save_order({**raw, "id": ""}, date.fromisoformat(made)))
            new.update(state=raw["state"], paid=date_of(raw["paid"]), told=raw["told"] is True)
            self.orders[key] = new

    def new_orders(self, other: Orders) -> dict[str, dict[str, Any]]:
        """Dem fra en backup, der ikke er her. Er der ikke plads, må intet blive hentet."""
        new = {k: o for k, o in other.orders.items() if k not in self.orders}
        if len(self.orders) + len(new) > MAX_ORDERS:
            raise BookError("full")
        return new
