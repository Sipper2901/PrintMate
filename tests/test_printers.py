"""Alle slags printere: deres tilstande og sensorer."""

import pytest

from custom_components.printmate.printers import find, is_printer, state


@pytest.mark.parametrize(
    ("value", "found"),
    [
        # Bambu Lab
        ("running", "printing"), ("prepare", "printing"), ("slicing", "printing"),
        ("pause", "paused"), ("finish", "done"), ("failed", "failed"), ("idle", "idle"),
        ("offline", None), ("init", "idle"),
        # PrusaLink
        ("printing", "printing"), ("busy", None), ("attention", "paused"), ("stopped", "failed"),
        ("finished", "done"), ("ready", "idle"), ("error", "failed"),
        # Moonraker (Klipper)
        ("standby", "idle"), ("complete", "done"), ("cancelled", "failed"),
        # OctoPrint
        ("printing_sd", "printing"), ("finishing", "printing"), ("cancelling", "failed"),
        ("operational", "idle"), ("resuming", "printing"), ("pausing", "paused"),
        ("offline_after_error", "failed"),
        # Andre
        ("Printing", "printing"), ("print_complete", "done"), ("Ready to print", "idle"),
        ("not printing", "idle"), ("heating", "printing"), ("exposuring", "printing"),
        ("print_done", "done"),
        ("unavailable", None), ("unknown", None), ("", None), (None, None), ("xyz", None),
    ],
)  # fmt: skip
def test_tilstande(value, found) -> None:
    assert state(value) == found


def row(platform, key, unit=None, options=None, name=None):
    entity = f"sensor.{name or 'x1_' + key}"
    return {"id": entity, "key": key, "unit": unit, "options": options, "platform": platform}


PRINTERS = {
    "bambu_lab": (
        [
            row("bambu_lab", "stage", options=["printing", "idle"]),
            row("bambu_lab", "print_status", options=["running", "idle", "pause"]),
            row("bambu_lab", "print_progress", "%"),
            row("bambu_lab", "model_download_percentage", "%"),
            row("bambu_lab", "gcode_file"),
            row("bambu_lab", "subtask_name"),
            row("bambu_lab", "print_length", "m"),
            row("bambu_lab", "print_weight", "g"),
        ],
        ("print_status", "print_progress", "subtask_name", "print_weight"),
    ),
    "prusalink": (
        [
            row("prusalink", "printer_state", options=["idle", "printing", "paused"]),
            row("prusalink", "progress", "%"),
            row("prusalink", "print_speed", "%"),
            row("prusalink", "filename"),
        ],
        ("printer_state", "progress", "filename", None),
    ),
    "moonraker": (
        [
            row("moonraker", "state"),
            row("moonraker", "print_state"),
            row("moonraker", "progress", "%"),
            row("moonraker", "filename"),
            row("moonraker", "total_filament_used", "m"),
            row("moonraker", "filament_used", "m"),
        ],
        ("print_state", "progress", "filename", "filament_used"),
    ),
    "octoprint": (
        [
            row("octoprint", "status", options=["printing", "operational", "paused"]),
            row("octoprint", None, "%", name="octoprint_job_percentage"),
            row("octoprint", "file_name"),
        ],
        ("status", None, "file_name", None),
    ),
    "ha_creality_ws": (
        [
            row("ha_creality_ws", "print_status", options=["idle", "printing", "paused"]),
            row("ha_creality_ws", "filament_status"),
            row("ha_creality_ws", "print_progress", "%"),
            row("ha_creality_ws", "used_material_length", "cm"),
        ],
        ("print_status", "print_progress", None, "used_material_length"),
    ),
    "helt_ny_printer": (
        [
            row("ny", None, options=["Printing", "Idle"], name="ny_print_status"),
            row("ny", None, "%", name="ny_print_progress"),
        ],
        (None, None, None, None),
    ),
}


@pytest.mark.parametrize("name", PRINTERS)
def test_sensorer_bliver_fundet(name) -> None:
    rows, wanted = PRINTERS[name]
    found = find(rows)
    assert is_printer(rows, found) and "status" in found and "progress" in found
    for kind, key in zip(("status", "progress", "file", "usage"), wanted, strict=True):
        if key:
            assert found[kind] == f"sensor.x1_{key}", kind


def test_andre_maskiner_er_ikke_printere() -> None:
    washer = [
        row("home_connect", "operation_state", options=["running", "idle", "paused"]),
        row("home_connect", "program_progress", "%"),
    ]
    assert not is_printer(washer, find(washer))
    paper = [row("ipp", "printer", options=["idle", "printing", "stopped"]), row("ipp", "ink", "%")]
    assert not is_printer(paper, find(paper))
