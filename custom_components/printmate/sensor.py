"""Hvad der er brugt denne måned, og hvor meget filament der er tilbage."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfMass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PrintMateEntry
from .entity import PrintMateEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: PrintMateEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    mate = entry.runtime_data
    async_add_entities(
        [Filament(mate, "filament"), Low(mate, "low"), Prints(mate, "prints"), Cost(mate, "cost")]
    )


class Filament(PrintMateEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.WEIGHT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfMass.GRAMS
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float:
        return round(sum(max(s["left"], 0) for s in self.mate.book.spools.values()), 1)


class Low(PrintMateEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def _low(self) -> list[str]:
        return [s["name"] for s in self.mate.book.spools.values() if s["left"] <= s["low"]]

    @property
    def native_value(self) -> int:
        return len(self._low())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"spools": self._low()}


class Prints(PrintMateEntity, SensorEntity):
    def _month(self) -> dict[str, Any]:
        return self.mate.book.month(self.mate.now, self.mate.zone)

    @property
    def native_value(self) -> int:
        return self._month()["prints"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        month = self._month()
        return {k: month[k] for k in ("failed", "grams", "hours")}


class Cost(PrintMateEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_suggested_display_precision = 2

    @property
    def native_unit_of_measurement(self) -> str:
        return self.hass.config.currency

    @property
    def native_value(self) -> float:
        return self.mate.book.month(self.mate.now, self.mate.zone)["cost"]
