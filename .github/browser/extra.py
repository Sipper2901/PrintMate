"""Billedet af et print fra ende til anden, som man selv ville. Med SHOTS=mappe gemmes skærme."""

from __future__ import annotations

import base64
import os
from datetime import UTC, datetime
from typing import Any

import __main__ as main

PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)

PAPER = """() => { window.open = () => {
  const frame = document.body.appendChild(document.createElement("iframe"));
  const page = frame.contentWindow;
  page.print = () => { window.printed = page.document.body.innerText; };
  return page; }; }"""


async def run(first: Any, house: Any, base: str) -> None:
    bad: list[str] = []
    page = await main.new_page(first.context.browser, house, 390, "billede", bad, [])

    async def do(action: str, **data: Any) -> Any:
        return await house.ask({"type": "printmate/do", "action": action, "data": data})

    async def shot(name: str) -> None:
        if folder := os.environ.get("SHOTS"):
            await page.wait_for_timeout(400)
            await page.screenshot(path=f"{folder}/{name}.png")

    spool = {"name": "Prøverulle", "material": "TPU", "price": 200, "net": 1000}
    rolls = [(await do("spool", spool=s))["id"] for s in (spool, {**spool, "material": "PETG"})]
    printer = (await do("printer", printer={"name": "Prøveprinter"}))["id"]
    for roll, outcome in ((0, "failed"), (0, "done"), (0, "done"), (1, "done")):
        row = {"printer": printer, "name": "Prøveprint", "outcome": outcome,
               "start": "2026-01-10T10:00:00+00:00", "end": "2026-01-10T12:00:00+00:00",
               "use": [{"spool": rolls[roll], "grams": 50}]}  # fmt: skip
        await do("add_print", print=row)

    # Et print i dag til 10 kr. og et budget på 8: linjen er rød
    now = datetime.now(UTC).isoformat()
    await do("add_print", print={"printer": printer, "name": "I dag", "outcome": "done",
                                 "start": now, "end": now,
                                 "use": [{"spool": rolls[1], "grams": 50}]})  # fmt: skip
    await page.goto(f"{base}/printmate", timeout=90000)
    await page.locator("[data-act=settings]").click(timeout=60000)
    await page.locator("dialog[open] [name=budget]").fill("8")
    await shot("budget-felt")
    await page.locator("dialog[open] .btn.go").click()
    await page.locator(".budget.bad").wait_for()
    await page.locator(".budget.bad").scroll_into_view_if_needed()
    await shot("budget")

    await page.locator("[data-act=tab][data-id=prints]").click(timeout=60000)
    await page.locator("summary[data-act=stats]").click()
    await page.locator(".score", has_text="TPU").get_by_text("33").first.wait_for()
    await shot("statistik")

    # Hvorfor det gik galt: feltet er der kun, når printet mislykkedes
    await page.locator("[data-act=edit-print]", has_text="❌ Prøveprint").first.click()
    box = page.locator("dialog[open]")
    await box.locator("[name=outcome]").select_option("done")
    await box.locator("[name=reason]").wait_for(state="hidden")
    await box.locator("[name=outcome]").select_option("failed")
    await box.locator("[name=reason]").select_option("loose")
    await box.locator(".btn.go").click()
    await box.wait_for(state="hidden")
    await page.locator("summary[data-act=stats]").scroll_into_view_if_needed()
    await page.locator("details.card", has_text="💡").wait_for()
    await shot("aarsag")

    await page.locator("[data-act=edit-print]", has_text="Prøveprint").first.click()
    file = page.locator("dialog[open] #photo input[type=file]")
    await file.set_input_files({"name": "x.jpg", "mimeType": "image/jpeg", "buffer": b"no"})
    await page.locator("dialog[open] .err", has_text="5 MB").wait_for()
    await file.set_input_files({"name": "x.png", "mimeType": "image/png", "buffer": PIXEL})
    picture = page.locator("dialog[open] img.photo")
    await picture.wait_for()
    await page.wait_for_function(
        """() => { const seek = (root) => root.querySelector("img.photo")
            || [...root.querySelectorAll("*")]
            .map((x) => x.shadowRoot && seek(x.shadowRoot)).find(Boolean);
          return seek(document)?.naturalWidth === 1; }"""
    )
    await shot("printbillede")
    drop = page.locator("dialog[open] [data-act=remove_photo]")
    await drop.click()
    await drop.click()  # der skal trykkes to gange
    await picture.wait_for(state="detached")
    # Mærket scannes, og rullen sættes i printeren
    await page.goto(f"{base}/printmate?spool={rolls[0]}", timeout=90000)
    sheet = page.locator("dialog[open]")
    await sheet.locator("[data-act=set-spool]", has_text="Prøveprinter").click(timeout=60000)
    await sheet.wait_for(state="hidden")
    await page.locator("[data-act=tab][data-id=filament]").click()
    await page.locator("[data-act=edit-spool]", has_text="Prøverulle").first.click()
    await sheet.locator("[data-act=label]").click()
    await sheet.locator("svg").wait_for()
    await shot("maerke")
    await sheet.locator("[data-act=close]").first.click()

    # En bestilling fra ny til færdig
    await page.locator("[data-act=tab][data-id=now]").click()
    await page.locator("[data-act=new-order]").click()
    await sheet.locator("[name=name]").fill("Prøvebestilling")
    await sheet.locator("[name=who]").fill("Naboen")
    await sheet.locator("[name=price]").fill("75")
    await sheet.locator("[name=due]").fill("2026-01-10")
    await shot("bestilling")
    await sheet.locator(".btn.go").click()
    row = page.locator(".row", has_text="Prøvebestilling")
    await row.scroll_into_view_if_needed()
    await shot("bestillinger")
    for step in ("printed", "delivered"):
        await row.locator(f"[data-what={step}]").click()
    await row.locator("[data-act=order-paid]").click()
    await row.wait_for(state="hidden")
    await page.locator("summary[data-act=old-orders]").click()
    await row.wait_for()
    await page.locator("[data-act=tab][data-id=calc]").click()
    await page.locator("[data-act=price-order]").click()
    await sheet.locator("[name=who]").wait_for()
    await sheet.locator("[data-act=close]").first.click()
    # Et prisoverslag fra beregneren, der også bliver til en bestilling. Kun én, selv om der
    # bliver trykket to gange
    await page.locator("[data-act=price-quote]").click()
    await sheet.locator("[name=name]").fill("Prøvevase <b>")
    await sheet.locator("[name=who]").fill("Mormor")
    await sheet.locator("[name=count]").fill("4")
    await sheet.locator("[name=price]").fill("1.250,50")
    await sheet.locator("[name=words]").fill("Betal, når du henter den.")
    await shot("prisoverslag")
    await page.evaluate(PAPER)
    await sheet.locator("button[value=paper]").click()
    await page.wait_for_function("window.printed")
    paper = await page.evaluate("window.printed")
    for text in ("Prisoverslag", "Prøvevase <b>", "Mormor", "1.250,50", "312,63", "Betal, når"):
        assert text in paper, paper
    await page.evaluate("""() => Object.defineProperty(navigator, "clipboard",
        { value: { writeText: async (x) => { window.copied = x; } } })""")
    await sheet.locator("button[value=text]").click()
    await page.wait_for_function("window.copied")
    assert "Prøvevase <b>" in await page.evaluate("window.copied")
    await page.wait_for_timeout(500)
    await sheet.locator("[data-act=close]").first.click()
    await page.locator("[data-act=tab][data-id=now]").click()
    mine = page.locator(".row", has_text="Prøvevase")
    await mine.wait_for()
    assert await mine.count() == 1
    await mine.locator("[data-act=edit-order]").click()
    await sheet.locator("[data-act=quote]").click()
    assert await sheet.locator("[name=words]").input_value() == "Betal, når du henter den."
    await sheet.locator("[data-act=edit-order]").click()
    await sheet.locator("[data-act=close]").first.click()
    # En dyse, og et print, der hører til en bestilling
    await page.locator("[data-act=tab][data-id=now]").click()
    await page.locator("[data-act=new-part]").first.click()
    await sheet.locator("[name=name]").fill("0,4 mm prøvedyse")
    await sheet.locator("[name=hours]").fill("12,5")
    await sheet.locator("[name=limit]").fill("10")
    await shot("dyse")
    await sheet.locator(".btn.go").click()
    await sheet.wait_for(state="hidden")
    await page.locator("[data-act=edit-part]", has_text="⚠️").first.wait_for()
    await page.locator("[data-act=new-order]").click()
    await sheet.locator("[name=name]").fill("Prøvelampe")
    await sheet.locator("[name=price]").fill("90")
    await sheet.locator(".btn.go").click()
    await sheet.wait_for(state="hidden")
    await page.locator("[data-act=tab][data-id=prints]").click()
    await page.locator("[data-act=edit-print]", has_text="I dag").first.click()
    await sheet.locator("[name=order]").select_option(label="Prøvelampe")
    await sheet.locator(".btn.go").click()
    await sheet.wait_for(state="hidden")
    await page.locator("[data-act=tab][data-id=now]").click()
    await page.locator(".row", has_text="Prøvelampe").get_by_text("fortjeneste 80").wait_for()
    await shot("fortjeneste")
    # Er siden forladt, når svaret kommer, må en besked eller et vindue ikke give en fejl
    await page.evaluate("""() => {
        const el = document.createElement("printmate-card");
        const find = (root) => [...root.querySelectorAll("*")].flatMap((x) =>
            [x, ...(x.shadowRoot ? find(x.shadowRoot) : [])]);
        el._hass = find(document).find((x) => x.localName === "printmate-panel")._hass;
        el.toast("x"); el.open("<p>x</p>");
    }""")
    # Browseren skriver selv, at det forkerte billede blev afvist. Andet må der ikke være
    assert all("415" in line for line in bad), bad
    await page.close()
    print("Billeder, mærker og bestillinger virker", flush=True)
