"""Listen for the first valid GroupState when the location id is unknown."""

from __future__ import annotations

import asyncio
import ipaddress
import socket

from pyivent.codec import MessageType, decode_datagram
from pyivent.exceptions import IVentProtocolError
from pyivent.models import AutoDiscoverResult
from pyivent.transport import Address, UdpTransport


def _ipv4_source_host(addr: tuple[object, ...]) -> str | None:
    """Return the UDP source host when it is a dotted IPv4 address."""
    if not addr:
        return None
    source_host = str(addr[0])
    try:
        ipaddress.IPv4Address(source_host)
    except ValueError:
        return None
    return source_host


def _capture_group_state(
    data: bytes,
    addr: tuple[object, ...],
) -> AutoDiscoverResult | None:
    """Return a capture when data is a usable type-6 GroupState from IPv4."""
    source_host = _ipv4_source_host(addr)
    if source_host is None:
        return None

    try:
        datagram = decode_datagram(data)
    except IVentProtocolError:
        return None

    if datagram.type != int(MessageType.GROUP_STATE) or not datagram.HasField(
        "announce"
    ):
        return None

    announce = datagram.announce
    if announce.WhichOneof("payload") != "group_state":
        return None
    if not announce.HasField("location_id"):
        return None

    location_id = int(announce.location_id)
    if location_id <= 0:
        return None
    return AutoDiscoverResult(location_id=location_id, source_host=source_host)


async def auto_discover(
    *,
    timeout: float,  # noqa: ASYNC109
    sock: socket.socket,
) -> AutoDiscoverResult:
    """Listen on the required UDP socket for the first valid GroupState.

    Returns the location id and UDP source host of that datagram. Raises
    TimeoutError when the caller-supplied wait ends with no valid GroupState.

    The caller must pass an already-bound socket. This call never creates or
    duplicates a socket. After the listen starts, UdpTransport.close releases
    that socket, matching IVentClient.close. If the listen never started, the
    socket stays open.
    """
    queue: asyncio.Queue[tuple[bytes, Address]] = asyncio.Queue()

    def _on_datagram(data: bytes, addr: Address) -> None:
        queue.put_nowait((data, addr))

    transport = UdpTransport(_on_datagram, sock=sock)
    try:
        await transport.start()
        async with asyncio.timeout(timeout):
            while True:
                data, addr = await queue.get()
                capture = _capture_group_state(data, addr)
                if capture is not None:
                    return capture
    finally:
        started = transport.is_open
        transport.close()
        if started:
            # Transport close releases the socket on the next loop turn.
            # Shield that wait so cancellation cannot skip the close.
            await asyncio.shield(asyncio.sleep(0))
