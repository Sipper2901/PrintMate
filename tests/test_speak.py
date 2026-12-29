"""Assist hører sætningerne og sender dem til den rigtige del af appen."""

from homeassistant.setup import async_setup_component
from test_integration import entry  # noqa: F401

SAID = [
    ("da", "hvor langt er printeren", "status"),
    ("da", "sæt printet på pause", "hold"),
    ("en", "how far is the 3d printer", "status"),
    ("en", "how much filament is left", "left"),
]


async def test_saetningerne(hass, entry) -> None:  # noqa: F811
    mate, heard = entry.runtime_data, []
    assert await async_setup_component(hass, "conversation", {})
    await hass.async_block_till_done()

    async def answer(what, slots):
        heard.append(what)
        return "svar"

    mate.speak.stop()
    mate.speak.answer = answer
    mate.speak.listen()
    await hass.async_block_till_done()

    async def say(language, text):
        data = {"text": text, "language": language}
        found = await hass.services.async_call(
            "conversation", "process", data, blocking=True, return_response=True
        )
        return found["response"]["speech"]["plain"]["speech"]

    for language, text, what in SAID:
        heard.clear()
        assert await say(language, text) == "Svar", text
        assert heard == [what], text
    mate.book.settings["voice"] = False
    mate.speak.stop()
    await mate.changed()
    assert await say("en", "hello there") != "Svar" and not mate.speak.on
