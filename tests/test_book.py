"""Filament og prints uden Home Assistant."""

import json
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.printmate.book import Book, BookError, clean_name, grams, total
from custom_components.printmate.fields import plain

DK = ZoneInfo("Europe/Copenhagen")
NOW = datetime(2026, 12, 28, 12, tzinfo=UTC)
MINUTE = timedelta(minutes=1)


def setup(slots=1, **printer):
    """En bog med to ruller, hvor den første sidder i printeren."""
    book = Book()
    a = book.save_spool({"name": "Rød", "material": "PLA", "price": "200", "net": 1000})
    b = book.save_spool({"name": "Sort", "material": "PETG", "price": 100, "net": 500})
    raw = {"name": "P1", "status": "sensor.s", "slots": [a] + [""] * (slots - 1), **printer}
    return book, book.save_printer(raw), a, b


def play(book, key, steps, start=NOW):
    """Hvert skridt er et minut. Svarer med de prints, der blev færdige."""
    out = []
    for i, seen in enumerate(steps):
        news = book.follow(key, seen, start + MINUTE * i)
        if isinstance(news, dict):
            out.append(news)
    return out


def usage(length=False, **rows):
    return {"rows": rows, "length": length}


def test_navne_og_laengde() -> None:
    assert clean_name("/usb/Vase_0.2mm.BGCODE") == clean_name("vase_0.2mm.gcode")
    assert clean_name("a.gcode.3mf") == "a" and clean_name("C:\\x\\b.gcode") == "b"
    assert grams(1000, 1.24, 1.75) == pytest.approx(2.98, abs=0.01)


def test_kendt_fil_bliver_trukket_fra_rullen() -> None:
    book, key, a, _ = setup(wear=2)
    book.save_job({"name": "vase.gcode", "grams": [50], "seconds": 3600})
    steps = [{"state": "printing", "name": "VASE.gcode", "progress": i} for i in range(60)]
    (row,) = play(book, key, [*steps, {"state": "done"}, {"state": "done"}, {"state": "idle"}])
    assert row["outcome"] == "done" and row["use"][0]["grams"] == 50
    assert book.spools[a]["left"] == 950 and row["use"][0]["cost"] == 10
    assert row["wear"] == pytest.approx(2) and total(row) == pytest.approx(12)
    assert not book.printers[key]["run"]


def test_afbrudt_print_bruger_kun_noget() -> None:
    book, key, a, _ = setup()
    book.save_job({"name": "vase", "grams": [100]})
    steps = [{"state": "printing", "name": "vase", "progress": 25}] * 5
    (row,) = play(book, key, [*steps, {"state": "failed"}])
    assert row["outcome"] == "failed" and book.spools[a]["left"] == 975
    assert book.month(NOW, DK)["lost"] == 5


def test_ledig_et_oejeblik_er_ikke_slut() -> None:
    book, key, _, _ = setup()
    on, idle = {"state": "printing", "progress": 50}, {"state": "idle"}
    assert play(book, key, [on, idle, on, idle, on]) == []
    (row,) = play(book, key, [on, idle, idle, idle], NOW + timedelta(hours=1))
    assert row["outcome"] == "failed"
    # Nåede den 100 %, er den færdig, også når den går direkte til ledig
    full = {"state": "idle", "progress": 100}
    (row,) = play(book, key, [on, full, full, full], NOW + timedelta(hours=2))
    assert row["outcome"] == "done"


def test_slukket_printer() -> None:
    book, key, _, _ = setup()
    assert play(book, key, [{"state": "paused"}]) == [] and not book.printers[key]["run"]
    on = {"state": "printing", "progress": 99}
    gone = [{"state": None}] * 31
    assert play(book, key, [on, *gone[:20], on]) == []
    (row,) = play(book, key, [on, *gone], NOW + timedelta(hours=1))
    assert row["outcome"] == "done" and row["start"] == NOW.isoformat()


def test_nyt_print_lige_efter() -> None:
    book, key, _, _ = setup()
    first = {"state": "printing", "progress": 98, "name": "a.gcode"}
    second = {"state": "printing", "progress": 0, "name": "b.gcode"}
    (row,) = play(book, key, [first, second, second])
    assert row["name"] == "a.gcode" and book.printers[key]["run"]["name"] == "b.gcode"


def test_kun_en_stroemmaaler() -> None:
    book, key, _, _ = setup(status="", meter="sensor.w", watts=50, pause=10)
    watts = [5] * 3 + [200] * 60 + [10] * 5 + [200] * 10 + [5] * 12
    done = []
    for i, w in enumerate(watts):
        now = NOW + MINUTE * i
        seen = {"watts": book.measure(key, w, False, now)}
        if isinstance(news := book.follow(key, seen, now), dict):
            done.append(news)
    (row,) = done
    hours = datetime.fromisoformat(row["end"]) - datetime.fromisoformat(row["start"])
    assert hours == 74 * MINUTE and row["measured"] and row["use"] == []
    assert row["kwh"] == pytest.approx(0.235, abs=0.01)
    assert row["power"] == pytest.approx(row["kwh"] * 2.5, abs=0.001)
    # Falder måleren ud, slutter printet ikke med det samme
    play(book, key, [{"watts": 200}], NOW + timedelta(hours=5))
    assert play(book, key, [{"watts": None}] * 20, NOW + timedelta(hours=5)) == []


def test_taeller_i_kwh_og_elpris() -> None:
    book, key, _, _ = setup(meter="sensor.e")
    book.price_now = 1.0
    book.follow(key, {"state": "printing"}, NOW)
    for i, value in enumerate((10.0, 10.0, 10.1, None, 10.2, 0.05)):
        book.measure(key, value, True, NOW + 10 * MINUTE * i)
    run = book.printers[key]["run"]
    assert run["kwh"] == pytest.approx(0.25) and run["power"] == pytest.approx(0.25)


def test_uden_maaler_bruges_gennemsnittet() -> None:
    book, key, _, _ = setup(average=100)
    raw = {"printer": key, "start": NOW.isoformat(), "end": (NOW + 120 * MINUTE).isoformat()}
    row = book.add_print(raw)
    assert row["kwh"] == 0.2 and row["power"] == 0.5 and not row["measured"]


def test_printerens_eget_forbrug() -> None:
    # Bambu siger vægten for hele printet på forhånd, fordelt på AMS-pladser
    book, key, a, b = setup(slots=4)
    book.load(key, 2, b)
    plan = usage(**{"0": 40, "2": 20})
    on = {"state": "printing", "progress": 50, "usage": plan}
    play(book, key, [on, on, {"state": "failed"}])
    assert (book.spools[a]["left"], book.spools[b]["left"]) == (980, 490)
    # Klipper tæller op i meter undervejs, så det er det brugte, også når det afbrydes
    book, key, a, _ = setup()
    steps = [
        {"state": "printing", "progress": p, "usage": usage(True, all=p * 100)}
        for p in range(1, 41)
    ]
    play(book, key, [*steps, {"state": "failed"}])
    assert book.spools[a]["left"] == pytest.approx(1000 - grams(4000, 1.24, 1.75), abs=0.01)


def test_flere_farver_og_for_lidt_filament() -> None:
    book, key, a, b = setup(slots=5)
    book.load(key, 1, b)
    book.save_job({"name": "x", "grams": [30, 600, 0]})
    book.follow(key, {"state": "printing", "name": "x.bgcode"}, NOW)
    assert book.short(key) == [(b, 100)]
    book.load(key, 3, a)  # den samme rulle kan kun sidde ét sted
    assert book.printers[key]["slots"] == ["", b, "", a, ""]
    row = play(book, key, [{"state": "done"}])[0]
    assert [u["spool"] for u in row["use"]] == ["", b]
    assert book.spools[b]["left"] == -100 and book.public(NOW, DK)["spools"][0]["left"] == 0


def test_ret_og_slet_giver_filamentet_tilbage() -> None:
    book, key, a, b = setup()
    times = {"start": NOW.isoformat(), "end": NOW.isoformat()}
    row = book.add_print({**times, "use": [{"spool": a, "grams": 950}]})
    assert book.low() == [a] and book.low() == []
    book.fix_print({"id": row["id"], "use": [{"spool": b, "grams": "50,5"}], "outcome": "failed"})
    assert book.spools[a]["left"] == 1000 and book.spools[b]["left"] == 449.5
    assert not book.low() and not book.spools[a]["told"]
    with pytest.raises(BookError, match="gone"):
        book.fix_print({"id": row["id"], "use": [{"spool": "nej", "grams": 1}]})
    assert book.spools[b]["left"] == 449.5
    book.remove_print(row["id"], True)
    assert book.spools[b]["left"] == 500 and not book.prints


def test_slettet_rulle_beholder_prisen() -> None:
    book, key, a, _ = setup()
    row = book.add_print(
        {"start": NOW.isoformat(), "end": NOW.isoformat(), "use": [{"spool": a, "grams": 10}]}
    )
    book.remove_spool(a)
    assert book.printers[key]["slots"] == [""] and total(row) == 2
    # Også når man bagefter retter noget andet på printet
    was = dict(row["use"][0])
    fix = {"id": row["id"], "name": "Vase", "use": [{"spool": a, "grams": "10"}]}
    book.fix_print(fix)
    assert row["use"] == [was] and row["name"] == "Vase" and total(row) == 2
    book.fix_print({**fix, "use": [{"spool": a, "grams": 5}]})
    assert total(row) == 1
    book.remove_print(row["id"], True)


@pytest.mark.parametrize(
    ("call", "code"),
    [
        (lambda b, k: b.save_printer({"name": ""}), "name"),
        (lambda b, k: b.save_printer({"name": "x", "slots": ["nej"]}), "gone"),
        (lambda b, k: b.save_spool({"net": 0}), "number"),
        (lambda b, k: b.save_spool({"price": "nan"}), "number"),
        (lambda b, k: b.save_job({"name": "x", "grams": [0]}), "grams"),
        (lambda b, k: b.save_job({"name": ".gcode", "grams": [1]}), "name"),
        (lambda b, k: b.load(k, 9, ""), "invalid"),
        (lambda b, k: b.add_print({"start": "x"}), "time"),
        (lambda b, k: b.set_settings({"vat": 101}), "number"),
    ],
)
def test_forkerte_tal(call, code) -> None:
    book, key, _, _ = setup()
    before = book.dump()
    with pytest.raises(BookError, match=code):
        call(book, key)
    assert book.dump() == before


def test_backup() -> None:
    book, key, a, _ = setup(slots=2, wear=3)
    book.save_job({"name": "x.gcode", "grams": [1, 2], "seconds": 60, "slots": [1, 0]})
    book.follow(key, {"state": "printing", "name": "x"}, NOW)
    play(book, key, [{"state": "done"}])
    copy = Book.restore(book.dump())
    assert copy.dump() == book.dump()
    book.remove_spool(a)
    book.add_missing(copy)
    assert a in book.spools and len(book.prints) == 1
    for change in (
        lambda d: d.update(spools=3),
        lambda d: d["spools"].update(x=d["spools"][a]),
        lambda d: d["prints"][0].update(start="i går"),
        lambda d: d["prints"][0]["use"][0].update(color="<b>"),
    ):
        data = Book(copy.dump()).dump()
        change(data)
        if data["prints"][0]["use"][0]["color"] == "<b>":
            assert Book.restore(data).prints[0]["use"][0]["color"] == "#808080"
            continue
        with pytest.raises(BookError, match="backup"):
            Book.restore(data)


def test_en_tavs_taeller_er_ikke_et_faerdigt_print() -> None:
    book = Book()
    key = book.save_printer({"name": "Ender", "meter": "sensor.e", "watts": 50, "pause": 5})
    on = {"state": None, "progress": None, "watts": 100, "counter": True}
    assert book.follow(key, on, NOW) == "start"
    gone = {**on, "watts": None, "counter": False}
    assert book.follow(key, gone, NOW + timedelta(minutes=10)) is None
    quiet = {**on, "watts": None}  # tælleren svarer, men står stille
    assert book.follow(key, quiet, NOW + timedelta(minutes=11))["outcome"] == "done"


def test_en_genstart_slutter_ikke_et_print() -> None:
    book = Book()
    key = book.save_printer({"name": "P1S", "status": "sensor.p"})
    book.follow(key, {"state": "printing"}, NOW)
    book = Book(book.dump())
    now = NOW + timedelta(hours=2)  # Home Assistant var slukket i to timer
    book.back(now)
    assert book.follow(key, {"state": None}, now) is None
    done = book.follow(key, {"state": None}, now + timedelta(minutes=31))
    assert done["end"] == NOW.isoformat()


def test_printkoeen_kommer_med_i_en_backup() -> None:
    book = Book()
    ids = [book.enqueue({"name": f"Vase {i}", "grams": 40, "hours": 2}) for i in range(3)]
    book.queue[1].update(
        many=True, printer="0123456789ab", at="2026-12-29T10:00:00+00:00", told=True
    )
    new = Book.restore(json.loads(json.dumps(book.dump())))
    assert [r["id"] for r in new.queue] == ids and new.queue[1]["many"]
    assert not new.queue[1]["told"] and new.queue[1]["at"] is None  # planen regnes ud igen
    new.unqueue(ids[0])
    new.add_missing(book)
    assert sorted(r["id"] for r in new.queue) == sorted(ids)
    tiny = Book()
    tiny.enqueue({"name": "Prik", "grams": 0.01, "hours": 0.001})
    assert Book.restore(tiny.dump()).queue == tiny.queue
    tiny.queue[0].update(grams=0.0, hours=0.0)  # sådan blev den gemt før
    assert Book.restore(tiny.dump()).queue[0]["grams"] == 0.1
    for bad in ({"id": "../x"}, {"grams": -1}, {"name": ""}):
        data = book.dump() | {"queue": [book.queue[0] | bad]}
        with pytest.raises(BookError):
            Book.restore(data)


def test_backup_husker_det_der_venter_og_det_der_er_i_gang() -> None:
    book = Book()
    key = book.save_printer({"name": "P1S", "meter": "sensor.watt"})
    wait = book.wait("Vase", NOW + timedelta(hours=5), NOW)
    new = Book.restore(json.loads(json.dumps(book.dump())))
    assert new.waiting == book.waiting
    new.stop_waiting(wait)
    new.add_missing(book)
    new.add_missing(book)
    assert [r["id"] for r in new.waiting] == [wait]
    for bad in ({"id": "../x"}, {"at": "x"}, {"at": None}):
        with pytest.raises(BookError):
            Book.restore(book.dump() | {"waiting": [book.waiting[0] | bad]})
    # Printeren er i gang nu, også selv om backuppen er gammel
    run = {"start": NOW.isoformat(), "kwh": 0.2}
    book.printers[key]["run"], other = run, Book.restore(book.dump())
    assert other.printers[key]["run"] is None
    other.go_on(book)
    assert other.printers[key]["run"] == run
    other = Book.restore(book.dump())
    other.printers[key]["meter"] = "sensor.en_anden"
    other.go_on(book)
    assert other.printers[key]["run"] is None


def test_en_kaempe_fil_i_koeen_kan_hentes_fra_en_backup():
    book = Book()
    book.save_job({"name": "hus.gcode", "grams": [60_000, 60_000], "seconds": 9_000_000})
    book.enqueue({"name": "hus.gcode"})
    row = Book.restore(book.dump()).queue[0]
    assert (row["grams"], row["hours"]) == (100_000, 1000)


def a_print(book, key, spool, grams=10, **more):
    raw = {"printer": key, "name": "Vase", "start": NOW.isoformat(), "end": NOW.isoformat()}
    return book.add_print({**raw, "use": [{"spool": spool, "grams": grams}], **more})["id"]


def test_hvor_tit_det_gaar_galt() -> None:
    book, key, a, b = setup()
    for _ in range(3):
        a_print(book, key, a)
    a_print(book, key, a, 50, outcome="failed")
    a_print(book, key, b)
    book.remove_spool(a)  # materialet er husket på printet
    pla, petg = book.stats()["materials"]
    assert pla == {"name": "PLA", "runs": 4, "failed": 1, "grams": 50, "lost": 10}
    assert (petg["name"], petg["runs"], petg["failed"], petg["lost"]) == ("PETG", 1, 0, 0)
    assert [(r["name"], r["runs"]) for r in book.stats()["printers"]] == [("P1", 5)]
    del book.prints[4]["use"][0]["material"]  # et print fra før
    assert book.stats()["materials"][1]["name"] == "PETG"
    again = Book.restore(json.loads(json.dumps(book.dump())))
    assert again.stats()["materials"][0] == pla


def test_hvorfor_gik_det_galt() -> None:
    book, key, a, _ = setup()
    one = a_print(book, key, a, 50, outcome="failed", reason="loose")
    two = a_print(book, key, a, 50, outcome="failed", reason="noget")
    three = a_print(book, key, a, 50, outcome="done", reason="loose")
    assert [p.get("reason") for p in book.prints] == ["loose", None, None]
    assert [(r["reason"], r["count"]) for r in book.stats()["reasons"]] == [("loose", 1), ("", 1)]
    book.why(two, "clog")
    book.why(one, "clog")
    again = Book.restore(json.loads(json.dumps(book.dump())))
    [row] = again.stats()["reasons"]
    assert row["reason"] == "clog" and row["count"] == 2 and row["lost"] > 0
    for print_, reason in ((three, "clog"), (one, "x"), ("ffffffffffff", "clog")):
        with pytest.raises(BookError):
            book.why(print_, reason)
    book.fix_print({**book.find_print(one), "outcome": "done"})  # det gik alligevel
    assert "reason" not in book.find_print(one)


def test_kun_de_nyeste_billeder_bliver_gemt(monkeypatch) -> None:
    monkeypatch.setattr("custom_components.printmate.book.MAX_PHOTOS", 2)
    book, key, a, _ = setup()
    ids = [a_print(book, key, a) for _ in range(3)]
    for n, one in enumerate(ids):
        book.set_photo(one, f"{n}" * 32)
    assert book.photos() == {"1" * 32, "2" * 32} and "photo" not in book.prints[0]
    assert Book.restore(book.dump()).photos() == book.photos()
    book.set_photo(ids[2], "")
    assert book.photos() == {"1" * 32}
    with pytest.raises(BookError, match="gone"):
        book.set_photo("nej", "")


def test_teksten_paa_et_prisoverslag() -> None:
    book = Book()
    assert book.settings["quote"] == ""
    book.set_settings({"quote": "  Betal med MobilePay \n"})
    assert Book(book.dump()).settings["quote"] == "Betal med MobilePay"
    book.set_settings({"budget": 10})  # andre indstillinger rører den ikke
    assert book.settings["quote"] == "Betal med MobilePay"
    book.set_settings({"quote": "x" * 900})
    assert len(book.settings["quote"]) == 500
    book.set_settings({"quote": None})
    assert book.settings["quote"] == ""


def test_budgettet_bliver_sagt_to_gange() -> None:
    book = Book()
    book.set_settings({"budget": 100})
    zone = NOW.tzinfo

    def spend(cost: float) -> None:
        book.prints.append(
            {"id": "0" * 12, "printer": "", "name": "x", "start": NOW.isoformat(),
             "end": NOW.isoformat(), "use": [], "kwh": 0, "power": cost, "wear": 0,
             "outcome": "done"}
        )  # fmt: skip

    spend(79)
    assert book.over_budget(NOW, zone) is None
    spend(1)
    assert book.over_budget(NOW, zone) == ("near", 80) and book.over_budget(NOW, zone) is None
    spend(21)
    assert book.over_budget(NOW, zone) == ("over", 101) and book.over_budget(NOW, zone) is None
    book.set_settings({"budget": 120})  # en ny grænse begynder forfra
    assert book.over_budget(NOW, zone) == ("near", 101)
    assert book.over_budget(NOW + timedelta(days=32), zone) is None
    assert Book(book.dump()).budget_told == book.budget_told
    book.set_settings({"budget": ""})
    assert book.over_budget(NOW, zone) is None


def test_uret_bliver_stillet_tilbage_midt_i_et_print() -> None:
    """En lille computer uden ur kan rette tiden baglæns. Strømmen må ikke blive negativ."""
    book = Book()
    key = book.save_printer({"name": "P1S", "meter": "sensor.w"})
    book.follow(key, {"watts": book.measure(key, 200, False, NOW)}, NOW)
    for back in (0, 1, 2):
        at = NOW - timedelta(hours=1) + MINUTE * back
        book.follow(key, {"watts": book.measure(key, 200, False, at)}, at)
    assert book.printers[key]["run"]["kwh"] == pytest.approx(0.2 * 2 / 60)


def test_beløb_med_tusinder() -> None:
    for written, meant in (
        ("1.500", "1500"), ("12.500,75", "12500,75"), ("1,250.50", "1250.50"), ("1 5,5", "15,5"),
        ("1.50", "1.50"), ("0.125", "0.125"), ("1,500", "1500"), ("1500", "1500"), (1.234, 1.234),
        ("", ""), (None, None), ("x", "x"),
    ):  # fmt: skip
        assert plain(written) == meant, written
