"""PrintMate i Home Assistant."""

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.printmate.book import Book
from custom_components.printmate.const import DOMAIN, EVENT_DONE


@pytest.fixture
async def entry(hass, hass_storage, freezer):
    freezer.move_to("2026-12-28T11:00:00+00:00")
    await async_setup_component(hass, "homeassistant", {})
    row = MockConfigEntry(domain=DOMAIN, title="PrintMate")
    row.add_to_hass(hass)
    assert await hass.config_entries.async_setup(row.entry_id)
    await hass.async_block_till_done()
    return row


async def ask(client, action, data=None):
    await client.send_json_auto_id({"type": "printmate/do", "action": action, "data": data or {}})
    while (answer := await client.receive_json())["type"] == "event":
        pass
    return answer


async def test_opsaetning(hass) -> None:
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert done["type"] == "create_entry"


async def test_fra_printer_til_pris(hass, entry, hass_ws_client, freezer) -> None:
    # En printer, som en anden integration har sat op
    other = MockConfigEntry(domain="bambu_lab")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("bambu_lab", "1")}, name="X1"
    )
    made = {}
    for key, unit, options in (
        ("print_status", None, ["running", "idle", "finish"]),
        ("print_progress", "%", None),
        ("subtask_name", None, None),
        ("print_weight", "g", None),
    ):
        made[key] = (
            er.async_get(hass)
            .async_get_or_create(
                "sensor", "bambu_lab", key, device_id=device.id, translation_key=key,
                unit_of_measurement=unit, capabilities={"options": options} if options else None,
            )
            .entity_id
        )  # fmt: skip
    ws = await hass_ws_client(hass)
    (found,) = (await ask(ws, "find"))["result"]["printers"]
    assert found["name"] == "X1" and found["status"] == made["print_status"]

    data = {"spool": {"name": "Rød", "price": 200}, "more": 1}
    spool = (await ask(ws, "spool", data))["result"]["id"]
    assert float(hass.states.get("sensor.printmate_filament_left").state) == 2000
    with patch(
        "custom_components.printmate.book.MAX_SPOOLS", 3
    ):  # plads til én, så ingen bliver gemt
        assert (await ask(ws, "spool", data))["error"]["code"] == "full"
    assert float(hass.states.get("sensor.printmate_filament_left").state) == 2000
    hass.states.async_set("sensor.kw", "0.2", {"unit_of_measurement": "kW"})
    hass.states.async_set("sensor.pris", "250", {"unit_of_measurement": "øre/kWh"})
    settings = {"phones": ["mobile_app_a"], "price": "sensor.pris"}
    assert (await ask(ws, "settings", {"settings": settings}))["success"]
    raw = {**found, "slots": ["", "", spool, ""], "meter": "sensor.kw", "tell": True}
    key = (await ask(ws, "printer", {"printer": raw}))["result"]["id"]
    sent, events = async_mock_service(hass, "notify", "mobile_app_a"), []
    hass.bus.async_listen(EVENT_DONE, callback(lambda e: events.append(e.data)))

    mate = entry.runtime_data
    weight = {"unit_of_measurement": "g", "AMS 1 Tray 3": 950}
    hass.states.async_set(made["subtask_name"], "Vase")
    hass.states.async_set(made["print_weight"], "950", weight)
    hass.states.async_set(made["print_progress"], "0", {"unit_of_measurement": "%"})
    hass.states.async_set(made["print_status"], "running")
    await hass.async_block_till_done()
    assert mate.book.printers[key]["run"]["name"] == "Vase"
    for _ in range(60):
        freezer.tick(60)
        await mate._minute(mate.now)
    old = mate
    # Overlever en genstart midt i printet
    assert await hass.config_entries.async_reload(entry.entry_id)
    mate = entry.runtime_data
    # Forsinkede kald fra den gamle instans må ikke registrere printet en gang til.
    await old.changed()
    assert not old._watched
    hass.states.async_set(made["print_status"], "finish")
    await old._minute(old.now)
    await old._look(key)
    assert not old.book.prints
    await hass.async_block_till_done()
    (row,) = mate.book.prints
    assert row["use"][0]["cost"] == 190 and row["kwh"] == pytest.approx(0.2, abs=0.01)
    assert row["power"] == pytest.approx(0.5, abs=0.02)
    assert len(events) == 1
    assert events[0]["name"] == "Vase" and events[0]["grams"] == 950
    # Beskeden om printet og beskeden om, at rullen snart er tom
    assert len(sent) == 2 and "190.5" in sent[0].data["message"] and "Rød" in sent[1].data["title"]
    assert hass.states.get("sensor.printmate_spools_almost_empty").state == "1"
    assert float(hass.states.get("sensor.printmate_print_cost_this_month").state) > 190


async def test_handlinger(hass, entry) -> None:
    book = entry.runtime_data.book
    spool = book.save_spool({"name": "Sort"})
    data = {"spool": "sort", "grams": 25, "hours": 2}
    await hass.services.async_call(DOMAIN, "add_print", data, blocking=True)
    assert book.spools[spool]["left"] == 975
    found = await hass.services.async_call(
        DOMAIN, "get_spools", {"material": "Other"}, blocking=True, return_response=True
    )
    assert found["spools"][0]["left"] == 975
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "add_print", {**data, "spool": "x"}, blocking=True)


async def test_backup_og_rettigheder(
    hass, entry, hass_client, hass_ws_client, hass_read_only_access_token
) -> None:
    mate = entry.runtime_data
    key = mate.book.save_spool({"name": "Rød"})
    http, ws = await hass_client(), await hass_ws_client(hass)
    data = await (await http.get("/api/printmate/backup")).read()
    mate.book.remove_spool(key)
    found = await (await http.post("/api/printmate/backup", data=data)).json()
    assert found["spools"] == 1 and not mate.book.spools
    assert (await ask(ws, "import", {"how": "replace"}))["success"]
    assert list(mate.book.spools) == [key]
    assert (await http.post("/api/printmate/backup", data=b"nej")).status == 400
    assert (await ask(ws, "load", {"id": "x", "slot": 0}))["error"]["code"] == "gone"
    assert (await ask(ws, "spool", {"spool": 3}))["error"]["code"] == "invalid"
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    assert (await ask(guest, "printer", {"printer": {}}))["error"]["code"] == "admin"
    assert (await ask(guest, "spool", {"spool": {"name": "B"}}))["success"]


async def test_elpris_i_cents(hass, entry) -> None:
    mate = entry.runtime_data
    mate.book.set_settings({"price": "sensor.pris"})
    for unit in ("cents/kWh", "¢/kWh", "øre/kWh"):
        hass.states.async_set("sensor.pris", "250", {"unit_of_measurement": unit})
        mate._read_price()
        assert mate.book.price_now == 2.5


async def test_med_i_den_samlede_backup(hass, entry, tmp_path) -> None:
    """Gennem ✨-menuen: lav filen, ødelæg alt, og hent det ind igen."""
    hass.config.language = "da"
    mate, menu = entry.runtime_data, hass.data["mates_hub"]
    mate.book.save_spool({"name": "Rød"})
    mate.book.enqueue({"name": "Vase", "grams": 40, "hours": 2, "color": "#ff0000"})
    await mate.plan()
    before = json.loads(json.dumps(mate.book.dump()))
    assert (await menu.backup())["apps"] == ["PrintMate"]
    mate.book.spools, mate.book.queue = {}, []
    seen = await menu.look(menu.made[0])
    assert seen["apps"][0]["state"] == "ok" and "1 ruller" in seen["apps"][0]["text"]
    assert len(await menu.restore(["printmate"], True, seen["preview"])) == 2
    assert json.loads(json.dumps(mate.book.dump())) == before


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


async def test_billede_af_det_faerdige_print(
    hass, entry, hass_client, hass_client_no_auth, hass_ws_client, tmp_path
) -> None:
    mate, menu = entry.runtime_data, hass.data["mates_hub"]
    mate.photos.folder = tmp_path / "printmate"
    ws, http = await hass_ws_client(hass), await hass_client()
    key = mate.book.save_printer({"name": "P1S", "status": "sensor.p", "camera": "camera.p"})
    hass.states.async_set("camera.p", "idle")
    seen = SimpleNamespace(content=PNG)
    with patch("homeassistant.components.camera.async_get_image", return_value=seen):
        for state in ("printing", "finished"):
            hass.states.async_set("sensor.p", state)
            await mate._look(key)
        await hass.async_block_till_done(wait_background_tasks=True)
    row = mate.book.prints[-1]
    page = await http.get(f"/api/printmate/photo/{row['photo']}")
    assert page.status == 200 and await page.read() == PNG
    assert page.headers["Content-Type"] == "image/png"
    stranger = await hass_client_no_auth()
    assert (await stranger.get(f"/api/printmate/photo/{row['photo']}")).status == 401
    assert (await http.get("/api/printmate/photo/..%2fsecrets.yaml")).status in (400, 404)
    # Selv: sæt et andet på, og fortryd at det blev slettet
    up = f"/api/printmate/photo?print={row['id']}"
    assert (await http.post(up, data=b"<html>")).status == 415
    assert (await http.post("/api/printmate/photo?print=nej", data=PNG)).status == 400
    assert (await http.post(up, data=PNG)).status == 200
    mine = row["photo"]
    undo = (await ask(ws, "remove_photo", {"id": row["id"]}))["result"]["undo"]
    await mate.photos.tidy(mate.book.photos())
    assert await mate.undo(undo) and mate.book.photos() == {mine}
    await mate.photos.tidy(mate.book.photos())
    await mate.photos.tidy(mate.book.photos())
    assert [f.name for f in mate.photos.folder.iterdir()] == [mine]
    # Med i den samlede backup, og tilbage igen
    await menu.backup()
    mate.photos.path(mine).unlink()
    mate.book.prints = []
    seen = await menu.look(menu.made[0])
    await menu.restore(["printmate"], True, seen["preview"])
    assert await mate.photos.read(mine) == PNG and mate.book.photos() == {mine}


async def test_et_kamera_der_ikke_svarer(hass, entry, tmp_path) -> None:
    mate = entry.runtime_data
    mate.photos.folder = tmp_path / "printmate"
    assert await mate.photos.take("camera.findes_ikke") == ""
    assert await mate.photos.take("image.findes_ikke") == ""


async def test_det_der_er_galt_staar_under_reparationer(hass, entry) -> None:
    mate = entry.runtime_data
    assert mate.problems() == {}
    key = mate.book.save_printer({"name": "P1S", "status": "sensor.p1s", "camera": "camera.p1s"})
    hass.states.async_set("camera.p1s", "idle")
    mate.book.settings.update(phones=["mobile_app_væk"], price="sensor.pris")
    mate._read_price()
    assert set(mate.problems()) == {"phone:mobile_app_væk", "price", "thing:sensor.p1s"}
    assert mate.book.printers[key]["name"] in str(mate.problems())


async def test_toerring(hass, entry, hass_ws_client, freezer) -> None:
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    sent = async_mock_service(hass, "notify", "mobile_app_test")
    mate.book.set_settings({"phones": ["mobile_app_test"]})
    rows = {
        "nylon": {"name": "Sort", "material": "PA", "opened": "2026-12-20"},
        "pla": {"name": "Hvid", "material": "PLA", "opened": "2026-12-20"},
        "never": {"name": "Rød", "material": "PA", "opened": "2026-12-20", "dry": 0},
        "own": {"name": "Blå", "material": "PLA", "opened": "2026-12-20", "dry": "5"},
        "closed": {"name": "Gul", "material": "PA"},
    }
    keys = {k: mate.book.save_spool(r) for k, r in rows.items()}
    mate.book.save_printer({"name": "P1", "slots": [keys["pla"]]})
    await mate.tell_damp()
    await mate.tell_damp()
    assert [c.data["title"] for c in sent] == ["Dry Sort", "Dry Blå"]
    assert "Nylon" in sent[0].data["message"] and "80 °C" in sent[0].data["message"]
    # Navnet kan rettes uden en ny besked, og alt kommer med i en backup
    mate.book.save_spool({**mate.book.spools[keys["nylon"]], "id": keys["nylon"], "name": "Sort 2"})
    assert Book.restore(mate.book.dump()).spools == mate.book.spools
    press = {"action": sent[0].data["data"]["actions"][0]["action"]}
    hass.bus.async_fire("mobile_app_notification_action", press)
    await hass.async_block_till_done()
    assert mate.book.dry_day(keys["nylon"]).isoformat() == "2026-12-30"
    assert [r["text"] for r in mate.week()] == ["Dry Sort 2", "Dry Blå"]
    # En rulle i en printer regnes for åbnet
    mate.book.printers[next(iter(mate.book.printers))]["slots"] = [keys["closed"]]
    await mate.tell_damp()
    assert mate.book.spools[keys["closed"]]["opened"] == "2026-12-28"
    wrong = {"spool": {"name": "x", "opened": "i går"}}
    assert (await ask(ws, "spool", wrong))["error"]["code"] == "date"
    assert (await ask(ws, "dried", {"id": keys["closed"]}))["success"]
    assert {"Sort 2", "P1"} <= {r["text"] for r in mate.search()}


async def test_fortryd(hass, entry, hass_ws_client) -> None:
    mate, ws = entry.runtime_data, await hass_ws_client(hass)
    spool = mate.book.save_spool({"name": "Sort", "left": 1000})
    printer = mate.book.save_printer({"name": "P1", "slots": [spool]})
    more = {"name": "Vase", "use": [{"spool": spool, "grams": 100}], "printer": printer,
            "start": "2026-12-28T08:00:00+00:00", "end": "2026-12-28T09:00:00+00:00"}  # fmt: skip
    assert (await ask(ws, "add_print", {"print": more}))["success"]
    cup = {"print": {"name": "Kop", "grams": 5, "hours": 1}}
    assert (await ask(ws, "enqueue", cup))["success"]
    await hass.async_block_till_done()
    before = json.loads(json.dumps(mate.book.dump()))
    row, wait = mate.book.prints[0]["id"], mate.book.queue[0]["id"]
    for action, data in (
        ("remove_print", {"id": row, "back": True}),
        ("remove_spool", {"id": spool}),
        ("remove_printer", {"id": printer}),
        ("unqueue", {"id": wait}),
    ):
        key = (await ask(ws, action, data))["result"]["undo"]
        assert mate.book.dump() != before
        assert await mate.undo(key), action
        now = mate.book.dump()
        for name in ("spools", "printers", "prints", "jobs"):
            assert now[name] == before[name], (action, name)
        assert [q["id"] for q in now["queue"]] == [wait]
        assert not await mate.undo(key)
    # Er der printet mere imens, kommer det halve ikke tilbage
    key = (await ask(ws, "remove_print", {"id": row, "back": True}))["result"]["undo"]
    mate.book.spools[spool]["left"] = 1
    assert not await mate.undo(key) and not mate.book.prints


async def test_aarsagen_kan_vaelges_i_beskeden(hass, entry) -> None:
    mate, sent = entry.runtime_data, async_mock_service(hass, "notify", "mobile_app_a")
    mate.book.set_settings({"phones": ["mobile_app_a"]})
    key = mate.book.save_printer({"name": "P1", "tell": True})
    now = mate.now.isoformat()
    raw = {"printer": key, "name": "Vase", "start": now, "end": now, "use": []}
    row = mate.book.add_print({**raw, "outcome": "failed"})
    await mate._finished(key, row)
    await hass.async_block_till_done()
    first = sent[0].data["data"]["actions"][0]["action"]
    for action in (first, "PRINTMATE_WHY_loose:ffffffffffff", "PRINTMATE_WHY_x"):
        hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done()
    assert mate.book.find_print(row["id"])["reason"] == "loose"
    await mate._finished(key, mate.book.add_print({**raw, "outcome": "done"}))
    assert not sent[1].data["data"].get("actions")


async def test_besked_om_budgettet(hass, entry) -> None:
    mate, sent = entry.runtime_data, async_mock_service(hass, "notify", "mobile_app_a")
    mate.book.set_settings({"budget": 10})
    now = mate.now.isoformat()
    mate.book.add_print({"start": now, "end": now, "kwh": 1, "power": 12, "use": []})
    await mate._minute(mate.now)
    assert not sent and not mate.book.budget_told  # uden en telefon bliver det ikke husket
    mate.book.set_settings({"phones": ["mobile_app_a"]})
    await mate._minute(mate.now)
    await mate._minute(mate.now)
    await hass.async_block_till_done()
    assert [s.data["data"]["tag"] for s in sent] == ["printmate-budget"]
    assert "12" in sent[0].data["message"]
