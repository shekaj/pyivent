"""Wire encoding and decoding helpers built on the generated protobuf schema."""

from __future__ import annotations

import socket
from enum import IntEnum

from google.protobuf.message import DecodeError

from pyivent._proto import ivent_pb2
from pyivent.exceptions import IVentProtocolError
from pyivent.models import (
    MODIFY_DEVICE_REVERSE_FLOW_MASK,
    MODIFY_GROUP_BUZZER_MASK,
    MODIFY_GROUP_LED_BUZZER_MASK,
    MODIFY_GROUP_LED_MASK,
    MODIFY_GROUP_REMOTE_MASK,
    BuzzerWorkMode,
    BypassRotation,
    Device,
    DeviceStatus,
    FanSpeed,
    FirmwareVersion,
    Group,
    GroupDetail,
    GroupProfile,
    GroupStateUpdate,
    Hello,
    LedWorkMode,
    MasterInfo,
    RemoteControl,
    SlavePingFlag,
    SpecialMode,
    TimeConfig,
    WorkMode,
    WorkModeFamily,
)

PROTOCOL_VERSION = 1
RPC_DIRECTION_RESPONSE = 1
RPC_DIRECTION_REQUEST = 2


class MessageType(IntEnum):
    """Datagram.type values observed."""

    SEEK = 1
    HELLO = 2
    GROUP_STATE = 6

    MASTER_INFO_REQ = 0x0101
    TELEMETRY_REQ = 0x0102
    GROUP_LIST_REQ = 0x010B
    DEVICE_LIST_REQ = 0x010C
    GROUP_DETAIL_REQ = 0x0113
    NETWORK_HASH_REQ = 0x0117
    TIME_CONFIG_REQ = 0x0119
    MODIFY_DEVICE_REQ = 0x1106
    SLAVE_PING_REQ = 0x110A
    MODIFY_GROUP_REQ = 0x1112

    MASTER_INFO_RESP = 0x8101
    TELEMETRY_RESP = 0x8102
    GROUP_LIST_RESP = 0x810B
    DEVICE_LIST_RESP = 0x810C
    GROUP_DETAIL_RESP = 0x8113
    NETWORK_HASH_RESP = 0x8117
    TIME_CONFIG_RESP = 0x8119
    ACK_RESP = 0x81FF


def _coerce_enum[EnumT: IntEnum](enum_cls: type[EnumT], value: int) -> EnumT | int:
    try:
        return enum_cls(value)
    except ValueError:
        return value


def mac_to_int(mac: str) -> int:
    """Convert a colon-separated MAC string to the wire little-endian uint64."""
    parts = mac.strip().split(":")
    if len(parts) != 6:
        raise ValueError(f"Invalid MAC address: {mac!r}")
    raw = bytes(int(part, 16) for part in parts)
    return int.from_bytes(raw, "little")


def int_to_mac(value: int) -> str:
    """Convert a wire little-endian MAC integer to lowercase colon-separated form."""
    raw = value.to_bytes(6, "little")
    return ":".join(f"{byte:02x}" for byte in raw)


def ipv4_to_fixed32(ip: str) -> int:
    """Encode a dotted IPv4 string to the wire fixed32 integer."""
    return int.from_bytes(socket.inet_aton(ip), "little")


def fixed32_to_ipv4(value: int) -> str:
    """Decode a wire fixed32 integer to a dotted IPv4 string."""
    return socket.inet_ntoa(value.to_bytes(4, "little"))


def decode_datagram(data: bytes) -> ivent_pb2.Datagram:
    """Parse a raw UDP payload into a protobuf Datagram."""
    datagram = ivent_pb2.Datagram()
    try:
        datagram.ParseFromString(data)
    except DecodeError as err:
        raise IVentProtocolError(f"Failed to decode protobuf datagram: {err}") from err
    if not datagram.HasField("type"):
        raise IVentProtocolError("Datagram missing required 'type' field")
    return datagram


def encode_seek(
    *,
    location_id: int,
    local_ip: str,
    node_id: int = 0,
) -> bytes:
    """Build a type-1 discovery seek datagram."""
    datagram = ivent_pb2.Datagram(
        type=int(MessageType.SEEK),
        version=PROTOCOL_VERSION,
        announce=ivent_pb2.Announce(
            location_id=location_id,
            seeker=ivent_pb2.Seeker(
                node_id=node_id,
                ip=ipv4_to_fixed32(local_ip),
            ),
        ),
    )
    return datagram.SerializeToString()


def _new_rpc_datagram(
    msg_type: MessageType,
    *,
    location_id: int,
    request_id: int,
    dest_mac: str,
    unix_seconds: int,
) -> ivent_pb2.Datagram:
    return ivent_pb2.Datagram(
        type=int(msg_type),
        version=PROTOCOL_VERSION,
        rpc=ivent_pb2.Rpc(
            location_id=location_id,
            request_id=request_id,
            reserved=0,
            source_node=0,
            dest_node=mac_to_int(dest_mac),
            unix_seconds=unix_seconds,
            direction=RPC_DIRECTION_REQUEST,
        ),
    )


def encode_master_info_request(
    *,
    location_id: int,
    request_id: int,
    master_mac: str,
    unix_seconds: int,
) -> bytes:
    """Build a 0x0101 MasterInfo request datagram."""
    datagram = _new_rpc_datagram(
        MessageType.MASTER_INFO_REQ,
        location_id=location_id,
        request_id=request_id,
        dest_mac=master_mac,
        unix_seconds=unix_seconds,
    )
    return datagram.SerializeToString()


def encode_group_list_request(
    *,
    location_id: int,
    request_id: int,
    master_mac: str,
    unix_seconds: int,
    offset: int = 0,
    limit: int = 16,
) -> bytes:
    """Build a 0x010B GroupList request datagram."""
    datagram = _new_rpc_datagram(
        MessageType.GROUP_LIST_REQ,
        location_id=location_id,
        request_id=request_id,
        dest_mac=master_mac,
        unix_seconds=unix_seconds,
    )
    datagram.rpc.group_list_request.offset = offset
    datagram.rpc.group_list_request.limit = limit
    return datagram.SerializeToString()


def encode_device_list_request(
    *,
    location_id: int,
    request_id: int,
    master_mac: str,
    unix_seconds: int,
    offset: int = 0,
    limit: int = 16,
) -> bytes:
    """Build a 0x010C DeviceList request datagram."""
    datagram = _new_rpc_datagram(
        MessageType.DEVICE_LIST_REQ,
        location_id=location_id,
        request_id=request_id,
        dest_mac=master_mac,
        unix_seconds=unix_seconds,
    )
    datagram.rpc.device_list_request.offset = offset
    datagram.rpc.device_list_request.limit = limit
    return datagram.SerializeToString()


def encode_group_detail_request(
    *,
    location_id: int,
    request_id: int,
    master_mac: str,
    unix_seconds: int,
    group_id: int,
) -> bytes:
    """Build a 0x0113 GroupDetail request datagram."""
    datagram = _new_rpc_datagram(
        MessageType.GROUP_DETAIL_REQ,
        location_id=location_id,
        request_id=request_id,
        dest_mac=master_mac,
        unix_seconds=unix_seconds,
    )
    datagram.rpc.group_detail_request.group_id = group_id
    return datagram.SerializeToString()


def encode_network_hash_request(
    *,
    location_id: int,
    request_id: int,
    master_mac: str,
    unix_seconds: int,
) -> bytes:
    """Build a 0x0117 NetworkHash request datagram."""
    datagram = _new_rpc_datagram(
        MessageType.NETWORK_HASH_REQ,
        location_id=location_id,
        request_id=request_id,
        dest_mac=master_mac,
        unix_seconds=unix_seconds,
    )
    datagram.rpc.network_hash_request.SetInParent()
    return datagram.SerializeToString()


def encode_time_config_request(
    *,
    location_id: int,
    request_id: int,
    master_mac: str,
    unix_seconds: int,
) -> bytes:
    """Build a 0x0119 TimeConfig request datagram."""
    datagram = _new_rpc_datagram(
        MessageType.TIME_CONFIG_REQ,
        location_id=location_id,
        request_id=request_id,
        dest_mac=master_mac,
        unix_seconds=unix_seconds,
    )
    datagram.rpc.time_config_request.SetInParent()
    return datagram.SerializeToString()


def encode_slave_ping_request(
    *,
    location_id: int,
    request_id: int,
    device_mac: str,
    unix_seconds: int,
    flag: int = SlavePingFlag.IDENTIFY,
) -> bytes:
    """Build a 0x110A SlavePing request datagram for a device action."""
    datagram = _new_rpc_datagram(
        MessageType.SLAVE_PING_REQ,
        location_id=location_id,
        request_id=request_id,
        dest_mac=device_mac,
        unix_seconds=unix_seconds,
    )
    datagram.rpc.slave_ping.flag = int(flag)
    return datagram.SerializeToString()


def encode_modify_device_request(
    *,
    location_id: int,
    request_id: int,
    device_mac: str,
    unix_seconds: int,
    reverse_flow: bool,
    mask: int = MODIFY_DEVICE_REVERSE_FLOW_MASK,
) -> bytes:
    """Build a 0x1106 ModifyDevice request datagram (unicast to the device)."""
    datagram = _new_rpc_datagram(
        MessageType.MODIFY_DEVICE_REQ,
        location_id=location_id,
        request_id=request_id,
        dest_mac=device_mac,
        unix_seconds=unix_seconds,
    )
    datagram.rpc.modify_device.reverse_flow = reverse_flow
    datagram.rpc.modify_device.mask = mask
    return datagram.SerializeToString()


def remote_control_to_proto(remote: RemoteControl) -> ivent_pb2.RemoteControl:
    """Convert a domain RemoteControl into a wire protobuf message."""
    msg = ivent_pb2.RemoteControl(
        special_mode=int(remote.special_mode),
        work_mode=int(remote.work_mode),
        bypass_rotation=int(remote.bypass_rotation),
        remote_control_work_mode=int(remote.family),
        remote_control_speed=int(remote.speed),
        special_mode_ends_at=remote.special_mode_ends_at,
    )
    if remote.work_mode_changed_at is not None:
        msg.work_mode_changed_at = remote.work_mode_changed_at
    if remote.current_mode_duration_in is not None:
        msg.current_mode_duration_in = remote.current_mode_duration_in
    if remote.current_mode_duration_out is not None:
        msg.current_mode_duration_out = remote.current_mode_duration_out
    return msg


def remote_control_from_proto(msg: ivent_pb2.RemoteControl) -> RemoteControl:
    """Convert a wire RemoteControl protobuf message into a domain object."""
    return RemoteControl(
        special_mode=_coerce_enum(SpecialMode, msg.special_mode),
        work_mode=_coerce_enum(WorkMode, msg.work_mode),
        bypass_rotation=_coerce_enum(BypassRotation, msg.bypass_rotation),
        family=_coerce_enum(WorkModeFamily, msg.remote_control_work_mode),
        speed=_coerce_enum(FanSpeed, msg.remote_control_speed),
        special_mode_ends_at=msg.special_mode_ends_at,
        work_mode_changed_at=(
            msg.work_mode_changed_at if msg.HasField("work_mode_changed_at") else None
        ),
        current_mode_duration_in=(
            msg.current_mode_duration_in
            if msg.HasField("current_mode_duration_in")
            else None
        ),
        current_mode_duration_out=(
            msg.current_mode_duration_out
            if msg.HasField("current_mode_duration_out")
            else None
        ),
    )


def modify_group_settings_mask(
    *,
    remote: bool = False,
    led: bool = False,
    buzzer: bool = False,
) -> int:
    """Build ModifyGroup.mask for written fields (always includes group_id)."""
    if remote and not led and not buzzer:
        return MODIFY_GROUP_REMOTE_MASK
    if led and buzzer and not remote:
        return MODIFY_GROUP_LED_BUZZER_MASK
    if led and not buzzer and not remote:
        return MODIFY_GROUP_LED_MASK
    if buzzer and not led and not remote:
        return MODIFY_GROUP_BUZZER_MASK
    mask = 0x2  # group_id
    if remote:
        mask |= 0x100
    if led:
        mask |= 0x40
    if buzzer:
        mask |= 0x80
    return mask


def encode_modify_group_request(
    *,
    location_id: int,
    request_id: int,
    master_mac: str,
    unix_seconds: int,
    group_id: int,
    remote: RemoteControl | None = None,
    led_mode: int | None = None,
    buzzer_mode: int | None = None,
    mask: int | None = None,
) -> bytes:
    """Build a 0x1112 ModifyGroup request (remote and/or LED/buzzer)."""
    if remote is None and led_mode is None and buzzer_mode is None:
        raise ValueError("ModifyGroup requires remote, led_mode, and/or buzzer_mode")
    if mask is None:
        mask = modify_group_settings_mask(
            remote=remote is not None,
            led=led_mode is not None,
            buzzer=buzzer_mode is not None,
        )
    datagram = _new_rpc_datagram(
        MessageType.MODIFY_GROUP_REQ,
        location_id=location_id,
        request_id=request_id,
        dest_mac=master_mac,
        unix_seconds=unix_seconds,
    )
    datagram.rpc.modify_group.group_id = group_id
    if remote is not None:
        datagram.rpc.modify_group.remote.CopyFrom(remote_control_to_proto(remote))
    if led_mode is not None:
        datagram.rpc.modify_group.led_mode = int(led_mode)
    if buzzer_mode is not None:
        datagram.rpc.modify_group.buzzer_mode = int(buzzer_mode)
    datagram.rpc.modify_group.mask = mask
    return datagram.SerializeToString()


def hello_from_proto(announce: ivent_pb2.Announce) -> Hello:
    """Convert an Announce.hello message to a Hello domain object."""
    return Hello(
        location_id=announce.location_id,
        mac=int_to_mac(announce.hello.mac),
        ip=fixed32_to_ipv4(announce.hello.ip),
        stamp=announce.hello.stamp,
    )


def group_state_from_proto(announce: ivent_pb2.Announce) -> GroupStateUpdate:
    """Convert an Announce.group_state message to a GroupStateUpdate."""
    return GroupStateUpdate(
        location_id=announce.location_id,
        group_id=announce.group_state.group_id,
        remote=remote_control_from_proto(announce.group_state.remote),
    )


def group_profile_from_proto(msg: ivent_pb2.GroupProfile) -> GroupProfile:
    """Convert a wire GroupProfile message to a GroupProfile domain object."""
    return GroupProfile(
        special_mode_duration=msg.special_mode_duration,
        heat_recovery_cycles=(
            msg.heat_recovery_cycle_1,
            msg.heat_recovery_cycle_2,
            msg.heat_recovery_cycle_3,
            msg.heat_recovery_cycle_4,
            msg.heat_recovery_cycle_5,
            msg.heat_recovery_cycle_6,
        ),
        bypass_period=msg.bypass_period,
    )


def group_list_from_proto(msg: ivent_pb2.GroupList) -> list[Group]:
    """Convert a wire GroupList message into a list of Group objects."""
    return [
        Group(
            id=group.id,
            name=group.name,
            remote=remote_control_from_proto(group.remote),
            profile=(
                group_profile_from_proto(group.profile)
                if group.HasField("profile")
                else None
            ),
            live_cycle_a=group.live_cycle_a,
            live_cycle_b=group.live_cycle_b,
            trailing=group.trailing,
        )
        for group in msg.groups
    ]


def group_detail_from_proto(msg: ivent_pb2.GroupDetail) -> GroupDetail:
    """Convert a wire GroupDetail message into a GroupDetail domain object."""
    return GroupDetail(
        id=msg.group_id,
        name=msg.name,
        remote=remote_control_from_proto(msg.remote),
        led_mode=_coerce_enum(LedWorkMode, msg.led_mode),
        buzzer_mode=_coerce_enum(BuzzerWorkMode, msg.buzzer_mode),
        enable_schedule=bool(msg.enable_schedule),
        profile=(
            group_profile_from_proto(msg.profile) if msg.HasField("profile") else None
        ),
        changed_at=msg.changed_at,
        live_cycle_a=msg.live_cycle_a,
        live_cycle_b=msg.live_cycle_b,
        trailing=msg.trailing,
    )


def device_list_from_proto(msg: ivent_pb2.DeviceList) -> list[Device]:
    """Convert a wire DeviceList message into a list of Device objects."""
    return [
        Device(
            mac=int_to_mac(device.mac),
            group_id=device.group_id,
            rssi=device.rssi,
            alive=device.alive,
            reverse_flow=device.reverse_flow,
            name=device.name,
            firmware_version=FirmwareVersion.from_int(device.firmware_version),
            ip=fixed32_to_ipv4(device.ip),
            status=DeviceStatus(device.status),
        )
        for device in msg.devices
    ]


def master_info_from_proto(msg: ivent_pb2.MasterInfo) -> MasterInfo:
    """Convert a wire MasterInfo message into a MasterInfo domain object."""
    return MasterInfo(
        mac=int_to_mac(msg.mac),
        role=msg.role,
        firmware_version=FirmwareVersion.from_int(msg.firmware_version),
        version_string=msg.version_string,
        build=msg.build,
        name=msg.name,
    )


def time_config_from_proto(msg: ivent_pb2.TimeConfig) -> TimeConfig:
    """Convert a wire TimeConfig message into a TimeConfig domain object."""
    return TimeConfig(tz=msg.zone.tz)
