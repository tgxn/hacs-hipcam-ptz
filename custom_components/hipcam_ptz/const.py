"""Constants for the Hipcam PTZ integration."""

from __future__ import annotations

DOMAIN = "hipcam_ptz"

CONF_SPEED = "speed"
CONF_NUDGE_MS = "nudge_ms"

DEFAULT_SPEED = 45  # camera accepts 1..63
DEFAULT_NUDGE_MS = 300

DIRECTIONS = ("left", "right", "up", "down")
