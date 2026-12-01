"""Async client for Hi3510 / "Hipcam" PTZ cameras.

  GET /web/cgi-bin/hi3510/ptzctrl.cgi?-step=0&-act=<action>&-speed=<1..63>
      -step=0 moves continuously until -act=stop is sent.
  GET /web/cgi-bin/hi3510/param.cgi?cmd=preset&-act=<set|goto>&-status=<1|0>&-number=<0-based>
  Basic auth. Success body: "[Succeed]set ok."
"""

from __future__ import annotations

import asyncio
import base64
import re

import aiohttp
from yarl import URL

ACTIONS = (
    "left", "right", "up", "down", "stop", "home",
    "hscan", "vscan", "zoomin", "zoomout", "focusin", "focusout",
)

_ERROR_RE = re.compile(r"\[?(error|fail)", re.IGNORECASE)
_VAR_RE = re.compile(r'var (\w+)="([^"]*)"')


class HipcamError(Exception):
    """Camera request failed."""


class HipcamAuthError(HipcamError):
    """Bad username/password."""


class HipcamPTZ:
    """Minimal PTZ client."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        username: str,
        password: str,
        speed: int = 45,
        timeout: float = 10,
    ) -> None:
        self._session = session
        self._base = f"http://{host}/web/cgi-bin/hi3510"
        # Built by hand: aiohttp's BasicAuth / auth= are deprecated (removed in aiohttp 4).
        token = base64.b64encode(f"{username}:{password}".encode()).decode()
        self._headers = {
            "Authorization": f"Basic {token}",
            "Connection": "close",  # camera closes every connection; don't reuse sockets
            "Cache-Control": "no-cache",
        }
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._lock = asyncio.Lock()  # one movement at a time so stops land in order
        self.speed = speed

    async def _request(self, path: str) -> str:
        url = URL(f"{self._base}/{path}", encoded=True)
        try:
            async with self._session.get(
                url, headers=self._headers, timeout=self._timeout
            ) as resp:
                body = (await resp.text(encoding="utf-8", errors="replace")).strip()
                status = resp.status
        except (aiohttp.ClientError, TimeoutError) as err:
            raise HipcamError(f"cannot reach camera: {err or type(err).__name__}") from err
        if status == 401:
            raise HipcamAuthError("invalid username or password")
        if status != 200:
            raise HipcamError(f"HTTP {status}: {body}")
        if _ERROR_RE.search(body):
            raise HipcamError(f"camera said: {body}")
        return body

    async def _get_vars(self, cmd: str) -> dict[str, str]:
        return dict(_VAR_RE.findall(await self._request(f"param.cgi?cmd={cmd}")))

    async def server_info(self) -> dict[str, str]:
        """Model / firmware info (read-only)."""
        return await self._get_vars("getserverinfo")

    async def motor_info(self) -> dict[str, str]:
        """Motor settings incl. power-on / alarm preset indexes (read-only)."""
        return await self._get_vars("getmotorattr")

    async def _cmd(self, action: str, speed: int | None = None) -> None:
        if action not in ACTIONS:
            raise ValueError(f"unknown action {action!r}")
        await self._request(
            f"ptzctrl.cgi?-step=0&-act={action}&-speed={speed or self.speed}"
        )

    async def command(self, action: str, speed: int | None = None) -> None:
        """Send a raw action (directions keep moving until stop())."""
        if action == "stop":
            return await self.stop()
        async with self._lock:
            await self._cmd(action, speed)

    async def stop(self) -> None:
        """Stop movement (never waits behind a running move)."""
        await self._cmd("stop")

    async def move(self, direction: str, ms: int = 300, speed: int | None = None) -> None:
        """Move for `ms` milliseconds then stop. Stop is always sent."""
        async with self._lock:
            try:
                await self._cmd(direction, speed)
                await asyncio.sleep(ms / 1000)
            finally:
                await self._cmd("stop")

    async def _preset(self, act: str, status: int, slot: int) -> None:
        if int(slot) < 1:
            raise ValueError("preset slots are 1-based")
        async with self._lock:
            await self._request(
                f"param.cgi?cmd=preset&-act={act}&-status={status}&-number={int(slot) - 1}"
            )

    async def goto_preset(self, slot: int) -> None:
        """Move to a saved preset (1-based slot, same as the web UI)."""
        await self._preset("goto", 1, slot)

    async def set_preset(self, slot: int) -> None:
        """Save current position to a preset slot."""
        await self._preset("set", 1, slot)

    async def remove_preset(self, slot: int) -> None:
        """Delete a preset slot."""
        await self._preset("set", 0, slot)
