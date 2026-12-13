from __future__ import annotations

import asyncio
import socket
from typing import Any
from unittest.mock import MagicMock

import pytest

from pyivent.exceptions import IVentConnectionError
from pyivent.transport import Address, UdpTransport, create_udp_socket


class MockDatagramTransport(asyncio.DatagramTransport):
    """In-memory mock asyncio.DatagramTransport (zero OS sockets)."""

    def __init__(self, sockname: Address = ("192.0.2.20", 1028)) -> None:
        self._sockname = sockname
        self._closing = False
        self.sent: list[tuple[bytes, Address]] = []

    def is_closing(self) -> bool:
        return self._closing

    def close(self) -> None:
        self._closing = True

    def get_extra_info(self, name: str, default: Any = None) -> Any:
        if name == "sockname":
            return self._sockname
        return default

    def sendto(self, data: bytes | bytearray | memoryview, addr: Any = None) -> None:
        assert addr is not None
        self.sent.append((bytes(data), (str(addr[0]), int(addr[1]))))


def test_create_udp_socket_configures_options_and_binds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_sock = MagicMock(spec=socket.socket)
    monkeypatch.setattr(socket, "socket", MagicMock(return_value=mock_sock))

    sock = create_udp_socket(
        ("192.0.2.20", 1028), allow_broadcast=True, reuse_port=True
    )
    assert sock is mock_sock
    mock_sock.setsockopt.assert_any_call(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    mock_sock.setsockopt.assert_any_call(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        mock_sock.setsockopt.assert_any_call(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    mock_sock.setblocking.assert_called_once_with(False)
    mock_sock.bind.assert_called_once_with(("192.0.2.20", 1028))


def test_create_udp_socket_closes_on_bind_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_sock = MagicMock(spec=socket.socket)
    mock_sock.bind.side_effect = OSError("address in use")
    monkeypatch.setattr(socket, "socket", MagicMock(return_value=mock_sock))

    with pytest.raises(OSError, match="address in use"):
        create_udp_socket(("0.0.0.0", 1028))
    mock_sock.close.assert_called_once()


async def test_udp_transport_lifecycle_with_injected_socket(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    received: list[tuple[bytes, Address]] = []
    mock_sock = MagicMock(spec=socket.socket)
    mock_dt = MockDatagramTransport(("192.0.2.20", 1028))
    captured: dict[str, Any] = {}

    async def fake_create_datagram_endpoint(
        protocol_factory: Any,
        *,
        sock: socket.socket,
    ) -> tuple[asyncio.DatagramTransport, asyncio.DatagramProtocol]:
        protocol = protocol_factory()
        captured["protocol"] = protocol
        captured["sock"] = sock
        return mock_dt, protocol

    loop = asyncio.get_running_loop()
    monkeypatch.setattr(loop, "create_datagram_endpoint", fake_create_datagram_endpoint)

    transport = UdpTransport(
        lambda data, addr: received.append((data, addr)),
        sock=mock_sock,
        loop=loop,
    )
    assert not transport.is_open
    assert transport.sockname is None

    with pytest.raises(IVentConnectionError):
        transport.send(b"hello", ("192.0.2.10", 1028))

    await transport.start()
    assert transport.is_open
    assert transport.sockname == ("192.0.2.20", 1028)
    assert captured["sock"] is mock_sock

    # Idempotent start
    await transport.start()

    transport.send(b"ping", ("192.0.2.10", 1028))
    assert mock_dt.sent == [(b"ping", ("192.0.2.10", 1028))]

    captured["protocol"].datagram_received(b"pong", ("192.0.2.10", 1028))
    assert received == [(b"pong", ("192.0.2.10", 1028))]

    # error_received does not raise
    captured["protocol"].error_received(OSError("icmp unreachable"))

    transport.close()
    assert not transport.is_open
    assert mock_dt.is_closing()


async def test_udp_transport_closes_owned_socket_if_endpoint_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owned_sock = MagicMock(spec=socket.socket)
    monkeypatch.setattr(
        "pyivent.transport.create_udp_socket", MagicMock(return_value=owned_sock)
    )

    async def failing_endpoint(*args: Any, **kwargs: Any) -> Any:
        raise OSError("loop error")

    loop = asyncio.get_running_loop()
    monkeypatch.setattr(loop, "create_datagram_endpoint", failing_endpoint)

    transport = UdpTransport(lambda _d, _a: None, loop=loop)
    with pytest.raises(OSError, match="loop error"):
        await transport.start()

    owned_sock.close.assert_called_once()
