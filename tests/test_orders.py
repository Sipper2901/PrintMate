"""Bestillinger og mærker på rullerne."""

import json
from datetime import date, timedelta

import pytest
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.printmate import orders
from custom_components.printmate.book import Book, BookError
from custom_components.printmate.const import DOMAIN

DAY = date(2026, 12, 28)
VASE = {"name": "Vase", "who": "Naboen", "count": 2, "price": "75,50", "due": "2026-12-29"}


@pytest.fixture
async def entry(hass, hass_storage, freezer):
    freezer.move_to("2026-12-28T15:59:30+00:00")
    await hass.config.async_set_time_zone("Europe/Copenhagen")
    row = MockConfigEntry(domain=DOMAIN, title="PrintMate")
    row.add_to_hass(hass)
    assert await hass.config_entries.async_setup(row.entry_id)
    await hass.async_block_till_done()
    return row


def test_fra_ny_til_betalt() -> None:
    book = Book()
    key = book.save_order(VASE, DAY)
    seen = book.show_orders(DAY)
    assert seen["owed"] == 75.5 and seen["earned"] == 0 and seen["orders"][0]["count"] == 2
    book.order_state(key, "delivered")
    assert not book.show_orders(DAY)["orders"][0]["done"]  # der mangler penge
    book.order_paid(key, True, DAY)
    book.order_paid(key, True, DAY + timedelta(days=9))  # dagen bliver stående
    seen = book.show_orders(DAY)
    assert seen["orders"][0]["paid"] == "2026-12-28" and seen["orders"][0]["done"]
    assert (seen["owed"], seen["earned"]) == (0, 75.5)
    assert book.show_orders(date(2027, 1, 1))["earned"] == 0
    book.save_order({**VASE, "id": key, "name": "Skål"}, DAY)  # at rette rører ikke betalingen
    assert book.orders[key]["paid"] and book.orders[key]["state"] == "delivered"
    free = book.save_order({"name": "Gave"}, DAY)
    book.order_state(free, "delivered")
    assert all(o["done"] for o in book.show_orders(DAY)["orders"])


def test_kun_det_rigtige_bliver_gemt(monkeypatch) -> None:
    book = Book()
    key = book.save_order(VASE, DAY)
    for bad in ({"name": " "}, {"price": -1}, {"count": 0}, {"due": "i morgen"}, {"id": "nej"}):
        with pytest.raises(BookError):
            book.save_order({**VASE, **bad}, DAY)
    with pytest.raises(BookError, match="invalid"):
        book.order_state(key, "væk")
    monkeypatch.setattr(orders, "MAX_ORDERS", 1)
    with pytest.raises(BookError, match="full"):
        book.save_order(VASE, DAY)
    other = Book()
    other.save_order(VASE, DAY)
    other.save_spool({"name": "Rød", "price": 100, "net": 1000})
    with pytest.raises(BookError, match="full"):
        book.add_missing(other)
    assert len(book.orders) == 1 and not book.spools  # enten alt eller intet
    book.order_state(key, "delivered")
    book.order_paid(key, True, DAY)
    with pytest.raises(BookError, match="number"):
        book.save_order({**VASE, "count": 0}, DAY)
    assert key in book.orders  # en fejl må ikke smide den gamle ud
    new = book.save_order(VASE, DAY)
    assert list(book.orders) == [new] and new != key


def test_backup() -> None:
    book = Book()
    key = book.save_order(VASE, DAY)
    book.order_paid(key, True, DAY)
    assert book.orders_due(DAY) == [key]
    again = Book.restore(json.loads(json.dumps(book.dump())))
    assert again.orders == book.orders and again.orders_due(DAY) == []
    old = book.dump()
    del old["orders"]
    assert Book.restore(old).orders == {}
    empty = Book()
    empty.add_missing(again)
    empty.add_missing(again)
    assert empty.orders == book.orders
    for bad in ({"state": "x"}, {"made": None}, {"price": -4}, {"paid": "x"}):
        with pytest.raises(BookError):
            Book.restore({**book.dump(), "orders": {key: {**book.orders[key], **bad}}})
    for rows in ([1], {"x": book.orders[key]}, {key: None}):
        with pytest.raises(BookError):
            Book.restore({**book.dump(), "orders": rows})


def test_en_ny_frist_bliver_sagt_igen() -> None:
    book = Book()
    key = book.save_order({**VASE, "due": "2026-12-30"}, DAY)
    assert book.orders_due(DAY) == []
    assert book.orders_due(DAY + timedelta(days=1)) == [key]
    book.save_order({**VASE, "id": key, "due": "2026-12-30", "note": "blå"}, DAY)
    assert book.orders_due(DAY + timedelta(days=1)) == []
    book.save_order({**VASE, "id": key}, DAY)
    assert book.orders_due(DAY) == [key]
    book.save_order({**VASE, "id": key, "due": "2026-12-28"}, DAY)
    book.order_state(key, "printed")
    assert book.orders_due(DAY) == []


async def test_besked_soegning_og_fortryd(hass, entry, hass_ws_client, freezer) -> None:
    mate = entry.runtime_data
    client = await hass_ws_client(hass)

    async def do(action, **data):
        await client.send_json_auto_id({"type": "printmate/do", "action": action, "data": data})
        while (answer := await client.receive_json())["type"] == "event":
            pass
        assert answer["success"], answer
        return answer["result"]

    key = (await do("order", order=VASE))["id"]
    await do("order", order={"name": "Senere", "due": "2027-02-01"})
    await mate.tell_orders()  # ingen telefon endnu, så den bliver ikke husket som sagt
    calls = async_mock_service(hass, "notify", "mobile_app_a")
    mate.book.settings["phones"] = ["mobile_app_a"]
    await mate.tell_orders()
    await mate.tell_orders()
    await hass.async_block_till_done()
    [call] = calls
    assert (
        call.data["title"] == "Due soon: 2 × Vase for Naboen" and "29.12." in call.data["message"]
    )
    assert "2 × Vase for Naboen" in [r["text"] for r in mate.search()]
    assert [r["day"] for r in mate.week()] == ["2026-12-29"]
    assert not mate.for_today()
    freezer.move_to("2026-12-30T12:00:00+00:00")
    assert mate.for_today()[0]["level"] == "now"
    await do("order_paid", id=key, paid=True)
    gone = await do("remove_order", id=key)
    assert key not in mate.book.orders
    assert await mate.undo(gone["undo"]) and mate.book.orders[key]["paid"]
    await do("order_state", id=key, state="delivered")
    assert not mate.for_today() and mate.public()["owed"] == 0


@pytest.mark.parametrize("system", ["Android", "iOS"])
async def test_et_maerke_viser_rullen(hass, entry, system) -> None:
    mate = entry.runtime_data
    key = mate.book.save_spool({"name": "Rød PLA", "price": 100, "net": 1000, "left": 420})
    calls = async_mock_service(hass, "notify", "mobile_app_min_telefon")
    phone = MockConfigEntry(
        domain="mobile_app", data={"device_name": "Min telefon", "os_name": system}
    )
    phone.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=phone.entry_id, identifiers={("mobile_app", "1")}
    )
    for tag, who in (
        (f"fixmate-{key}", device.id), ("printmate-nej", device.id), (key, device.id),
        (f"printmate-{key}", "ukendt"), (f"printmate-{key}", device.id),
    ):  # fmt: skip
        hass.bus.async_fire("tag_scanned", {"tag_id": tag, "device_id": who})
        await hass.async_block_till_done()
    [call] = calls
    url = f"/printmate?spool={key}"
    if system == "Android":
        assert call.data["message"] == "command_webview" and call.data["data"]["command"] == url
    else:
        assert call.data["title"] == "Rød PLA" and "420" in call.data["message"]
        assert call.data["data"]["url"] == url
