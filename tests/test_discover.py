from __future__ import annotations

import asyncio
import inspect
import socket
from dataclasses import FrozenInstanceError
from typing import Any
from unittest.mock import MagicMock

import pytest

from pyivent import (
    AutoDiscoverResult,
    GroupStateUpdate,
    IVentClient,
    IVentTimeoutError,
    auto_discover,
)
from pyivent._proto import ivent_pb2
from pyivent.client import IVentClient as ClientClass
from pyivent.codec import (
    PROTOCOL_VERSION,
    MessageType,
    encode_seek,
    remote_control_to_proto,
)
from pyivent.discover import _capture_group_state
from pyivent.models import (
    BypassRotation,
    FanSpeed,
    RemoteControl,
    SpecialMode,
    WorkMode,
    WorkModeFamily,
)
from pyivent.transport import create_udp_socket

LOCATION_ID = 3976804361735287565
OTHER_LOCATION_ID = 1111111111111111111
SOURCE_HOST = "127.0.0.1"
GROUP_ID = 0xAABBCCDD


def _remote() -> RemoteControl:
    return RemoteControl(
        special_mode=SpecialMode.OFF,
        work_mode=WorkMode.HEAT_RECOVERY_MEDIUM,
        bypass_rotation=BypassRotation.FORWARD,
        family=WorkModeFamily.HEAT_RECOVERY,
        speed=FanSpeed.MEDIUM,
    )


def _group_state_bytes(
    location_id: int | None = LOCATION_ID,
    *,
    include_location_id: bool = True,
) -> bytes:
    announce = ivent_pb2.Announce(
        group_state=ivent_pb2.GroupState(
            group_id=GROUP_ID,
            remote=remote_control_to_proto(_remote()),
        ),
    )
    if include_location_id and location_id is not None:
        announce.location_id = location_id
    return ivent_pb2.Datagram(
        type=int(MessageType.GROUP_STATE),
        version=PROTOCOL_VERSION,
        announce=announce,
    ).SerializeToString()


def _hello_bytes() -> bytes:
    return ivent_pb2.Datagram(
        type=int(MessageType.HELLO),
        version=PROTOCOL_VERSION,
        announce=ivent_pb2.Announce(
            location_id=LOCATION_ID,
            hello=ivent_pb2.Hello(stamp=1, mac=1, ip=1),
        ),
    ).SerializeToString()


def _type6_hello_bytes() -> bytes:
    return ivent_pb2.Datagram(
        type=int(MessageType.GROUP_STATE),
        version=PROTOCOL_VERSION,
        announce=ivent_pb2.Announce(
            location_id=LOCATION_ID,
            hello=ivent_pb2.Hello(stamp=1, mac=1, ip=1),
        ),
    ).SerializeToString()


def _bound_sock() -> socket.socket:
    return create_udp_socket(("0.0.0.0", 1028), allow_broadcast=True, reuse_port=False)


def _send(data: bytes, *, source_port: int = 0) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind((SOURCE_HOST, source_port))
        sock.sendto(data, (SOURCE_HOST, 1028))
    finally:
        sock.close()


async def _wait_until_listening() -> None:
    # The caller binds the socket before auto_discover starts, so wait until
    # the listen task has opened the transport.
    for _ in range(20):
        await asyncio.sleep(0)
    await asyncio.sleep(0.01)


def _assert_port_released() -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", 1028))
    finally:
        sock.close()


def _assert_socket_closed(sock: socket.socket) -> None:
    assert sock.fileno() == -1
    _assert_port_released()


def _assert_socket_open(sock: socket.socket) -> None:
    assert sock.fileno() != -1
    assert sock.getsockname()[1] == 1028


def test_auto_discover_result_is_exported_and_frozen() -> None:
    from pyivent import AutoDiscoverResult as Exported

    result = Exported(location_id=LOCATION_ID, source_host="192.0.2.10")
    assert result.location_id == LOCATION_ID
    assert result.source_host == "192.0.2.10"
    with pytest.raises(FrozenInstanceError):
        result.location_id = 1  # type: ignore[misc]


def test_auto_discover_requires_timeout_and_sock() -> None:
    from pyivent import auto_discover as exported

    signature = inspect.signature(exported)
    timeout = signature.parameters["timeout"]
    sock = signature.parameters["sock"]
    assert list(signature.parameters) == ["timeout", "sock"]
    assert timeout.kind is inspect.Parameter.KEYWORD_ONLY
    assert timeout.default is inspect.Parameter.empty
    assert sock.kind is inspect.Parameter.KEYWORD_ONLY
    assert sock.default is inspect.Parameter.empty
    assert inspect.iscoroutinefunction(exported)


async def test_missing_sock_does_not_create_a_socket(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[object] = []

    def spy_create(*_args: object, **_kwargs: object) -> socket.socket:
        created.append(True)
        raise AssertionError("auto_discover created a socket")

    monkeypatch.setattr("pyivent.transport.create_udp_socket", spy_create)
    with pytest.raises(TypeError):
        await auto_discover(timeout=0.05)  # type: ignore[call-arg]
    assert created == []


def test_capture_accepts_valid_group_state_and_rejects_unusable() -> None:
    capture = _capture_group_state(_group_state_bytes(), ("192.0.2.10", 40000))
    assert capture == AutoDiscoverResult(
        location_id=LOCATION_ID,
        source_host="192.0.2.10",
    )

    assert _capture_group_state(_hello_bytes(), ("192.0.2.10", 1028)) is None
    assert _capture_group_state(b"\xff\xff\xff\xff", ("192.0.2.10", 1028)) is None
    assert _capture_group_state(_group_state_bytes(0), ("192.0.2.10", 1028)) is None
    assert (
        _capture_group_state(
            _group_state_bytes(include_location_id=False),
            ("192.0.2.10", 1028),
        )
        is None
    )
    assert _capture_group_state(_type6_hello_bytes(), ("192.0.2.10", 1028)) is None
    assert _capture_group_state(_group_state_bytes(), ("::1", 1028)) is None


async def test_auto_discover_returns_first_valid_group_state() -> None:
    sock = _bound_sock()
    try:
        task = asyncio.create_task(auto_discover(timeout=1.0, sock=sock))
        await _wait_until_listening()
        _send(_group_state_bytes())
        result = await task
        assert result.location_id == LOCATION_ID
        assert result.source_host == SOURCE_HOST
        _assert_socket_closed(sock)
    finally:
        sock.close()


async def test_later_group_state_does_not_replace_first_capture() -> None:
    sock = _bound_sock()
    try:
        task = asyncio.create_task(auto_discover(timeout=1.0, sock=sock))
        await _wait_until_listening()
        _send(_group_state_bytes(LOCATION_ID))
        _send(_group_state_bytes(OTHER_LOCATION_ID))
        result = await task
        assert result.location_id == LOCATION_ID
        assert result.source_host == SOURCE_HOST
    finally:
        sock.close()


async def test_unusable_datagrams_keep_the_wait_open() -> None:
    sock = _bound_sock()
    try:
        task = asyncio.create_task(auto_discover(timeout=1.0, sock=sock))
        await _wait_until_listening()
        _send(_hello_bytes())
        _send(b"\xff\xff\xff\xff")
        _send(_group_state_bytes(0))
        _send(_group_state_bytes(include_location_id=False))
        _send(_type6_hello_bytes())
        _send(_group_state_bytes())
        result = await task
        assert result.location_id == LOCATION_ID
        assert result.source_host == SOURCE_HOST
    finally:
        sock.close()


async def test_source_port_other_than_1028_is_accepted() -> None:
    sock = _bound_sock()
    try:
        task = asyncio.create_task(auto_discover(timeout=1.0, sock=sock))
        await _wait_until_listening()
        _send(_group_state_bytes(), source_port=40000)
        result = await task
        assert result.location_id == LOCATION_ID
        assert result.source_host == SOURCE_HOST
    finally:
        sock.close()


async def test_required_socket_is_used_and_sends_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[object] = []
    duplicated: list[object] = []
    sent: list[object] = []
    real_create = create_udp_socket
    real_dup = socket.socket.dup

    def spy_create(*args: object, **kwargs: object) -> socket.socket:
        created.append((args, kwargs))
        return real_create(*args, **kwargs)  # type: ignore[arg-type]

    def spy_dup(self: socket.socket) -> socket.socket:
        duplicated.append(self)
        return real_dup(self)

    loop = asyncio.get_running_loop()
    real_endpoint = loop.create_datagram_endpoint

    async def spy_endpoint(
        protocol_factory: Any,
        *,
        sock: socket.socket,
    ) -> tuple[asyncio.DatagramTransport, asyncio.DatagramProtocol]:
        transport, protocol = await real_endpoint(protocol_factory, sock=sock)
        original_sendto = transport.sendto

        def tracking_sendto(*args: object, **kwargs: object) -> None:
            sent.append(args)
            original_sendto(*args, **kwargs)

        transport.sendto = tracking_sendto  # type: ignore[method-assign]
        assert sock is listen_sock
        return transport, protocol

    monkeypatch.setattr("pyivent.transport.create_udp_socket", spy_create)
    monkeypatch.setattr(socket.socket, "dup", spy_dup)
    monkeypatch.setattr(loop, "create_datagram_endpoint", spy_endpoint)
    constructed = MagicMock(side_effect=AssertionError("IVentClient constructed"))
    monkeypatch.setattr(ClientClass, "__init__", constructed)

    listen_sock = _bound_sock()
    created.clear()
    try:
        task = asyncio.create_task(auto_discover(timeout=0.2, sock=listen_sock))
        await _wait_until_listening()

        assert listen_sock.getsockname() == ("0.0.0.0", 1028)
        assert listen_sock.getsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST) != 0
        if hasattr(socket, "SO_REUSEPORT"):
            assert listen_sock.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT) == 0
        if hasattr(socket, "IP_PKTINFO"):
            assert listen_sock.getsockopt(socket.IPPROTO_IP, socket.IP_PKTINFO) == 0
        constructed.assert_not_called()
        assert created == []
        assert duplicated == []
        assert sent == []

        with pytest.raises(TimeoutError):
            await task
        assert sent == []
        _assert_socket_closed(listen_sock)
    finally:
        listen_sock.close()


async def test_timeout_raises_timeout_error_and_closes_socket() -> None:
    sock = _bound_sock()
    try:
        with pytest.raises(TimeoutError) as caught:
            await auto_discover(timeout=0.05, sock=sock)
        assert type(caught.value) is TimeoutError
        assert not isinstance(caught.value, IVentTimeoutError)
        _assert_socket_closed(sock)
    finally:
        sock.close()


async def test_cancellation_closes_listen_socket() -> None:
    sock = _bound_sock()
    try:
        task = asyncio.create_task(auto_discover(timeout=5.0, sock=sock))
        await _wait_until_listening()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        _assert_socket_closed(sock)
    finally:
        sock.close()


async def test_failed_transport_start_leaves_socket_open(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sock = _bound_sock()
    loop = asyncio.get_running_loop()

    async def fail_endpoint(*_args: object, **_kwargs: object) -> Any:
        raise OSError("endpoint failed")

    monkeypatch.setattr(loop, "create_datagram_endpoint", fail_endpoint)
    try:
        with pytest.raises(OSError, match="endpoint failed"):
            await auto_discover(timeout=0.2, sock=sock)
        _assert_socket_open(sock)
    finally:
        sock.close()


async def test_discover_still_sends_seek_and_group_state_omits_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.test_client import LOCATION_ID as CLIENT_LOCATION_ID
    from tests.test_client import MockMaster, _wire_mock_network

    master = MockMaster()
    buses, mock_sock = _wire_mock_network(monkeypatch, master)
    pushes: list[GroupStateUpdate] = []

    async with IVentClient(
        CLIENT_LOCATION_ID,
        sock=mock_sock,
        broadcast_addr="192.0.2.255",
        local_ip="192.0.2.20",
        timeout=0.5,
    ) as client:
        client.on_group_state(pushes.append)
        hello = await client.discover()
        assert hello.location_id == CLIENT_LOCATION_ID
        sent = buses[0].sent[0][0]
        seek = encode_seek(location_id=CLIENT_LOCATION_ID, local_ip="192.0.2.20")
        assert sent == seek

        push = _group_state_bytes(CLIENT_LOCATION_ID)
        buses[0].deliver(push)
        await asyncio.sleep(0)
        assert len(pushes) == 1
        assert not hasattr(pushes[0], "source_host")
        assert set(GroupStateUpdate.__dataclass_fields__) == {
            "location_id",
            "group_id",
            "remote",
        }


def test_ivent_client_still_requires_location_id() -> None:
    with pytest.raises(TypeError):
        IVentClient()  # type: ignore[call-arg]


async def test_auto_discover_does_not_call_discover(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        IVentClient,
        "__init__",
        MagicMock(side_effect=AssertionError("IVentClient constructed")),
    )
    monkeypatch.setattr(
        IVentClient,
        "discover",
        MagicMock(side_effect=AssertionError("discover() called")),
    )

    sock = _bound_sock()
    try:
        task = asyncio.create_task(auto_discover(timeout=1.0, sock=sock))
        await _wait_until_listening()
        _send(_group_state_bytes())
        result = await task
        assert result.location_id == LOCATION_ID
    finally:
        sock.close()
