"""Hipcam / Hi3510 PTZ camera control for Home Assistant."""

from __future__ import annotations

from dataclasses import dataclass

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import (
    ConfigEntryError,
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import HipcamAuthError, HipcamError, HipcamPTZ
from .const import (
    CONF_NUDGE_MS,
    CONF_SPEED,
    DEFAULT_NUDGE_MS,
    DEFAULT_SPEED,
    DIRECTIONS,
    DOMAIN,
)

PLATFORMS = [Platform.BUTTON]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

ATTR_CONFIG_ENTRY = "config_entry_id"
ATTR_VIEW = "view"
ATTR_DIRECTION = "direction"
ATTR_DURATION = "duration_ms"
ATTR_SPEED = "speed"


@dataclass
class HipcamData:
    """Runtime data for a config entry."""

    api: HipcamPTZ
    info: dict[str, str]
    nudge_ms: int


type HipcamConfigEntry = ConfigEntry[HipcamData]


def make_api(hass: HomeAssistant, data: dict, speed: int = DEFAULT_SPEED) -> HipcamPTZ:
    """Build an API client from config entry data."""
    return HipcamPTZ(
        async_get_clientsession(hass),
        data[CONF_HOST],
        data[CONF_USERNAME],
        data[CONF_PASSWORD],
        speed=speed,
    )


async def async_setup_entry(hass: HomeAssistant, entry: HipcamConfigEntry) -> bool:
    """Set up a camera from a config entry."""
    api = make_api(hass, entry.data, int(entry.options.get(CONF_SPEED, DEFAULT_SPEED)))
    try:
        info = await api.server_info()
    except HipcamAuthError as err:
        raise ConfigEntryError(f"Authentication failed: {err}") from err
    except HipcamError as err:
        raise ConfigEntryNotReady(str(err)) from err

    entry.runtime_data = HipcamData(
        api=api,
        info=info,
        nudge_ms=int(entry.options.get(CONF_NUDGE_MS, DEFAULT_NUDGE_MS)),
    )
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload(hass: HomeAssistant, entry: HipcamConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: HipcamConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


# ---------------------------------------------------------------- actions

_BASE = {vol.Optional(ATTR_CONFIG_ENTRY): cv.string}
# A "view" is a camera preset slot, 1-based like the camera's web UI.
_VIEW_SCHEMA = vol.Schema(
    {**_BASE, vol.Required(ATTR_VIEW): vol.All(vol.Coerce(int), vol.Range(min=1, max=255))}
)
_MOVE_SCHEMA = vol.Schema(
    {
        **_BASE,
        vol.Required(ATTR_DIRECTION): vol.In(DIRECTIONS),
        vol.Optional(ATTR_DURATION): vol.All(vol.Coerce(int), vol.Range(min=50, max=10000)),
        vol.Optional(ATTR_SPEED): vol.All(vol.Coerce(int), vol.Range(min=1, max=63)),
    }
)


def _get_data(hass: HomeAssistant, call: ServiceCall) -> HipcamData:
    """Pick the target camera: the given entry, or the only one configured."""
    if entry_id := call.data.get(ATTR_CONFIG_ENTRY):
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            raise ServiceValidationError(f"Unknown camera config entry {entry_id}")
    else:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if len(entries) != 1:
            raise ServiceValidationError(
                f"{len(entries)} cameras loaded; specify {ATTR_CONFIG_ENTRY}"
            )
        entry = entries[0]
    if entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(f"Camera {entry.title} is not loaded")
    return entry.runtime_data


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register actions (once, for all cameras)."""

    def wrap(fn):
        async def handler(call: ServiceCall) -> None:
            data = _get_data(hass, call)
            try:
                await fn(data, call)
            except HipcamError as err:
                raise HomeAssistantError(f"Camera error: {err}") from err

        return handler

    async def set_view(d: HipcamData, call: ServiceCall) -> None:
        await d.api.goto_preset(call.data[ATTR_VIEW])

    async def save_view(d: HipcamData, call: ServiceCall) -> None:
        await d.api.set_preset(call.data[ATTR_VIEW])

    async def remove_view(d: HipcamData, call: ServiceCall) -> None:
        await d.api.remove_preset(call.data[ATTR_VIEW])

    async def move(d: HipcamData, call: ServiceCall) -> None:
        await d.api.move(
            call.data[ATTR_DIRECTION],
            call.data.get(ATTR_DURATION, d.nudge_ms),
            call.data.get(ATTR_SPEED),
        )

    for name, fn, schema in (
        ("set_view", set_view, _VIEW_SCHEMA),
        ("save_view", save_view, _VIEW_SCHEMA),
        ("remove_view", remove_view, _VIEW_SCHEMA),
        ("move", move, _MOVE_SCHEMA),
    ):
        hass.services.async_register(DOMAIN, name, wrap(fn), schema=schema)
    return True
