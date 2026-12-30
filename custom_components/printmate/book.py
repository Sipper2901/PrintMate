"""Filament, printere og prints: hvad der er brugt, og hvad det kostede. Kender ikke HA."""

from __future__ import annotations

import math
import re
from collections.abc import Container, Mapping
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta, tzinfo
from typing import Any

from .fields import ROW_ID, BookError, date_of, new_id, number_of, plain, text_of, total
from .orders import Orders
from .parts import MAX_PARTS, Parts

MAX_SPOOLS, MAX_PRINTERS, MAX_PRINTS, MAX_FILES, MAX_SLOTS = 1000, 50, 2000, 300, 32
PHOTO = re.compile(r"^[0-9a-f]{32}$")
MAX_PHOTOS = 200  # de nyeste prints beholder deres billede
COLOR = re.compile(r"^#[0-9a-f]{6}$")
# g pr. cm³. De samme tal står i text.js
DENSITY = {
    "PLA": 1.24, "PETG": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21, "PC": 1.2, "PA": 1.14,
    "PVA": 1.23, "HIPS": 1.03, "PP": 0.9, "Resin": 1.1, "Other": 1.24,
}  # fmt: skip
ENTITIES = ("status", "progress", "file", "usage")
HELPERS = ("camera", "hold", "resume")  # kamera, og knapperne til pause og fortsæt
# Hvor længe filament kan ligge åbent, og hvordan det tørres: (dage, grader, timer). PP suger
# ikke fugt, og resin tørres ikke
DRY = {
    "PLA": (180, 45, 6), "PETG": (30, 65, 6), "ABS": (60, 80, 4), "ASA": (60, 80, 4),
    "TPU": (7, 50, 6), "PC": (7, 80, 8), "PA": (2, 80, 12), "PVA": (2, 45, 8), "HIPS": (60, 65, 6),
}  # fmt: skip
SETTINGS: dict[str, Any] = {
    "price": "", "kwh": 2.5, "phones": [], "labour": 0.0, "minutes": 0.0, "profit": 50.0,
    "waste": 5.0, "vat": 25.0, "auto_shop": True, "voice": True, "dry": True, "photos": True,
    "budget": 0.0, "quote": "",
}  # fmt: skip
NEAR = 0.8  # så meget af månedens budget må være brugt, før vi siger til
MAX_WAIT = 20  # planlagte starter
MAX_QUEUE = 50
ROOM = 5  # gram, der skal være til overs på en rulle
LATE = timedelta(hours=6)  # så gammel en plan bliver ikke sagt
GONE = timedelta(minutes=30)  # så længe må en printer være væk, før printet regnes for slut
CALM = timedelta(minutes=2)  # nogle printere siger kort "ledig" midt i et print
GAP = timedelta(minutes=5)
LONG = timedelta(days=60)  # så længe kan et print højst vare
TOP = 20_000  # watt. Et større tal er en fejl i måleren


# Det, der gik galt. Teksterne og rådene er på skærmen
REASONS = (
    "loose", "spaghetti", "clog", "runout", "warp", "shift", "stopped", "other",
)  # fmt: skip


def _iso(when: datetime) -> str:
    return when.astimezone(UTC).isoformat()


def _time(value: Any) -> datetime:
    when = datetime.fromisoformat(str(value))
    if when.tzinfo is None:
        raise ValueError("naive")
    return when


def clean_name(name: Any) -> str:
    """Filens navn uden mappe og endelse, så printerens navn passer til slicerens."""
    text = str(name or "").replace("\\", "/").rsplit("/", 1)[-1].casefold().strip()
    return re.sub(r"(\.(gcode|bgcode|gco|g|3mf|ufp))+$", "", text)[:200]


def grams(mm: float, density: float, diameter: float) -> float:
    return math.pi * (diameter / 2) ** 2 * mm / 1000 * density


class Book(Orders, Parts):
    """Al data som almindelige ordbøger, så den kan gemmes direkte."""

    def __init__(self, data: Mapping[str, Any] | None = None) -> None:
        data = deepcopy(dict(data or {}))
        self.spools: dict[str, dict[str, Any]] = data.get("spools") or {}
        self.printers: dict[str, dict[str, Any]] = data.get("printers") or {}
        self.prints: list[dict[str, Any]] = data.get("prints") or []
        self.jobs: dict[str, dict[str, Any]] = data.get("jobs") or {}  # filer fra sliceren
        # Prints, der venter på billig strøm: {id, name, at}
        self.waiting: list[dict[str, Any]] = data.get("waiting") or []
        # Printkøen: det, man har bedt om, og den rulle, printer og tid, det har fået
        self.queue: list[dict[str, Any]] = data.get("queue") or []
        self.open_orders(data)
        self.open_parts(data)
        self.settings: dict[str, Any] = {**SETTINGS, **(data.get("settings") or {})}
        # Hvad der er sagt om budgettet: {month: "2026-12", budget, over}
        self.budget_told: dict[str, Any] = data.get("budget_told") or {}
        self.price_now: float | None = None  # elprisen, når den kommer fra en sensor
        for spool in self.spools.values():
            spool.setdefault("shopped", False)
            for name in ("opened", "dried", "dry"):
                spool.setdefault(name, None)
            spool.setdefault("dry_told", False)
        for key, printer in self.printers.items():
            for name in HELPERS:
                printer.setdefault(name, None)  # None = der er ikke ledt efter den endnu
            if not printer.get("total"):  # fra før der blev talt: begynd med det, der huskes
                printer["total"] = {"runs": 0, "hours": 0.0}
                for row in self.prints:
                    if row["printer"] == key:
                        self._tally(row, 1)

    @property
    def rate_now(self) -> float:
        return self.settings["kwh"] if self.price_now is None else self.price_now

    def dump(self) -> dict[str, Any]:
        return {
            "spools": self.spools,
            "printers": self.printers,
            "prints": self.prints,
            "jobs": self.jobs,
            "waiting": self.waiting,
            "queue": self.queue,
            "orders": self.orders,
            "parts": self.parts,
            "settings": self.settings,
            "budget_told": self.budget_told,
        }

    # --- filament --------------------------------------------------------------------------

    def spool(self, key: str) -> dict[str, Any]:
        if key not in self.spools:
            raise BookError("gone")
        return self.spools[key]

    def room(self, count: int) -> None:
        """Er der plads til så mange nye ruller?"""
        if count and len(self.spools) + count > MAX_SPOOLS:
            raise BookError("full")

    def save_spool(self, raw: Mapping[str, Any]) -> str:
        key = str(raw.get("id") or "")
        old = self.spool(key) if key else {}
        if not key and len(self.spools) >= MAX_SPOOLS:
            raise BookError("full")
        material = raw.get("material") if raw.get("material") in DENSITY else "Other"
        color = str(raw.get("color") or "").casefold()
        net = number_of(plain(raw.get("net")), 1, 100_000) or 1000
        left = number_of(plain(raw.get("left")), 0, 100_000)
        row = {
            "name": text_of(raw.get("name")) or material,
            "brand": text_of(raw.get("brand")),
            "material": material,
            "color": color if COLOR.match(color) else "#808080",
            "net": net,
            "left": net if left is None else left,
            "price": number_of(plain(raw.get("price")), 0, 1_000_000) or 0.0,
            "density": number_of(raw.get("density"), 0.1, 20) or DENSITY[material],
            "diameter": number_of(raw.get("diameter"), 0.5, 10) or 1.75,
            "low": number_of(plain(raw.get("low")), 0, 100_000),
            "note": str(raw.get("note") or "").strip()[:500].strip(),
            "told": bool(old.get("told")),
            "shopped": bool(old.get("shopped")),
            "opened": date_of(raw.get("opened", old.get("opened"))),
            "dried": date_of(raw.get("dried", old.get("dried"))),
            # Dage mellem to tørringer. None = det, der passer til materialet, 0 = aldrig
            "dry": number_of(raw.get("dry", old.get("dry")), 0, 3650),
        }
        same = all(row[k] == old.get(k) for k in ("opened", "dried", "dry", "material"))
        row["dry_told"] = bool(old.get("dry_told")) and same
        if row["low"] is None:
            row["low"] = 100.0
        if row["left"] > row["low"]:
            row.update(told=False, shopped=False)
        key = key or new_id()
        self.spools[key] = row
        return key

    # --- tørring ---------------------------------------------------------------------------

    def dry_day(self, key: str) -> date | None:
        """Dagen, rullen skal tørres. None = aldrig, eller den er ikke åbnet."""
        spool = self.spools[key]
        days = [d for d in (spool["opened"], spool["dried"]) if d]
        every = DRY.get(spool["material"], (0,))[0] if spool["dry"] is None else spool["dry"]
        if not days or not every or spool["left"] <= 0:
            return None
        return date.fromisoformat(max(days)) + timedelta(days=int(every))

    def damp(self, today: date) -> list[str]:
        """Åbn dem, der sidder i en printer, og find dem, der skal tørres. De huskes som sagt."""
        for printer in self.printers.values():
            for slot in printer["slots"]:
                if slot in self.spools and not self.spools[slot]["opened"]:
                    self.spools[slot]["opened"] = today.isoformat()
        found = []
        for key, spool in self.spools.items():
            if not spool["dry_told"] and (day := self.dry_day(key)) and day <= today:
                spool["dry_told"] = True
                found.append(key)
        return found

    def dried(self, key: str, today: date) -> None:
        spool = self.spool(key)
        spool.update(dried=today.isoformat(), dry_told=False)
        spool["opened"] = spool["opened"] or today.isoformat()

    def remove_spool(self, key: str) -> None:
        """Prints beholder deres pris og navnet på filamentet."""
        self.spool(key)
        del self.spools[key]
        for printer in self.printers.values():
            printer["slots"] = ["" if s == key else s for s in printer["slots"]]

    def rate(self, key: str) -> float:
        """Pris pr. gram."""
        spool = self.spools.get(key)
        return spool["price"] / spool["net"] if spool else 0.0

    # --- printere --------------------------------------------------------------------------

    def printer(self, key: str) -> dict[str, Any]:
        if key not in self.printers:
            raise BookError("gone")
        return self.printers[key]

    def save_printer(self, raw: Mapping[str, Any]) -> str:
        key = str(raw.get("id") or "")
        old = self.printer(key) if key else {}
        if not key and len(self.printers) >= MAX_PRINTERS:
            raise BookError("full")
        name = text_of(raw.get("name"))
        if not name:
            raise BookError("name")
        slots = [str(s or "") for s in raw.get("slots") or [""]][:MAX_SLOTS]
        if any(s and s not in self.spools for s in slots):
            raise BookError("gone")
        # Den samme rulle kan kun sidde ét sted
        slots = [s if s not in slots[:i] else "" for i, s in enumerate(slots)]
        for other, printer in self.printers.items():
            if other != key:
                printer["slots"] = ["" if s in slots else s for s in printer["slots"]]
        meter = text_of(raw.get("meter"), 255)
        row = {
            "name": name,
            "device": text_of(raw.get("device"), 100),
            **{k: text_of(raw.get(k), 255) for k in (*ENTITIES, *HELPERS)},
            "meter": meter,
            "watts": number_of(raw.get("watts"), 1, 5000) or 40.0,
            "pause": int(number_of(raw.get("pause"), 1, 180) or 10),
            "average": number_of(raw.get("average"), 0, 5000) or 0.0,  # watt, når intet måler det
            "wear": number_of(raw.get("wear"), 0, 10_000) or 0.0,  # slid pr. time
            "slots": slots or [""],
            "tell": bool(raw.get("tell")),
            "run": old.get("run"),
            "total": old.get("total") or {"runs": 0, "hours": 0.0},
            "last": old.get("last") if meter == old.get("meter") else None,
        }
        key = key or new_id()
        self.printers[key] = row
        return key

    def remove_printer(self, key: str) -> None:
        self.printer(key)
        del self.printers[key]
        self.parts = {k: p for k, p in self.parts.items() if p["printer"] != key}

    def load(self, key: str, slot: int, spool: str) -> None:
        """Sæt en rulle i printeren. Den samme rulle kan kun sidde ét sted."""
        printer = self.printer(key)
        if spool:
            self.spool(spool)
        if not 0 <= slot < len(printer["slots"]):
            raise BookError("invalid")
        for other in self.printers.values():
            if spool:
                other["slots"] = ["" if s == spool else s for s in other["slots"]]
        printer["slots"][slot] = spool

    # --- filer fra sliceren ----------------------------------------------------------------

    def save_job(self, raw: Mapping[str, Any]) -> str:
        """Husk, hvad en fil bruger. Når en printer starter den, er tallene klar."""
        name = text_of(raw.get("name"), 200)
        key = clean_name(name)
        if not key:
            raise BookError("name")
        amounts = raw.get("grams")
        if not isinstance(amounts, list) or len(amounts) > MAX_SLOTS:
            raise BookError("invalid")
        rows = [number_of(g, 0, 100_000) or 0.0 for g in amounts]
        if not sum(rows):
            raise BookError("grams")
        self.jobs.pop(key, None)  # den nyeste ligger sidst
        self.jobs[key] = {
            "name": name,
            "grams": rows,
            "seconds": int(number_of(raw.get("seconds"), 0, 10_000_000) or 0),
            "slots": [int(number_of(s, 0, MAX_SLOTS - 1) or 0) for s in raw.get("slots") or []][
                : len(rows)
            ],
        }
        while len(self.jobs) > MAX_FILES:
            del self.jobs[next(iter(self.jobs))]
        return key

    def remove_job(self, key: str) -> None:
        if self.jobs.pop(key, None) is None:
            raise BookError("gone")

    def job_use(self, printer: Mapping[str, Any], name: str) -> list[tuple[str, float]]:
        """[(rulle, gram)] for en kendt fil på den printer."""
        job = self.jobs.get(clean_name(name))
        if job is None:
            return []
        used = [(i, g) for i, g in enumerate(job["grams"]) if g > 0]
        slots = printer["slots"]
        only = len(used) == 1 and sum(1 for s in slots if s) == 1
        out = []
        for i, amount in used:
            slot = job["slots"][i] if i < len(job["slots"]) else i
            spool = next(s for s in slots if s) if only else ""
            if not only and slot < len(slots):
                spool = slots[slot]
            out.append((spool, amount))
        return out

    def short(self, key: str) -> list[tuple[str, float]]:
        """Ruller, der ikke har nok til det, der printes nu: [(rulle, gram, der mangler)]"""
        printer = self.printer(key)
        need: dict[str, float] = {}
        for spool, amount in self.job_use(printer, (printer["run"] or {}).get("name", "")):
            need[spool] = need.get(spool, 0) + amount
        return [
            (s, g - self.spools[s]["left"])
            for s, g in need.items()
            if s in self.spools and g > self.spools[s]["left"]
        ]

    # --- følg printeren --------------------------------------------------------------------

    def measure(self, key: str, value: float | None, total: bool, now: datetime) -> float | None:
        """Læg strøm til det print, der kører. Svarer med watt lige nu, når det vides.

        value er watt, eller en tællers samlede kWh. Kaldes ved ændringer og hvert minut."""
        printer = self.printer(key)
        last, used, watts = printer["last"], 0.0, None if total else value
        printer["last"] = {"at": _iso(now), "value": value}
        if value is None:
            if total and last:  # en tæller husker selv
                printer["last"] = last
            return None
        if last and last["value"] is not None:
            time = (now - _time(last["at"])) / timedelta(hours=1)
            if total:
                used = value - last["value"] if value >= last["value"] else value
                if used == 0:
                    printer["last"] = last
                    return None
                watts = used / max(time, 1 / 3600) * 1000
                if watts > TOP:
                    return None
            elif 0 <= time <= GAP / timedelta(hours=1) and 0 <= last["value"] <= TOP:
                used = last["value"] / 1000 * time
        if used and (run := printer["run"]):
            run["kwh"] += used
            run["power"] += used * self.rate_now
            run["metered"] = True
        return watts if watts is None or 0 <= watts <= TOP else None

    def follow(self, key: str, seen: Mapping[str, Any], now: datetime) -> Any:
        """Ny viden om printeren: {state, progress, name, usage, watts}.

        Svarer "start", printet, når det er slut, eller None. Går den lige i gang med et nyt,
        svarer den med det gamle, og det nye kører allerede."""
        printer = self.printer(key)
        run, state = printer["run"], seen.get("state")
        progress = seen.get("progress")
        if not printer["status"]:
            state = self._guess(printer, seen, now)
        busy = state in ("printing", "paused")
        if run is None:
            if state != "printing":  # "se efter printeren" er ikke et nyt print
                return None
            printer["run"] = {
                "start": _iso(now), "seen": _iso(now), "calm": None, "name": "", "progress": None,
                "first": None, "usage": None, "state": state, "kwh": 0.0, "power": 0.0,
                "metered": False,
            }  # fmt: skip
            self._note(printer["run"], seen)
            return "start"
        if busy:
            name = seen.get("name")
            new = name and run["name"] and clean_name(name) != clean_name(run["name"])
            if new and (progress or 0) < (run["progress"] or 0):
                done = self._finish(key, None, now)
                self.follow(key, seen, now)
                return done
            run.update(seen=_iso(now), calm=None, state=state)
            self._note(run, seen)
            return None
        if state in ("done", "failed"):
            run["seen"] = _iso(now)
            self._note(run, {**seen, "progress": None})
            return self._finish(key, state, now)
        if state == "idle":
            run["calm"] = run["calm"] or _iso(now)
            if (progress or 0) >= 99.5:
                run["progress"] = 100
            if now - _time(run["calm"]) >= CALM:
                return self._finish(key, None, _time(run["calm"]))
            return None
        if state == "quiet":
            return self._finish(key, "done", now)
        # Printeren svarer ikke. Den kan være slukket, eller nettet kan være væk
        return self._finish(key, None, _time(run["seen"])) if self._lost(printer, now) else None

    @staticmethod
    def _heard(run: Mapping[str, Any]) -> datetime:
        """Sidst printeren kan have svaret. Mens Home Assistant var slukket, tæller ikke."""
        return max(_time(run["seen"]), _time(run.get("back") or run["seen"]))

    @classmethod
    def _lost(cls, printer: Mapping[str, Any], now: datetime) -> bool:
        return now - cls._heard(printer["run"]) >= GONE

    def back(self, now: datetime) -> None:
        """Home Assistant er lige startet, så printerne får tid til at melde sig."""
        for printer in self.printers.values():
            if printer["run"]:
                printer["run"]["back"] = _iso(now)

    @classmethod
    def _guess(
        cls, printer: Mapping[str, Any], seen: Mapping[str, Any], now: datetime
    ) -> str | None:
        """Uden en sensor til tilstanden: brug fremgangen eller strømmen."""
        run, progress = printer["run"], seen.get("progress")
        if printer["progress"]:
            if progress is None:
                return None
            if 0 < progress < 100:
                return "printing"
            return "done" if progress >= 100 else "idle"
        if not printer["meter"]:
            return None
        watts = seen.get("watts")
        if watts is None and not seen.get("counter"):
            return None  # måleren svarer ikke
        if (watts or 0) >= printer["watts"]:
            return "printing"
        if run and now - cls._heard(run) < timedelta(minutes=printer["pause"]):
            return None
        return "quiet"

    @staticmethod
    def _note(run: dict[str, Any], seen: Mapping[str, Any]) -> None:
        if seen.get("name"):
            run["name"] = text_of(seen["name"], 200)
        if seen.get("progress") is not None:
            run["progress"] = seen["progress"]
        if (usage := seen.get("usage")) and sum(usage["rows"].values()) > 0:
            total = sum(usage["rows"].values())
            run["first"] = total if run["first"] is None else run["first"]
            run["usage"] = usage

    def _finish(self, key: str, outcome: str | None, end: datetime) -> dict[str, Any]:
        printer = self.printers[key]
        run, printer["run"] = printer["run"], None
        progress = run["progress"]
        by_power = not printer["status"] and not printer["progress"]
        if by_power:
            end = _time(run["seen"])
        if outcome is None:
            outcome = "done" if progress is None or progress >= 95 else "failed"
        part = 1.0 if outcome == "done" or progress is None else max(0.0, min(1, progress / 100))
        use = [(s, g * part) for s, g in self.job_use(printer, run["name"])]
        if not use:
            use = self._read_usage(printer, run, part)
        return self.add_print(
            {
                # En sensor, der hænger eller måler forkert, må ikke stå i vejen
                "printer": key, "name": run["name"], "end": _iso(end),
                "start": _iso(min(max(_time(run["start"]), end - LONG), end)),
                "use": [{"spool": s, "grams": min(max(g, 0), 100_000)} for s, g in use],
                "kwh": run["kwh"] if run["metered"] else None,
                "power": run["power"] if run["metered"] else None,
                "outcome": outcome,
                "order": run.get("order"),
            }
        )  # fmt: skip

    def _read_usage(
        self, printer: Mapping[str, Any], run: Mapping[str, Any], part: float
    ) -> list[tuple[str, float]]:
        """Forbruget fra printerens egen sensor."""
        usage = run["usage"]
        if not usage:
            return []
        loaded = [s for s in printer["slots"] if s]
        total = sum(usage["rows"].values())
        # Tæller den op undervejs, er det brugt. Ellers er det planen for hele printet
        if total > (run["first"] or total) * 1.02:
            part = 1.0
        out = []
        for slot, amount in usage["rows"].items():
            spool = ""
            if slot.isdigit() and int(slot) < len(printer["slots"]):
                spool = printer["slots"][int(slot)]
            elif not slot.isdigit() and len(loaded) == 1:
                spool = loaded[0]
            row = self.spools.get(spool, {"density": 1.24, "diameter": 1.75})
            if usage["length"]:
                amount = grams(amount, row["density"], row["diameter"])
            out.append((spool, amount * part))
        return out

    # --- prints ----------------------------------------------------------------------------

    def add_print(self, raw: Mapping[str, Any]) -> dict[str, Any]:
        """Skriv et print ned, og tag filamentet fra rullerne."""
        key = str(raw.get("printer") or "")
        printer = self.printers.get(key)
        try:
            start, end = _time(raw["start"]), _time(raw["end"])
        except (KeyError, ValueError) as err:
            raise BookError("time") from err
        if not timedelta(0) <= end - start <= LONG:
            raise BookError("time")
        hours = (end - start) / timedelta(hours=1)
        kwh, power = raw.get("kwh"), raw.get("power")
        measured = kwh is not None
        if kwh is None and printer and printer["average"]:
            kwh = printer["average"] / 1000 * hours
            power = kwh * self.rate_now
        row = {
            "id": new_id(),
            "printer": key if printer else "",
            "printer_name": printer["name"] if printer else "",
            "name": text_of(raw.get("name"), 200),
            "start": _iso(start),
            "end": _iso(end),
            "use": [],
            "kwh": round(kwh or 0, 4),
            "power": round(power or 0, 4),
            "measured": measured,
            "wear": round((printer["wear"] if printer else 0) * hours, 4),
            "order": self._order_of(raw),
            **_result(raw),
        }
        use = self._uses(raw.get("use") or [])
        self._take(use, 1)
        row["use"] = use
        self.prints = [*self.prints, row][-MAX_PRINTS:]
        self._tally(row, 1)
        self.wear_parts(row["printer"], end, hours)
        return row

    def _order_of(self, raw: Mapping[str, Any]) -> str:
        """Bestillingen, printet hører til. Den kan være slettet, mens der blev printet."""
        key = str(raw.get("order") or "")
        return key if key in self.orders else ""

    def set_photo(self, key: str, photo: str) -> None:
        """Sæt et billede på printet, eller tag det af. De ældste billeder ryger ud."""
        row = self.find_print(key)
        row.pop("photo", None)
        if photo:
            row["photo"] = photo
            for old in [p for p in self.prints if p.get("photo")][:-MAX_PHOTOS]:
                del old["photo"]

    def photos(self) -> set[str]:
        return {p["photo"] for p in self.prints if p.get("photo")}

    def _tally(self, row: Mapping[str, Any], sign: int) -> None:
        """Hvor meget printeren har kørt i alt, også når gamle prints ryger ud af listen."""
        if (printer := self.printers.get(row["printer"])) is None:
            return
        time = (_time(row["end"]) - _time(row["start"])) / timedelta(hours=1)
        total = printer["total"]
        printer["total"] = {
            "runs": max(0, total["runs"] + sign),
            "hours": round(max(0.0, total["hours"] + sign * time), 2),
        }

    def _uses(self, raw: Any, old: Any = ()) -> list[dict[str, Any]]:
        """old er det, der stod før, så en slettet rulle beholder sit navn og sin pris."""
        gone = {u["spool"]: u for u in old if u["spool"] not in self.spools and u["grams"]}
        if not isinstance(raw, list) or len(raw) > MAX_SLOTS:
            raise BookError("invalid")
        out = []
        for line in raw:
            key, amount = str(line.get("spool") or ""), number_of(line.get("grams"), 0, 100_000)
            if key and key not in self.spools and key not in gone:
                raise BookError("gone")
            if not amount:
                continue
            if key in gone:
                was = gone[key]
                cost = round(was["cost"] * amount / was["grams"], 4)
                out.append({**was, "grams": round(amount, 2), "cost": cost})
                continue
            spool = self.spools.get(key)
            out.append(
                {
                    "spool": key,
                    "name": spool["name"] if spool else "",
                    "color": spool["color"] if spool else "#808080",
                    "material": spool["material"] if spool else "",
                    "grams": round(amount, 2),
                    "cost": round(amount * self.rate(key), 4),
                }
            )
        return out

    def _take(self, use: list[dict[str, Any]], sign: int) -> None:
        for line in use:
            if spool := self.spools.get(line["spool"]):
                # Må gerne gå under nul, så en rettelse bagefter giver det rigtige tal
                spool["left"] = round(spool["left"] - sign * line["grams"], 2)

    def find_print(self, key: str) -> dict[str, Any]:
        found = next((p for p in self.prints if p["id"] == key), None)
        if found is None:
            raise BookError("gone")
        return found

    def fix_print(self, raw: Mapping[str, Any]) -> None:
        """Ret et print. Rullerne får det gamle tilbage og bliver trukket det nye."""
        row = self.find_print(str(raw.get("id")))
        use = self._uses(raw.get("use") or [], row["use"])
        name = text_of(raw.get("name"), 200)
        self._take(row["use"], -1)
        self._take(use, 1)
        row.update(use=use, name=name or row["name"])
        if "order" in raw and raw["order"] != row.get("order"):
            row["order"] = self._order_of(raw)
        row.pop("reason", None)
        row.update(_result(raw))

    def why(self, key: str, reason: str) -> None:
        """Hvorfor et print mislykkedes, valgt i beskeden."""
        row = self.find_print(key)
        if row["outcome"] != "failed" or reason not in REASONS:
            raise BookError("invalid")
        row["reason"] = reason

    def remove_print(self, key: str, back: bool) -> None:
        """back = printet er en fejl, så rullerne får filamentet tilbage."""
        row = self.find_print(key)
        if back:
            self._take(row["use"], -1)
            self._tally(row, -1)
            start, end = _time(row["start"]), _time(row["end"])
            self.wear_parts(row["printer"], end, (start - end) / timedelta(hours=1))
        self.prints = [p for p in self.prints if p["id"] != key]

    def low(self) -> list[str]:
        """Ruller, der lige er blevet næsten tomme. De huskes som sagt."""
        found = [k for k, s in self.spools.items() if not s["told"] and s["left"] <= s["low"]]
        for key in found:
            self.spools[key]["told"] = True
        for spool in self.spools.values():
            if spool["left"] > spool["low"]:
                spool["told"] = False
        return found

    def to_buy(self) -> list[str]:
        """Næsten tomme ruller, der ikke ligger en fyldt magen til. Hver kun én gang."""
        for spool in self.spools.values():
            if spool["left"] > spool["low"]:
                spool["shopped"] = False
        kind = {k: (s["material"], s["name"].casefold()) for k, s in self.spools.items()}
        full = {kind[k] for k, s in self.spools.items() if s["left"] > s["low"]}
        done = {kind[k] for k, s in self.spools.items() if s["shopped"]}
        found: dict[Any, str] = {}
        for key, spool in self.spools.items():
            if spool["left"] <= spool["low"] and kind[key] not in full | done:
                found.setdefault(kind[key], key)
        return list(found.values())

    # --- vent på billig strøm --------------------------------------------------------------

    def wait(self, name: Any, at: datetime, now: datetime) -> str:
        if not now - timedelta(minutes=1) <= at <= now + timedelta(days=7):
            raise BookError("time")
        if len(self.waiting) >= MAX_WAIT:
            raise BookError("full")
        row = {"id": new_id(), "name": text_of(name, 200), "at": _iso(at)}
        self.waiting = sorted([*self.waiting, row], key=lambda r: r["at"])
        return row["id"]

    def stop_waiting(self, key: str) -> None:
        self.waiting = [r for r in self.waiting if r["id"] != key]

    def ready(self, now: datetime) -> list[dict[str, Any]]:
        """Prints, hvor strømmen er billig nu. For gamle bliver bare fjernet."""
        found = [r for r in self.waiting if _time(r["at"]) <= now]
        if found:
            self.waiting = [r for r in self.waiting if r not in found]
        return [r for r in found if now - _time(r["at"]) < LATE]

    # --- printkøen --------------------------------------------------------------------------

    def enqueue(self, raw: Mapping[str, Any]) -> str:
        """Læg et print i kø. Kendes filen, er gram og tid der allerede."""
        if len(self.queue) >= MAX_QUEUE:
            raise BookError("full")
        name = text_of(raw.get("name"), 200)
        if not name:
            raise BookError("name")
        job = self.jobs.get(clean_name(name)) or {}
        colors = sum(1 for g in job.get("grams") or [] if g > 0)
        grams = number_of(raw.get("grams"), 0, 100_000) or sum(job.get("grams") or [])
        hours = number_of(raw.get("hours"), 0, 1000) or (job.get("seconds") or 0) / 3600
        if not grams:
            raise BookError("grams")
        if not hours:
            raise BookError("hours")
        color = str(raw.get("color") or "").casefold()
        row = {
            "id": new_id(),
            "name": name,
            "grams": min(max(round(grams, 1), 0.1), 100_000),
            "hours": min(max(round(hours, 2), 0.01), 1000),
            "material": raw.get("material") if raw.get("material") in DENSITY else "PLA",
            "color": color if COLOR.match(color) else "",
            "many": colors > 1,  # flere farver bruger de ruller, der sidder i printeren
            "order": self._order_of(raw),
            "printer": "",
            "spool": "",
            "at": None,
            "why": "",
            "told": False,
        }
        self.queue.append(row)
        return row["id"]

    def unqueue(self, key: str) -> None:
        if not any(r["id"] == key for r in self.queue):
            raise BookError("gone")
        self.queue = [r for r in self.queue if r["id"] != key]

    def first(self, key: str) -> None:
        """Flyt et print forrest."""
        row = next((r for r in self.queue if r["id"] == key), None)
        if row is None:
            raise BookError("gone")
        self.queue = [row, *(r for r in self.queue if r is not row)]

    def pick(
        self, row: Mapping[str, Any], free: Mapping[str, datetime], used: Mapping[str, float]
    ) -> tuple[str, str, str]:
        """(printer, rulle, hvorfor ikke). Først en rulle, der sidder i og rækker. Ellers den,
        der rækker med mindst til overs, så resterne bliver brugt."""
        soon = sorted(free, key=lambda k: free[k])
        if not soon:
            return "", "", "printer"
        if row["many"]:
            return soon[0], "", ""
        at = {s: k for k, p in self.printers.items() for s in p["slots"] if s}
        fits = []
        for key, spool in self.spools.items():
            left = spool["left"] - used.get(key, 0)
            if spool["material"] != row["material"] or left < row["grams"] + ROOM:
                continue
            if row["color"] and spool["color"] != row["color"]:
                continue
            fits.append((key not in at, left, key))
        if not fits:
            return soon[0], "", "spool"
        spool = min(fits)[2]
        return at.get(spool, soon[0]), spool, ""

    def watts(self, key: str) -> float:
        """Hvad printeren bruger i gennemsnit. Et skøn på 100 W, når intet er målt."""
        rows = [p for p in self.prints[-50:] if p["printer"] == key and p["measured"]]
        hours = sum((_time(p["end"]) - _time(p["start"])) / timedelta(hours=1) for p in rows)
        if hours:
            return sum(p["kwh"] for p in rows) / hours * 1000 or 100.0
        return (self.printers.get(key) or {}).get("average") or 100.0

    def begun(self, key: str) -> bool:
        """Printeren er gået i gang. Er det noget fra køen, er det ikke i kø mere."""
        run = self.printers[key]["run"]
        if run is None or run.get("queued") or not self.queue:
            return False
        name = clean_name(run["name"])
        row = next((r for r in self.queue if name and clean_name(r["name"]) == name), None)
        if row is None:  # et andet navn, men man er lige blevet bedt om at starte det
            told = (r for r in self.queue if r["told"] and r["printer"] == key)
            row = next((r for r in told if r["told"] <= run["start"]), None)
            if row is None or (not name and self.printers[key]["file"]):  # navnet er på vej
                return False
        run["queued"] = True
        run["order"] = row.get("order") or ""
        self.queue = [r for r in self.queue if r is not row]
        return True

    # --- indstillinger, backup og tal ------------------------------------------------------

    def set_settings(self, raw: Mapping[str, Any]) -> None:
        new = dict(self.settings)
        if "phones" in raw:
            if not isinstance(raw["phones"], list):
                raise BookError("invalid")
            new["phones"] = [str(p)[:100] for p in raw["phones"]][:20]
        if "price" in raw:
            new["price"] = text_of(raw["price"], 255)
        tops = {"kwh": 100, "labour": 100_000, "minutes": 10_000, "profit": 10_000, "waste": 1000,
                "budget": 1_000_000}  # fmt: skip
        for name, top in {**tops, "vat": 100}.items():
            if name in raw:
                value = plain(raw[name]) if name == "budget" else raw[name]
                new[name] = number_of(value, 0, top) or 0.0
        if "quote" in raw:  # det, der står nederst på et prisoverslag
            new["quote"] = str(raw["quote"] or "").strip()[:500].strip()
        for name in ("auto_shop", "voice", "dry", "photos"):
            if name in raw:
                new[name] = raw[name] is True
        self.settings = new

    @classmethod
    def restore(cls, data: Any) -> Book:
        """En bog fra en fil, man selv har valgt. Alt bliver tjekket, som var det skrevet ind."""
        try:
            raw, book = cls(data), cls()
            raw.let_go()
            for key, spool in raw.spools.items():
                left = float(spool["left"])
                if not ROW_ID.match(key) or not math.isfinite(left):
                    raise BookError("backup")
                new = book.save_spool({**spool, "id": "", "left": None})
                # Den må gerne være under nul, som når et print har brugt mere, end der var
                book.spools[key] = {
                    **book.spools.pop(new),
                    "left": round(min(max(left, -1e9), 1e9), 4),
                    "told": bool(spool["told"]),
                    "dry_told": bool(spool["dry_told"]),
                }
            for key, printer in raw.printers.items():
                if not ROW_ID.match(key):
                    raise BookError("backup")
                new = book.printers.pop(book.save_printer({**printer, "id": ""}))
                new["total"] = {
                    "runs": int(number_of(printer["total"]["runs"], 0, 1e7) or 0),
                    "hours": number_of(printer["total"]["hours"], 0, 1e7) or 0.0,
                }
                book.printers[key] = new
            book.restore_parts(raw.parts)
            book.restore_orders(raw.orders)
            for job in raw.jobs.values():
                book.save_job(job)
            book.prints = [_print(p) for p in raw.prints[-MAX_PRINTS:]]
            for row in raw.queue:  # hvor og hvornår bliver regnet ud igen
                if not ROW_ID.match(row["id"]):
                    raise BookError("backup")
                least = {"grams": row["grams"] or 0.1, "hours": row["hours"] or 0.01}
                book.enqueue({**row, **least})
                book.queue[-1].update(id=row["id"], many=row["many"] is True)
            for row in raw.waiting[:MAX_WAIT]:  # er tiden gået, ryger den ud af sig selv
                if not ROW_ID.match(row["id"]):
                    raise BookError("backup")
                at = _iso(_time(row["at"]))
                book.waiting.append({"id": row["id"], "name": text_of(row["name"], 200), "at": at})
            book.set_settings(raw.settings)
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as err:
            raise BookError("backup") from err
        return book

    def let_go(self, first: Container[str] = ()) -> None:
        """En rulle, der er slettet eller sat i en anden printer, er ikke i den, der kom tilbage.

        first er de printere, der hele tiden var der. De beholder deres."""
        taken: set[str] = set()
        for key in sorted(self.printers, key=lambda k: k not in first):
            slots = self.printers[key]["slots"]
            for i, spool in enumerate(slots):
                if spool and (spool in taken or spool not in self.spools):
                    slots[i] = ""
                taken.add(spool)
        self.parts = {k: p for k, p in self.parts.items() if p["printer"] in self.printers}

    def go_on(self, old: Book) -> None:
        """Bogen er hentet fra en backup, men det, der printes, er nu og ikke dengang."""
        for key, printer in self.printers.items():
            now = old.printers.get(key)
            if now and all(printer[k] == now[k] for k in ("device", "status", "meter")):
                printer["run"], printer["last"] = now["run"], now["last"]
        self.budget_told = old.budget_told

    def add_missing(self, other: Book) -> None:
        """Tag det med fra en backup, som ikke er her i forvejen. Intet bliver ændret."""
        spools = {k: s for k, s in other.spools.items() if k not in self.spools}
        printers = {k: p for k, p in other.printers.items() if k not in self.printers}
        if len(self.spools) + len(spools) > MAX_SPOOLS:
            raise BookError("full")
        if len(self.printers) + len(printers) > MAX_PRINTERS:
            raise BookError("full")
        parts = {k: p for k, p in other.parts.items() if k not in self.parts}
        if len(self.parts) + len(parts) > MAX_PARTS:
            raise BookError("full")
        orders = self.new_orders(other)  # før noget bliver ændret: enten alt eller intet
        self.orders = {**self.orders, **orders}
        self.spools = {**self.spools, **spools}
        # En rulle, der allerede sidder et sted, bliver der
        taken = {s for p in self.printers.values() for s in p["slots"] if s}
        for printer in printers.values():
            printer["slots"] = ["" if s in taken else s for s in printer["slots"]]
        self.printers = {**self.printers, **printers}
        here = {k: p for k, p in parts.items() if p["printer"] in self.printers}
        self.parts = {**self.parts, **here}
        self.jobs = {**other.jobs, **self.jobs}
        waits = {r["id"] for r in self.queue}
        self.queue += [r for r in other.queue if r["id"] not in waits][: MAX_QUEUE - len(waits)]
        known = {r["id"] for r in self.waiting}
        rows = [*self.waiting, *(r for r in other.waiting if r["id"] not in known)]
        self.waiting = sorted(rows[:MAX_WAIT], key=lambda r: r["at"])
        known = {p["id"] for p in self.prints}
        rows = [*self.prints, *(p for p in other.prints if p["id"] not in known)]
        self.prints = sorted(rows, key=lambda p: p["start"])[-MAX_PRINTS:]

    def month(self, now: datetime, zone: tzinfo) -> dict[str, Any]:
        local = now.astimezone(zone)
        out = {"prints": 0, "failed": 0, "grams": 0.0, "cost": 0.0, "hours": 0.0, "lost": 0.0}
        for row in self.prints:
            start = _time(row["start"]).astimezone(zone)
            if (start.year, start.month) != (local.year, local.month):
                continue
            cost = total(row)
            out["prints"] += 1
            out["grams"] += sum(u["grams"] for u in row["use"])
            out["cost"] += cost
            out["hours"] += (_time(row["end"]) - _time(row["start"])) / timedelta(hours=1)
            if row["outcome"] == "failed":
                out["failed"] += 1
                out["lost"] += cost
        return {k: round(v, 2) for k, v in out.items()}

    def over_budget(self, now: datetime, zone: tzinfo) -> tuple[str, float] | None:
        """("near" eller "over", brugt), når det skal siges. Hver kun én gang på en måned."""
        if not (budget := self.settings["budget"]):
            return None
        month, told = f"{now.astimezone(zone):%Y-%m}", self.budget_told
        fresh = (told.get("month"), told.get("budget")) != (month, budget)
        spent = self.month(now, zone)["cost"]
        if spent < budget * NEAR:
            return None
        over = spent > budget
        if not fresh and (told["over"] or not over):
            return None
        self.budget_told = {"month": month, "budget": budget, "over": over}
        return "over" if over else "near", spent

    def stats(self) -> dict[str, list[dict[str, Any]]]:
        """Hvor tit det går galt, for hvert materiale og hver printer.

        Et print med to materialer tæller med i begge. Spildet er kun det materiales eget."""
        out: dict[str, dict[str, dict[str, Any]]] = {"materials": {}, "printers": {}}

        def add(where: str, name: str, failed: bool, use: list[dict[str, Any]]) -> None:
            empty = {"name": name, "runs": 0, "failed": 0, "grams": 0.0, "lost": 0.0}
            row = out[where].setdefault(name, empty)
            row["runs"] += 1
            if failed:
                row["failed"] += 1
                row["grams"] += sum(u["grams"] for u in use)
                row["lost"] += sum(u["cost"] for u in use)

        for row in self.prints:
            failed = row["outcome"] == "failed"
            parts: dict[str, list[dict[str, Any]]] = {}
            for line in row["use"]:
                # Prints fra før materialet blev husket: rullen ved det måske endnu
                spool = self.spools.get(line["spool"]) or {}
                if name := line.get("material") or spool.get("material"):
                    parts.setdefault(name, []).append(line)
            for name, use in parts.items():
                add("materials", name, failed, use)
            if printer := self.printers.get(row["printer"]):
                add("printers", printer["name"], failed, row["use"])
        reasons: dict[str, dict[str, Any]] = {}
        for row in self.prints:
            if row["outcome"] == "failed":
                reason = row.get("reason", "")
                one = reasons.setdefault(reason, {"reason": reason, "count": 0, "lost": 0.0})
                one["count"] += 1
                one["lost"] += total(row)
        # Dem uden en årsag står til sidst
        why = sorted(reasons.values(), key=lambda r: (not r["reason"], -r["count"], r["reason"]))
        return {"reasons": [{**r, "lost": round(r["lost"], 2)} for r in why]} | {
            where: [
                {**r, "grams": round(r["grams"], 1), "lost": round(r["lost"], 2)}
                for r in sorted(rows.values(), key=lambda r: (-r["runs"], r["name"]))
            ]
            for where, rows in out.items()
        }

    def public(self, now: datetime, zone: tzinfo) -> dict[str, Any]:
        """Til skærmen."""
        printers = []
        for key, printer in self.printers.items():
            run = printer["run"]
            printers.append(
                {
                    **{k: v for k, v in printer.items() if k not in ("last", "run")},
                    "id": key,
                    "run": run
                    and {k: run[k] for k in ("start", "name", "progress", "state", "kwh")},
                    "short": [{"spool": s, "grams": round(g, 1)} for s, g in self.short(key)],
                }
            )
        spools = [
            {
                **{k: v for k, v in s.items() if k not in ("told", "dry_told")},
                "dry_day": day.isoformat() if (day := self.dry_day(k)) else None,
                "how": DRY.get(s["material"], (0, 0, 0))[1:],
                "id": k,
                "left": max(s["left"], 0),
            }
            for k, s in self.spools.items()
        ]
        return {
            "printers": sorted(printers, key=lambda p: p["name"].casefold()),
            "spools": sorted(spools, key=lambda s: (s["material"], s["name"].casefold())),
            "prints": [{**p, "cost": total(p)} for p in reversed(self.prints[-100:])],
            "jobs": [{**j, "id": k} for k, j in reversed(self.jobs.items())],
            "waiting": self.waiting,
            "queue": self.queue,
            "parts": self.show_parts(),
            **self.show_orders(now.astimezone(zone).date()),
            "settings": self.settings,
            "month": self.month(now, zone),
            "stats": self.stats(),
            "rate": round(self.rate_now, 4),
            "now": _iso(now),
        }


def _result(raw: Mapping[str, Any]) -> dict[str, str]:
    """Hvordan det gik, og hvad der gik galt, når det er valgt."""
    if raw.get("outcome") != "failed":
        return {"outcome": "done"}
    reason = raw.get("reason")
    return {"outcome": "failed", **({"reason": reason} if reason in REASONS else {})}


def _print(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Et print fra en backup."""
    start, end = _time(raw["start"]), _time(raw["end"])
    if not ROW_ID.match(raw["id"]) or end < start or raw["outcome"] not in ("done", "failed"):
        raise BookError("backup")
    return {
        "id": raw["id"],
        "printer": text_of(raw["printer"]),
        "printer_name": text_of(raw["printer_name"]),
        "name": text_of(raw["name"], 200),
        "start": _iso(start),
        "end": _iso(end),
        "use": [
            {
                "spool": text_of(u["spool"]),
                "name": text_of(u["name"]),
                "color": u["color"] if COLOR.match(u["color"]) else "#808080",
                "material": u["material"] if u.get("material") in DENSITY else "",
                "grams": number_of(u["grams"], 0, 100_000) or 0.0,
                "cost": number_of(u["cost"], 0, 1e12) or 0.0,
            }
            for u in raw["use"][:MAX_SLOTS]
        ],
        "kwh": number_of(raw["kwh"], 0, 1e9) or 0.0,
        "power": number_of(raw["power"], -1e12, 1e12) or 0.0,
        "measured": bool(raw["measured"]),
        "wear": number_of(raw["wear"], 0, 1e12) or 0.0,
        "order": text_of(raw.get("order")),
        **_result(raw),
        **({"photo": raw["photo"]} if PHOTO.match(str(raw.get("photo") or "")) else {}),
    }
