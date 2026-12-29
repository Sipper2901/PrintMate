"""Printkøen, kameraet, pauseknappen, kom i gang og stemmen."""

from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service
from test_integration import ask, entry  # noqa: F401

from custom_components.printmate import mates, printers
from custom_components.printmate.book import Book, BookError


def spool(**more):
    return {"name": "Sort", "material": "PLA", "net": 1000, "left": 500, **more}


def test_rullen_der_passer_bedst() -> None:
    book = Book()
    key = book.save_printer({"name": "P1S", "slots": ["", ""]})
    full = book.save_spool(spool(name="Hel", left=1000))
    rest = book.save_spool(spool(name="Rest", left=80))
    book.save_spool(spool(name="Andet", material="PETG", left=60))
    row = {"material": "PLA", "grams": 60, "color": "", "many": False}
    free = {key: 1}
    assert book.pick(row, free, {}) == (key, rest, "")  # resten rækker, så den bliver brugt
    assert book.pick(row, free, {rest: 30}) == (key, full, "")  # resten er lovet væk
    book.load(key, 0, full)
    assert book.pick(row, free, {}) == (key, full, "")  # den, der sidder i, er nemmest
    assert book.pick({**row, "grams": 5000}, free, {}) == (key, "", "spool")
    assert book.pick(row, {}, {}) == ("", "", "printer")


def test_koe_bliver_tjekket() -> None:
    book = Book()
    with pytest.raises(BookError, match="grams"):
        book.enqueue({"name": "Vase"})
    with pytest.raises(BookError, match="hours"):
        book.enqueue({"name": "Vase", "grams": 10})
    book.save_job({"name": "Vase.3mf", "grams": [10, 0, 5], "seconds": 7200})
    first = book.enqueue({"name": "vase.gcode"})  # filen er kendt, så tallene er der
    assert book.queue[0]["grams"] == 15 and book.queue[0]["hours"] == 2 and book.queue[0]["many"]
    second = book.enqueue({"name": "Krog", "grams": "4,5", "hours": 1, "color": "#FF0000"})
    book.first(second)
    assert [r["id"] for r in book.queue] == [second, first]
    assert Book(book.dump()).queue == book.queue
    book.unqueue(second)
    with pytest.raises(BookError, match="gone"):
        book.unqueue(second)


async def test_koe_fra_start_til_slut(hass, entry, hass_ws_client, freezer) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    sent = async_mock_service(hass, "notify", "mobile_app_a")
    mate.book.set_settings({"phones": ["mobile_app_a"]})
    printer = {"name": "P1S", "status": "sensor.p", "file": "sensor.f", "tell": True}
    key = mate.book.save_printer(printer)
    mate.book.save_spool(spool())
    cheap = mate.now + timedelta(hours=3)
    mates.join(
        hass, "wattmate", "WattMate", "/wattmate",
        best=lambda need: {"start": max(cheap, need["after"]), "cost": 1, "now": 2},
    )  # fmt: skip
    for name in ("Vase", "Krog", "Skål"):
        data = {"print": {"name": name, "grams": 200, "hours": 2}}
        assert (await ask(ws, "enqueue", data))["success"]
    vase, hook, bowl = mate.book.queue
    assert vase["at"] == cheap.isoformat() and vase["printer"] == key
    assert hook["at"] == (cheap + timedelta(hours=2)).isoformat()  # én ad gangen
    assert bowl["why"] == "spool" and bowl["at"] is None  # rullen er brugt af de to andre

    freezer.move_to(cheap)
    await mate._minute(mate.now)
    await mate._minute(mate.now)
    assert len(sent) == 1 and "Vase" in sent[0].data["title"] and "Sort" in sent[0].data["message"]
    hass.states.async_set("sensor.p", "printing")
    await hass.async_block_till_done()
    assert len(mate.book.queue) == 3  # navnet er ikke kommet endnu
    hass.states.async_set("sensor.f", "vase.3mf")
    await mate._minute(mate.now)
    assert [r["name"] for r in mate.book.queue] == ["Krog", "Skål"]


async def test_kamera_og_pause(hass, entry, hass_ws_client) -> None:  # noqa: F811
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    sent = async_mock_service(hass, "notify", "mobile_app_a")
    pressed = async_mock_service(hass, "button", "press")
    mate.book.set_settings({"phones": ["mobile_app_a"]})
    for entity in ("camera.p", "button.hold", "button.go"):
        hass.states.async_set(entity, "ok")
    buttons = {"camera": "camera.p", "hold": "button.hold", "resume": "button.go"}
    key = mate.book.save_printer({"name": "P1S", "status": "sensor.p", "tell": True, **buttons})
    mate.watch()
    hass.states.async_set("sensor.p", "printing")
    await hass.async_block_till_done()
    hass.states.async_set("sensor.p", "paused")
    await hass.async_block_till_done()
    (row,) = sent
    assert row.data["data"]["image"] == "/api/camera_proxy/camera.p"
    (button,) = row.data["data"]["actions"]
    hass.bus.async_fire("mobile_app_notification_action", {"action": button["action"]})
    await hass.async_block_till_done()
    assert pressed[-1].data["entity_id"] == "button.go"
    hass.states.async_set("sensor.p", "printing")
    await hass.async_block_till_done()
    assert (await ask(ws, "steer", {"id": key, "what": "hold"}))["success"]
    hass.states.async_set("sensor.p", "paused")
    await hass.async_block_till_done()
    assert len(sent) == 1 and pressed[-1].data["entity_id"] == "button.hold"  # vi ved det godt
    hass.states.async_remove("button.go")
    assert (await ask(ws, "steer", {"id": key, "what": "go"}))["error"]["code"] == "button"
    hass.states.async_set("sensor.p", "failed")
    await hass.async_block_till_done()
    assert "image" in sent[-1].data["data"]
    hass.bus.async_fire("mobile_app_notification_action", {"action": button["action"]})
    await hass.async_block_till_done()
    assert len(pressed) == 2  # en gammel besked styrer ikke noget


async def test_kom_i_gang(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    other = MockConfigEntry(domain="bambu_lab")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("bambu_lab", "1")}, name="X1"
    )
    for domain, key, options in (
        ("sensor", "print_status", {"options": ["running", "idle"]}),
        ("camera", "camera", None),
        ("button", "resume", None),
        ("button", "pause", None),
    ):
        er.async_get(hass).async_get_or_create(
            domain, "bambu_lab", key, device_id=device.id, translation_key=key, capabilities=options
        )
    (row,) = mate.setup()
    assert not row["done"] and "X1" in row["text"]
    await mate.use_setup([row["id"], "findes ikke"])
    (printer,) = mate.book.printers.values()
    assert printer["tell"] and printer["camera"].startswith("camera.")
    assert (printer["resume"], printer["hold"]) == ("button.x1", "button.x1_2")
    assert mate.setup()[0]["done"]
    # En printer fra før kameraet får det selv
    old = {k: v for k, v in printer.items() if k not in ("camera", "hold", "resume")}
    mate.book = Book({"printers": {"0" * 12: old}})
    mate.fill()
    assert mate.book.printers["0" * 12]["camera"] == printer["camera"]


def test_hjaelpere() -> None:
    rows = [{"id": "button.x_unpause"}, {"id": "image.x_cover"}, {"id": "button.x_pause_job"}]
    assert printers.helpers(rows) == {"resume": "button.x_unpause", "hold": "button.x_pause_job"}


async def test_stemmen_vaelger_den_rigtige_printer(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    pressed = async_mock_service(hass, "button", "press")
    for n in ("a", "b"):
        hass.states.async_set(f"button.hold_{n}", "ok")
        hass.states.async_set(f"button.go_{n}", "ok")
        buttons = {"hold": f"button.hold_{n}", "resume": f"button.go_{n}"}
        mate.book.save_printer({"name": n.upper(), "status": f"sensor.{n}", **buttons})
    mate.watch()
    for n in ("a", "b"):
        hass.states.async_set(f"sensor.{n}", "printing")
    await hass.async_block_till_done()
    hass.states.async_set("sensor.b", "paused")
    await hass.async_block_till_done()
    await mate.spoken("go", {})
    assert pressed[-1].data["entity_id"] == "button.go_b"
    await mate.spoken("hold", {})
    assert pressed[-1].data["entity_id"] == "button.hold_a"


async def test_stemmen(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    hass.config.language = "da"
    assert await mate.spoken("status", {}) == "Der bliver ikke printet lige nu."
    assert "ingen ruller" in await mate.spoken("left", {})
    mate.book.save_spool(spool())
    assert await mate.spoken("left", {"spool": "pla"}) == "Sort har 500 gram."
    assert "kender jeg ikke" in await mate.spoken("left", {"spool": "guld"})
    assert "tom" in await mate.spoken("queue", {})
    mate.book.save_printer({"name": "P1S", "status": "sensor.p"})
    mate.watch()
    hass.states.async_set("sensor.p", "printing")
    await hass.async_block_till_done()
    assert "P1S er i gang." == await mate.spoken("status", {})
    assert "knapper" in await mate.spoken("hold", {})
    with pytest.raises((BookError, HomeAssistantError)):
        await mate.steer(next(iter(mate.book.printers)), "hold")


async def test_en_slettet_printer_slipper_koeen(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    old = mate.book.save_printer({"name": "Gammel", "status": "sensor.g"})
    mate.book.save_spool(spool())
    mate.book.enqueue({"name": "Vase", "grams": 20, "hours": 2})
    await mate.plan()
    mate.book.queue[0]["told"] = mate.now.isoformat()
    mate.book.remove_printer(old)
    await mate.plan()
    assert mate.book.queue[0]["why"] == "printer" and not mate.book.queue[0]["told"]
    new = mate.book.save_printer({"name": "Ny", "status": "sensor.n"})
    await mate.plan()
    assert mate.book.queue[0]["printer"] == new and mate.book.queue[0]["at"]


async def test_nyt_i_koeen_mens_den_bliver_planlagt(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    mate.book.save_printer({"name": "P1S", "status": "sensor.p"})
    mate.book.save_spool(spool())
    mate.book.enqueue({"name": "Vase", "grams": 20, "hours": 2})

    async def best(need):
        if len(mate.book.queue) == 1:
            mate.book.enqueue({"name": "Krog", "grams": 20, "hours": 1})
            await mate.plan()  # den første er stadig i gang
        return {"start": need["after"], "cost": 1, "now": 2}

    mates.join(hass, "wattmate", "WattMate", "/wattmate", best=best)
    await mate.plan()
    assert all(row["at"] for row in mate.book.queue) and len(mate.book.queue) == 2


async def test_et_umuligt_tidspunkt(hass, entry, hass_ws_client) -> None:  # noqa: F811
    answer = await ask(await hass_ws_client(hass), "wait", {"name": "Vase", "at": "0001-01-01"})
    assert answer["error"]["code"] == "time"
