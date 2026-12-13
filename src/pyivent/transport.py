"""Asyncio UDP datagram transport with injectable raw socket support."""

from __future__ import annotations

import asyncio
import logging
import socket
from collections.abc import Callable

from pyivent.exceptions import IVentConnectionError
from pyivent.models import DEFAULT_PORT

_LOGGER = logging.getLogger(__name__)

Address = tuple[str, int]
DatagramCallback = Callable[[bytes, Address], None]


def create_udp_socket(
    local_addr: Address = ("0.0.0.0", DEFAULT_PORT),
    *,
    allow_broadcast: bool = True,
    reuse_port: bool = False,
) -> socket.socket:
    """Create and bind a non-blocking IPv4 UDP socket suitable for asyncio."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if reuse_port and hasattr(socket, "SO_REUSEPORT"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        if allow_broadcast:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setblocking(False)
        sock.bind(local_addr)
    except Exception:
        sock.close()
        raise
    return sock


class _DatagramProtocol(asyncio.DatagramProtocol):
    """Internal asyncio DatagramProtocol adapter."""

    def __init__(self, on_datagram: DatagramCallback) -> None:
        self._on_datagram = on_datagram

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self._on_datagram(data, addr)

    def error_received(self, exc: Exception) -> None:
        _LOGGER.debug("UDP transport error received: %s", exc)


class UdpTransport:
    """Thin wrapper over asyncio.DatagramTransport with optional injected socket."""

    def __init__(
        self,
        on_datagram: DatagramCallback,
        *,
        local_addr: Address = ("0.0.0.0", DEFAULT_PORT),
        sock: socket.socket | None = None,
        allow_broadcast: bool = True,
        loop: asyncio.AbstractEventLoop | None = None,
    ) -> None:
        self._on_datagram = on_datagram
        self._local_addr = local_addr
        self._external_sock = sock
        self._allow_broadcast = allow_broadcast
        self._loop = loop
        self._transport: asyncio.DatagramTransport | None = None

    @property
    def is_open(self) -> bool:
        """Return True while the underlying datagram transport is open."""
        return self._transport is not None and not self._transport.is_closing()

    @property
    def sockname(self) -> Address | None:
        """Return the bound (host, port) of the active socket, if open."""
        if self._transport is None:
            return None
        info = self._transport.get_extra_info("sockname")
        if isinstance(info, tuple) and len(info) >= 2:
            return (str(info[0]), int(info[1]))
        return None

    async def start(self) -> None:
        """Attach the datagram protocol to the event loop."""
        if self.is_open:
            return
        loop = self._loop or asyncio.get_running_loop()
        sock = (
            self._external_sock
            if self._external_sock is not None
            else create_udp_socket(
                self._local_addr,
                allow_broadcast=self._allow_broadcast,
            )
        )
        try:
            transport, _ = await loop.create_datagram_endpoint(
                lambda: _DatagramProtocol(self._on_datagram),
                sock=sock,
            )
        except Exception:
            if self._external_sock is None:
                sock.close()
            raise
        self._transport = transport

    def send(self, data: bytes, addr: Address) -> None:
        """Send a single UDP datagram to (host, port)."""
        if not self.is_open or self._transport is None:
            raise IVentConnectionError("UDP transport is not open")
        self._transport.sendto(data, addr)

    def close(self) -> None:
        """Close the underlying datagram transport."""
        if self._transport is not None:
            self._transport.close()
            self._transport = None
