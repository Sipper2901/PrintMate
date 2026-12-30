"""Dyser, plader og fortjenesten på en bestilling."""

import json
from datetime import UTC, date, datetime, timedelta

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.printmate.book import Book, BookError
from custom_components.printmate.const import DOMAIN

NOW = datetime(2026, 12, 30, 12, tzinfo=UTC)
DAY = date(2026, 12, 30)


def run(book, printer, hours=2, end=NOW, **more):
    start = end - timedelta(hours=hours)
    row = {"printer": printer, "name": "Vase", "start": start.isoformat(), "end": end.isoformat()}
    return book.add_print({**row, **more})


@pytest.fixture
def book():
    out = Book()
    out.set_settings({"kwh": 0})
    out.one = out.save_printer({"name": "A"})
    out.two = out.save_printer({"name": "B"})
    return out


def test_timerne_taeller_kun_det_der_sidder_i(book) -> None:
    row = {"printer": book.one, "kind": "nozzle", "name": "0,4", "limit": "4", "on": True}
    old = book.save_part(row, NOW - timedelta(days=1))
    run(book, book.one)
    run(book, book.two)
    run(book, book.one, end=NOW - timedelta(days=2))  # fra før den blev sat i
    assert book.parts[old]["hours"] == 2 and not book.parts_due()
    new = book.save_part({**row, "name": "0,6", "swap": True}, NOW)
    plate = book.save_part({**row, "kind": "plate", "swap": True}, NOW)
    assert [book.parts[k]["on"] for k in (old, new, plate)] == [False, True, True]
    book.save_part({**row, "id": old, "hours": None}, NOW)  # to hoveder: begge sidder i
    last = run(book, book.one)
    assert [book.parts[k]["hours"] for k in (old, new, plate)] == [4, 2, 2]
    assert book.parts_due() == [old] and not book.parts_due()
    book.save_part({**row, "id": old, "name": "Messing", "hours": None}, NOW)
    assert not book.parts_due()  # at rette navnet er ikke nyt
    book.remove_print(last["id"], True)
    assert book.parts[old]["hours"] == 2
    book.fresh_part(old, NOW)
    assert book.parts[old]["hours"] == 0
    book.remove_printer(book.one)
    assert not book.parts


def test_forkerte_dele(book) -> None:
    good = {"printer": book.one, "kind": "nozzle", "name": "0,4"}
    for bad in ({"name": ""}, {"printer": "x"}, {"kind": "x"}, {"hours": -1}, {"id": "x"}):
        with pytest.raises(BookError):
            book.save_part({**good, **bad}, NOW)
    assert not book.parts


def test_fortjeneste_og_backup(book) -> None:
    roll = book.save_spool({"name": "Rød", "price": 200, "net": 1000})
    key = book.save_order({"name": "Vase", "price": 100}, DAY)
    use = {"use": [{"spool": roll, "grams": 100}], "order": key}
    first = run(book, book.one, **use)
    run(book, book.one, outcome="failed", **use)  # et mislykket print koster også
    assert run(book, book.one, order="væk")["order"] == ""
    book.order_paid(key, True, DAY)
    seen = book.show_orders(DAY)
    assert (seen["orders"][0]["runs"], seen["orders"][0]["cost"], seen["profit"]) == (2, 40, 60)
    book.save_part({"printer": book.one, "kind": "plate", "name": "PEI", "limit": 9}, NOW)
    again = Book.restore(json.loads(json.dumps(book.dump())))
    assert again.parts == book.parts and again.prints == book.prints
    fix = {"id": first["id"], "use": first["use"], "order": ""}
    book.fix_print(fix)
    assert book.show_orders(DAY)["profit"] == 80
    book.remove_order(key)
    book.fix_print({**fix, "order": key})
    assert book.find_print(first["id"])["order"] == ""
    empty = Book()
    empty.add_missing(again)
    assert empty.parts == again.parts and empty.show_orders(DAY)["profit"] == 60


def test_koeen_giver_bestillingen_videre(book) -> None:
    key = book.save_order({"name": "Vase", "price": 100}, DAY)
    book.printers[book.one]["status"] = "sensor.a"
    book.enqueue({"name": "Vase", "grams": 10, "hours": 1, "order": key})
    book.follow(book.one, {"state": "printing", "name": "Vase.gcode"}, NOW)
    assert book.begun(book.one)
    row = book.follow(book.one, {"state": "done"}, NOW + timedelta(hours=1))
    assert row["order"] == key


async def test_besked_og_knap(hass, hass_storage, hass_ws_client) -> None:
    row = MockConfigEntry(domain=DOMAIN, title="PrintMate")
    row.add_to_hass(hass)
    assert await hass.config_entries.async_setup(row.entry_id)
    mate, sent = row.runtime_data, async_mock_service(hass, "notify", "mobile_app_a")
    mate.book.set_settings({"phones": ["mobile_app_a"]})
    printer = mate.book.save_printer({"name": "A"})
    client = await hass_ws_client()
    part = {"printer": printer, "kind": "nozzle", "name": "0,4 mm", "hours": 5, "limit": 5}
    await client.send_json_auto_id(
        {"type": "printmate/do", "action": "part", "data": {"part": {**part, "on": True}}}
    )
    key = (await client.receive_json())["result"]["id"]
    await hass.async_block_till_done()
    assert "0,4 mm" in sent[0].data["title"]
    assert [r["icon"] for r in mate.for_today()] == ["🔩"]
    action = sent[0].data["data"]["actions"][0]["action"]
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done()
    assert mate.book.parts[key]["hours"] == 0 and not mate.for_today()
    await client.send_json_auto_id(
        {"type": "printmate/do", "action": "remove_part", "data": {"id": key}}
    )
    undo = (await client.receive_json())["result"]["undo"]
    assert not mate.book.parts and await mate.undo(undo) and key in mate.book.parts
