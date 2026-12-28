"""PrintMate i Home Assistant: følger printerne, måler strømmen og sender beskeder."""

from __future__ import annotations

import logging
import math
import re
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import mates, printers
from .book import ENTITIES, Book, BookError, total
from .const import DOMAIN, EVENT_DONE, PANEL_URL, SIGNAL, STORAGE_KEY, STORAGE_VERSION

_LOGGER = logging.getLogger(__name__)
POWER = {"W": 1, "kW": 1000, "MW": 1_000_000}
ENERGY = {"Wh": 0.001, "kWh": 1, "MWh": 1000}
WEIGHT = {"g": 1, "kg": 1000}
LENGTH = {"mm": 1, "cm": 10, "m": 1000}
TRAY = re.compile(r"^AMS (\d+) Tray (\d+)$")
SAY = {
    "done": ("{name} er færdig", "{name} is done"),
    "failed": ("{name} blev afbrudt", "{name} was interrupted"),
    "print": ("Printet", "The print"),
    "cost": ("Det kostede {cost} og tog {time}.", "It cost {cost} and took {time}."),
    "ask": (
        "Det tog {time}. Skriv, hvor meget filament det brugte.",
        "It took {time}. Enter how much filament it used.",
    ),
    "short": ("{name} har måske ikke nok filament", "{name} may not have enough filament"),
    "missing": ("{spool} mangler ca. {grams} g", "{spool} is about {grams} g short"),
    "low": ("{spool} er næsten tom", "{spool} is almost empty"),
    "now": ("Start {name} nu", "Start {name} now"),
    "cheap": ("Nu er strømmen billigst.", "Power is at its cheapest now."),
    "today_run": ("{name} printer", "{name} is printing"),
    "today_done": ("færdig ca. kl. {time}", "done around {time}"),
    "today_wait": ("Start {name}", "Start {name}"),
    "buy": ("Filament: {name}", "Filament: {name}"),
    "left": ("Der er ca. {grams} g tilbage.", "About {grams} g left."),
}

CENTS = ("øre", "öre", "ore", "ct", "cent", "cents", "c", "p", "gr", "¢")

type PrintMateEntry = ConfigEntry[PrintMate]


class PrintMate:
    def __init__(self, hass: HomeAssistant, entry: PrintMateEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.book = Book()
        self.seen: Book | None = None  # en backup, der er set, men ikke valgt endnu
        self.store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._watched: set[str] = set()
        self._stop_watch: CALLBACK_TYPE | None = None
        self._shopping = False
        self._shop_again = self.now

    async def load(self) -> None:
        self.book = Book(await self.store.async_load())
        self.watch()
        self.entry.async_on_unload(self._unwatch)
        self.entry.async_on_unload(async_track_time_change(self.hass, self._minute, second=0))
        self.entry.async_on_unload(async_dispatcher_connect(self.hass, mates.APPS, self._mates))

    @property
    def now(self) -> datetime:
        return dt_util.utcnow()

    @property
    def zone(self):
        return dt_util.get_default_time_zone()

    def public(self) -> dict[str, Any]:
        self._read_price()
        data = self.book.public(self.now, self.zone)
        apps = mates.apps(self.hass, DOMAIN)
        return {**data, "mates": apps, "can_shop": mates.has(self.hass, "menumate", "shop")}

    def say(self, key: str, **values: Any) -> str:
        danish = (self.hass.config.language or "en").startswith("da")
        return SAY[key][0 if danish else 1].format(**values)

    def money(self, value: float) -> str:
        danish = (self.hass.config.language or "en").startswith("da")
        text = f"{value:.2f}".replace(".", "," if danish else ".")
        currency = self.hass.config.currency
        return f"{text} {'kr.' if currency == 'DKK' else currency}"

    async def changed(self) -> None:
        """Gem, og fortæl det til skærme og enheder."""
        self.watch()
        await self.store.async_save(self.book.dump())
        self.tell()
        self.buy()

    @callback
    def tell(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL)
        mates.news(self.hass, DOMAIN)

    # --- de andre Mate-apps ----------------------------------------------------------------

    @callback
    def join(self) -> None:
        self.entry.async_on_unload(
            mates.join(
                self.hass,
                DOMAIN,
                "PrintMate",
                f"/{PANEL_URL}",
                today=self.for_today,
                counts=self.counts,
            )
        )
        self.buy()

    @callback
    def _mates(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL)
        self.buy()

    def for_today(self) -> list[dict[str, Any]]:
        rows = []
        for key, printer in self.book.printers.items():
            if (run := printer["run"]) is None:
                continue
            done, progress = self._done_at(run), run["progress"]
            note = [f"{progress:.0f} %"] if progress is not None else []
            if done:
                time = f"{done.astimezone(self.zone):%H:%M}"
                note.append(self.say("today_done", time=time))
            rows.append(
                {
                    "id": key,
                    "icon": "🖨️",
                    "text": self.say("today_run", name=printer["name"]),
                    "note": ", ".join(note),
                    "level": "now" if self.book.short(key) else "running",
                    "url": f"/{PANEL_URL}",
                    "entities": [e for e in (printer["status"], printer["progress"]) if e],
                    "devices": [printer["device"]] if printer["device"] else [],
                }
            )
        for wait in self.book.waiting:
            name = wait["name"] or self.say("print")
            rows.append(
                {
                    "id": wait["id"],
                    "icon": "🖨️",
                    "text": self.say("today_wait", name=name),
                    "level": "today",
                    "when": wait["at"],
                    "url": f"/{PANEL_URL}",
                }
            )
        return rows

    def _done_at(self, run: dict[str, Any]) -> datetime | None:
        """Regnet ud fra, hvor langt printet er nået. Ikke et løfte, og ikke i begyndelsen."""
        progress = run["progress"]
        if progress is None or not 5 <= progress < 100:
            return None
        start = datetime.fromisoformat(run["start"])
        return start + (self.now - start) / (progress / 100)

    def counts(self) -> list[dict[str, Any]]:
        return [
            {"id": key, "name": p["name"], "unit": unit, "value": p["total"][unit]}
            for key, p in self.book.printers.items()
            for unit in ("runs", "hours")
        ]

    async def best(self, hours: float, kwh: float) -> dict[str, Any] | None:
        """Den billigste start på et print, når WattMate er her."""
        found = await mates.call(self.hass, "wattmate", "best", {"hours": hours, "kwh": kwh})
        if not found:
            return None
        return {k: v.isoformat() if isinstance(v, datetime) else v for k, v in found.items()}

    async def shop(self, key: str) -> None:
        """Sæt filamentet på MenuMates indkøbsliste."""
        if not await self._shop(key):
            raise BookError("list")
        await self.changed()

    async def _shop(self, key: str) -> bool:
        spool = self.book.spool(key)
        name = " ".join(x for x in (spool["brand"], spool["material"], spool["name"]) if x)
        if spool["material"].casefold() in spool["name"].casefold():
            name = " ".join(x for x in (spool["brand"], spool["name"]) if x)
        text = self.say("buy", name=name)
        if not await mates.call(self.hass, "menumate", "shop", "PrintMate", text):
            return False
        spool["shopped"] = True
        return True

    @callback
    def buy(self) -> None:
        """Næsten tomme ruller kommer selv på MenuMates liste."""
        ready = self.book.settings["auto_shop"] and mates.has(self.hass, "menumate", "shop")
        if not ready or self._shopping or self.now < self._shop_again:
            return
        if keys := self.book.to_buy():
            self._shopping = True
            self.entry.async_create_background_task(self.hass, self._buy(keys), "printmate shop")

    async def _buy(self, keys: list[str]) -> None:
        bought = False
        try:
            for key in keys:
                if key not in self.book.spools:
                    continue
                if not await self._shop(key):  # listen svarer ikke, så vent lidt
                    self._shop_again = self.now + timedelta(hours=1)
                    break
                bought = True
        finally:
            self._shopping = False
        if bought:
            await self.store.async_save(self.book.dump())
            self.tell()

    # --- læs enheder -----------------------------------------------------------------------

    def _number(self, entity: str) -> float | None:
        state = self.hass.states.get(entity) if entity else None
        try:
            value = float(state.state) if state else None
        except ValueError:  # "unavailable" og "unknown" er ikke en måling
            return None
        return value if value is not None and math.isfinite(value) else None

    def _unit(self, entity: str) -> str:
        state = self.hass.states.get(entity) if entity else None
        return str(state.attributes.get("unit_of_measurement") or "") if state else ""

    def _text(self, entity: str) -> str:
        state = self.hass.states.get(entity) if entity else None
        bad = ("unavailable", "unknown", "none", "")
        return "" if state is None or state.state.casefold() in bad else state.state

    @callback
    def _read_price(self) -> None:
        """Elprisen pr. kWh fra den valgte sensor. Ører og cent bliver til hele kroner."""
        entity = self.book.settings["price"]
        value, unit = self._number(entity), self._unit(entity).casefold()
        if value is not None:
            money, _, energy = unit.partition("/")
            if energy.strip() == "mwh":
                value /= 1000
            if money.strip() in CENTS:
                value /= 100
        self.book.price_now = value

    def _usage(self, entity: str) -> dict[str, Any] | None:
        """{"rows": {plads: mængde}, "length": bool}. Bambu fortæller det for hver AMS-plads."""
        value, unit = self._number(entity), self._unit(entity)
        if value is None or not (unit in WEIGHT or unit in LENGTH):
            return None
        times = WEIGHT.get(unit) or LENGTH[unit]
        rows = {}
        for name, amount in self.hass.states.get(entity).attributes.items():
            if (tray := TRAY.match(str(name))) and isinstance(amount, int | float):
                rows[str((int(tray[1]) - 1) * 4 + int(tray[2]) - 1)] = amount * times
        return {"rows": rows or {"all": value * times}, "length": unit in LENGTH}

    # --- følg printerne --------------------------------------------------------------------

    @callback
    def watch(self) -> None:
        wanted = {p[k] for p in self.book.printers.values() for k in (*ENTITIES, "meter") if p[k]}
        if wanted != self._watched:
            self._unwatch()
            self._watched = wanted
            if wanted:
                self._stop_watch = async_track_state_change_event(self.hass, wanted, self._moved)

    @callback
    def _unwatch(self) -> None:
        if self._stop_watch:
            self._stop_watch()
        self._stop_watch = None
        self._watched = set()

    async def _moved(self, event: Event[EventStateChangedData]) -> None:
        entity = event.data["entity_id"]
        for key, printer in list(self.book.printers.items()):
            if entity in [printer[k] for k in (*ENTITIES, "meter")]:
                await self._look(key)

    async def _look(self, key: str) -> None:
        """Læs printeren nu. Er den startet eller færdig, så gem og sig til."""
        printer = self.book.printers.get(key)
        if printer is None:
            return
        self._read_price()
        watts, counter = None, False
        if meter := printer["meter"]:
            value, unit = self._number(meter), self._unit(meter)
            counter = unit in ENERGY
            times = ENERGY.get(unit) if counter else POWER.get(unit)
            value = None if value is None or times is None else value * times
            watts = self.book.measure(key, value, counter, self.now)
        news = self.book.follow(
            key,
            {
                "state": printers.state(self._text(printer["status"])),
                "progress": self._number(printer["progress"]),
                "name": self._text(printer["file"]),
                "usage": self._usage(printer["usage"]),
                "watts": watts,
                "counter": counter,
            },
            self.now,
        )
        if news is None:
            return
        if news != "start":
            await self._finished(key, news)
        if printer["run"]:
            printer["run"]["warned"] = False
        await self.changed()

    async def _minute(self, moment: datetime) -> None:
        for key in list(self.book.printers):
            await self._look(key)
            printer = self.book.printers.get(key)
            # Filens navn kommer tit lidt efter starten, så der kigges igen
            if printer and (run := printer["run"]) and not run.get("warned"):
                if short := self.book.short(key):
                    run["warned"] = True
                    await self._warn(printer, short)
        if ready := self.book.ready(self.now):
            await self.changed()
            for row in ready:
                title = self.say("now", name=row["name"] or self.say("print"))
                await self._push(title, self.say("cheap"), f"printmate-wait-{row['id']}")
        running = any(p["run"] for p in self.book.printers.values())
        if running and self.now.minute % 5 == 0:
            await self.changed()
        elif running:
            self.tell()

    async def _warn(self, printer: dict[str, Any], short: list[tuple[str, float]]) -> None:
        if printer["tell"]:
            rows = [
                self.say("missing", spool=self.book.spools[s]["name"], grams=round(g))
                for s, g in short
            ]
            title = self.say("short", name=printer["name"])
            await self._push(title, "\n".join(rows), "printmate-short")

    async def _finished(self, key: str, row: dict[str, Any]) -> None:
        keep = ("id", "name", "printer_name", "start", "end", "outcome", "kwh")
        grams = round(sum(u["grams"] for u in row["use"]), 1)
        data = {**{k: row[k] for k in keep}, "grams": grams, "cost": total(row)}
        self.hass.bus.async_fire(EVENT_DONE, data)
        if (printer := self.book.printers.get(key)) and printer["tell"]:
            name = row["name"] or self.say("print")
            start, end = (datetime.fromisoformat(row[k]) for k in ("start", "end"))
            minutes = round((end - start).total_seconds() / 60)
            time = f"{minutes // 60}:{minutes % 60:02}"
            if row["use"]:
                text = self.say("cost", cost=self.money(total(row)), time=time)
            else:
                text = self.say("ask", time=time)
            title = self.say(row["outcome"], name=name)
            await self._push(title, text, f"printmate-{key}")
        await self.tell_low()

    async def tell_low(self) -> None:
        # Kopier, for en rulle kan blive fjernet, mens en besked bliver sendt
        for key, spool in [(k, dict(self.book.spools[k])) for k in self.book.low()]:
            title = self.say("low", spool=spool["name"])
            text = self.say("left", grams=max(round(spool["left"]), 0))
            await self._push(title, text, f"printmate-spool-{key}")

    # --- find printere ---------------------------------------------------------------------

    def find(self) -> list[dict[str, Any]]:
        """Alle enheder i Home Assistant, der ligner en 3D-printer, med deres sensorer."""
        entities, devices = er.async_get(self.hass), dr.async_get(self.hass)
        by_device: dict[str, list[dict[str, Any]]] = {}
        for e in entities.entities.values():
            if e.device_id and e.domain == "sensor" and not e.disabled_by:
                options = (e.capabilities or {}).get("options")
                by_device.setdefault(e.device_id, []).append(
                    {
                        "id": e.entity_id,
                        "key": e.translation_key,
                        "unit": e.unit_of_measurement,
                        "options": options,
                        "platform": e.platform,
                    }
                )
        found = []
        for device_id, rows in by_device.items():
            device, sensors = devices.async_get(device_id), printers.find(rows)
            if device and printers.is_printer(rows, sensors):
                name = device.name_by_user or device.name or ""
                found.append({"device": device_id, "name": name, **sensors})
        return sorted(found, key=lambda r: r["name"].casefold())

    # --- backup ----------------------------------------------------------------------------

    async def use_import(self, replace: bool) -> None:
        """Hent den backup, der lige er set."""
        if self.seen is None:
            raise BookError("gone")
        if replace:
            self.book = self.seen
        else:
            self.book.add_missing(self.seen)
        self.seen = None
        await self.changed()

    # --- beskeder --------------------------------------------------------------------------

    async def test(self) -> int:
        return await self._push("PrintMate", "🖨️ ✓", "printmate-test")

    async def _push(self, title: str, message: str, tag: str) -> int:
        """Send til de valgte telefoner. Svarer med, hvor mange der fik den."""
        data: dict[str, Any] = {"tag": tag, "url": "/printmate", "clickAction": "/printmate"}
        sent = 0
        for phone in self.book.settings["phones"]:
            if not self.hass.services.has_service("notify", phone):
                continue
            try:
                await self.hass.services.async_call(
                    "notify", phone, {"title": title, "message": message, "data": data}, True
                )
                sent += 1
            except HomeAssistantError as err:
                _LOGGER.warning("Beskeden til %s kunne ikke sendes: %s", phone, err)
        return sent
