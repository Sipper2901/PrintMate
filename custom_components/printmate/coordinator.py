"""PrintMate i Home Assistant: følger printerne, måler strømmen og sender beskeder."""

from __future__ import annotations

import logging
import math
import re
from contextlib import suppress
from datetime import date, datetime, timedelta
from pathlib import Path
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
from homeassistant.util import slugify

from . import copies, hub, mates, photos, post, printers, problems
from .book import DRY, ENTITIES, HELPERS, Book, BookError, clean_name, total
from .const import BACKUP, DOMAIN, EVENT_DONE, PANEL_URL, SIGNAL, STORAGE_KEY, STORAGE_VERSION
from .parts import worn
from .speak import Speak, listed
from .undo import Undo

_LOGGER = logging.getLogger(__name__)
POWER = {"W": 1, "kW": 1000, "MW": 1_000_000}
ENERGY = {"Wh": 0.001, "kWh": 1, "MWh": 1000}
WEIGHT = {"g": 1, "kg": 1000}
LENGTH = {"mm": 1, "cm": 10, "m": 1000}
WHY = "PRINTMATE_WHY_"  # og så årsagen, et kolon og printet
TAG = "printmate-"  # mærkerne på rullerne: den her og så rullens id
HOLD, GO, DRIED = "PRINTMATE_HOLD_", "PRINTMATE_GO_", "PRINTMATE_DRIED_"  # knapperne på beskeden
NEW = "PRINTMATE_NEW_"  # der er sat en ny dyse eller plade i
AHEAD = timedelta(hours=24)  # så længe må et print i køen vente på billig strøm
TRAY = re.compile(r"^AMS (\d+) Tray (\d+)$")
SAY = {
    "budget_near": (
        "Budgettet til 3D-print er snart brugt",
        "Your 3D printing budget is almost gone",
    ),
    "budget_over": ("Budgettet til 3D-print er brugt", "Your 3D printing budget is gone"),
    "budget_text": (
        "I har brugt {cost} i denne måned. Jeres grænse er {limit}.",
        "You have spent {cost} this month. Your limit is {limit}.",
    ),
    "backup": ("{spools} ruller og {prints} print", "{spools} spools and {prints} prints"),
    "done": ("{name} er færdig", "{name} is done"),
    "failed": ("{name} blev afbrudt", "{name} was interrupted"),
    "why_loose": ("Løsnede sig", "Came loose"),
    "why_spaghetti": ("Spaghetti", "Spaghetti"),
    "why_clog": ("Dysen stoppet", "Clogged nozzle"),
    "print": ("Printet", "The print"),
    "cost": ("Det kostede {cost} og tog {time}.", "It cost {cost} and took {time}."),
    "ask": (
        "Det tog {time}. Skriv, hvor meget filament det brugte.",
        "It took {time}. Enter how much filament it used.",
    ),
    "short": ("{name} har måske ikke nok filament", "{name} may not have enough filament"),
    "missing": ("{spool} mangler ca. {grams} g", "{spool} is about {grams} g short"),
    "damp": ("Tør {spool}", "Dry {spool}"),
    "damp_text": (
        "{material} suger fugt og har ligget åbent længe: {heat} °C i {hours} timer.",
        "{material} soaks up moisture and has been open a long time: {heat} °C for {hours} hours.",
    ),
    "damp_own": ("Den har ligget åbent længe.", "It has been open a long time."),
    "damp_did": ("Den er tørret", "It's dried"),
    "open": ("Åbn", "Open"),
    "order": ("{name} til {who}", "{name} for {who}"),
    "order_soon": ("Skal være klar: {order}", "Due soon: {order}"),
    "order_text": ("Fristen er {day}, og det er ikke printet.", "It is due {day} and not printed."),
    "part": ("Skift {part}", "Replace {part}"),
    "part_text": (
        "Den har kørt {hours} timer i {printer}.",
        "It has run {hours} hours in {printer}.",
    ),
    "part_did": ("Den er skiftet", "It's replaced"),
    "low": ("{spool} er næsten tom", "{spool} is almost empty"),
    "now": ("Start {name} nu", "Start {name} now"),
    "cheap": ("Nu er strømmen billigst.", "Power is at its cheapest now."),
    "today_run": ("{name} printer", "{name} is printing"),
    "today_done": ("færdig ca. kl. {time}", "done around {time}"),
    "today_wait": ("Start {name}", "Start {name}"),
    "buy": ("Filament: {name}", "Filament: {name}"),
    "left": ("Der er ca. {grams} g tilbage.", "About {grams} g left."),
    "stopped": ("{name} er gået i stå", "{name} has stopped"),
    "stopped_text": (
        "{printer} er på pause. Se efter den.",
        "{printer} is paused. Go and check it.",
    ),
    "hold": ("Pause", "Pause"),
    "go": ("Fortsæt", "Resume"),
    "with": ("Brug {spool} i {printer}.", "Use {spool} in {printer}."),
    "on": ("Brug {printer}.", "Use {printer}."),
    "follow": ("Følg {name}", "Follow {name}"),
    "price": ("Brug WattMates elpris", "Use WattMate's electricity price"),
    "v_idle": ("Der bliver ikke printet lige nu.", "Nothing is printing right now."),
    "v_run": ("{name} er i gang", "{name} is printing"),
    "v_at": ("{name} er {progress} procent færdig", "{name} is {progress} percent done"),
    "v_done": ("{text} og er færdig omkring kl. {time}.", "{text} and will finish around {time}."),
    "v_none": ("Den rulle kender jeg ikke.", "I don't know that spool."),
    "v_empty": ("Der er ingen ruller i PrintMate.", "There are no spools in PrintMate."),
    "v_left": ("{spool} har {grams} gram", "{spool} has {grams} grams"),
    "v_held": ("{name} er sat på pause.", "{name} is paused."),
    "v_went": ("{name} fortsætter.", "{name} is resuming."),
    "v_cannot": (
        "Jeg kan ikke styre printeren. Vælg dens knapper i PrintMate.",
        "I can't control the printer. Choose its buttons in PrintMate.",
    ),
    "v_queue": ("Det næste i køen er {name}, {time}.", "Next in the queue is {name}, {time}."),
    "v_queue_none": ("Køen er tom.", "The queue is empty."),
    "v_clock": ("kl. {time}", "at {time}"),
    "v_unplanned": ("uden et tidspunkt endnu", "with no time yet"),
}
SENTENCES = {
    "status": [
        "hvor langt er (printeren|printet|3d printeren)",
        "hvornår er (printeren|printet|3d printet) færdig[t]",
        "how far is the [3d] (printer|print)",
        "when (is|will) the [3d] print [be] (done|finished|ready)",
    ],
    "left": [
        "hvor meget filament er der tilbage",
        "hvor meget er der tilbage af {spool} filament",
        "how much filament is left",
        "how much {spool} filament is left",
    ],
    "hold": [
        "sæt (printeren|printet) på pause",
        "pause the [3d] (printer|print)",
    ],
    "go": [
        "fortsæt (printeren|printet)",
        "(resume|continue) the [3d] (printer|print)",
    ],
    "queue": [
        "hvad er det næste (der skal printes|print|i printkøen)",
        "(what is|what's) next in the print queue",
    ],
}

CENTS = ("øre", "öre", "ore", "ct", "cent", "cents", "c", "p", "gr", "¢")

type PrintMateEntry = ConfigEntry[PrintMate]


class PrintMate:
    def __init__(self, hass: HomeAssistant, entry: PrintMateEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.book = Book()
        self.regrets = Undo(
            lambda: self.book, ("spools", "printers", "prints", "jobs", "queue", "orders", "parts")
        )
        self.photos = photos.Photos(hass)
        self.seen: Book | None = None  # en backup, der er set, men ikke valgt endnu
        self.store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._closed = False
        self._watched: set[str] = set()
        self._stop_watch: CALLBACK_TYPE | None = None
        self._shopping = False
        self._shop_again = self.now
        self._planning = False
        self._again = False
        self.speak = Speak(
            hass, "PrintMate", SENTENCES, self.spoken, lambda: self.book.settings["voice"]
        )

    async def load(self) -> None:
        self.book = Book(await self.store.async_load())
        self.book.back(self.now)
        await self.photos.tidy(self.book.photos(), start=True)
        self.watch()
        self.entry.async_on_unload(self._close)
        self.entry.async_on_unload(async_track_time_change(self.hass, self._minute, second=0))
        self.entry.async_on_unload(async_dispatcher_connect(self.hass, mates.APPS, self._mates))
        pressed = self.hass.bus.async_listen("mobile_app_notification_action", self._pressed)
        self.entry.async_on_unload(pressed)
        self.entry.async_on_unload(self.hass.bus.async_listen("tag_scanned", self._scanned))
        self.speak.listen()
        self.entry.async_on_unload(self.speak.stop)
        problems.Problems(self.hass, self.entry, self.problems)

    def problems(self) -> problems.Found:
        """Det, der er galt lige nu, til Reparationer."""
        settings = self.book.settings
        out = problems.phones(self.hass, settings["phones"])
        if settings["price"] and self.book.price_now is None:
            out["price"] = (problems.DAY, {"entity": settings["price"]})
        for printer in self.book.printers.values():
            for name in (*ENTITIES, *HELPERS):
                out |= problems.entity(self.hass, "thing", printer["name"], printer[name] or "")
        return out

    @property
    def now(self) -> datetime:
        return dt_util.utcnow()

    @property
    def today(self) -> date:
        return self.now.astimezone(self.zone).date()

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
        if self._closed:
            return
        self.regrets.seal()
        self.watch()
        self.speak.listen()
        await self.store.async_save(self.book.dump())
        self.tell()
        self.buy()

    @callback
    def tell(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL)
        mates.news(self.hass, DOMAIN)

    # --- de andre Mate-apps ----------------------------------------------------------------

    def model_names(self) -> list[str]:
        rows = [*self.book.queue, *reversed(self.book.prints)]
        return list(dict.fromkeys(row["name"] for row in rows if row.get("name")))[:200]

    @callback
    def join(self) -> None:
        self.entry.async_on_unload(
            mates.join(
                self.hass,
                DOMAIN,
                "PrintMate",
                f"/{PANEL_URL}",
                today=self.for_today,
                model_names=self.model_names,
                counts=self.counts,
                setup=self.setup,
                use_setup=self.use_setup,
                backup=self.save_backup,
                look_backup=self.look_backup,
                use_backup=self.use_backup,
                find=self.search,
                week=self.week,
                undo=self.undo,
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
        today = self.today.isoformat()
        for key, order in self.book.orders.items():
            if order["state"] == "delivered" or not order["due"] or order["due"] > today:
                continue
            rows.append(
                {
                    "id": key,
                    "icon": "📦",
                    "text": self.order_name(order),
                    "level": "now" if order["due"] < today else "today",
                    "url": f"/{PANEL_URL}",
                }
            )
        for key, part in self.book.parts.items():
            if part["on"] and worn(part):
                text = self.say("part", part=part["name"])
                row = {"id": key, "icon": "🔩", "text": text, "level": "today"}
                rows.append({**row, "note": self.part_note(part), "url": f"/{PANEL_URL}"})
        return rows

    def part_note(self, part: dict[str, Any]) -> str:
        name = self.book.printers[part["printer"]]["name"]
        return self.say("part_text", hours=round(part["hours"]), printer=name)

    def order_name(self, order: dict[str, Any]) -> str:
        name = order["name"] if order["count"] == 1 else f"{order['count']} × {order['name']}"
        return self.say("order", name=name, who=order["who"]) if order["who"] else name

    def search(self) -> list[dict[str, Any]]:
        """Alt, man kan søge i fra ✨-menuen."""
        url, rows = f"/{PANEL_URL}", []
        for key, spool in self.book.spools.items():
            about = " ".join(x for x in (spool["brand"], spool["material"]) if x)
            left = self.say("left", grams=max(round(spool["left"]), 0))
            rows.append({"icon": "🧵", "text": spool["name"], "note": f"{about} · {left}",
                         "words": spool["note"], "url": f"{url}?spool={key}"})  # fmt: skip
        rows += [{"icon": "🖨️", "text": p["name"], "url": url} for p in self.book.printers.values()]
        for row in reversed(self.book.prints):
            day = datetime.fromisoformat(row["start"]).astimezone(self.zone)
            if row["name"]:
                rows.append(
                    {"icon": "🧱", "text": row["name"], "note": f"{day:%d.%m.%Y}", "url": url}
                )
        rows += [{"icon": "⏳", "text": r["name"], "url": url} for r in self.book.queue]
        for order in self.book.orders.values():
            rows.append({"icon": "📦", "text": self.order_name(order), "words": order["note"],
                         "url": url})  # fmt: skip
        rows += [{"icon": "🔩", "text": p["name"], "url": url} for p in self.book.parts.values()]
        return rows

    def week(self) -> list[dict[str, Any]]:
        """Bestillinger og filament, der skal tørres de næste syv dage, til ugens overblik."""
        last = self.today + timedelta(days=7)
        orders = [
            {"icon": "📦", "text": self.order_name(o), "day": o["due"]}
            for o in self.book.orders.values()
            if o["state"] != "delivered" and o["due"] and o["due"] <= last.isoformat()
        ]
        if not self.book.settings["dry"]:
            return orders
        days = [(s["name"], self.book.dry_day(k)) for k, s in self.book.spools.items()]
        return orders + [
            {"icon": "💧", "text": self.say("damp", spool=name), "day": day.isoformat()}
            for name, day in days
            if day and day <= last
        ]

    async def undo(self, key: Any) -> bool:
        """Læg det, der lige blev slettet, tilbage."""
        before = set(self.book.printers)
        if not self.regrets.use(key):
            return False
        self.book.let_go(before)
        await self.plan()  # køen får en ny tid, for den gamle kan være gået
        await self.changed()
        return True

    # --- kom i gang ------------------------------------------------------------------------

    def _price_sensor(self) -> str:
        """WattMates elpris nu, når den er her."""
        entities = er.async_get(self.hass).entities.values()
        ours = (e.entity_id for e in entities if e.platform == "wattmate" and e.domain == "sensor")
        return next((e for e in sorted(ours) if self._unit(e).casefold().endswith("/kwh")), "")

    def setup(self) -> list[dict[str, Any]]:
        """Det, PrintMate selv har fundet i Home Assistant."""
        danish = (self.hass.config.language or "en").startswith("da")
        taken = {p["device"] for p in self.book.printers.values()}
        rows = [
            {
                "id": f"printer:{p['device']}",
                "icon": "🖨️",
                "text": self.say("follow", name=p["name"]),
                "done": p["device"] in taken,
            }
            for p in self.find()
        ]
        if self._price_sensor():
            done = bool(self.book.settings["price"])
            rows.append({"id": "price", "icon": "⚡", "text": self.say("price"), "done": done})
        phones = {"phones": self.book.settings["phones"]}
        return [*rows, *hub.setup_rows(self.hass, danish, phones)]

    async def use_setup(self, ids: list[str]) -> None:
        rows = {r["id"]: r for r in self.setup() if not r["done"] and r["id"] in ids}
        for printer in self.find():
            if f"printer:{printer['device']}" in rows:
                with suppress(BookError):  # der er ikke plads til flere, men resten skal med
                    self.book.save_printer({**printer, "tell": True})
        if "price" in rows:
            self.book.set_settings({"price": self._price_sensor()})
        if "phones" in rows:
            self.book.set_settings({"phones": rows["phones"]["value"]})
        await self.changed()
        for key in list(self.book.printers):
            await self._look(key)

    # --- stemme ----------------------------------------------------------------------------

    async def spoken(self, what: str, slots: dict[str, str]) -> str:
        danish = (self.hass.config.language or "en").startswith("da")
        running = {k: p for k, p in self.book.printers.items() if p["run"]}
        if what == "status":
            lines = []
            for printer in running.values():
                run, done = printer["run"], self._done_at(printer["run"])
                name = run["name"] or printer["name"]
                if run["progress"] is None:
                    text = self.say("v_run", name=name)
                else:
                    text = self.say("v_at", name=name, progress=round(run["progress"]))
                if done:
                    clock = f"{done.astimezone(self.zone):%H:%M}"
                    lines.append(self.say("v_done", text=text, time=clock))
                else:
                    lines.append(f"{text}.")
            return " ".join(lines) or self.say("v_idle")
        if what == "left":
            rows, wanted = list(self.book.spools.values()), slots.get("spool", "").casefold()
            if not rows:
                return self.say("v_empty")
            if wanted:
                rows = [
                    s
                    for s in rows
                    if wanted in f"{s['brand']} {s['material']} {s['name']}".casefold()
                ]
                if not rows:
                    return self.say("v_none")
            rows.sort(key=lambda s: s["left"])
            names = [
                self.say("v_left", spool=s["name"], grams=max(0, round(s["left"])))
                for s in rows[:5]
            ]
            return f"{listed(names, danish)}."
        if what == "queue":
            if not self.book.queue:
                return self.say("v_queue_none")
            row = self.book.queue[0]
            when = self.say("v_unplanned")
            if at := dt_util.parse_datetime(row["at"] or ""):
                when = self.say("v_clock", time=f"{at.astimezone(self.zone):%H:%M}")
            return self.say("v_queue", name=row["name"], time=when)
        if not running:
            return self.say("v_idle")
        # Med flere printere: helst den, der kan sættes på pause eller fortsætte lige nu
        fits = {"hold": "printing", "go": "paused"}[what]
        rows = sorted(running.items(), key=lambda row: row[1]["run"]["state"] != fits)
        for key, printer in rows:
            if printer[{"hold": "hold", "go": "resume"}[what]]:
                await self.steer(key, what)
                word = "v_held" if what == "hold" else "v_went"
                return self.say(word, name=printer["name"])
        return self.say("v_cannot")

    # --- pause og kamera -------------------------------------------------------------------

    async def steer(self, key: str, what: str) -> None:
        """Tryk på printerens egen knap: hold = pause, go = fortsæt."""
        printer = self.book.printer(key)
        button = printer["hold" if what == "hold" else "resume"]
        if not button or self.hass.states.get(button) is None:
            raise BookError("button")
        if printer["run"]:
            printer["run"]["asked"] = what == "hold"  # så siges der ikke, at den er gået i stå
        try:
            await self.hass.services.async_call(
                "button", "press", {"entity_id": button}, blocking=True
            )
        except Exception:
            if printer["run"]:  # vi nåede det ikke, så næste pause er ikke vores
                printer["run"]["asked"] = False
            raise

    async def _pressed(self, event: Event) -> None:
        action = str(event.data.get("action") or "")
        if (key := action.removeprefix(DRIED)) != action:
            if key in self.book.spools:
                await self.dried(key)
            return
        if (key := action.removeprefix(NEW)) != action:
            if key in self.book.parts:
                self.book.fresh_part(key, self.now)
                await self.changed()
            return
        if action.startswith(WHY):
            reason, _, key = action.removeprefix(WHY).partition(":")
            with suppress(BookError):  # printet er slettet eller rettet siden
                self.book.why(key, reason)
                await self.changed()
            return
        for start, what in ((HOLD, "hold"), (GO, "go")):
            key = action.removeprefix(start)
            printer = self.book.printers.get(key)
            # Trykket kan komme fra en gammel besked, så der skal stadig være et print
            if key == action or printer is None or not printer["run"]:
                continue
            try:
                await self.steer(key, what)
            except (BookError, HomeAssistantError) as err:
                _LOGGER.warning("%s kunne ikke styres: %s", printer["name"], err)

    def _photo(self, printer: dict[str, Any]) -> str:
        """Kameraets billede. Telefonen henter det selv, med sit eget login."""
        camera = printer["camera"] or ""
        state = self.hass.states.get(camera) if camera else None
        if state is None or state.state == "unavailable":
            return ""
        return f"/api/{camera.split('.')[0]}_proxy/{camera}"

    def _help(self, key: str, *buttons: str) -> dict[str, Any]:
        """Billede og knapper til en besked om printeren."""
        printer = self.book.printers[key]
        rows = {"hold": (HOLD, printer["hold"]), "go": (GO, printer["resume"])}
        return {
            "image": self._photo(printer),
            "actions": [
                {"action": rows[b][0] + key, "title": self.say(b)} for b in buttons if rows[b][1]
            ],
        }

    async def _stopped(self, key: str) -> None:
        """Printet er på pause, og det er ikke os, der har bedt om det."""
        printer = self.book.printers[key]
        name = printer["run"]["name"] or self.say("print")
        text = self.say("stopped_text", printer=printer["name"])
        await self._push(
            self.say("stopped", name=name), text, f"printmate-{key}", "now", **self._help(key, "go")
        )

    # --- printkøen -------------------------------------------------------------------------

    def _free(self) -> dict[str, datetime]:
        """Hvornår hver printer er ledig."""
        free = {}
        for key, printer in self.book.printers.items():
            free[key] = self.now
            if run := printer["run"]:
                done = self._done_at(run)
                job = self.book.jobs.get(clean_name(run["name"])) or {}
                planned = datetime.fromisoformat(run["start"]) + timedelta(
                    seconds=job.get("seconds") or 3600
                )
                free[key] = max(self.now, done or planned)
        return free

    async def plan(self) -> None:
        """Giv alt i køen en printer, en rulle og den billigste tid. Det første kommer først."""
        if self._planning:
            self._again = True
            return
        self._planning, self._again = True, False
        try:
            book = self.book  # en backup kan skifte den ud imens
            free, used = self._free(), {}
            for printer in book.printers.values():
                for spool, grams in book.job_use(printer, (printer["run"] or {}).get("name")):
                    used[spool] = used.get(spool, 0) + grams
            for row in list(book.queue):
                if not row["told"] or row["printer"] not in free:  # printeren kan være slettet
                    printer, spool, why = book.pick(row, free, used)
                    at = free.get(printer)
                    if at and not why:
                        kwh = row["hours"] * book.watts(printer) / 1000
                        need = {"hours": max(row["hours"], 0.1), "kwh": max(kwh, 0.01)}
                        until = at + timedelta(hours=row["hours"]) + AHEAD
                        need.update(after=at, before=until)
                        if best := await mates.call(self.hass, "wattmate", "best", need):
                            at = best["start"]
                    row.update(
                        printer=printer, spool=spool, why=why, told=False,
                        at=at.isoformat() if at and not why else None,
                    )  # fmt: skip
                if row["at"]:
                    start = max(
                        datetime.fromisoformat(row["at"]), free.get(row["printer"], self.now)
                    )
                    free[row["printer"]] = start + timedelta(hours=row["hours"])
                    used[row["spool"]] = used.get(row["spool"], 0) + row["grams"]
        finally:
            self._planning = False
        if self._again:  # køen blev ændret imens
            await self.plan()

    async def _next(self) -> bool:
        """Sig til, når det er tid til det næste i køen."""
        told = False
        for row in list(self.book.queue):
            at = dt_util.parse_datetime(row["at"] or "")
            printer = self.book.printers.get(row["printer"])
            if row["told"] or at is None or printer is None or at > self.now or printer["run"]:
                continue
            if any(r["told"] and r["printer"] == row["printer"] for r in self.book.queue):
                continue  # det forrige er ikke startet endnu
            row["told"], told = self.now.isoformat(), True
            spool = self.book.spools.get(row["spool"])
            key = "with" if spool else "on"
            text = self.say(key, printer=printer["name"], spool=spool["name"] if spool else "")
            title = self.say("now", name=row["name"])
            await self._push(title, text, f"printmate-queue-{row['id']}", "now")
        return told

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
        if spool := self.book.spools.get(key):  # den kan være rettet eller slettet imens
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
    def _close(self) -> None:
        """Allerede planlagte kald må ikke genstarte overvågningen efter genindlæsning."""
        self._closed = True
        self._unwatch()

    @callback
    def watch(self) -> None:
        if self._closed:
            return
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
        if self._closed:
            return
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
            counter = counter and value is not None  # en tavs måler er ikke det samme som 0 W
        before = (printer["run"] or {}).get("state")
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
        begun = self.book.begun(key)
        if news is None:
            run = printer["run"]
            if run and run["state"] != before:
                if run["state"] == "printing":
                    run["asked"] = False
                elif run["state"] == "paused" and printer["tell"] and not run.get("asked"):
                    await self._stopped(key)
                await self.changed()
            elif begun:
                await self.changed()
            return
        if news != "start":
            await self._finished(key, news)
        if printer["run"]:
            printer["run"]["warned"] = False
        await self.changed()

    async def _minute(self, moment: datetime) -> None:
        if self._closed:
            return
        for key in list(self.book.printers):
            await self._look(key)
            printer = self.book.printers.get(key)
            # Filens navn kommer tit lidt efter starten, så der kigges igen
            if printer and (run := printer["run"]) and not run.get("warned"):
                if short := self.book.short(key):
                    run["warned"] = True
                    await self._warn(key, short)
        await self._budget()
        if self.now.minute == 7:
            await self.photos.tidy(self.book.photos())
        if ready := self.book.ready(self.now):
            await self.changed()
            for row in ready:
                title = self.say("now", name=row["name"] or self.say("print"))
                await self._push(title, self.say("cheap"), f"printmate-wait-{row['id']}", "now")
        if (local := self.now.astimezone(self.zone)).hour == 17 and local.minute == 0:
            await self.tell_damp()
            await self.tell_orders()
        if self.book.queue:
            fresh = self.now.minute % 15 == 0
            if fresh:
                await self.plan()
            if await self._next() or fresh:
                await self.changed()
        running = any(p["run"] for p in self.book.printers.values())
        if running and self.now.minute % 5 == 0:
            await self.changed()
        elif running:
            self.tell()

    async def _warn(self, key: str, short: list[tuple[str, float]]) -> None:
        printer = self.book.printers[key]
        if printer["tell"]:
            rows = [
                self.say("missing", spool=self.book.spools[s]["name"], grams=round(g))
                for s, g in short
            ]
            title = self.say("short", name=printer["name"])
            await self._push(
                title, "\n".join(rows), "printmate-short", "now", **self._help(key, "hold")
            )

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
            failed = row["outcome"] == "failed"
            extra = self._help(key)
            if failed:
                extra["actions"] = [
                    {"action": f"{WHY}{reason}:{row['id']}", "title": self.say(f"why_{reason}")}
                    for reason in ("loose", "spaghetti", "clog")
                ]
            level = "now" if failed else "normal"
            await self._push(title, text, f"printmate-{key}", level, **extra)
        if printer and self.book.settings["photos"] and self._photo(printer):
            # Kameraet kan være langsomt, og beskeden skal ikke vente på det
            work = self._snap(row["id"], printer["camera"])
            self.entry.async_create_background_task(self.hass, work, "printmate foto")
        await self.tell_low()
        await self.tell_parts()

    async def _snap(self, key: str, camera: str) -> None:
        """Gem et billede af det færdige print."""
        photo = await self.photos.take(camera)
        with suppress(BookError):  # printet er slettet imens
            if photo and not self.book.find_print(key).get("photo"):
                self.book.set_photo(key, photo)
                await self.changed()

    async def tell_low(self) -> None:
        # Kopier, for en rulle kan blive fjernet, mens en besked bliver sendt
        for key, spool in [(k, dict(self.book.spools[k])) for k in self.book.low()]:
            title = self.say("low", spool=spool["name"])
            text = self.say("left", grams=max(round(spool["left"]), 0))
            await self._push(title, text, f"printmate-spool-{key}")

    async def tell_parts(self) -> None:
        """Dyser og plader, der har kørt så længe, som de må."""
        rows = [(k, dict(self.book.parts[k])) for k in self.book.parts_due()]
        for key, part in [(k, p) for k, p in rows if p["printer"] in self.book.printers]:
            actions = [{"action": NEW + key, "title": self.say("part_did")}]
            title = self.say("part", part=part["name"])
            tag = f"printmate-part-{key}"
            await self._push(title, self.part_note(part), tag, actions=actions)

    async def tell_damp(self) -> None:
        """Én gang om dagen: filament, der har suget fugt."""
        if not self.book.settings["dry"]:
            return
        today = self.now.astimezone(self.zone).date()
        before = [s["opened"] for s in self.book.spools.values()]
        found = [(k, dict(self.book.spools[k])) for k in self.book.damp(today)]
        if found or before != [s["opened"] for s in self.book.spools.values()]:
            await self.changed()
        for key, spool in found:
            text = self.say("damp_own")
            if spool["material"] in DRY:
                _, heat, hours = DRY[spool["material"]]
                name = {"PA": "Nylon"}.get(spool["material"], spool["material"])
                text = self.say("damp_text", material=name, heat=heat, hours=hours)
            actions = [{"action": DRIED + key, "title": self.say("damp_did")}]
            title = self.say("damp", spool=spool["name"])
            await self._push(title, text, f"printmate-dry-{key}", actions=actions)

    async def tell_orders(self) -> None:
        """Sig til dagen før, når noget ikke er printet. Uden en telefon huskes intet."""
        has = self.hass.services.has_service
        if not any(has("notify", phone) for phone in self.book.settings["phones"]):
            return
        if not (found := self.book.orders_due(self.today)):
            return
        await self.changed()
        for key in found:
            order = self.book.orders.get(key)
            if order is None:  # slettet, mens vi sendte
                continue
            title = self.say("order_soon", order=self.order_name(order))
            day = f"{date.fromisoformat(order['due']):%d.%m.}"
            await self._push(title, self.say("order_text", day=day), f"printmate-order-{key}")

    async def _scanned(self, event: Event) -> None:
        """Et mærke på en rulle blev scannet: vis rullen på den telefon, der gjorde det."""
        tag = str(event.data.get("tag_id") or "")
        key = tag.removeprefix(TAG)
        if not tag.startswith(TAG) or (spool := self.book.spools.get(key)) is None:
            return
        device = dr.async_get(self.hass).async_get(str(event.data.get("device_id") or ""))
        for entry_id in device.config_entries if device else ():
            entry = self.hass.config_entries.async_get_entry(entry_id)
            if entry is None or entry.domain != "mobile_app":
                continue
            phone = f"mobile_app_{slugify(entry.data.get('device_name') or '')}"
            url = f"/{PANEL_URL}?spool={key}"
            if str(entry.data.get("os_name") or "").casefold() == "android":
                # Android kan åbne siden med det samme. En iPhone skal have en besked at trykke på
                row = {"message": "command_webview", "data": {"command": url}}
            else:
                actions = [{"action": "URI", "title": self.say("open"), "uri": url}]
                data: dict[str, Any] = {"tag": f"printmate-scan-{key}", "actions": actions}
                data |= {"url": url, "clickAction": url}
                text = self.say("left", grams=max(round(spool["left"]), 0))
                row = {
                    "title": spool["name"],
                    "message": text,
                    "data": data,
                }
            if self.hass.services.has_service("notify", phone):
                try:
                    await post.send(self.hass, phone, row, "now")
                except HomeAssistantError as err:
                    _LOGGER.warning("Beskeden til %s kunne ikke sendes: %s", phone, err)
            return

    async def dried(self, key: str) -> None:
        self.book.dried(key, self.now.astimezone(self.zone).date())
        await self.changed()

    # --- find printere ---------------------------------------------------------------------

    def find(self) -> list[dict[str, Any]]:
        """Alle enheder i Home Assistant, der ligner en 3D-printer, med deres sensorer."""
        entities, devices = er.async_get(self.hass), dr.async_get(self.hass)
        by_device: dict[str, list[dict[str, Any]]] = {}
        for e in entities.entities.values():
            wanted = e.domain in ("sensor", "button", "camera", "image")
            if e.device_id and wanted and not e.disabled_by:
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
            device = devices.async_get(device_id)
            sensors = {**printers.find(rows), **printers.helpers(rows)}
            if device and printers.is_printer(rows, sensors):
                name = device.name_by_user or device.name or ""
                found.append({"device": device_id, "name": name, **sensors})
        return sorted(found, key=lambda r: r["name"].casefold())

    @callback
    def fill(self) -> None:
        """Printere fra før kamera og knapper: find dem selv, så ingen skal vælge dem."""
        new = [p for p in self.book.printers.values() if any(p[k] is None for k in HELPERS)]
        if not new:
            return
        found = {p["device"]: p for p in self.find()}
        for printer in new:
            for name in HELPERS:
                if printer[name] is None:
                    printer[name] = found.get(printer["device"], {}).get(name, "")

    # --- backup ----------------------------------------------------------------------------

    async def save_backup(self) -> Path:
        """Til den samlede backup af alle Mate-apps."""
        files = {p: self.photos.path(p) for p in self.book.photos()}
        return await copies.save(self.hass, DOMAIN, BACKUP, self.book.dump(), files)

    async def _open_backup(self, path: Path) -> Book:
        data = await copies.load(self.hass, path, DOMAIN, BACKUP)
        try:
            return Book.restore(data)
        except BookError as err:
            raise copies.CopyError(str(err)) from err

    async def look_backup(self, path: Path) -> str:
        book = await self._open_backup(path)
        return self.say("backup", spools=len(book.spools), prints=len(book.prints))

    async def use_backup(self, path: Path) -> bool:
        self.seen = await self._open_backup(path)
        if path.suffix == ".zip":
            wanted = {p: self.photos.path(p) for p in self.seen.photos()}
            good = photos.picture_type
            await copies.unpack(self.hass, path, wanted, photos.MAX_PHOTO, good)
        await self.use_import(True)
        return True

    async def use_import(self, replace: bool) -> None:
        """Hent den backup, der lige er set."""
        if self.seen is None:
            raise BookError("gone")
        here = await self.photos.here(self.seen.photos())
        for row in self.seen.prints:  # et billede, der mangler, skal ikke stå der
            if row.get("photo") not in here:
                row.pop("photo", None)
        if replace:
            self.seen.go_on(self.book)
            self.book = self.seen
        else:
            self.book.add_missing(self.seen)
        self.seen = None
        await self.plan()
        await self.changed()

    # --- beskeder --------------------------------------------------------------------------

    async def _budget(self) -> None:
        """Uden en telefon huskes intet, så den første telefon får det at vide."""
        has = self.hass.services.has_service
        if not any(has("notify", phone) for phone in self.book.settings["phones"]):
            return
        if found := self.book.over_budget(self.now, self.zone):
            what, spent = found
            limit = self.money(self.book.settings["budget"])
            text = self.say("budget_text", cost=self.money(spent), limit=limit)
            await self.changed()
            await self._push(self.say(f"budget_{what}"), text, "printmate-budget")

    async def test(self) -> int:
        return await self._push("PrintMate", "🖨️ ✓", "printmate-test", "now")

    async def _push(
        self, title: str, message: str, tag: str, level: str = "normal",
        actions: list[dict[str, str]] | None = None, image: str = "",
    ) -> int:  # fmt: skip
        """Send til de valgte telefoner. Svarer med, hvor mange der fik den."""
        data: dict[str, Any] = {"tag": tag, "url": "/printmate", "clickAction": "/printmate"}
        if actions:
            data["actions"] = actions
        if image:
            data["image"] = image
        sent = 0
        for phone in self.book.settings["phones"]:
            if self._closed:
                break
            if not self.hass.services.has_service("notify", phone):
                continue
            try:
                await post.send(
                    self.hass, phone, {"title": title, "message": message, "data": data}, level
                )
                sent += 1
            except HomeAssistantError as err:
                _LOGGER.warning("Beskeden til %s kunne ikke sendes: %s", phone, err)
        return sent
