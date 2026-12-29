"""Navne, der bruges flere steder."""

DOMAIN = "printmate"
PANEL_URL = "printmate"
STATIC_URL = "/printmate_static"
STORAGE_KEY = DOMAIN
STORAGE_VERSION = 1
SIGNAL = f"{DOMAIN}_changed"
EVENT_DONE = f"{DOMAIN}_print_done"
BACKUP = 1  # udgaven af indholdet i en backup
