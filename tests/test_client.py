from __future__ import annotations

import asyncio
import socket
from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest

from const import (
    MODIFY_DEVICE_REVERSE_FLOW_MASK,
    MODIFY_GROUP_BUZZER_MASK,
    MODIFY_GROUP_ID_ONLY_MASK,
    MODIFY_GROUP_LED_BUZZER_MASK,
    MODIFY_GROUP_LED_MASK,
    MODIFY_GROUP_REMOTE_MASK,
)
from pyivent import (
    BuzzerWorkMode,
    BypassRotation,
    Device,
    DeviceStatus,
    FanSpeed,
    FirmwareVersion,
    GroupStateUpdate,
    Hello,
    IVentAckError,
    IVentClient,
    IVentConnectionError,
    IVentProtocolError,
    IVentTimeoutError,
    LedWorkMode,
    RemoteControl,
    SpecialMode,
    WorkMode,
    WorkModeFamily,
)
from pyivent._proto import ivent_pb2
from pyivent.codec import (
    PROTOCOL_VERSION,
    RPC_DIRECTION_RESPONSE,
    MessageType,
    decode_datagram,
    ipv4_to_fixed32,
    mac_to_int,
    remote_control_to_proto,
)
from pyivent.transport import Address

LOCATION_ID = 0x1122334455667788
MASTER_MAC = "02:00:00:00:00:01"
SLAVE_MAC = "02:00:00:00:00:02"
MASTER_IP = "192.0.2.10"
SLAVE_IP = "192.0.2.11"
CLIENT_IP = "192.0.2.20"
GROUP_ID = 0xAABBCCDD


class InMemoryBusTransport(asyncio.DatagramTransport):
    """In-memory mock DatagramTransport routed to a Python handler (no OS sockets)."""

    def __init__(
        self,
        loop: asyncio.AbstractEventLoop,
        protocol: asyncio.DatagramProtocol,
        handler: Callable[[bytes, Address, InMemoryBusTransport], None],
        sockname: Address = (CLIENT_IP, 1028),
    ) -> None:
        self._loop = loop
        self._protocol = protocol
        self._handler = handler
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
        payload = bytes(data)
        target = (str(addr[0]), int(addr[1]))
        self.sent.append((payload, target))
        self._handler(payload, target, self)

    def deliver(self, data: bytes, addr: Address = (MASTER_IP, 1028)) -> None:
        """Schedule a datagram delivery to the client protocol on the event loop."""
        if not self._closing:
            self._loop.call_soon(self._protocol.datagram_received, data, addr)


class MockMaster:
    """Pure in-memory mock i-Vent master responder for deterministic CI tests."""

    def __init__(self) -> None:
        self.ack_status = 0
        self.drop_next = 0
        self.drop_all = False
        self.network_hash = 0xCAFEBABE12345678
        self.led_mode = LedWorkMode.OFF
        self.buzzer_mode = BuzzerWorkMode.OFF
        self.remote = RemoteControl(
            special_mode=SpecialMode.OFF,
            work_mode=WorkMode.HEAT_RECOVERY_MEDIUM,
            bypass_rotation=BypassRotation.FORWARD,
            family=WorkModeFamily.HEAT_RECOVERY,
            speed=FanSpeed.MEDIUM,
            special_mode_ends_at=0,
            work_mode_changed_at=1700000000,
            current_mode_duration_in=65,
            current_mode_duration_out=65,
        )
        self.received_modify: list[ivent_pb2.ModifyGroup] = []
        self.received_modify_device: list[ivent_pb2.ModifyDevice] = []
        self.received_slave_pings: list[ivent_pb2.SlavePing] = []
        self.override_response: Callable[[ivent_pb2.Datagram], bytes] | None = None

    def handle(
        self,
        data: bytes,
        _target: Address,
        bus: InMemoryBusTransport,
    ) -> None:
        if self.drop_all:
            return
        if self.drop_next > 0:
            self.drop_next -= 1
            return

        dg = decode_datagram(data)
        if self.override_response is not None:
            bus.deliver(self.override_response(dg))
            return

        if dg.type == int(MessageType.SEEK):
            reply = ivent_pb2.Datagram(
                type=int(MessageType.HELLO),
                version=PROTOCOL_VERSION,
                announce=ivent_pb2.Announce(
                    location_id=LOCATION_ID,
                    hello=ivent_pb2.Hello(
                        stamp=1700000000,
                        mac=mac_to_int(MASTER_MAC),
                        ip=ipv4_to_fixed32(MASTER_IP),
                    ),
                ),
            )
            bus.deliver(reply.SerializeToString())
            return

        if dg.WhichOneof("payload") != "rpc":
            return

        rpc = dg.rpc
        base_rpc: dict[str, Any] = {
            "location_id": LOCATION_ID,
            "request_id": rpc.request_id,
            "reserved": 0,
            "source_node": mac_to_int(MASTER_MAC),
            "dest_node": 0,
            "unix_seconds": rpc.unix_seconds,
            "direction": RPC_DIRECTION_RESPONSE,
        }

        if dg.type == int(MessageType.MASTER_INFO_REQ):
            reply = ivent_pb2.Datagram(
                type=int(MessageType.MASTER_INFO_RESP),
                version=PROTOCOL_VERSION,
                rpc=ivent_pb2.Rpc(
                    **base_rpc,
                    master_info=ivent_pb2.MasterInfo(
                        mac=mac_to_int(MASTER_MAC),
                        role=2,
                        firmware_version=204070000,
                        version_string="0.001.000",
                        build="v3.4-mock",
                        name="Living Room",
                    ),
                ),
            )
            bus.deliver(reply.SerializeToString())
        elif dg.type == int(MessageType.GROUP_LIST_REQ):
            reply = ivent_pb2.Datagram(
                type=int(MessageType.GROUP_LIST_RESP),
                version=PROTOCOL_VERSION,
                rpc=ivent_pb2.Rpc(
                    **base_rpc,
                    group_list=ivent_pb2.GroupList(
                        count=1,
                        groups=[
                            ivent_pb2.Group(
                                id=GROUP_ID,
                                name="Living Room",
                                remote=remote_control_to_proto(self.remote),
                                live_cycle_a=65,
                                live_cycle_b=65,
                                trailing=0,
                            )
                        ],
                    ),
                ),
            )
            bus.deliver(reply.SerializeToString())
        elif dg.type == int(MessageType.DEVICE_LIST_REQ):
            reply = ivent_pb2.Datagram(
                type=int(MessageType.DEVICE_LIST_RESP),
                version=PROTOCOL_VERSION,
                rpc=ivent_pb2.Rpc(
                    **base_rpc,
                    device_list=ivent_pb2.DeviceList(
                        count=1,
                        devices=[
                            ivent_pb2.Device(
                                mac=mac_to_int(SLAVE_MAC),
                                group_id=GROUP_ID,
                                rssi=-65,
                                alive=True,
                                reverse_flow=False,
                                name="Unit 1",
                                firmware_version=204070000,
                                ip=ipv4_to_fixed32("192.0.2.11"),
                                status=DeviceStatus.FILTER_DIRTY,
                            )
                        ],
                    ),
                ),
            )
            bus.deliver(reply.SerializeToString())
        elif dg.type == int(MessageType.NETWORK_HASH_REQ):
            reply = ivent_pb2.Datagram(
                type=int(MessageType.NETWORK_HASH_RESP),
                version=PROTOCOL_VERSION,
                rpc=ivent_pb2.Rpc(
                    **base_rpc,
                    network_hash=ivent_pb2.NetworkHash(hash=self.network_hash),
                ),
            )
            bus.deliver(reply.SerializeToString())
        elif dg.type == int(MessageType.TIME_CONFIG_REQ):
            reply = ivent_pb2.Datagram(
                type=int(MessageType.TIME_CONFIG_RESP),
                version=PROTOCOL_VERSION,
                rpc=ivent_pb2.Rpc(
                    **base_rpc,
                    time_config=ivent_pb2.TimeConfig(
                        zone=ivent_pb2.TimeZone(
                            flag_1=1,
                            tz="CET-1CEST,M3.5.0,M10.5.0/3",
                            flag_3=1,
                            flag_4=1,
                        )
                    ),
                ),
            )
            bus.deliver(reply.SerializeToString())
        elif dg.type == int(MessageType.GROUP_DETAIL_REQ):
            reply = ivent_pb2.Datagram(
                type=int(MessageType.GROUP_DETAIL_RESP),
                version=PROTOCOL_VERSION,
                rpc=ivent_pb2.Rpc(
                    **base_rpc,
                    group_detail=ivent_pb2.GroupDetail(
                        enable_schedule=1,
                        name="Living Room",
                        remote=remote_control_to_proto(self.remote),
                        led_mode=int(self.led_mode),
                        buzzer_mode=int(self.buzzer_mode),
                        changed_at=1700000100,
                        group_id=rpc.group_detail_request.group_id,
                        live_cycle_a=65,
                        live_cycle_b=65,
                        trailing=0,
                    ),
                ),
            )
            bus.deliver(reply.SerializeToString())
        elif dg.type == int(MessageType.MODIFY_GROUP_REQ):
            self.received_modify.append(rpc.modify_group)
            if rpc.modify_group.HasField("led_mode"):
                self.led_mode = rpc.modify_group.led_mode
            if rpc.modify_group.HasField("buzzer_mode"):
                self.buzzer_mode = rpc.modify_group.buzzer_mode
            ack = ivent_pb2.Datagram(
                type=int(MessageType.ACK_RESP),
                version=PROTOCOL_VERSION,
                rpc=ivent_pb2.Rpc(
                    **base_rpc,
                    ack=ivent_pb2.Ack(status=self.ack_status),
                ),
            )
            bus.deliver(ack.SerializeToString())
            if self.ack_status == 0 and rpc.modify_group.HasField("remote"):
                push = ivent_pb2.Datagram(
                    type=int(MessageType.GROUP_STATE),
                    version=PROTOCOL_VERSION,
                    announce=ivent_pb2.Announce(
                        location_id=LOCATION_ID,
                        group_state=ivent_pb2.GroupState(
                            group_id=rpc.modify_group.group_id,
                            remote=rpc.modify_group.remote,
                        ),
                    ),
                ).SerializeToString()
                # Mirror master burst: 3 identical copies
                for _ in range(3):
                    bus.deliver(push)
        elif dg.type == int(MessageType.SLAVE_PING_REQ):
            self.received_slave_pings.append(rpc.slave_ping)
            bus.deliver(
                ivent_pb2.Datagram(
                    type=int(MessageType.ACK_RESP),
                    version=PROTOCOL_VERSION,
                    rpc=ivent_pb2.Rpc(
                        **base_rpc,
                        ack=ivent_pb2.Ack(status=self.ack_status),
                    ),
                ).SerializeToString()
            )
        elif dg.type == int(MessageType.MODIFY_DEVICE_REQ):
            self.received_modify_device.append(rpc.modify_device)
            bus.deliver(
                ivent_pb2.Datagram(
                    type=int(MessageType.ACK_RESP),
                    version=PROTOCOL_VERSION,
                    rpc=ivent_pb2.Rpc(
                        **base_rpc,
                        ack=ivent_pb2.Ack(status=self.ack_status),
                    ),
                ).SerializeToString()
            )


def _wire_mock_network(
    monkeypatch: pytest.MonkeyPatch,
    master: MockMaster,
) -> tuple[list[InMemoryBusTransport], MagicMock]:
    loop = asyncio.get_running_loop()
    buses: list[InMemoryBusTransport] = []
    mock_sock = MagicMock(spec=socket.socket)

    async def fake_endpoint(
        protocol_factory: Callable[[], asyncio.DatagramProtocol],
        *,
        sock: socket.socket,
    ) -> tuple[asyncio.DatagramTransport, asyncio.DatagramProtocol]:
        assert sock is mock_sock
        protocol = protocol_factory()
        bus = InMemoryBusTransport(loop, protocol, master.handle)
        buses.append(bus)
        return bus, protocol

    monkeypatch.setattr(loop, "create_datagram_endpoint", fake_endpoint)
    return buses, mock_sock


async def test_client_discover_reads_write_and_deduplicated_push(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    master = MockMaster()
    buses, mock_sock = _wire_mock_network(monkeypatch, master)

    hellos: list[Hello] = []
    pushes: list[GroupStateUpdate] = []

    async with IVentClient(
        LOCATION_ID,
        sock=mock_sock,
        broadcast_addr="192.0.2.255",
        local_ip=CLIENT_IP,
        timeout=0.5,
        retries=1,
        clock=lambda: 1700000000,
    ) as client:
        unsub_hello = client.on_hello(hellos.append)
        unsub_push = client.on_group_state(pushes.append)

        hello = await client.discover()
        assert hello.ip == MASTER_IP
        assert hello.mac == MASTER_MAC
        assert len(hellos) == 1
        assert buses[0].sent[0][1] == ("192.0.2.255", 1028)

        info = await client.get_master_info()
        assert info.name == "Living Room"

        groups = await client.get_groups()
        assert len(groups) == 1
        assert groups[0].id == GROUP_ID

        devices = await client.get_devices()
        assert len(devices) == 1
        assert devices[0].rssi == -65

        assert await client.get_network_hash() == master.network_hash
        assert (await client.get_time_config()).tz == "CET-1CEST,M3.5.0,M10.5.0/3"

        updated = groups[0].remote.with_speed(FanSpeed.HIGH)
        await client.modify_group(GROUP_ID).with_remote(updated)
        await asyncio.sleep(0)

        assert len(master.received_modify) == 1
        assert master.received_modify[0].mask == MODIFY_GROUP_REMOTE_MASK
        assert len(pushes) == 1
        assert pushes[0].group_id == GROUP_ID
        assert pushes[0].remote.work_mode is WorkMode.HEAT_RECOVERY_HIGH

        # Unsubscribe stops future notifications
        unsub_hello()
        unsub_push()
        await client.modify_group(GROUP_ID).with_remote(updated.with_power(False))
        await asyncio.sleep(0)
        assert len(pushes) == 1


def test_modify_builders_accumulate_masks() -> None:
    client = IVentClient(LOCATION_ID)
    remote = RemoteControl(
        special_mode=SpecialMode.OFF,
        work_mode=WorkMode.HEAT_RECOVERY_MEDIUM,
        bypass_rotation=BypassRotation.FORWARD,
        family=WorkModeFamily.HEAT_RECOVERY,
        speed=FanSpeed.MEDIUM,
    )
    device = Device(
        mac=SLAVE_MAC,
        group_id=GROUP_ID,
        rssi=-65,
        alive=True,
        reverse_flow=False,
        name="Living Room",
        firmware_version=FirmwareVersion.from_int(204070000),
        ip=SLAVE_IP,
        status=DeviceStatus(0),
    )

    assert client.modify_group(GROUP_ID).mask == MODIFY_GROUP_ID_ONLY_MASK
    assert client.modify_group(GROUP_ID).with_remote(remote).mask == (
        MODIFY_GROUP_REMOTE_MASK
    )
    assert client.modify_group(GROUP_ID).with_led(LedWorkMode.ON).mask == (
        MODIFY_GROUP_LED_MASK
    )
    assert client.modify_group(GROUP_ID).with_buzzer(BuzzerWorkMode.OFF).mask == (
        MODIFY_GROUP_BUZZER_MASK
    )
    assert (
        client.modify_group(GROUP_ID)
        .with_led(LedWorkMode.ON)
        .with_buzzer(BuzzerWorkMode.OFF)
        .mask
        == MODIFY_GROUP_LED_BUZZER_MASK
    )
    assert client.modify_device(device).mask == 0
    assert client.modify_device(device).with_reverse_flow(True).mask == (
        MODIFY_DEVICE_REVERSE_FLOW_MASK
    )


async def test_client_group_detail_and_led_buzzer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    master = MockMaster()
    master.led_mode = LedWorkMode.OFF
    master.buzzer_mode = BuzzerWorkMode.ON_MUTE_ERR
    _buses, mock_sock = _wire_mock_network(monkeypatch, master)
    pushes: list[GroupStateUpdate] = []

    async with IVentClient(
        LOCATION_ID,
        master_ip=MASTER_IP,
        master_mac=MASTER_MAC,
        sock=mock_sock,
        timeout=0.5,
        clock=lambda: 1700000000,
    ) as client:
        client.on_group_state(pushes.append)

        detail = await client.get_group_detail(GROUP_ID)
        assert detail.id == GROUP_ID
        assert detail.name == "Living Room"
        assert detail.led_mode is LedWorkMode.OFF
        assert detail.buzzer_mode is BuzzerWorkMode.ON_MUTE_ERR
        assert detail.enable_schedule is True
        assert detail.live_cycle_a == 65

        await client.modify_group(GROUP_ID).with_led(LedWorkMode.ON)
        assert len(master.received_modify) == 1
        mg = master.received_modify[0]
        assert mg.group_id == GROUP_ID
        assert mg.led_mode == LedWorkMode.ON
        assert not mg.HasField("buzzer_mode")
        assert not mg.HasField("remote")
        led_write = client.modify_group(GROUP_ID).with_led(LedWorkMode.ON)
        assert mg.mask == led_write.mask == MODIFY_GROUP_LED_MASK
        assert master.led_mode == LedWorkMode.ON
        assert len(pushes) == 0  # LED/buzzer writes do not type-6 push

        both_write = (
            client.modify_group(GROUP_ID)
            .with_led(LedWorkMode.ON)
            .with_buzzer(BuzzerWorkMode.OFF)
        )
        await both_write
        mg2 = master.received_modify[1]
        assert mg2.mask == both_write.mask == MODIFY_GROUP_LED_BUZZER_MASK
        assert mg2.led_mode == LedWorkMode.ON
        assert mg2.buzzer_mode == BuzzerWorkMode.OFF

        detail2 = await client.get_group_detail(GROUP_ID)
        assert detail2.led_mode is LedWorkMode.ON
        assert detail2.buzzer_mode is BuzzerWorkMode.OFF

        with pytest.raises(ValueError, match="at least one field"):
            await client.modify_group(GROUP_ID)


async def test_client_concurrent_rpcs_correlate_out_of_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    master = MockMaster()
    _buses, mock_sock = _wire_mock_network(monkeypatch, master)

    async with IVentClient(
        LOCATION_ID,
        master_ip=MASTER_IP,
        master_mac=MASTER_MAC,
        sock=mock_sock,
        timeout=0.5,
    ) as client:
        info, groups, devices, net_hash, tz = await asyncio.gather(
            client.get_master_info(),
            client.get_groups(),
            client.get_devices(),
            client.get_network_hash(),
            client.get_time_config(),
        )
        assert info.mac == MASTER_MAC
        assert len(groups) == 1
        assert len(devices) == 1
        assert net_hash == master.network_hash
        assert tz.tz == "CET-1CEST,M3.5.0,M10.5.0/3"


async def test_client_retries_ack_errors_and_timeouts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    master = MockMaster()
    _buses, mock_sock = _wire_mock_network(monkeypatch, master)

    client = IVentClient(
        LOCATION_ID,
        sock=mock_sock,
        local_ip=CLIENT_IP,
        timeout=0.05,
        retries=1,
    )

    with pytest.raises(IVentConnectionError):
        await client.discover()
    with pytest.raises(IVentConnectionError):
        await client.get_network_hash()

    await client.start()
    try:
        with pytest.raises(IVentConnectionError):
            await client.get_network_hash()

        # Discover timeout when master drops seek
        master.drop_all = True
        with pytest.raises(IVentTimeoutError):
            await client.discover()
        master.drop_all = False

        client.master_ip = MASTER_IP
        client.master_mac = MASTER_MAC

        # First RPC dropped, retry succeeds
        master.drop_next = 1
        assert await client.get_network_hash() == master.network_hash

        # Non-zero ack raises IVentAckError
        master.ack_status = 7
        with pytest.raises(IVentAckError) as exc_info:
            await client.modify_group(GROUP_ID).with_remote(master.remote)
        assert exc_info.value.status == 7

        # All attempts dropped raises IVentTimeoutError
        master.drop_all = True
        with pytest.raises(IVentTimeoutError):
            await client.get_network_hash()
    finally:
        await client.close()


async def test_client_identify_device(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    master = MockMaster()
    buses, mock_sock = _wire_mock_network(monkeypatch, master)
    device = Device(
        mac=SLAVE_MAC,
        group_id=GROUP_ID,
        rssi=-65,
        alive=True,
        reverse_flow=False,
        name="Living Room",
        firmware_version=FirmwareVersion.from_int(204070000),
        ip=SLAVE_IP,
        status=DeviceStatus.FILTER_DIRTY,
    )

    async with IVentClient(
        LOCATION_ID,
        sock=mock_sock,
        timeout=0.5,
        retries=0,
        clock=lambda: 1700000000,
    ) as client:
        # Identify does not require master discovery — only a Device with IP.
        await client.identify_device(device)
        assert len(master.received_slave_pings) == 1
        assert master.received_slave_pings[0].flag == 1
        assert buses[0].sent[-1][1] == (SLAVE_IP, 1028)
        sent = decode_datagram(buses[0].sent[-1][0])
        assert sent.type == int(MessageType.SLAVE_PING_REQ)
        assert sent.rpc.dest_node == mac_to_int(SLAVE_MAC)

        with pytest.raises(IVentConnectionError, match="no usable LAN IP"):
            await client.identify_device(
                Device(
                    mac=SLAVE_MAC,
                    group_id=GROUP_ID,
                    rssi=-65,
                    alive=True,
                    reverse_flow=False,
                    name="Living Room",
                    firmware_version=FirmwareVersion.from_int(204070000),
                    ip="0.0.0.0",
                    status=DeviceStatus.FILTER_DIRTY,
                )
            )

        master.ack_status = 3
        with pytest.raises(IVentAckError) as exc_info:
            await client.identify_device(device)
        assert exc_info.value.status == 3


async def test_client_mark_filter_cleaned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    master = MockMaster()
    buses, mock_sock = _wire_mock_network(monkeypatch, master)
    device = Device(
        mac=SLAVE_MAC,
        group_id=GROUP_ID,
        rssi=-65,
        alive=True,
        reverse_flow=False,
        name="Living Room",
        firmware_version=FirmwareVersion.from_int(204070000),
        ip=SLAVE_IP,
        status=DeviceStatus.FILTER_DIRTY,
    )

    async with IVentClient(
        LOCATION_ID,
        sock=mock_sock,
        timeout=0.5,
        retries=0,
        clock=lambda: 1700000000,
    ) as client:
        await client.mark_filter_cleaned(device)
        assert len(master.received_slave_pings) == 1
        assert master.received_slave_pings[0].flag == 18
        assert buses[0].sent[-1][1] == (SLAVE_IP, 1028)
        sent = decode_datagram(buses[0].sent[-1][0])
        assert sent.type == int(MessageType.SLAVE_PING_REQ)
        assert sent.rpc.dest_node == mac_to_int(SLAVE_MAC)

        with pytest.raises(IVentConnectionError, match="no usable LAN IP"):
            await client.mark_filter_cleaned(
                Device(
                    mac=SLAVE_MAC,
                    group_id=GROUP_ID,
                    rssi=-65,
                    alive=True,
                    reverse_flow=False,
                    name="Living Room",
                    firmware_version=FirmwareVersion.from_int(204070000),
                    ip="0.0.0.0",
                    status=DeviceStatus.FILTER_DIRTY,
                )
            )

        master.ack_status = 3
        with pytest.raises(IVentAckError) as exc_info:
            await client.mark_filter_cleaned(device)
        assert exc_info.value.status == 3


async def test_client_modify_device_reverse_flow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    master = MockMaster()
    buses, mock_sock = _wire_mock_network(monkeypatch, master)
    device = Device(
        mac=SLAVE_MAC,
        group_id=GROUP_ID,
        rssi=-65,
        alive=True,
        reverse_flow=False,
        name="Living Room",
        firmware_version=FirmwareVersion.from_int(204070000),
        ip=SLAVE_IP,
        status=DeviceStatus.FILTER_DIRTY,
    )

    async with IVentClient(
        LOCATION_ID,
        sock=mock_sock,
        timeout=0.5,
        retries=0,
        clock=lambda: 1700000000,
    ) as client:
        await client.modify_device(device).with_reverse_flow(True)
        assert len(master.received_modify_device) == 1
        assert master.received_modify_device[0].reverse_flow is True
        assert master.received_modify_device[0].mask == MODIFY_DEVICE_REVERSE_FLOW_MASK
        assert client.modify_device(device).with_reverse_flow(True).mask == (
            MODIFY_DEVICE_REVERSE_FLOW_MASK
        )
        assert buses[0].sent[-1][1] == (SLAVE_IP, 1028)
        sent = decode_datagram(buses[0].sent[-1][0])
        assert sent.type == int(MessageType.MODIFY_DEVICE_REQ)
        assert sent.rpc.dest_node == mac_to_int(SLAVE_MAC)

        await client.modify_device(device).with_reverse_flow(False)
        assert master.received_modify_device[-1].reverse_flow is False

        with pytest.raises(IVentConnectionError, match="no usable LAN IP"):
            await client.modify_device(
                Device(
                    mac=SLAVE_MAC,
                    group_id=GROUP_ID,
                    rssi=-65,
                    alive=True,
                    reverse_flow=False,
                    name="Living Room",
                    firmware_version=FirmwareVersion.from_int(204070000),
                    ip="0.0.0.0",
                    status=DeviceStatus.FILTER_DIRTY,
                ),
            ).with_reverse_flow(True)

        with pytest.raises(ValueError, match="requires at least one field"):
            await client.modify_device(device)

        master.ack_status = 3
        with pytest.raises(IVentAckError) as exc_info:
            await client.modify_device(device).with_reverse_flow(True)
        assert exc_info.value.status == 3


async def test_client_protocol_mismatch_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    master = MockMaster()
    _buses, mock_sock = _wire_mock_network(monkeypatch, master)

    async with IVentClient(
        LOCATION_ID,
        master_ip=MASTER_IP,
        master_mac=MASTER_MAC,
        sock=mock_sock,
        timeout=0.2,
        retries=0,
    ) as client:
        # Wrong response type
        master.override_response = lambda dg: ivent_pb2.Datagram(
            type=int(MessageType.ACK_RESP),
            version=PROTOCOL_VERSION,
            rpc=ivent_pb2.Rpc(
                location_id=LOCATION_ID,
                request_id=dg.rpc.request_id,
                direction=RPC_DIRECTION_RESPONSE,
                ack=ivent_pb2.Ack(status=0),
            ),
        ).SerializeToString()
        with pytest.raises(IVentProtocolError, match="Expected response type"):
            await client.get_network_hash()

        # Right response type, wrong body field
        master.override_response = lambda dg: ivent_pb2.Datagram(
            type=int(MessageType.NETWORK_HASH_RESP),
            version=PROTOCOL_VERSION,
            rpc=ivent_pb2.Rpc(
                location_id=LOCATION_ID,
                request_id=dg.rpc.request_id,
                direction=RPC_DIRECTION_RESPONSE,
                ack=ivent_pb2.Ack(status=0),
            ),
        ).SerializeToString()
        with pytest.raises(IVentProtocolError, match="Expected rpc body"):
            await client.get_network_hash()


async def test_client_ignores_bad_packets_and_isolates_callback_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    master = MockMaster()
    buses, mock_sock = _wire_mock_network(monkeypatch, master)
    pushes: list[GroupStateUpdate] = []

    def broken_callback(_update: GroupStateUpdate) -> None:
        raise RuntimeError("boom")

    async with IVentClient(
        LOCATION_ID,
        sock=mock_sock,
        deduplicate_pushes=False,
        timeout=0.1,
    ) as client:
        client.on_group_state(broken_callback)
        client.on_group_state(pushes.append)

        bus = buses[0]
        # Malformed bytes
        bus.deliver(b"\xff\xff\xff\xff")
        # Different location_id
        other_loc = ivent_pb2.Datagram(
            type=int(MessageType.GROUP_STATE),
            version=PROTOCOL_VERSION,
            announce=ivent_pb2.Announce(
                location_id=999999,
                group_state=ivent_pb2.GroupState(
                    group_id=GROUP_ID,
                    remote=ivent_pb2.RemoteControl(work_mode=17),
                ),
            ),
        ).SerializeToString()
        bus.deliver(other_loc)

        # Valid push for our location — reaches second callback despite broken first
        valid_push = ivent_pb2.Datagram(
            type=int(MessageType.GROUP_STATE),
            version=PROTOCOL_VERSION,
            announce=ivent_pb2.Announce(
                location_id=LOCATION_ID,
                group_state=ivent_pb2.GroupState(
                    group_id=GROUP_ID,
                    remote=remote_control_to_proto(master.remote),
                ),
            ),
        ).SerializeToString()
        bus.deliver(valid_push)
        bus.deliver(valid_push)

        await asyncio.sleep(0)
        assert len(pushes) == 2
