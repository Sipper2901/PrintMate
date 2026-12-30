"""Billeder af det, der er printet. De ligger som filer, og printet husker kun navnet."""

from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Iterable
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

PHOTO_ID = re.compile(r"^[0-9a-f]{32}$")
MAX_PHOTO = 5 * 1024 * 1024
FOLDER = "printmate"
_LOGGER = logging.getLogger(__name__)


def picture_type(data: bytes) -> str | None:
    """Slå typen op i selve filen. Det, der bliver sagt om den, bliver ikke brugt."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return "image/webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else None


class Photos:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.folder = Path(hass.config.path(FOLDER))
        self._left: set[str] = set()  # billeder, ingen brugte, sidst der blev ryddet op

    def path(self, photo: str) -> Path:
        return self.folder / photo

    async def save(self, data: bytes) -> str:
        photo = uuid.uuid4().hex

        def write() -> None:
            self.folder.mkdir(exist_ok=True)
            self.path(photo).write_bytes(data)

        await self.hass.async_add_executor_job(write)
        return photo

    async def read(self, photo: str) -> bytes | None:
        def read() -> bytes | None:
            try:
                return self.path(photo).read_bytes()
            except OSError:
                return None

        return await self.hass.async_add_executor_job(read)

    async def here(self, photos: Iterable[str]) -> set[str]:
        """Dem af billederne, der ligger på disken."""
        wanted = set(photos)
        return await self.hass.async_add_executor_job(
            lambda: {p for p in wanted if self.path(p).is_file()}
        )

    async def take(self, entity: str) -> str:
        """Et billede fra printerens kamera. Svarer med navnet, eller intet, hvis det ikke gik."""
        try:
            if entity.startswith("camera."):
                from homeassistant.components.camera import async_get_image
            else:
                from homeassistant.components.image import async_get_image
            data = (await async_get_image(self.hass, entity)).content
            if data and len(data) <= MAX_PHOTO and picture_type(data):
                return await self.save(data)
        except (HomeAssistantError, ImportError, KeyError, OSError, TimeoutError) as err:
            _LOGGER.debug("%s gav ikke et billede: %s", entity, err)
        return ""

    async def tidy(self, used: set[str], start: bool = False) -> None:
        """Slet det, ingen bruger. Først anden gang, for en sletning kan fortrydes imens."""

        def work() -> set[str]:
            found = {f.name for f in self.folder.glob("*") if PHOTO_ID.match(f.name)} - used
            for name in found if start else found & self._left:
                self.path(name).unlink(missing_ok=True)
            return found

        self._left = await self.hass.async_add_executor_job(work)
