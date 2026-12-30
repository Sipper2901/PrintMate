"""PrintMate: filament, tid og pris på hvert 3D-print."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import voluptuous as vol
from aiohttp import web
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.components.http.const import KEY_HASS_USER
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.http import KEY_HASS
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from . import hub, mates
from .book import DENSITY, Book, BookError
from .const import BACKUP, DOMAIN, PANEL_URL, SIGNAL, STATIC_URL
from .coordinator import PrintMate, PrintMateEntry
from .photos import MAX_PHOTO, picture_type

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = ["sensor"]
FRONTEND = Path(__file__).parent / "frontend"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Det, der kun må registreres én gang: filer, kommandoer og handlinger."""
    version = (await async_get_integration(hass, DOMAIN)).version
    # Versionen står i stien, så browseren henter alle filer igen efter en opdatering
    url = f"{STATIC_URL}/{version}"
    await hass.http.async_register_static_paths([StaticPathConfig(url, str(FRONTEND), True)])
    hass.data[DOMAIN] = {"url": f"{url}/printmate.js"}
    for command in (ws_subscribe, ws_do):
        websocket_api.async_register_command(hass, command)
    hass.http.register_view(BackupView())
    hass.http.register_view(PhotosView())
    hass.http.register_view(PhotoView())
    _register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PrintMateEntry) -> bool:
    mate = entry.runtime_data = PrintMate(hass, entry)
    await mate.load()
    await hub.attach(hass, entry)
    url = hass.data[DOMAIN]["url"]
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="printmate-panel",
        sidebar_title="PrintMate",
        sidebar_icon="mdi:printer-3d-nozzle",
        module_url=url,
        embed_iframe=False,
        require_admin=False,
    )
    entry.async_on_unload(lambda: frontend.async_remove_panel(hass, PANEL_URL))
    frontend.add_extra_js_url(hass, url)  # kortet til dashboards
    entry.async_on_unload(lambda: frontend.remove_extra_js_url(hass, url))
    hass.data[DOMAIN]["mate"] = mate
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    mate.join()

    async def started(_hass: HomeAssistant) -> None:
        mate.fill()  # først nu er de andre integrationers enheder her
        mate.tell()

    entry.async_on_unload(async_at_started(hass, started))
    mate.tell()  # skærme, der allerede er åbne, får alt nu
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PrintMateEntry) -> bool:
    """Filamentet og historikken bliver liggende, så de er der igen ved en ny installation."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    hass.data[DOMAIN].pop("mate", None)
    return True


def _mate(hass: HomeAssistant) -> PrintMate | None:
    return hass.data.get(DOMAIN, {}).get("mate")


# ---- skærmen ----


@websocket_api.websocket_command({vol.Required("type"): "printmate/subscribe"})
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send alt nu, og hver gang noget ændres."""

    @callback
    def send() -> None:
        if mate := _mate(hass):
            connection.send_message(websocket_api.event_message(msg["id"], mate.public()))

    mates.watch(connection, msg["id"], async_dispatcher_connect(hass, SIGNAL, send))
    connection.send_result(msg["id"])
    send()


type Action = Callable[[PrintMate, dict[str, Any]], Awaitable[Any]]


async def _save(mate: PrintMate, key: str | None = None) -> Any:
    await mate.changed()
    return {"id": key} if key else None


async def _spool(mate: PrintMate, data: dict[str, Any]) -> Any:
    more = max(0, int(data.get("more") or 0))
    mate.book.room(more + (not data["spool"].get("id")))  # enten alle eller ingen
    key = mate.book.save_spool(data["spool"])
    for _ in range(more):  # flere ens ruller på én gang
        mate.book.save_spool({**data["spool"], "id": ""})
    return await _save(mate, key)


async def _dried(mate: PrintMate, data: dict[str, Any]) -> None:
    await mate.dried(data["id"])


async def _remove_spool(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.remove_spool(data["id"])
    return await _save(mate)


async def _printer(mate: PrintMate, data: dict[str, Any]) -> Any:
    return await _save(mate, mate.book.save_printer(data["printer"]))


async def _remove_printer(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.remove_printer(data["id"])
    return await _save(mate)


async def _load(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.load(data["id"], int(data["slot"]), str(data.get("spool") or ""))
    return await _save(mate)


async def _job(mate: PrintMate, data: dict[str, Any]) -> Any:
    return await _save(mate, mate.book.save_job(data["job"]))


async def _remove_job(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.remove_job(data["id"])
    return await _save(mate)


async def _add_print(mate: PrintMate, data: dict[str, Any]) -> Any:
    raw = data["print"]
    fields = ("printer", "name", "start", "end", "use", "outcome", "reason", "order")
    allowed = {k: raw.get(k) for k in fields}
    row = mate.book.add_print(allowed)
    await mate.tell_low()
    await mate.tell_parts()
    return await _save(mate, row["id"])


async def _fix_print(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.fix_print(data["print"])
    await mate.tell_low()
    return await _save(mate)


async def _remove_print(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.remove_print(data["id"], bool(data.get("back")))
    return await _save(mate)


async def _remove_photo(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.set_photo(data["id"], "")
    return await _save(mate)


async def _settings(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.set_settings(data["settings"])
    return await _save(mate)


async def _import(mate: PrintMate, data: dict[str, Any]) -> None:
    if data["how"] not in ("add", "replace"):
        raise BookError("invalid")
    await mate.use_import(data["how"] == "replace")


async def _find(mate: PrintMate, data: dict[str, Any]) -> Any:
    return {"printers": mate.find()}


async def _test(mate: PrintMate, data: dict[str, Any]) -> Any:
    return {"sent": await mate.test()}


async def _shop(mate: PrintMate, data: dict[str, Any]) -> None:
    await mate.shop(data["id"])


async def _best(mate: PrintMate, data: dict[str, Any]) -> Any:
    return await mate.best(float(data["hours"]), float(data["kwh"]))


async def _wait(mate: PrintMate, data: dict[str, Any]) -> Any:
    at = dt_util.parse_datetime(str(data["at"]))
    if at is None or not 2000 < at.year < 2100:
        raise BookError("time")
    return await _save(mate, mate.book.wait(data.get("name"), dt_util.as_utc(at), mate.now))


async def _stop_wait(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.stop_waiting(str(data["id"]))
    return await _save(mate)


async def _enqueue(mate: PrintMate, data: dict[str, Any]) -> Any:
    key = mate.book.enqueue(data["print"])
    await mate.plan()
    return await _save(mate, key)


async def _unqueue(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.unqueue(str(data["id"]))
    await mate.plan()
    return await _save(mate)


async def _first(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.first(str(data["id"]))
    await mate.plan()
    return await _save(mate)


async def _steer(mate: PrintMate, data: dict[str, Any]) -> None:
    if data["what"] not in ("hold", "go"):
        raise BookError("invalid")
    await mate.steer(str(data["id"]), data["what"])


async def _order(mate: PrintMate, data: dict[str, Any]) -> Any:
    return await _save(mate, mate.book.save_order(data["order"], mate.today))


async def _order_state(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.order_state(str(data["id"]), str(data["state"]))
    return await _save(mate)


async def _order_paid(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.order_paid(str(data["id"]), data["paid"] is True, mate.today)
    return await _save(mate)


async def _remove_order(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.remove_order(str(data["id"]))
    return await _save(mate)


async def _part(mate: PrintMate, data: dict[str, Any]) -> Any:
    key = mate.book.save_part(data["part"], mate.now)
    await mate.tell_parts()
    return await _save(mate, key)


async def _fresh_part(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.fresh_part(str(data["id"]), mate.now)
    return await _save(mate)


async def _remove_part(mate: PrintMate, data: dict[str, Any]) -> Any:
    mate.book.remove_part(str(data["id"]))
    return await _save(mate)


ACTIONS: dict[str, Action] = {
    "part": _part,
    "fresh_part": _fresh_part,
    "remove_part": _remove_part,
    "order": _order,
    "order_state": _order_state,
    "order_paid": _order_paid,
    "remove_order": _remove_order,
    "enqueue": _enqueue,
    "unqueue": _unqueue,
    "first": _first,
    "steer": _steer,
    "shop": _shop,
    "best": _best,
    "wait": _wait,
    "stop_wait": _stop_wait,
    "spool": _spool,
    "remove_spool": _remove_spool,
    "dried": _dried,
    "printer": _printer,
    "remove_printer": _remove_printer,
    "load": _load,
    "job": _job,
    "remove_job": _remove_job,
    "add_print": _add_print,
    "fix_print": _fix_print,
    "remove_print": _remove_print,
    "remove_photo": _remove_photo,
    "settings": _settings,
    "import": _import,
    "find": _find,
    "test": _test,
}
ADMIN = ("printer", "remove_printer", "settings", "import", "find")


@websocket_api.websocket_command(
    {
        vol.Required("type"): "printmate/do",
        vol.Required("action"): vol.In(list(ACTIONS)),
        vol.Optional("data", default={}): dict,
    }
)
@websocket_api.async_response
async def ws_do(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if (mate := _mate(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "PrintMate is not set up")
        return
    if msg["action"] in ADMIN and not connection.user.is_admin:
        connection.send_error(msg["id"], "admin", "Only administrators can change this")
        return
    try:
        work = ACTIONS[msg["action"]](mate, msg["data"])
        if msg["action"].startswith("remove_") or msg["action"] == "unqueue":
            # Med et print følger gram og timer, så der skal alt eller intet tilbage
            result = await mate.regrets.run(work, whole=msg["action"] == "remove_print")
        else:
            result = await work
    except BookError as err:
        connection.send_error(msg["id"], str(err), str(err))
    except (KeyError, TypeError, ValueError, AttributeError):
        connection.send_error(msg["id"], "invalid", "invalid")
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "failed", str(err))
    else:
        connection.send_result(msg["id"], result)


# ---- backup ----

MAX_BACKUP = 10 * 1024 * 1024


class BackupView(HomeAssistantView):
    """Hent alt som en fil, eller se, hvad der er i en."""

    url = "/api/printmate/backup"
    name = "api:printmate:backup"

    async def get(self, request: web.Request) -> web.Response:
        if not request[KEY_HASS_USER].is_admin:
            raise Unauthorized
        if (mate := _mate(request.app[KEY_HASS])) is None:
            return self.json_message("not_loaded", 404)
        made = dt_util.now()
        head = {"app": "printmate", "version": BACKUP, "made": made.isoformat()}
        text = json.dumps({**head, "data": mate.book.dump()}, ensure_ascii=False, indent=1)
        name = f"printmate-{made:%Y-%m-%d}.json"
        return web.Response(
            text=text,
            content_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="{name}"',
                "Cache-Control": "no-store",
            },
        )

    async def post(self, request: web.Request) -> web.Response:
        """Tag imod en backup, og svar med, hvad der er i den. Intet bliver ændret endnu."""
        if not request[KEY_HASS_USER].is_admin:
            raise Unauthorized
        if (mate := _mate(request.app[KEY_HASS])) is None:
            return self.json_message("not_loaded", 404)
        raw = bytearray()
        async for chunk in request.content.iter_chunked(65536):
            raw += chunk
            if len(raw) > MAX_BACKUP:
                return self.json_message("backup", 413)
        try:
            head = json.loads(raw)
            if head["app"] != "printmate":
                raise BookError("backup")
            if int(head["version"]) > BACKUP:
                raise BookError("newer")
            made = datetime.fromisoformat(head["made"]).isoformat()
            book = Book.restore(head["data"])
        except BookError as err:
            return self.json_message(str(err), 400)
        except (KeyError, TypeError, ValueError, RecursionError):
            return self.json_message("backup", 400)
        mate.seen = book
        return self.json({"made": made, "spools": len(book.spools), "prints": len(book.prints)})


# ---- billeder af prints ----


class PhotosView(HomeAssistantView):
    """Tag imod et billede til et print."""

    url = "/api/printmate/photo"
    name = "api:printmate:photos"

    async def post(self, request: web.Request) -> web.Response:
        if (mate := _mate(request.app[KEY_HASS])) is None:
            return self.json_message("not_loaded", 404)
        raw = bytearray()
        async for chunk in request.content.iter_chunked(65536):
            raw += chunk
            if len(raw) > MAX_PHOTO:
                return self.json_message("photo", 413)
        if picture_type(bytes(raw)) is None:
            return self.json_message("photo", 415)
        try:
            key = request.query.get("print", "")
            mate.book.find_print(key)
            mate.book.set_photo(key, await mate.photos.save(bytes(raw)))
        except BookError as err:
            return self.json_message(str(err), 400)
        except OSError:
            return self.json_message("failed", 500)
        await mate.changed()
        return self.json({"id": key})


class PhotoView(HomeAssistantView):
    """Vis et billede af et print."""

    url = "/api/printmate/photo/{photo}"
    name = "api:printmate:photo"

    async def get(self, request: web.Request, photo: str) -> web.Response:
        mate = _mate(request.app[KEY_HASS])
        data = await mate.photos.read(photo) if mate and photo in mate.book.photos() else None
        if data is None:
            return self.json_message("gone", 404)
        return web.Response(
            body=data,
            headers={
                "Content-Type": picture_type(data) or "application/octet-stream",
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "private, max-age=3600",
            },
        )


# ---- handlinger ----


def _register_services(hass: HomeAssistant) -> None:
    def mate() -> PrintMate:
        if (found := _mate(hass)) is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")
        return found

    def pick(rows: dict[str, dict[str, Any]], name: str) -> str:
        """Id'et, eller navnet som på skærmen."""
        if name in rows:
            return name
        found = [k for k, r in rows.items() if r["name"].casefold() == name.casefold().strip()]
        if len(found) != 1:
            key = "many" if found else "gone"
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key=key)
        return found[0]

    async def add_print(call: ServiceCall) -> None:
        data, book = call.data, mate().book
        use = [{"spool": pick(book.spools, data["spool"]), "grams": data["grams"]}]
        end = mate().now
        try:
            book.add_print(
                {
                    "printer": pick(book.printers, data["printer"]) if "printer" in data else "",
                    "name": data.get("name"),
                    "start": (end - timedelta(hours=data["hours"])).isoformat(),
                    "end": end.isoformat(),
                    "use": use,
                    "outcome": "failed" if data["failed"] else "done",
                }
            )
        except BookError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=str(err)
            ) from err
        await mate().tell_low()
        await mate().changed()

    async def get_spools(call: ServiceCall) -> ServiceResponse:
        wanted = call.data.get("material")
        keep = ("id", "name", "brand", "material", "color", "left", "low")
        rows = mate().public()["spools"]
        return {
            "spools": [
                {k: s[k] for k in keep} for s in rows if not wanted or s["material"] == wanted
            ]
        }

    hass.services.async_register(
        DOMAIN,
        "add_print",
        add_print,
        vol.Schema(
            {
                vol.Required("spool"): cv.string,
                vol.Required("grams"): vol.All(vol.Coerce(float), vol.Range(0.1, 100_000)),
                vol.Optional("hours", default=0): vol.All(vol.Coerce(float), vol.Range(0, 1000)),
                vol.Optional("printer"): cv.string,
                vol.Optional("name"): cv.string,
                vol.Optional("failed", default=False): cv.boolean,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "get_spools",
        get_spools,
        vol.Schema({vol.Optional("material"): vol.In(list(DENSITY))}),
        supports_response=SupportsResponse.ONLY,
    )
