"""Tilfældige handlinger. Uanset rækkefølgen skal backuppen kunne læses igen."""

from __future__ import annotations

import json
import random
from datetime import UTC, datetime, timedelta

import pytest

from custom_components.printmate.book import DENSITY, REASONS, SETTINGS, Book, BookError

START = datetime(2026, 12, 30, tzinfo=UTC)
FILES = ("Båd.gcode", "vase.3mf", "", "x" * 199 + " y")


def _spool(rnd: random.Random) -> dict:
    return {
        "name": rnd.choice(["Sort", "", "x" * 79 + " y"]), "material": rnd.choice([*DENSITY, "?"]),
        "color": rnd.choice(["#FF0000", "rød"]), "net": rnd.choice(["", 1, 750.55]),
        "left": rnd.choice(["", 0, 12.34567, 99_999]), "price": rnd.choice(["", 1e6, "199,95"]),
        "low": rnd.choice(["", 0, 50]), "opened": rnd.choice([None, "2026-01-31"]),
        "dry": rnd.choice([None, 0, 7.5]),
    }  # fmt: skip


def _printer(rnd: random.Random, book: Book) -> dict:
    kind = rnd.choice(["status", "progress", "meter"])
    return {
        "name": "Prusa", kind: "sensor.x", "watts": rnd.choice(["", 60.5]), "pause": 1.5,
        "average": rnd.choice(["", 120, 5000]), "wear": rnd.choice(["", 0.333333, 10_000]),
        "slots": rnd.choices(["", *book.spools], k=rnd.randint(1, 4)),
    }  # fmt: skip


def _step(rnd: random.Random, book: Book, now: datetime) -> None:
    spool, key = (rnd.choice([*rows, "findes_ikke"]) for rows in (book.spools, book.printers))
    row = rnd.choice([p["id"] for p in book.prints] or ["findes_ikke"])
    use = [{"spool": rnd.choice(["", spool]), "grams": rnd.choice([0, 5.555, 100_000])}]
    what = rnd.randint(0, 17)
    if what <= 1:
        book.save_spool({**_spool(rnd), "id": rnd.choice(["", spool])})
    elif what == 2:
        book.save_printer({**_printer(rnd, book), "id": rnd.choice(["", key])})
    elif what == 3:
        rnd.choice([book.remove_spool, book.remove_printer])(rnd.choice([spool, key]))
    elif what == 4:
        book.load(key, rnd.randint(0, 3), rnd.choice(["", spool]))
    elif what == 5:
        grams = [rnd.choice([0, 33.3333, 100_000]) for _ in range(rnd.randint(1, 4))]
        book.save_job({"name": rnd.choice(FILES), "grams": grams, "seconds": 1.5, "slots": [2, 1]})
    elif what == 6:
        begun = now - timedelta(hours=rnd.choice([0, 3.3, 1400]))
        raw = {"start": begun.isoformat(), "end": now.isoformat(), "printer": key, "use": use}
        book.add_print(
            {**raw, "name": rnd.choice(FILES), "outcome": rnd.choice(["done", "failed"])}
        )
    elif what == 7:
        outcome, reason = rnd.choice(["done", "failed"]), rnd.choice([*REASONS, "?"])
        book.fix_print({"id": row, "use": use, "outcome": outcome, "reason": reason})
    elif what == 8:
        book.remove_print(row, rnd.random() < 0.5)
    elif what == 9:
        book.wait("Båd", now + timedelta(hours=5), now)
        book.ready(now)
    elif what == 10:
        name = rnd.choice(FILES)
        book.enqueue({"name": name, "grams": rnd.choice(["", 0.04]), "hours": rnd.choice(["", 1])})
    elif what == 11:
        book.set_settings({"kwh": rnd.choice(["", 100]), "vat": "12,5", "phones": ["mobile_app_a"]})
        book.damp(now.date())
        book.low()
        book.to_buy()
    elif what == 12:
        book.set_photo(row, rnd.choice(["", "0123456789abcdef" * 2]))
    else:
        for one in book.printers:
            watts = book.measure(one, rnd.choice([None, 0, 300, 19_999, 4e6]), what == 13, now)
            usage = {"rows": {rnd.choice(["0", "3", "x"]): 9e5}, "length": rnd.random() < 0.5}
            seen = {
                "state": rnd.choice(["printing", "paused", "idle", "done", "failed", None]),
                "progress": rnd.choice([None, 0, 50.5, 100]), "watts": watts,
                "name": rnd.choice(FILES), "usage": rnd.choice([None, usage]),
            }  # fmt: skip
            book.follow(one, seen, now)
            book.begun(one)


def _kept(book: Book) -> dict:
    """Det, en backup skal have med. Et print, der er i gang, kommer ikke med."""
    data = json.loads(json.dumps(book.dump()))
    for printer in data["printers"].values():
        del printer["run"], printer["last"]
    for spool in data["spools"].values():
        del spool["shopped"]
    for row in data["queue"]:  # bliver regnet ud igen
        for name in ("printer", "spool", "at", "why", "told"):
            del row[name]
    return data


@pytest.mark.parametrize("seed", range(40))
def test_backuppen_kan_altid_laeses(seed: int) -> None:
    rnd, book, now = random.Random(seed), Book(), START
    for n in range(250):
        now += timedelta(minutes=rnd.choice([1, 4, 40, 9000]))
        try:
            _step(rnd, book, now)
        except BookError:
            continue
        if n % 5 == 0:
            copy = Book.restore(json.loads(json.dumps(book.dump())))
            assert _kept(copy) == _kept(book)
            assert set(copy.settings) == set(SETTINGS)
            json.dumps(book.public(now, UTC))
            for spool in book.spools:
                assert sum(p["slots"].count(spool) for p in book.printers.values()) <= 99
