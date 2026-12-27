from __future__ import annotations

import pytest

from const import (
    MODIFY_DEVICE_REVERSE_FLOW_MASK,
    MODIFY_GROUP_BUZZER_MASK,
    MODIFY_GROUP_LED_BUZZER_MASK,
    MODIFY_GROUP_LED_MASK,
    MODIFY_GROUP_REMOTE_MASK,
)
from pyivent import IVentClient
from pyivent._proto import ivent_pb2
from pyivent.codec import (
    PROTOCOL_VERSION,
    RPC_DIRECTION_REQUEST,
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
    fixed32_to_ipv4,
    group_detail_from_proto,
    group_list_from_proto,
    group_state_from_proto,
    hello_from_proto,
    int_to_mac,
    ipv4_to_fixed32,
    mac_to_int,
    master_info_from_proto,
    remote_control_from_proto,
    remote_control_to_proto,
    time_config_from_proto,
)
from pyivent.exceptions import IVentProtocolError
from pyivent.models import (
    BuzzerWorkMode,
    BypassRotation,
    Device,
    DeviceStatus,
    FanSpeed,
    FirmwareVersion,
    LedWorkMode,
    RemoteControl,
    SlavePingFlag,
    SpecialMode,
    WorkMode,
    WorkModeFamily,
)

LOCATION_ID = 0x1122334455667788
MASTER_MAC = "02:00:00:00:00:01"
SLAVE_MAC = "02:00:00:00:00:02"
MASTER_IP = "192.0.2.10"
CLIENT_IP = "192.0.2.20"
GROUP_ID = 0xAABBCCDD


def test_mac_and_ipv4_conversions() -> None:
    mac_int = mac_to_int("02:11:22:33:44:55")
    assert mac_int == 0x0000554433221102
    assert int_to_mac(mac_int) == "02:11:22:33:44:55"
    assert mac_to_int("AA:BB:CC:DD:EE:FF") == mac_to_int("aa:bb:cc:dd:ee:ff")

    with pytest.raises(ValueError, match="Invalid MAC"):
        mac_to_int("02:11:22")

    ip_int = ipv4_to_fixed32("192.0.2.20")
    assert ip_int.to_bytes(4, "little") == bytes([192, 0, 2, 20])
    assert fixed32_to_ipv4(ip_int) == "192.0.2.20"

    with pytest.raises(OSError, match="illegal IP address"):
        ipv4_to_fixed32("not-an-ip")


def test_decode_datagram_errors() -> None:
    with pytest.raises(IVentProtocolError, match="Failed to decode"):
        decode_datagram(b"\xff\xff\xff\xff")

    with pytest.raises(IVentProtocolError, match="missing required 'type'"):
        decode_datagram(b"")


def test_encode_seek_wire_format() -> None:
    raw = encode_seek(location_id=LOCATION_ID, local_ip=CLIENT_IP)
    dg = decode_datagram(raw)
    assert dg.type == int(MessageType.SEEK)
    assert dg.version == PROTOCOL_VERSION
    assert dg.WhichOneof("payload") == "announce"
    assert dg.announce.location_id == LOCATION_ID
    assert dg.announce.WhichOneof("payload") == "seeker"
    assert dg.announce.seeker.HasField("node_id")
    assert dg.announce.seeker.node_id == 0
    assert fixed32_to_ipv4(dg.announce.seeker.ip) == CLIENT_IP


def test_rpc_request_encoders_preserve_explicit_zeros_and_empty_bodies() -> None:
    # MasterInfo (no body)
    dg = decode_datagram(
        encode_master_info_request(
            location_id=LOCATION_ID,
            request_id=0x01020304,
            master_mac=MASTER_MAC,
            unix_seconds=1700000000,
        )
    )
    assert dg.type == int(MessageType.MASTER_INFO_REQ)
    assert dg.rpc.location_id == LOCATION_ID
    assert dg.rpc.request_id == 0x01020304
    assert dg.rpc.HasField("reserved")
    assert dg.rpc.reserved == 0
    assert dg.rpc.HasField("source_node")
    assert dg.rpc.source_node == 0
    assert dg.rpc.dest_node == mac_to_int(MASTER_MAC)
    assert dg.rpc.unix_seconds == 1700000000
    assert dg.rpc.direction == RPC_DIRECTION_REQUEST
    assert dg.rpc.WhichOneof("body") is None

    # GroupList (offset/limit)
    dg = decode_datagram(
        encode_group_list_request(
            location_id=LOCATION_ID,
            request_id=1,
            master_mac=MASTER_MAC,
            unix_seconds=1700000001,
            offset=0,
            limit=16,
        )
    )
    assert dg.type == int(MessageType.GROUP_LIST_REQ)
    assert dg.rpc.WhichOneof("body") == "group_list_request"
    assert dg.rpc.group_list_request.HasField("offset")
    assert dg.rpc.group_list_request.offset == 0
    assert dg.rpc.group_list_request.limit == 16

    # DeviceList (offset/limit)
    dg = decode_datagram(
        encode_device_list_request(
            location_id=LOCATION_ID,
            request_id=2,
            master_mac=MASTER_MAC,
            unix_seconds=1700000002,
            offset=0,
            limit=16,
        )
    )
    assert dg.type == int(MessageType.DEVICE_LIST_REQ)
    assert dg.rpc.WhichOneof("body") == "device_list_request"
    assert dg.rpc.device_list_request.offset == 0
    assert dg.rpc.device_list_request.limit == 16

    # NetworkHash (empty submessage must be present on the wire)
    dg = decode_datagram(
        encode_network_hash_request(
            location_id=LOCATION_ID,
            request_id=3,
            master_mac=MASTER_MAC,
            unix_seconds=1700000003,
        )
    )
    assert dg.type == int(MessageType.NETWORK_HASH_REQ)
    assert dg.rpc.WhichOneof("body") == "network_hash_request"

    # TimeConfig (empty submessage must be present on the wire)
    dg = decode_datagram(
        encode_time_config_request(
            location_id=LOCATION_ID,
            request_id=4,
            master_mac=MASTER_MAC,
            unix_seconds=1700000004,
        )
    )
    assert dg.type == int(MessageType.TIME_CONFIG_REQ)
    assert dg.rpc.WhichOneof("body") == "time_config_request"

    # SlavePing / identify (dest_node is the device MAC)
    dg = decode_datagram(
        encode_slave_ping_request(
            location_id=LOCATION_ID,
            request_id=5,
            device_mac=SLAVE_MAC,
            unix_seconds=1700000005,
        )
    )
    assert dg.type == int(MessageType.SLAVE_PING_REQ)
    assert dg.rpc.dest_node == mac_to_int(SLAVE_MAC)
    assert dg.rpc.WhichOneof("body") == "slave_ping"
    assert dg.rpc.slave_ping.flag == int(SlavePingFlag.IDENTIFY)

    dg = decode_datagram(
        encode_slave_ping_request(
            location_id=LOCATION_ID,
            request_id=5,
            device_mac=SLAVE_MAC,
            unix_seconds=1700000005,
            flag=SlavePingFlag.FILTER_CLEANED,
        )
    )
    assert dg.rpc.slave_ping.flag == int(SlavePingFlag.FILTER_CLEANED)

    # ModifyDevice / reverse_flow (unicast to device; explicit false is encoded)
    client = IVentClient(LOCATION_ID)
    device = Device(
        mac=SLAVE_MAC,
        group_id=GROUP_ID,
        rssi=-65,
        alive=True,
        reverse_flow=False,
        name="Living Room",
        firmware_version=FirmwareVersion.from_int(204070000),
        ip="192.0.2.11",
        status=DeviceStatus(0),
    )
    for reverse_flow, expected_hex_suffix in (
        (True, "080199060200000000000000"),
        (False, "080099060200000000000000"),
    ):
        write = client.modify_device(device).with_reverse_flow(reverse_flow)
        assert write.mask == MODIFY_DEVICE_REVERSE_FLOW_MASK
        raw = encode_modify_device_request(
            location_id=LOCATION_ID,
            request_id=6,
            device_mac=SLAVE_MAC,
            unix_seconds=1700000006,
            reverse_flow=reverse_flow,
            mask=write.mask,
        )
        dg = decode_datagram(raw)
        assert dg.type == int(MessageType.MODIFY_DEVICE_REQ)
        assert dg.rpc.dest_node == mac_to_int(SLAVE_MAC)
        assert dg.rpc.WhichOneof("body") == "modify_device"
        assert dg.rpc.modify_device.reverse_flow is reverse_flow
        assert dg.rpc.modify_device.mask == write.mask
        assert dg.rpc.modify_device.SerializeToString().hex() == expected_hex_suffix


def test_modify_group_request_encodes_explicit_zeros_and_mask() -> None:
    remote = RemoteControl(
        special_mode=SpecialMode.OFF,
        work_mode=WorkMode.OFF,
        bypass_rotation=BypassRotation.FORWARD,
        family=WorkModeFamily.HEAT_RECOVERY,
        speed=FanSpeed.HIGH,
        special_mode_ends_at=0,
        work_mode_changed_at=1700000000,
        current_mode_duration_in=65,
        current_mode_duration_out=65,
    )
    write = IVentClient(LOCATION_ID).modify_group(GROUP_ID).with_remote(remote)
    assert write.mask == MODIFY_GROUP_REMOTE_MASK
    raw = encode_modify_group_request(
        location_id=LOCATION_ID,
        request_id=99,
        master_mac=MASTER_MAC,
        unix_seconds=1700000010,
        group_id=GROUP_ID,
        remote=remote,
        mask=write.mask,
    )
    dg = decode_datagram(raw)
    assert dg.type == int(MessageType.MODIFY_GROUP_REQ)
    assert dg.rpc.WhichOneof("body") == "modify_group"
    mg = dg.rpc.modify_group
    assert mg.group_id == GROUP_ID
    assert mg.mask == write.mask
    assert mg.remote.HasField("special_mode")
    assert mg.remote.special_mode == 0
    assert mg.remote.HasField("work_mode")
    assert mg.remote.work_mode == 0
    assert mg.remote.HasField("special_mode_ends_at")
    assert mg.remote.special_mode_ends_at == 0
    assert remote_control_from_proto(mg.remote) == remote


def test_modify_group_led_buzzer_and_group_detail() -> None:
    client = IVentClient(LOCATION_ID)
    led_write = client.modify_group(GROUP_ID).with_led(LedWorkMode.ON)
    assert led_write.mask == MODIFY_GROUP_LED_MASK
    led_raw = encode_modify_group_request(
        location_id=LOCATION_ID,
        request_id=7,
        master_mac=MASTER_MAC,
        unix_seconds=1700000007,
        group_id=GROUP_ID,
        led_mode=LedWorkMode.ON,
        mask=led_write.mask,
    )
    led_dg = decode_datagram(led_raw)
    assert led_dg.rpc.modify_group.led_mode == LedWorkMode.ON
    assert not led_dg.rpc.modify_group.HasField("buzzer_mode")
    assert not led_dg.rpc.modify_group.HasField("remote")
    assert led_dg.rpc.modify_group.mask == led_write.mask

    buz_write = client.modify_group(GROUP_ID).with_buzzer(BuzzerWorkMode.OFF)
    assert buz_write.mask == MODIFY_GROUP_BUZZER_MASK
    buz_raw = encode_modify_group_request(
        location_id=LOCATION_ID,
        request_id=8,
        master_mac=MASTER_MAC,
        unix_seconds=1700000008,
        group_id=GROUP_ID,
        buzzer_mode=BuzzerWorkMode.OFF,
        mask=buz_write.mask,
    )
    assert decode_datagram(buz_raw).rpc.modify_group.mask == buz_write.mask

    both_write = (
        client.modify_group(GROUP_ID)
        .with_led(LedWorkMode.ON)
        .with_buzzer(BuzzerWorkMode.OFF)
    )
    assert both_write.mask == MODIFY_GROUP_LED_BUZZER_MASK
    both_raw = encode_modify_group_request(
        location_id=LOCATION_ID,
        request_id=9,
        master_mac=MASTER_MAC,
        unix_seconds=1700000009,
        group_id=GROUP_ID,
        led_mode=LedWorkMode.ON,
        buzzer_mode=BuzzerWorkMode.OFF,
        mask=both_write.mask,
    )
    both = decode_datagram(both_raw).rpc.modify_group
    assert both.mask == both_write.mask
    assert both.led_mode == LedWorkMode.ON
    assert both.buzzer_mode == BuzzerWorkMode.OFF

    with pytest.raises(ValueError, match="requires remote"):
        encode_modify_group_request(
            location_id=LOCATION_ID,
            request_id=10,
            master_mac=MASTER_MAC,
            unix_seconds=1700000010,
            group_id=GROUP_ID,
            mask=1 << 1,
        )

    detail_req = encode_group_detail_request(
        location_id=LOCATION_ID,
        request_id=11,
        master_mac=MASTER_MAC,
        unix_seconds=1700000011,
        group_id=GROUP_ID,
    )
    req_dg = decode_datagram(detail_req)
    assert req_dg.type == int(MessageType.GROUP_DETAIL_REQ)
    assert req_dg.rpc.group_detail_request.group_id == GROUP_ID

    detail = group_detail_from_proto(
        ivent_pb2.GroupDetail(
            enable_schedule=1,
            name="Bedrooms",
            remote=ivent_pb2.RemoteControl(
                special_mode=0,
                work_mode=16,
                bypass_rotation=1,
                remote_control_work_mode=1,
                remote_control_speed=1,
                special_mode_ends_at=0,
            ),
            led_mode=1,
            buzzer_mode=0,
            changed_at=1798392692,
            group_id=GROUP_ID,
            live_cycle_a=65,
            live_cycle_b=65,
            trailing=0,
        )
    )
    assert detail.name == "Bedrooms"
    assert detail.led_mode is LedWorkMode.ON
    assert detail.buzzer_mode is BuzzerWorkMode.OFF
    assert detail.enable_schedule is True
    assert detail.changed_at == 1798392692


def test_response_and_announce_decoders() -> None:
    # Hello
    hello_msg = ivent_pb2.Announce(
        location_id=LOCATION_ID,
        hello=ivent_pb2.Hello(
            stamp=1700000000,
            mac=mac_to_int(MASTER_MAC),
            ip=ipv4_to_fixed32(MASTER_IP),
        ),
    )
    hello = hello_from_proto(hello_msg)
    assert hello.location_id == LOCATION_ID
    assert hello.mac == MASTER_MAC
    assert hello.ip == MASTER_IP
    assert hello.stamp == 1700000000

    # GroupState
    rc = RemoteControl(
        special_mode=SpecialMode.BOOST,
        work_mode=WorkMode.BYPASS_HIGH,
        bypass_rotation=BypassRotation.REVERSE,
        family=WorkModeFamily.BYPASS,
        speed=FanSpeed.HIGH,
        special_mode_ends_at=1700003600,
        work_mode_changed_at=1700000000,
        current_mode_duration_in=65,
        current_mode_duration_out=65,
    )
    gs_msg = ivent_pb2.Announce(
        location_id=LOCATION_ID,
        group_state=ivent_pb2.GroupState(
            group_id=GROUP_ID,
            remote=remote_control_to_proto(rc),
        ),
    )
    gs = group_state_from_proto(gs_msg)
    assert gs.location_id == LOCATION_ID
    assert gs.group_id == GROUP_ID
    assert gs.remote == rc

    # GroupList including empty group with omitted RemoteControl fields 7-9
    glist_msg = ivent_pb2.GroupList(
        count=2,
        groups=[
            ivent_pb2.Group(
                id=1,
                name="Empty",
                remote=ivent_pb2.RemoteControl(
                    special_mode=0,
                    work_mode=16,
                    bypass_rotation=1,
                    remote_control_work_mode=1,
                    remote_control_speed=1,
                    special_mode_ends_at=0,
                ),
            ),
            ivent_pb2.Group(
                id=GROUP_ID,
                name="Living Room",
                remote=remote_control_to_proto(rc),
                profile=ivent_pb2.GroupProfile(
                    special_mode_duration=3600,
                    heat_recovery_cycle_1=65,
                    heat_recovery_cycle_2=65,
                    heat_recovery_cycle_3=65,
                    heat_recovery_cycle_4=65,
                    heat_recovery_cycle_5=65,
                    heat_recovery_cycle_6=65,
                    bypass_period=1800,
                ),
                live_cycle_a=1800,
                live_cycle_b=1800,
                trailing=0,
            ),
        ],
    )
    groups = group_list_from_proto(glist_msg)
    assert len(groups) == 2
    assert groups[0].profile is None
    assert groups[0].remote.work_mode_changed_at is None
    assert groups[0].remote.current_mode_duration_in is None
    assert groups[0].remote.current_mode_duration_out is None
    assert groups[1].profile is not None
    assert groups[1].profile.special_mode_duration == 3600
    assert groups[1].profile.bypass_period == 1800
    assert groups[1].profile.heat_recovery_cycles == (65, 65, 65, 65, 65, 65)

    # DeviceList with two's-complement negative RSSI round-trip through wire bytes
    dlist_raw = ivent_pb2.Datagram(
        type=int(MessageType.DEVICE_LIST_RESP),
        version=PROTOCOL_VERSION,
        rpc=ivent_pb2.Rpc(
            location_id=LOCATION_ID,
            request_id=7,
            reserved=0,
            source_node=mac_to_int(MASTER_MAC),
            dest_node=0,
            unix_seconds=1700000000,
            direction=RPC_DIRECTION_RESPONSE,
            device_list=ivent_pb2.DeviceList(
                count=2,
                devices=[
                    ivent_pb2.Device(
                        mac=mac_to_int(MASTER_MAC),
                        group_id=0,
                        rssi=-50,
                        alive=True,
                        reverse_flow=False,
                        name="Master Unit",
                        firmware_version=204070000,
                        ip=ipv4_to_fixed32(MASTER_IP),
                        status=0,
                    ),
                    ivent_pb2.Device(
                        mac=mac_to_int(SLAVE_MAC),
                        group_id=GROUP_ID,
                        rssi=-72,
                        alive=True,
                        reverse_flow=True,
                        name="Bedroom",
                        firmware_version=204070000,
                        ip=ipv4_to_fixed32("192.0.2.11"),
                        status=1024,
                    ),
                ],
            ),
        ),
    ).SerializeToString()
    devices = device_list_from_proto(decode_datagram(dlist_raw).rpc.device_list)
    assert len(devices) == 2
    assert devices[0].rssi == -50
    assert devices[0].reverse_flow is False
    assert devices[1].mac == SLAVE_MAC
    assert devices[1].rssi == -72
    assert devices[1].reverse_flow is True
    assert devices[1].status == DeviceStatus.FILTER_DIRTY
    assert DeviceStatus.FILTER_DIRTY in devices[1].status
    assert not (devices[0].status & DeviceStatus.FILTER_DIRTY)
    assert devices[0].firmware_version == FirmwareVersion(2, 4, 7, 0)
    assert str(devices[0].firmware_version) == "2.4.7+0"

    # MasterInfo & TimeConfig
    minfo = master_info_from_proto(
        ivent_pb2.MasterInfo(
            mac=mac_to_int(MASTER_MAC),
            role=2,
            firmware_version=204070000,
            version_string="0.001.000",
            build="v3.4-test",
            name="Master Unit",
        )
    )
    assert minfo.mac == MASTER_MAC
    assert minfo.version_string == "0.001.000"
    assert str(minfo.firmware_version) == "2.4.7+0"

    tcfg = time_config_from_proto(
        ivent_pb2.TimeConfig(
            zone=ivent_pb2.TimeZone(
                flag_1=1, tz="CET-1CEST,M3.5.0,M10.5.0/3", flag_3=1, flag_4=1
            )
        )
    )
    assert tcfg.tz == "CET-1CEST,M3.5.0,M10.5.0/3"


def test_firmware_version_round_trip() -> None:
    assert FirmwareVersion.from_int(0) == FirmwareVersion(0, 0, 0, 0)
    assert str(FirmwareVersion.from_int(204070012)) == "2.4.7+12"
    assert int(FirmwareVersion(2, 4, 7, 12)) == 204070012
    with pytest.raises(ValueError, match="invalid firmware version -1"):
        FirmwareVersion.from_int(-1)
    with pytest.raises(ValueError, match=r"invalid firmware version 2\.100\.0\+0"):
        FirmwareVersion(2, 100, 0, 0)


def test_unknown_enum_values_are_preserved_as_ints() -> None:
    msg = ivent_pb2.RemoteControl(
        special_mode=4,
        work_mode=99,
        bypass_rotation=9,
        remote_control_work_mode=7,
        remote_control_speed=5,
        special_mode_ends_at=0,
    )
    rc = remote_control_from_proto(msg)
    assert rc.special_mode == 4
    assert rc.work_mode == 99
    assert rc.bypass_rotation == 9
    assert rc.family == 7
    assert rc.speed == 5


def test_remote_control_transitions() -> None:
    start = RemoteControl(
        special_mode=SpecialMode.OFF,
        work_mode=WorkMode.HEAT_RECOVERY_MEDIUM,
        bypass_rotation=BypassRotation.FORWARD,
        family=WorkModeFamily.HEAT_RECOVERY,
        speed=FanSpeed.MEDIUM,
        special_mode_ends_at=1700003600,
        work_mode_changed_at=1700000000,
        current_mode_duration_in=65,
        current_mode_duration_out=65,
    )
    assert start.is_on

    high = start.with_speed(FanSpeed.HIGH)
    assert high.work_mode is WorkMode.HEAT_RECOVERY_HIGH
    assert high.speed is FanSpeed.HIGH
    assert high.current_mode_duration_in == 65
    assert high.work_mode_changed_at == 1700000000

    off = high.with_power(False)
    assert not off.is_on
    assert off.work_mode is WorkMode.OFF
    assert off.speed is FanSpeed.HIGH

    # Switching family while powered off keeps work_mode OFF
    off_bypass = off.with_family(WorkModeFamily.BYPASS)
    assert not off_bypass.is_on
    assert off_bypass.family is WorkModeFamily.BYPASS
    assert off_bypass.work_mode is WorkMode.OFF

    # Powering on uses persisted family and speed
    on_bypass = off_bypass.with_power(True)
    assert on_bypass.is_on
    assert on_bypass.work_mode is WorkMode.BYPASS_HIGH

    # Switching family while powered on updates work_mode at persisted speed
    back_hr = on_bypass.with_family(WorkModeFamily.HEAT_RECOVERY)
    assert back_hr.work_mode is WorkMode.HEAT_RECOVERY_HIGH

    rev = on_bypass.with_bypass_rotation(BypassRotation.REVERSE)
    assert rev.bypass_rotation is BypassRotation.REVERSE

    boost = start.with_special_mode(SpecialMode.BOOST)
    assert boost.special_mode is SpecialMode.BOOST
    assert boost.work_mode is WorkMode.HEAT_RECOVERY_MEDIUM
    assert boost.speed is FanSpeed.MEDIUM
    assert boost.special_mode_ends_at == 1700003600
