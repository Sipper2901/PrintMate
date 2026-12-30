"""Det, man skriver, bliver til tal, tekst og datoer. Kender ikke HA."""

from __future__ import annotations

import math
import re
import uuid
from collections.abc import Mapping
from datetime import date
from typing import Any

ROW_ID = re.compile(r"^[0-9a-f]{12}$")


class BookError(ValueError):
    """Noget er ikke skrevet rigtigt. Teksten er en nøgle, skærmen oversætter."""


def text_of(value: Any, size: int = 80) -> str:
    return " ".join(str(value or "").split())[:size].strip()


DOTS = re.compile(r"[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?")
COMMAS = re.compile(r"[1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?")


def plain(value: Any) -> Any:
    """Beløb, som folk skriver dem: "1.500", "1.250,50", "1,500" og "1,250.50" med tusinder."""
    if not isinstance(value, str):
        return value
    found = "".join(value.split())
    if COMMAS.fullmatch(found):
        return found.replace(",", "")
    return found.replace(".", "") if DOTS.fullmatch(found) else found


def number_of(value: Any, low: float, top: float) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(str(value).replace(",", "."))
    except ValueError as err:
        raise BookError("number") from err
    if not math.isfinite(number) or not low <= number <= top:
        raise BookError("number")
    return round(number, 4)


def date_of(value: Any) -> str | None:
    if value in (None, ""):
        return None
    try:
        day = date.fromisoformat(str(value))
    except ValueError as err:
        raise BookError("date") from err
    if not 2000 <= day.year <= 2200:
        raise BookError("date")
    return day.isoformat()


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def total(row: Mapping[str, Any]) -> float:
    """Hvad et print har kostet: filament, strøm og slid."""
    return round(sum(u["cost"] for u in row["use"]) + row["power"] + row["wear"], 4)
