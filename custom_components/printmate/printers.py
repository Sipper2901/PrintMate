"""Forstå alle slags printere: hvad de kalder deres tilstand, og hvilke enheder de har.

Kender ikke Home Assistant. Passer blandt andet til Bambu Lab, PrusaLink, OctoPrint, Moonraker
(Klipper), Elegoo, Creality og Anycubic, og gætter ud fra navnene på dem, den ikke kender."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

PLATFORMS = (
    "bambu_lab", "prusalink", "octoprint", "moonraker", "elegoo_printer", "ha_creality_ws",
    "creality", "creality_control", "anycubic_cloud", "ultimaker", "flashforge", "snapmaker",
    "repetier", "duet3d", "klipper", "qidi", "mainsail", "prusa_connect",
)  # fmt: skip
# Rækkefølgen tæller: "print complete" er færdig, og "printing paused" er på pause
STATES = (
    ("failed", re.compile(
        r"fail|cancel|abort|(?<![a-z])error|stopped|stopping|exception|annull|fejl"
    )),
    ("done", re.compile(
        r"finished|(?<![a-z])finish(?![a-z])|complete|success|(?<![a-z])done|færdig"
    )),
    ("paused", re.compile(r"paus|attention|filament.?change|runout")),
    ("printing", re.compile(
        r"print(?!er|_?ready)|running|prepar|slicing|heating|homing|level|resum|finishing|busy_print"
        r"|exposur|dropping|lifting|starting(?!_streaming)|calibrat"
    )),
    ("idle", re.compile(r"idle|standby|operational|(?<![a-z])init(?![a-z])")),
)  # fmt: skip
STATE_WORDS = {"printing", "running", "paused", "idle", "printing_sd"}
USAGE = re.compile(r"filament_?(used|usage)|print_?(length|weight)|used_?(material|filament)")
ESTIMATE = re.compile(r"total_filament|remaining|estimate|object_filament|lifetime")
FILE = re.compile(r"file_?name|subtask|task_name|print_name|current_file|gcode_file|job_name")
STATUS = (
    "print_status", "print_state", "printer_state", "current_print_state", "status", "state",
    "current_state", "job_state", "current_status",
)  # fmt: skip


def state(value: Any) -> str | None:
    """Printerens tilstand med vores ord. None = det ved den ikke lige nu."""
    text = str(value if value is not None else "").strip().casefold()
    if text in ("", "unknown", "unavailable", "none", "offline"):
        return None
    if re.search(r"not.?print|\bready", text):
        return "idle"
    if text == "busy":  # PrusaLink kan sige det midt i et print
        return None
    return next((name for name, words in STATES if words.search(text)), None)


def _key(entity: dict[str, Any]) -> str:
    """Integrationens eget navn, hvis der er et. Ellers det sidste af enhedens id."""
    return str(entity.get("key") or entity["id"].split(".", 1)[1]).casefold()


def find(entities: Iterable[dict[str, Any]]) -> dict[str, str]:
    """Gæt, hvilke af en enheds sensorer der er tilstand, fremgang, fil og forbrug.

    entities: {id, key, unit, options, platform}"""
    rows = [e for e in entities if e["id"].startswith("sensor.")]
    out: dict[str, str] = {}

    def rank(e: dict[str, Any]) -> int | None:
        key, words = _key(e), {str(o).casefold() for o in e.get("options") or []}
        fits = next((i for i, s in enumerate(STATUS) if key == s or key.endswith(f"_{s}")), None)
        if re.search(r"stage|filament|wifi|sd_?card|firmware|error|light|cover|door", key):
            return None
        if words & STATE_WORDS and not words & {"auto_bed_leveling"}:
            return fits if fits is not None else 20
        # Et navn alene er nok, når integrationen er en printer
        return 40 + fits if fits is not None and e.get("platform") in PLATFORMS else None

    ranked = [(r, e["id"]) for e in rows if (r := rank(e)) is not None]
    if ranked:
        out["status"] = min(ranked)[1]
    for e in rows:
        key, unit = _key(e), e.get("unit")
        if unit == "%" and re.search(r"progress|percentage|completion|percent", key):
            if not re.search(r"download|humid|fan|upload|remaining_filament|battery", key):
                out.setdefault("progress", e["id"])
        elif not unit and FILE.search(key) and "download" not in key:
            # Navnet på printet er pænere end stien til filen
            if "file" not in out or re.search(r"subtask|task_name|print_name", key):
                out["file"] = e["id"]
        elif unit in ("g", "kg", "m", "cm", "mm") and USAGE.search(key):
            if not ESTIMATE.search(key) and ("usage" not in out or unit in ("g", "kg")):
                out["usage"] = e["id"]
    return out


def is_printer(entities: list[dict[str, Any]], found: dict[str, str]) -> bool:
    known = any(e.get("platform") in PLATFORMS for e in entities)
    sure = "progress" in found and any("print" in e["id"] for e in entities)
    return ("status" in found or "progress" in found) if known else "status" in found and sure


HELP = {
    "camera": ("camera", "image"),
    "hold": ("button",),
    "resume": ("button",),
}


def helpers(entities: Iterable[dict[str, Any]]) -> dict[str, str]:
    """Kameraet og knapperne til pause og fortsæt, når printeren har dem."""
    out: dict[str, str] = {}
    for e in entities:
        kind, key = e["id"].split(".", 1)[0], _key(e)
        for name, kinds in HELP.items():
            if kind not in kinds or name in out:
                continue
            if name == "hold" and not re.search(r"(?<!un)pause", key):
                continue
            if name == "resume" and not re.search(r"resume|unpause|continue", key):
                continue
            if kind == "image" and not re.search(r"camera|snapshot|webcam", key):
                continue  # et billede af filen er ikke et billede af printet
            out[name] = e["id"]
    return out
