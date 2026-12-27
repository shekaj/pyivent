"""Async UDP client for local control of an i-Vent location."""

from __future__ import annotations

import asyncio
import logging
import secrets
import socket
import time
from collections.abc import Callable, Generator
from typing import Any, Self

from pyivent._proto import ivent_pb2
from pyivent.codec import (
    RPC_DIRECTION_RESPONSE,
    MessageType,
    decode_datagram,
    device_list_from_proto,
    encode_device_list_request,
    encode_group_detail_request,
    encode_group_list_request,
    encode_master_info_request,
    encode_modify_device_request,
    encode_modify_group_request,
    encode_network_hash_request,
    encode_seek,
    encode_slave_ping_request,
    encode_time_config_request,
    group_detail_from_proto,
    group_list_from_proto,
    group_state_from_proto,
    hello_from_proto,
    master_info_from_proto,
    time_config_from_proto,
)
from pyivent.exceptions import (
    IVentAckError,
    IVentConnectionError,
    IVentProtocolError,
    IVentTimeoutError,
)
from pyivent.models import (
    DEFAULT_PORT,
    BuzzerWorkMode,
    Device,
    Group,
    GroupDetail,
    GroupStateUpdate,
    Hello,
    LedWorkMode,
    MasterInfo,
    RemoteControl,
    SlavePingFlag,
    TimeConfig,
)
from pyivent.transport import Address, UdpTransport

_LOGGER = logging.getLogger(__name__)

_GROUP_MODIFY_EMPTY = "ModifyGroup requires at least one field to write"
_DEVICE_MODIFY_EMPTY = "ModifyDevice requires at least one field to write"


class GroupModify:
    """Awaitable builder for a ModifyGroup (0x1112) write."""

    def __init__(self, client: IVentClient, group_id: int) -> None:
        self._client = client
        self._group_id = group_id
        self._remote: RemoteControl | None = None
        self._led_mode: LedWorkMode | int | None = None
        self._buzzer_mode: BuzzerWorkMode | int | None = None
        # ModifyGroup.mask bit N = field N; group_id (field 1) is always present.
        self._mask = 1 << 1

    def with_remote(self, remote: RemoteControl) -> Self:
        self._remote = remote
        self._mask |= 1 << 8
        return self

    def with_led(self, mode: LedWorkMode | int) -> Self:
        self._led_mode = mode
        self._mask |= 1 << 6
        return self

    def with_buzzer(self, mode: BuzzerWorkMode | int) -> Self:
        self._buzzer_mode = mode
        self._mask |= 1 << 7
        return self

    @property
    def mask(self) -> int:
        return self._mask

    def __await__(self) -> Generator[Any, None, None]:
        return self._send().__await__()

    async def _send(self) -> None:
        if (
            self._remote is None
            and self._led_mode is None
            and self._buzzer_mode is None
        ):
            raise ValueError(_GROUP_MODIFY_EMPTY)
        client = self._client
        group_id = self._group_id
        remote = self._remote
        led_mode = None if self._led_mode is None else int(self._led_mode)
        buzzer_mode = None if self._buzzer_mode is None else int(self._buzzer_mode)
        mask = self._mask
        rpc = await client._rpc_call(
            build_request=lambda req_id, mac, now: encode_modify_group_request(
                location_id=client.location_id,
                request_id=req_id,
                master_mac=mac,
                unix_seconds=now,
                group_id=group_id,
                remote=remote,
                led_mode=led_mode,
                buzzer_mode=buzzer_mode,
                mask=mask,
            ),
            expected_type=MessageType.ACK_RESP,
            expected_body="ack",
        )
        if rpc.ack.status != 0:
            raise IVentAckError(rpc.ack.status)


class DeviceModify:
    """Awaitable builder for a ModifyDevice (0x1106) write."""

    def __init__(self, client: IVentClient, device: Device) -> None:
        self._client = client
        self._device = device
        self._reverse_flow: bool | None = None
        self._mask = 0

    def with_reverse_flow(self, reverse_flow: bool) -> Self:
        self._reverse_flow = reverse_flow
        self._mask |= 1 << 1
        return self

    @property
    def mask(self) -> int:
        return self._mask

    def __await__(self) -> Generator[Any, None, None]:
        return self._send().__await__()

    async def _send(self) -> None:
        if self._reverse_flow is None:
            raise ValueError(_DEVICE_MODIFY_EMPTY)
        device = self._device
        if not device.ip or device.ip in {"0.0.0.0", "255.255.255.255"}:
            raise IVentConnectionError(
                f"Device {device.mac} has no usable LAN IP for ModifyDevice"
            )
        client = self._client
        reverse_flow = self._reverse_flow
        mask = self._mask
        rpc = await client._rpc_call(
            build_request=lambda req_id, mac, now: encode_modify_device_request(
                location_id=client.location_id,
                request_id=req_id,
                device_mac=mac,
                unix_seconds=now,
                reverse_flow=reverse_flow,
                mask=mask,
            ),
            expected_type=MessageType.ACK_RESP,
            expected_body="ack",
            host=device.ip,
            dest_mac=device.mac,
        )
        if rpc.ack.status != 0:
            raise IVentAckError(rpc.ack.status)


def _detect_local_ip(target_host: str = "192.0.2.1") -> str:
    """Best-effort local IPv4 address via routing table lookup (no packet sent)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect((target_host, DEFAULT_PORT))
        return str(sock.getsockname()[0])
    except OSError:
        return "0.0.0.0"
    finally:
        sock.close()


class IVentClient:
    """Async client for communicating with an i-Vent location master over UDP."""

    def __init__(
        self,
        location_id: int,
        *,
        master_ip: str | None = None,
        master_mac: str | None = None,
        local_addr: Address = ("0.0.0.0", DEFAULT_PORT),
        broadcast_addr: str = "255.255.255.255",
        port: int = DEFAULT_PORT,
        local_ip: str | None = None,
        sock: socket.socket | None = None,
        timeout: float = 3.0,
        retries: int = 2,
        deduplicate_pushes: bool = True,
        deduplicate_window: float = 1.0,
        loop: asyncio.AbstractEventLoop | None = None,
        clock: Callable[[], int] | None = None,
    ) -> None:
        self.location_id = location_id
        self.master_ip = master_ip
        self.master_mac = master_mac
        self.broadcast_addr = broadcast_addr
        self.port = port
        self._local_ip = local_ip
        self._timeout = timeout
        self._retries = retries
        self._deduplicate_pushes = deduplicate_pushes
        self._deduplicate_window = deduplicate_window
        self._loop = loop
        self._clock = clock or (lambda: int(time.time()))

        self._transport = UdpTransport(
            self._handle_datagram,
            local_addr=local_addr,
            sock=sock,
            loop=loop,
        )
        self._pending: dict[int, asyncio.Future[ivent_pb2.Datagram]] = {}
        self._hello_waiters: list[asyncio.Future[Hello]] = []
        self._group_state_callbacks: list[Callable[[GroupStateUpdate], None]] = []
        self._hello_callbacks: list[Callable[[Hello], None]] = []
        self._last_group_push: dict[int, tuple[bytes, float]] = {}

    @property
    def is_connected(self) -> bool:
        """Return True when the UDP transport is open."""
        return self._transport.is_open

    @property
    def sockname(self) -> Address | None:
        """Return the active socket's bound (host, port)."""
        return self._transport.sockname

    async def start(self) -> None:
        """Open the UDP socket and begin receiving datagrams."""
        await self._transport.start()

    async def close(self) -> None:
        """Close the UDP socket and cancel all pending RPC/discovery waiters."""
        self._transport.close()
        for future in self._pending.values():
            if not future.done():
                future.cancel()
        self._pending.clear()
        for waiter in self._hello_waiters:
            if not waiter.done():
                waiter.cancel()
        self._hello_waiters.clear()

    async def __aenter__(self) -> Self:
        await self.start()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.close()

    def on_group_state(
        self,
        callback: Callable[[GroupStateUpdate], None],
    ) -> Callable[[], None]:
        """Register a listener for type-6 GroupState broadcasts; returns unsubscribe."""
        self._group_state_callbacks.append(callback)

        def _unsubscribe() -> None:
            if callback in self._group_state_callbacks:
                self._group_state_callbacks.remove(callback)

        return _unsubscribe

    def on_hello(
        self,
        callback: Callable[[Hello], None],
    ) -> Callable[[], None]:
        """Register a listener for type-2 Hello beacons; returns unsubscribe."""
        self._hello_callbacks.append(callback)

        def _unsubscribe() -> None:
            if callback in self._hello_callbacks:
                self._hello_callbacks.remove(callback)

        return _unsubscribe

    async def discover(
        self,
        *,
        broadcast_addr: str | None = None,
    ) -> Hello:
        """Broadcast a type-1 Seek and wait for the master's type-2 Hello."""
        if not self.is_connected:
            raise IVentConnectionError("Client is not started; call start() first")

        loop = self._loop or asyncio.get_running_loop()
        waiter: asyncio.Future[Hello] = loop.create_future()
        self._hello_waiters.append(waiter)

        seek_ip = self._local_ip or _detect_local_ip()
        payload = encode_seek(location_id=self.location_id, local_ip=seek_ip)
        target = (broadcast_addr or self.broadcast_addr, self.port)

        try:
            self._transport.send(payload, target)
            async with asyncio.timeout(self._timeout):
                hello = await waiter
        except TimeoutError as err:
            raise IVentTimeoutError(
                f"Timed out waiting for Hello for location {self.location_id}"
            ) from err
        finally:
            if waiter in self._hello_waiters:
                self._hello_waiters.remove(waiter)

        self.master_ip = hello.ip
        self.master_mac = hello.mac
        return hello

    async def get_master_info(self) -> MasterInfo:
        """Fetch master identity information (0x0101)."""
        rpc = await self._rpc_call(
            build_request=lambda req_id, mac, now: encode_master_info_request(
                location_id=self.location_id,
                request_id=req_id,
                master_mac=mac,
                unix_seconds=now,
            ),
            expected_type=MessageType.MASTER_INFO_RESP,
            expected_body="master_info",
        )
        return master_info_from_proto(rpc.master_info)

    async def get_groups(self, *, offset: int = 0, limit: int = 16) -> list[Group]:
        """Fetch all groups in the location (0x010B)."""
        rpc = await self._rpc_call(
            build_request=lambda req_id, mac, now: encode_group_list_request(
                location_id=self.location_id,
                request_id=req_id,
                master_mac=mac,
                unix_seconds=now,
                offset=offset,
                limit=limit,
            ),
            expected_type=MessageType.GROUP_LIST_RESP,
            expected_body="group_list",
        )
        return group_list_from_proto(rpc.group_list)

    async def get_devices(self, *, offset: int = 0, limit: int = 16) -> list[Device]:
        """Fetch all devices in the location (0x010C)."""
        rpc = await self._rpc_call(
            build_request=lambda req_id, mac, now: encode_device_list_request(
                location_id=self.location_id,
                request_id=req_id,
                master_mac=mac,
                unix_seconds=now,
                offset=offset,
                limit=limit,
            ),
            expected_type=MessageType.DEVICE_LIST_RESP,
            expected_body="device_list",
        )
        return device_list_from_proto(rpc.device_list)

    async def get_group_detail(self, group_id: int) -> GroupDetail:
        """Fetch one group's detail including LED/buzzer (0x0113)."""
        rpc = await self._rpc_call(
            build_request=lambda req_id, mac, now: encode_group_detail_request(
                location_id=self.location_id,
                request_id=req_id,
                master_mac=mac,
                unix_seconds=now,
                group_id=group_id,
            ),
            expected_type=MessageType.GROUP_DETAIL_RESP,
            expected_body="group_detail",
        )
        return group_detail_from_proto(rpc.group_detail)

    async def get_network_hash(self) -> int:
        """Fetch the location's LAN network_hash (0x0117)."""
        rpc = await self._rpc_call(
            build_request=lambda req_id, mac, now: encode_network_hash_request(
                location_id=self.location_id,
                request_id=req_id,
                master_mac=mac,
                unix_seconds=now,
            ),
            expected_type=MessageType.NETWORK_HASH_RESP,
            expected_body="network_hash",
        )
        return int(rpc.network_hash.hash)

    async def get_time_config(self) -> TimeConfig:
        """Fetch the master's POSIX time-zone configuration (0x0119)."""
        rpc = await self._rpc_call(
            build_request=lambda req_id, mac, now: encode_time_config_request(
                location_id=self.location_id,
                request_id=req_id,
                master_mac=mac,
                unix_seconds=now,
            ),
            expected_type=MessageType.TIME_CONFIG_RESP,
            expected_body="time_config",
        )
        return time_config_from_proto(rpc.time_config)

    def modify_group(self, group_id: int) -> GroupModify:
        """Start a fluent ModifyGroup (0x1112) write; chain with_* then await."""
        return GroupModify(self, group_id)

    def modify_device(self, device: Device) -> DeviceModify:
        """Start a fluent ModifyDevice (0x1106) write; chain with_* then await."""
        return DeviceModify(self, device)

    async def identify_device(self, device: Device) -> None:
        """Blink/identify a device via SlavePing flag=1; unicast to device.ip."""
        await self._slave_ping(device, SlavePingFlag.IDENTIFY)

    async def mark_filter_cleaned(self, device: Device) -> None:
        """Mark filter cleaned via SlavePing flag=18; unicast to device.ip."""
        await self._slave_ping(device, SlavePingFlag.FILTER_CLEANED)

    async def _slave_ping(
        self,
        device: Device,
        flag: SlavePingFlag | int,
    ) -> None:
        if not device.ip or device.ip in {"0.0.0.0", "255.255.255.255"}:
            raise IVentConnectionError(
                f"Device {device.mac} has no usable LAN IP for SlavePing"
            )
        rpc = await self._rpc_call(
            build_request=lambda req_id, mac, now: encode_slave_ping_request(
                location_id=self.location_id,
                request_id=req_id,
                device_mac=mac,
                unix_seconds=now,
                flag=int(flag),
            ),
            expected_type=MessageType.ACK_RESP,
            expected_body="ack",
            host=device.ip,
            dest_mac=device.mac,
        )
        if rpc.ack.status != 0:
            raise IVentAckError(rpc.ack.status)

    def _require_connected(self) -> None:
        if not self.is_connected:
            raise IVentConnectionError("Client is not started; call start() first")

    def _require_master(self) -> tuple[str, str]:
        self._require_connected()
        if self.master_ip is None or self.master_mac is None:
            raise IVentConnectionError(
                "Master endpoint unknown; call discover() or pass "
                "master_ip and master_mac"
            )
        return self.master_ip, self.master_mac

    def _next_request_id(self) -> int:
        while True:
            request_id = secrets.randbits(32)
            if request_id not in self._pending:
                return request_id

    async def _rpc_call(
        self,
        *,
        build_request: Callable[[int, str, int], bytes],
        expected_type: MessageType,
        expected_body: str,
        host: str | None = None,
        dest_mac: str | None = None,
    ) -> ivent_pb2.Rpc:
        if host is None or dest_mac is None:
            host, dest_mac = self._require_master()
        else:
            self._require_connected()

        loop = self._loop or asyncio.get_running_loop()
        target = (host, self.port)

        attempts = self._retries + 1
        last_err: TimeoutError | None = None

        for _ in range(attempts):
            request_id = self._next_request_id()
            future: asyncio.Future[ivent_pb2.Datagram] = loop.create_future()
            self._pending[request_id] = future
            payload = build_request(request_id, dest_mac, self._clock())

            try:
                self._transport.send(payload, target)
                async with asyncio.timeout(self._timeout):
                    datagram = await future
            except TimeoutError as err:
                last_err = err
                continue
            finally:
                self._pending.pop(request_id, None)

            if datagram.type != int(expected_type):
                raise IVentProtocolError(
                    f"Expected response type 0x{int(expected_type):04X}, "
                    f"got 0x{datagram.type:04X}"
                )
            if datagram.WhichOneof("payload") != "rpc":
                raise IVentProtocolError("Response datagram missing rpc payload")
            if datagram.rpc.WhichOneof("body") != expected_body:
                raise IVentProtocolError(
                    f"Expected rpc body {expected_body!r}, "
                    f"got {datagram.rpc.WhichOneof('body')!r}"
                )
            return datagram.rpc

        raise IVentTimeoutError(
            f"RPC 0x{int(expected_type):04X} timed out after {attempts} attempt(s)"
        ) from last_err

    def _handle_datagram(self, data: bytes, addr: Address) -> None:
        try:
            datagram = decode_datagram(data)
        except IVentProtocolError:
            _LOGGER.debug("Ignoring malformed datagram from %s (%dB)", addr, len(data))
            return

        payload_kind = datagram.WhichOneof("payload")
        if payload_kind == "announce":
            self._handle_announce(datagram, data)
        elif payload_kind == "rpc":
            self._handle_rpc(datagram)

    def _handle_announce(self, datagram: ivent_pb2.Datagram, raw: bytes) -> None:
        announce = datagram.announce
        if announce.location_id != self.location_id:
            return

        kind = announce.WhichOneof("payload")
        if datagram.type == int(MessageType.HELLO) and kind == "hello":
            hello = hello_from_proto(announce)
            for waiter in list(self._hello_waiters):
                if not waiter.done():
                    waiter.set_result(hello)
            for hello_cb in list(self._hello_callbacks):
                try:
                    hello_cb(hello)
                except Exception:
                    _LOGGER.exception("Error in Hello callback")
        elif datagram.type == int(MessageType.GROUP_STATE) and kind == "group_state":
            group_id = announce.group_state.group_id
            if self._deduplicate_pushes:
                now = time.monotonic()
                prev = self._last_group_push.get(group_id)
                if (
                    prev is not None
                    and prev[0] == raw
                    and (now - prev[1]) <= self._deduplicate_window
                ):
                    return
                self._last_group_push[group_id] = (raw, now)

            update = group_state_from_proto(announce)
            for state_cb in list(self._group_state_callbacks):
                try:
                    state_cb(update)
                except Exception:
                    _LOGGER.exception("Error in GroupState callback")

    def _handle_rpc(self, datagram: ivent_pb2.Datagram) -> None:
        rpc = datagram.rpc
        if rpc.location_id != self.location_id:
            return
        if rpc.direction != RPC_DIRECTION_RESPONSE:
            return
        future = self._pending.get(rpc.request_id)
        if future is not None and not future.done():
            future.set_result(datagram)
