"""Dyser og plader: hvad der sidder i printeren, og hvor længe det har kørt."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from .fields import ROW_ID, BookError, new_id, number_of, text_of

MAX_PARTS = 300
KINDS = ("nozzle", "plate", "other")


def worn(part: Mapping[str, Any]) -> bool:
    return bool(part["limit"]) and part["hours"] >= part["limit"]


class Parts:
    parts: dict[str, dict[str, Any]]
    printers: dict[str, dict[str, Any]]

    def open_parts(self, data: Mapping[str, Any]) -> None:
        self.parts = data.get("parts") or {}

    def part(self, key: str) -> dict[str, Any]:
        if key not in self.parts:
            raise BookError("gone")
        return self.parts[key]

    def save_part(self, raw: Mapping[str, Any], now: datetime) -> str:
        key = str(raw.get("id") or "")
        old = self.part(key) if key else {}
        name = text_of(raw.get("name"))
        if not name:
            raise BookError("name")
        printer = str(raw.get("printer") or "")
        if printer not in self.printers:
            raise BookError("gone")
        if raw.get("kind") not in KINDS:
            raise BookError("invalid")
        hours = number_of(raw.get("hours"), 0, 1e7)
        row = {
            "name": name,
            "printer": printer,
            "kind": raw["kind"],
            "hours": round(old.get("hours", 0.0) if hours is None else hours, 2),
            "limit": number_of(raw.get("limit"), 0, 1e6) or None,  # None = sig ikke til
            "on": raw.get("on") is True,
            "since": old.get("since") or now.astimezone(UTC).isoformat(),
            "told": False,
        }
        row["told"] = bool(old.get("told")) and worn(row) and row["limit"] == old.get("limit")
        if not key and len(self.parts) >= MAX_PARTS:
            raise BookError("full")
        key = key or new_id()
        if row["on"] and raw.get("swap") is True:
            for other in self.parts.values():
                if (other["printer"], other["kind"]) == (printer, row["kind"]):
                    other["on"] = False
        self.parts[key] = row
        return key

    def fresh_part(self, key: str, now: datetime) -> None:
        """Der er sat en ny i magen til den gamle, så timerne begynder forfra."""
        self.part(key).update(hours=0.0, told=False, since=now.astimezone(UTC).isoformat())

    def remove_part(self, key: str) -> None:
        self.part(key)
        del self.parts[key]

    def wear_parts(self, printer: str, end: datetime, hours: float) -> None:
        """Et print har brugt det, der sidder i. Et print fra før, det blev sat i, tæller ikke."""
        for part in self.parts.values():
            if part["printer"] != printer or not part["on"]:
                continue
            if end >= datetime.fromisoformat(part["since"]):
                part["hours"] = round(max(0.0, part["hours"] + hours), 2)

    def parts_due(self) -> list[str]:
        """Dem, der lige er slidt op. De huskes som sagt."""
        found = [k for k, p in self.parts.items() if p["on"] and worn(p) and not p["told"]]
        for key in found:
            self.parts[key]["told"] = True
        return found

    def show_parts(self) -> list[dict[str, Any]]:
        rows = [
            {**{k: v for k, v in p.items() if k != "told"}, "id": key, "worn": worn(p)}
            for key, p in self.parts.items()
        ]
        order = {kind: i for i, kind in enumerate(KINDS)}
        return sorted(rows, key=lambda r: (not r["on"], order[r["kind"]], r["name"].casefold()))

    def restore_parts(self, rows: Mapping[str, Any]) -> None:
        """Fra en backup. Printerne skal være hentet først."""
        if len(rows) > MAX_PARTS:
            raise BookError("backup")
        for key, raw in rows.items():
            since = datetime.fromisoformat(raw["since"])
            if not ROW_ID.match(key) or since.tzinfo is None:
                raise BookError("backup")
            if raw["printer"] not in self.printers:
                continue
            new = self.parts.pop(self.save_part({**raw, "id": "", "swap": False}, since))
            self.parts[key] = {**new, "told": raw["told"] is True}
