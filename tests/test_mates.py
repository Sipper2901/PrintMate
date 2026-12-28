"""Samspillet med de andre Mate-apps, også når de ikke er her."""

from datetime import timedelta

import pytest
from pytest_homeassistant_custom_component.common import async_mock_service
from test_integration import entry  # noqa: F401

from custom_components.printmate import mates
from custom_components.printmate.book import Book, BookError


def spool(**more):
    return {"name": "Sort", "material": "PLA", "net": 1000, "left": 50, **more}


def print_row(key, start="2026-12-28T06:00:00+00:00", end="2026-12-28T08:30:00+00:00"):
    return {"printer": key, "start": start, "end": end, "use": []}


def test_printeren_taeller_timer() -> None:
    book = Book()
    key = book.save_printer({"name": "P1S"})
    row = book.add_print(print_row(key))
    book.add_print(print_row(key))
    assert book.printers[key]["total"] == {"runs": 2, "hours": 5}
    book.remove_print(row["id"], True)
    book.save_printer({"id": key, "name": "P1S 2"})
    assert book.printers[key]["total"] == {"runs": 1, "hours": 2.5}
    data = book.dump()
    assert Book.restore(data).printers[key]["total"]["hours"] == 2.5
    del data["printers"][key]["total"], data["waiting"]
    assert Book(data).printers[key]["total"] == {"runs": 1, "hours": 2.5}


def test_kun_det_der_mangler_bliver_koebt() -> None:
    book = Book()
    first = book.save_spool(spool())
    book.save_spool(spool())  # to ens, næsten tomme: kun én på listen
    assert book.to_buy() == [first]
    book.spools[first]["shopped"] = True
    assert book.to_buy() == []
    book.save_spool(spool(id=first, left=1000))
    assert book.to_buy() == []  # der ligger en fyldt magen til


async def test_uden_de_andre(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    mate.book.save_spool(spool())
    await mate.changed()
    data = mate.public()
    assert data["mates"] == {} and not data["can_shop"]
    assert await mate.best(10, 1) is None
    with pytest.raises(BookError, match="list"):
        await mate.shop(next(iter(mate.book.spools)))


async def test_filament_paa_listen(hass, entry) -> None:  # noqa: F811
    mate, bought = entry.runtime_data, []
    key = mate.book.save_spool(spool(brand="Prusament"))
    await mate.changed()
    leave = mates.join(
        hass, "menumate", "MenuMate", "/menumate", shop=lambda a, t: bought.append(t) or True
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    await mate.changed()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert bought == ["Filament: Prusament PLA Sort"] and mate.public()["can_shop"]
    await mate.shop(key)
    assert len(bought) == 2  # man må godt selv trykke igen
    leave()
    assert not mate.public()["can_shop"]


async def test_vent_paa_billig_stroem(hass, entry, freezer) -> None:  # noqa: F811
    mate = entry.runtime_data
    at = mate.now + timedelta(hours=3)
    best = {"start": at, "end": at + timedelta(hours=8), "cost": 2.0, "now": 5.0}
    mates.join(hass, "wattmate", "WattMate", "/wattmate", best=lambda data: best)
    assert (await mate.best(8, 1))["start"] == at.isoformat()
    calls = async_mock_service(hass, "notify", "mobile_app_a")
    mate.book.set_settings({"phones": ["mobile_app_a"]})
    mate.book.wait("Krus", at, mate.now)
    with pytest.raises(BookError):
        mate.book.wait("Krus", at + timedelta(days=9), mate.now)
    assert mate.for_today()[0]["when"] == at.isoformat()
    await mate._minute(mate.now)
    assert not calls
    freezer.move_to(at)
    await mate._minute(mate.now)
    await mate._minute(mate.now)
    assert len(calls) == 1 and "Krus" in calls[0].data["title"]


async def test_et_print_i_gang(hass, entry) -> None:  # noqa: F811
    mate = entry.runtime_data
    key = mate.book.save_printer({"name": "P1S", "status": "sensor.p", "device": "d1"})
    start = (mate.now - timedelta(hours=1)).isoformat()
    mate.book.printers[key]["run"] = {
        "start": start, "name": "Krus", "progress": 50.0, "state": "printing", "kwh": 0,
    }  # fmt: skip
    row = mates.ask(hass, "today")["printmate"][0]
    assert row["note"].startswith("50 %") and row["devices"] == ["d1"]
    assert mate._done_at(mate.book.printers[key]["run"]) == mate.now + timedelta(hours=1)
