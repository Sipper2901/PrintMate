"""Mange tilfældige ændringer, sletninger og fortrydelser. Bogen skal altid kunne læses igen."""

import random
from datetime import UTC, date, datetime, timedelta

import pytest

from custom_components.printmate.book import Book, BookError
from custom_components.printmate.orders import STATES
from custom_components.printmate.parts import KINDS
from custom_components.printmate.undo import Undo

DAY = date(2026, 5, 1)
NOW = datetime(2026, 5, 1, 12, tzinfo=UTC)


def test_en_rulle_sidder_kun_et_sted_efter_fortryd() -> None:
    book = Book()
    red, blue = (book.save_spool({"name": n, "price": 100, "net": 1000}) for n in ("Rød", "Blå"))
    old = book.save_printer({"name": "A", "slots": [red, blue]})
    new = book.save_printer({"name": "B", "slots": [red]})
    book.let_go({new})  # A var slettet, og imens kom den røde i B
    assert book.printers[old]["slots"] == ["", blue] and book.printers[new]["slots"] == [red]
    del book.spools[blue]
    assert Book.restore(book.dump()).printers[old]["slots"] == ["", ""]


@pytest.mark.parametrize("seed", range(6))
async def test_bogen_kan_altid_laeses_igen(seed) -> None:
    luck, book, keys = random.Random(seed), Book(), []
    names = ("spools", "printers", "prints", "jobs", "queue", "orders", "parts")
    regrets = Undo(lambda: book, names)

    def one() -> None:
        spool, printer = luck.choice([*book.spools, ""]), luck.choice([*book.printers, ""])
        match luck.randrange(13):
            case 0 | 1:
                book.save_spool({"name": "Rød", "price": 100, "net": 1000})
            case 2:
                book.save_printer({"name": "A", "slots": ["", ""]})
            case 3 | 4:
                book.load(printer, luck.randrange(2), spool)
            case 5:
                book.remove_spool(spool)
            case 6:
                book.remove_printer(printer)
            case 7:
                book.enqueue({"name": "x", "grams": luck.randint(1, 99), "hours": 2})
            case 8:
                key = luck.choice([*book.orders, ""])
                price, due = luck.choice(["", 0, "12,5"]), luck.choice(["", "2026-05-02"])
                key = book.save_order({"id": key, "name": "Vase", "price": price, "due": due}, DAY)
                book.order_state(key, luck.choice(STATES))
                book.order_paid(key, luck.random() < 0.5, DAY)
            case 9:
                book.remove_order(luck.choice([*book.orders, ""]))
            case 10:
                part = {"id": luck.choice([*book.parts, ""]), "name": "0,4", "printer": printer}
                more = {"kind": luck.choice(KINDS), "limit": luck.choice(["", 5, 0])}
                flags = {"on": luck.random() < 0.7, "swap": luck.random() < 0.5}
                book.save_part({**part, **more, **flags}, NOW)
            case 11:
                book.remove_part(luck.choice([*book.parts, ""]))
            case 12:
                end = NOW + timedelta(hours=luck.randrange(-5, 5))
                times = {"start": (end - timedelta(hours=2)).isoformat(), "end": end.isoformat()}
                order = luck.choice([*book.orders, "", "væk"])
                row = book.add_print({**times, "printer": printer, "order": order, "use": []})
                if luck.random() < 0.5:
                    book.remove_print(row["id"], luck.random() < 0.7)

    async def work() -> None:
        one()

    for _ in range(400):
        try:
            answer = await regrets.run(work())
        except (BookError, KeyError):
            continue
        keys = [*keys[-4:], answer["undo"]] if answer else keys
        before = set(book.printers)
        if keys and luck.random() < 0.4 and regrets.use(luck.choice(keys)):
            book.let_go(before)
        seated = [s for p in book.printers.values() for s in p["slots"] if s]
        assert len(seated) == len(set(seated)) and set(seated) <= set(book.spools)
        again = Book.restore(book.dump())
        assert again.spools == book.spools and again.printers == book.printers
        assert again.parts == book.parts and again.prints == book.prints
        assert all(p["printer"] in book.printers for p in book.parts.values())
        assert again.orders == book.orders and book.show_orders(DAY)["owed"] >= 0
