"""Nudge buttons: move the camera a little left/right/up/down."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HipcamConfigEntry
from .api import HipcamError
from .const import DIRECTIONS, DOMAIN

_ICONS = {
    "left": "mdi:arrow-left-bold",
    "right": "mdi:arrow-right-bold",
    "up": "mdi:arrow-up-bold",
    "down": "mdi:arrow-down-bold",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HipcamConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the nudge buttons for a camera."""
    async_add_entities(NudgeButton(entry, d) for d in DIRECTIONS)


class NudgeButton(ButtonEntity):
    """Move a little in one direction."""

    _attr_has_entity_name = True

    def __init__(self, entry: HipcamConfigEntry, direction: str) -> None:
        self._data = entry.runtime_data
        self._direction = direction
        self._attr_name = f"Nudge {direction}"
        self._attr_icon = _ICONS[direction]
        self._attr_unique_id = f"{entry.entry_id}_nudge_{direction}"
        info = self._data.info
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Hipcam",
            model=info.get("model"),
            sw_version=info.get("softVersion"),
            hw_version=info.get("hardVersion"),
            configuration_url=f"http://{entry.data[CONF_HOST]}/",
        )

    async def async_press(self) -> None:
        try:
            await self._data.api.move(self._direction, self._data.nudge_ms)
        except HipcamError as err:
            raise HomeAssistantError(f"Camera error: {err}") from err
