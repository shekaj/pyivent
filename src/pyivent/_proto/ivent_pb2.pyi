from google.protobuf.internal import containers as _containers
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class Datagram(_message.Message):
    __slots__ = ("type", "version", "announce", "rpc")
    TYPE_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    ANNOUNCE_FIELD_NUMBER: _ClassVar[int]
    RPC_FIELD_NUMBER: _ClassVar[int]
    type: int
    version: int
    announce: Announce
    rpc: Rpc
    def __init__(self, type: _Optional[int] = ..., version: _Optional[int] = ..., announce: _Optional[_Union[Announce, _Mapping]] = ..., rpc: _Optional[_Union[Rpc, _Mapping]] = ...) -> None: ...

class Announce(_message.Message):
    __slots__ = ("location_id", "hello", "seeker", "group_state")
    LOCATION_ID_FIELD_NUMBER: _ClassVar[int]
    HELLO_FIELD_NUMBER: _ClassVar[int]
    SEEKER_FIELD_NUMBER: _ClassVar[int]
    GROUP_STATE_FIELD_NUMBER: _ClassVar[int]
    location_id: int
    hello: Hello
    seeker: Seeker
    group_state: GroupState
    def __init__(self, location_id: _Optional[int] = ..., hello: _Optional[_Union[Hello, _Mapping]] = ..., seeker: _Optional[_Union[Seeker, _Mapping]] = ..., group_state: _Optional[_Union[GroupState, _Mapping]] = ...) -> None: ...

class Seeker(_message.Message):
    __slots__ = ("node_id", "ip")
    NODE_ID_FIELD_NUMBER: _ClassVar[int]
    IP_FIELD_NUMBER: _ClassVar[int]
    node_id: int
    ip: int
    def __init__(self, node_id: _Optional[int] = ..., ip: _Optional[int] = ...) -> None: ...

class Hello(_message.Message):
    __slots__ = ("stamp", "mac", "ip")
    STAMP_FIELD_NUMBER: _ClassVar[int]
    MAC_FIELD_NUMBER: _ClassVar[int]
    IP_FIELD_NUMBER: _ClassVar[int]
    stamp: int
    mac: int
    ip: int
    def __init__(self, stamp: _Optional[int] = ..., mac: _Optional[int] = ..., ip: _Optional[int] = ...) -> None: ...

class GroupState(_message.Message):
    __slots__ = ("remote", "group_id")
    REMOTE_FIELD_NUMBER: _ClassVar[int]
    GROUP_ID_FIELD_NUMBER: _ClassVar[int]
    remote: RemoteControl
    group_id: int
    def __init__(self, remote: _Optional[_Union[RemoteControl, _Mapping]] = ..., group_id: _Optional[int] = ...) -> None: ...

class Rpc(_message.Message):
    __slots__ = ("location_id", "request_id", "reserved", "source_node", "dest_node", "unix_seconds", "direction", "master_info", "telemetry", "modify_device", "ack", "slave_ping", "group_list_request", "group_list", "device_list_request", "device_list", "modify_group", "group_detail_request", "group_detail", "network_hash_request", "network_hash", "time_config_request", "time_config")
    LOCATION_ID_FIELD_NUMBER: _ClassVar[int]
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    RESERVED_FIELD_NUMBER: _ClassVar[int]
    SOURCE_NODE_FIELD_NUMBER: _ClassVar[int]
    DEST_NODE_FIELD_NUMBER: _ClassVar[int]
    UNIX_SECONDS_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    MASTER_INFO_FIELD_NUMBER: _ClassVar[int]
    TELEMETRY_FIELD_NUMBER: _ClassVar[int]
    MODIFY_DEVICE_FIELD_NUMBER: _ClassVar[int]
    ACK_FIELD_NUMBER: _ClassVar[int]
    SLAVE_PING_FIELD_NUMBER: _ClassVar[int]
    GROUP_LIST_REQUEST_FIELD_NUMBER: _ClassVar[int]
    GROUP_LIST_FIELD_NUMBER: _ClassVar[int]
    DEVICE_LIST_REQUEST_FIELD_NUMBER: _ClassVar[int]
    DEVICE_LIST_FIELD_NUMBER: _ClassVar[int]
    MODIFY_GROUP_FIELD_NUMBER: _ClassVar[int]
    GROUP_DETAIL_REQUEST_FIELD_NUMBER: _ClassVar[int]
    GROUP_DETAIL_FIELD_NUMBER: _ClassVar[int]
    NETWORK_HASH_REQUEST_FIELD_NUMBER: _ClassVar[int]
    NETWORK_HASH_FIELD_NUMBER: _ClassVar[int]
    TIME_CONFIG_REQUEST_FIELD_NUMBER: _ClassVar[int]
    TIME_CONFIG_FIELD_NUMBER: _ClassVar[int]
    location_id: int
    request_id: int
    reserved: int
    source_node: int
    dest_node: int
    unix_seconds: int
    direction: int
    master_info: MasterInfo
    telemetry: Telemetry
    modify_device: ModifyDevice
    ack: Ack
    slave_ping: SlavePing
    group_list_request: PageQuery
    group_list: GroupList
    device_list_request: PageQuery
    device_list: DeviceList
    modify_group: ModifyGroup
    group_detail_request: GroupDetailRequest
    group_detail: GroupDetail
    network_hash_request: Empty
    network_hash: NetworkHash
    time_config_request: Empty
    time_config: TimeConfig
    def __init__(self, location_id: _Optional[int] = ..., request_id: _Optional[int] = ..., reserved: _Optional[int] = ..., source_node: _Optional[int] = ..., dest_node: _Optional[int] = ..., unix_seconds: _Optional[int] = ..., direction: _Optional[int] = ..., master_info: _Optional[_Union[MasterInfo, _Mapping]] = ..., telemetry: _Optional[_Union[Telemetry, _Mapping]] = ..., modify_device: _Optional[_Union[ModifyDevice, _Mapping]] = ..., ack: _Optional[_Union[Ack, _Mapping]] = ..., slave_ping: _Optional[_Union[SlavePing, _Mapping]] = ..., group_list_request: _Optional[_Union[PageQuery, _Mapping]] = ..., group_list: _Optional[_Union[GroupList, _Mapping]] = ..., device_list_request: _Optional[_Union[PageQuery, _Mapping]] = ..., device_list: _Optional[_Union[DeviceList, _Mapping]] = ..., modify_group: _Optional[_Union[ModifyGroup, _Mapping]] = ..., group_detail_request: _Optional[_Union[GroupDetailRequest, _Mapping]] = ..., group_detail: _Optional[_Union[GroupDetail, _Mapping]] = ..., network_hash_request: _Optional[_Union[Empty, _Mapping]] = ..., network_hash: _Optional[_Union[NetworkHash, _Mapping]] = ..., time_config_request: _Optional[_Union[Empty, _Mapping]] = ..., time_config: _Optional[_Union[TimeConfig, _Mapping]] = ...) -> None: ...

class Empty(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class PageQuery(_message.Message):
    __slots__ = ("offset", "limit")
    OFFSET_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    offset: int
    limit: int
    def __init__(self, offset: _Optional[int] = ..., limit: _Optional[int] = ...) -> None: ...

class Ack(_message.Message):
    __slots__ = ("status",)
    STATUS_FIELD_NUMBER: _ClassVar[int]
    status: int
    def __init__(self, status: _Optional[int] = ...) -> None: ...

class SlavePing(_message.Message):
    __slots__ = ("flag",)
    FLAG_FIELD_NUMBER: _ClassVar[int]
    flag: int
    def __init__(self, flag: _Optional[int] = ...) -> None: ...

class NetworkHash(_message.Message):
    __slots__ = ("hash",)
    HASH_FIELD_NUMBER: _ClassVar[int]
    hash: int
    def __init__(self, hash: _Optional[int] = ...) -> None: ...

class MasterInfo(_message.Message):
    __slots__ = ("mac", "flag", "zero_3", "zero_4", "role", "firmware_version", "version_string", "build", "name", "readings", "zero_13")
    MAC_FIELD_NUMBER: _ClassVar[int]
    FLAG_FIELD_NUMBER: _ClassVar[int]
    ZERO_3_FIELD_NUMBER: _ClassVar[int]
    ZERO_4_FIELD_NUMBER: _ClassVar[int]
    ROLE_FIELD_NUMBER: _ClassVar[int]
    FIRMWARE_VERSION_FIELD_NUMBER: _ClassVar[int]
    VERSION_STRING_FIELD_NUMBER: _ClassVar[int]
    BUILD_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    READINGS_FIELD_NUMBER: _ClassVar[int]
    ZERO_13_FIELD_NUMBER: _ClassVar[int]
    mac: int
    flag: int
    zero_3: int
    zero_4: int
    role: int
    firmware_version: int
    version_string: str
    build: str
    name: str
    readings: MasterReadings
    zero_13: int
    def __init__(self, mac: _Optional[int] = ..., flag: _Optional[int] = ..., zero_3: _Optional[int] = ..., zero_4: _Optional[int] = ..., role: _Optional[int] = ..., firmware_version: _Optional[int] = ..., version_string: _Optional[str] = ..., build: _Optional[str] = ..., name: _Optional[str] = ..., readings: _Optional[_Union[MasterReadings, _Mapping]] = ..., zero_13: _Optional[int] = ...) -> None: ...

class MasterReadings(_message.Message):
    __slots__ = ("field_1", "field_2", "field_3", "field_4", "field_5", "field_6", "field_7", "field_8", "field_9", "field_10", "field_11", "field_12", "field_13")
    FIELD_1_FIELD_NUMBER: _ClassVar[int]
    FIELD_2_FIELD_NUMBER: _ClassVar[int]
    FIELD_3_FIELD_NUMBER: _ClassVar[int]
    FIELD_4_FIELD_NUMBER: _ClassVar[int]
    FIELD_5_FIELD_NUMBER: _ClassVar[int]
    FIELD_6_FIELD_NUMBER: _ClassVar[int]
    FIELD_7_FIELD_NUMBER: _ClassVar[int]
    FIELD_8_FIELD_NUMBER: _ClassVar[int]
    FIELD_9_FIELD_NUMBER: _ClassVar[int]
    FIELD_10_FIELD_NUMBER: _ClassVar[int]
    FIELD_11_FIELD_NUMBER: _ClassVar[int]
    FIELD_12_FIELD_NUMBER: _ClassVar[int]
    FIELD_13_FIELD_NUMBER: _ClassVar[int]
    field_1: int
    field_2: int
    field_3: int
    field_4: int
    field_5: int
    field_6: int
    field_7: int
    field_8: int
    field_9: int
    field_10: int
    field_11: int
    field_12: int
    field_13: int
    def __init__(self, field_1: _Optional[int] = ..., field_2: _Optional[int] = ..., field_3: _Optional[int] = ..., field_4: _Optional[int] = ..., field_5: _Optional[int] = ..., field_6: _Optional[int] = ..., field_7: _Optional[int] = ..., field_8: _Optional[int] = ..., field_9: _Optional[int] = ..., field_10: _Optional[int] = ..., field_11: _Optional[int] = ..., field_12: _Optional[int] = ..., field_13: _Optional[int] = ...) -> None: ...

class Telemetry(_message.Message):
    __slots__ = ("field_1", "field_2", "field_3", "field_4", "field_6", "field_7", "field_8", "field_9", "field_10", "field_11", "field_14", "field_15", "field_16", "field_17", "field_18", "field_19", "field_20", "field_21", "field_22", "field_23", "field_24")
    FIELD_1_FIELD_NUMBER: _ClassVar[int]
    FIELD_2_FIELD_NUMBER: _ClassVar[int]
    FIELD_3_FIELD_NUMBER: _ClassVar[int]
    FIELD_4_FIELD_NUMBER: _ClassVar[int]
    FIELD_6_FIELD_NUMBER: _ClassVar[int]
    FIELD_7_FIELD_NUMBER: _ClassVar[int]
    FIELD_8_FIELD_NUMBER: _ClassVar[int]
    FIELD_9_FIELD_NUMBER: _ClassVar[int]
    FIELD_10_FIELD_NUMBER: _ClassVar[int]
    FIELD_11_FIELD_NUMBER: _ClassVar[int]
    FIELD_14_FIELD_NUMBER: _ClassVar[int]
    FIELD_15_FIELD_NUMBER: _ClassVar[int]
    FIELD_16_FIELD_NUMBER: _ClassVar[int]
    FIELD_17_FIELD_NUMBER: _ClassVar[int]
    FIELD_18_FIELD_NUMBER: _ClassVar[int]
    FIELD_19_FIELD_NUMBER: _ClassVar[int]
    FIELD_20_FIELD_NUMBER: _ClassVar[int]
    FIELD_21_FIELD_NUMBER: _ClassVar[int]
    FIELD_22_FIELD_NUMBER: _ClassVar[int]
    FIELD_23_FIELD_NUMBER: _ClassVar[int]
    FIELD_24_FIELD_NUMBER: _ClassVar[int]
    field_1: int
    field_2: int
    field_3: int
    field_4: int
    field_6: int
    field_7: int
    field_8: int
    field_9: int
    field_10: int
    field_11: int
    field_14: int
    field_15: int
    field_16: int
    field_17: int
    field_18: int
    field_19: int
    field_20: int
    field_21: int
    field_22: int
    field_23: int
    field_24: int
    def __init__(self, field_1: _Optional[int] = ..., field_2: _Optional[int] = ..., field_3: _Optional[int] = ..., field_4: _Optional[int] = ..., field_6: _Optional[int] = ..., field_7: _Optional[int] = ..., field_8: _Optional[int] = ..., field_9: _Optional[int] = ..., field_10: _Optional[int] = ..., field_11: _Optional[int] = ..., field_14: _Optional[int] = ..., field_15: _Optional[int] = ..., field_16: _Optional[int] = ..., field_17: _Optional[int] = ..., field_18: _Optional[int] = ..., field_19: _Optional[int] = ..., field_20: _Optional[int] = ..., field_21: _Optional[int] = ..., field_22: _Optional[int] = ..., field_23: _Optional[int] = ..., field_24: _Optional[int] = ...) -> None: ...

class TimeConfig(_message.Message):
    __slots__ = ("zone",)
    ZONE_FIELD_NUMBER: _ClassVar[int]
    zone: TimeZone
    def __init__(self, zone: _Optional[_Union[TimeZone, _Mapping]] = ...) -> None: ...

class TimeZone(_message.Message):
    __slots__ = ("flag_1", "tz", "flag_3", "flag_4")
    FLAG_1_FIELD_NUMBER: _ClassVar[int]
    TZ_FIELD_NUMBER: _ClassVar[int]
    FLAG_3_FIELD_NUMBER: _ClassVar[int]
    FLAG_4_FIELD_NUMBER: _ClassVar[int]
    flag_1: int
    tz: str
    flag_3: int
    flag_4: int
    def __init__(self, flag_1: _Optional[int] = ..., tz: _Optional[str] = ..., flag_3: _Optional[int] = ..., flag_4: _Optional[int] = ...) -> None: ...

class GroupList(_message.Message):
    __slots__ = ("count", "groups")
    COUNT_FIELD_NUMBER: _ClassVar[int]
    GROUPS_FIELD_NUMBER: _ClassVar[int]
    count: int
    groups: _containers.RepeatedCompositeFieldContainer[Group]
    def __init__(self, count: _Optional[int] = ..., groups: _Optional[_Iterable[_Union[Group, _Mapping]]] = ...) -> None: ...

class Group(_message.Message):
    __slots__ = ("id", "name", "remote", "profile", "live_cycle_a", "live_cycle_b", "trailing")
    ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    REMOTE_FIELD_NUMBER: _ClassVar[int]
    PROFILE_FIELD_NUMBER: _ClassVar[int]
    LIVE_CYCLE_A_FIELD_NUMBER: _ClassVar[int]
    LIVE_CYCLE_B_FIELD_NUMBER: _ClassVar[int]
    TRAILING_FIELD_NUMBER: _ClassVar[int]
    id: int
    name: str
    remote: RemoteControl
    profile: GroupProfile
    live_cycle_a: int
    live_cycle_b: int
    trailing: int
    def __init__(self, id: _Optional[int] = ..., name: _Optional[str] = ..., remote: _Optional[_Union[RemoteControl, _Mapping]] = ..., profile: _Optional[_Union[GroupProfile, _Mapping]] = ..., live_cycle_a: _Optional[int] = ..., live_cycle_b: _Optional[int] = ..., trailing: _Optional[int] = ...) -> None: ...

class GroupProfile(_message.Message):
    __slots__ = ("special_mode_duration", "heat_recovery_cycle_1", "heat_recovery_cycle_2", "heat_recovery_cycle_3", "heat_recovery_cycle_4", "heat_recovery_cycle_5", "heat_recovery_cycle_6", "field_8", "field_9", "field_10", "field_11", "bypass_period", "field_13", "field_14", "field_15", "field_16", "field_17", "field_18")
    SPECIAL_MODE_DURATION_FIELD_NUMBER: _ClassVar[int]
    HEAT_RECOVERY_CYCLE_1_FIELD_NUMBER: _ClassVar[int]
    HEAT_RECOVERY_CYCLE_2_FIELD_NUMBER: _ClassVar[int]
    HEAT_RECOVERY_CYCLE_3_FIELD_NUMBER: _ClassVar[int]
    HEAT_RECOVERY_CYCLE_4_FIELD_NUMBER: _ClassVar[int]
    HEAT_RECOVERY_CYCLE_5_FIELD_NUMBER: _ClassVar[int]
    HEAT_RECOVERY_CYCLE_6_FIELD_NUMBER: _ClassVar[int]
    FIELD_8_FIELD_NUMBER: _ClassVar[int]
    FIELD_9_FIELD_NUMBER: _ClassVar[int]
    FIELD_10_FIELD_NUMBER: _ClassVar[int]
    FIELD_11_FIELD_NUMBER: _ClassVar[int]
    BYPASS_PERIOD_FIELD_NUMBER: _ClassVar[int]
    FIELD_13_FIELD_NUMBER: _ClassVar[int]
    FIELD_14_FIELD_NUMBER: _ClassVar[int]
    FIELD_15_FIELD_NUMBER: _ClassVar[int]
    FIELD_16_FIELD_NUMBER: _ClassVar[int]
    FIELD_17_FIELD_NUMBER: _ClassVar[int]
    FIELD_18_FIELD_NUMBER: _ClassVar[int]
    special_mode_duration: int
    heat_recovery_cycle_1: int
    heat_recovery_cycle_2: int
    heat_recovery_cycle_3: int
    heat_recovery_cycle_4: int
    heat_recovery_cycle_5: int
    heat_recovery_cycle_6: int
    field_8: int
    field_9: int
    field_10: int
    field_11: int
    bypass_period: int
    field_13: int
    field_14: int
    field_15: int
    field_16: int
    field_17: int
    field_18: int
    def __init__(self, special_mode_duration: _Optional[int] = ..., heat_recovery_cycle_1: _Optional[int] = ..., heat_recovery_cycle_2: _Optional[int] = ..., heat_recovery_cycle_3: _Optional[int] = ..., heat_recovery_cycle_4: _Optional[int] = ..., heat_recovery_cycle_5: _Optional[int] = ..., heat_recovery_cycle_6: _Optional[int] = ..., field_8: _Optional[int] = ..., field_9: _Optional[int] = ..., field_10: _Optional[int] = ..., field_11: _Optional[int] = ..., bypass_period: _Optional[int] = ..., field_13: _Optional[int] = ..., field_14: _Optional[int] = ..., field_15: _Optional[int] = ..., field_16: _Optional[int] = ..., field_17: _Optional[int] = ..., field_18: _Optional[int] = ...) -> None: ...

class DeviceList(_message.Message):
    __slots__ = ("count", "devices")
    COUNT_FIELD_NUMBER: _ClassVar[int]
    DEVICES_FIELD_NUMBER: _ClassVar[int]
    count: int
    devices: _containers.RepeatedCompositeFieldContainer[Device]
    def __init__(self, count: _Optional[int] = ..., devices: _Optional[_Iterable[_Union[Device, _Mapping]]] = ...) -> None: ...

class Device(_message.Message):
    __slots__ = ("mac", "group_id", "rssi", "alive", "reverse_flow", "name", "firmware_version", "ip", "status")
    MAC_FIELD_NUMBER: _ClassVar[int]
    GROUP_ID_FIELD_NUMBER: _ClassVar[int]
    RSSI_FIELD_NUMBER: _ClassVar[int]
    ALIVE_FIELD_NUMBER: _ClassVar[int]
    REVERSE_FLOW_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    FIRMWARE_VERSION_FIELD_NUMBER: _ClassVar[int]
    IP_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    mac: int
    group_id: int
    rssi: int
    alive: bool
    reverse_flow: bool
    name: str
    firmware_version: int
    ip: int
    status: int
    def __init__(self, mac: _Optional[int] = ..., group_id: _Optional[int] = ..., rssi: _Optional[int] = ..., alive: bool = ..., reverse_flow: bool = ..., name: _Optional[str] = ..., firmware_version: _Optional[int] = ..., ip: _Optional[int] = ..., status: _Optional[int] = ...) -> None: ...

class RemoteControl(_message.Message):
    __slots__ = ("special_mode", "work_mode", "bypass_rotation", "remote_control_work_mode", "remote_control_speed", "special_mode_ends_at", "work_mode_changed_at", "current_mode_duration_in", "current_mode_duration_out")
    SPECIAL_MODE_FIELD_NUMBER: _ClassVar[int]
    WORK_MODE_FIELD_NUMBER: _ClassVar[int]
    BYPASS_ROTATION_FIELD_NUMBER: _ClassVar[int]
    REMOTE_CONTROL_WORK_MODE_FIELD_NUMBER: _ClassVar[int]
    REMOTE_CONTROL_SPEED_FIELD_NUMBER: _ClassVar[int]
    SPECIAL_MODE_ENDS_AT_FIELD_NUMBER: _ClassVar[int]
    WORK_MODE_CHANGED_AT_FIELD_NUMBER: _ClassVar[int]
    CURRENT_MODE_DURATION_IN_FIELD_NUMBER: _ClassVar[int]
    CURRENT_MODE_DURATION_OUT_FIELD_NUMBER: _ClassVar[int]
    special_mode: int
    work_mode: int
    bypass_rotation: int
    remote_control_work_mode: int
    remote_control_speed: int
    special_mode_ends_at: int
    work_mode_changed_at: int
    current_mode_duration_in: int
    current_mode_duration_out: int
    def __init__(self, special_mode: _Optional[int] = ..., work_mode: _Optional[int] = ..., bypass_rotation: _Optional[int] = ..., remote_control_work_mode: _Optional[int] = ..., remote_control_speed: _Optional[int] = ..., special_mode_ends_at: _Optional[int] = ..., work_mode_changed_at: _Optional[int] = ..., current_mode_duration_in: _Optional[int] = ..., current_mode_duration_out: _Optional[int] = ...) -> None: ...

class ModifyDevice(_message.Message):
    __slots__ = ("reverse_flow", "mask")
    REVERSE_FLOW_FIELD_NUMBER: _ClassVar[int]
    MASK_FIELD_NUMBER: _ClassVar[int]
    reverse_flow: bool
    mask: int
    def __init__(self, reverse_flow: bool = ..., mask: _Optional[int] = ...) -> None: ...

class ModifyGroup(_message.Message):
    __slots__ = ("group_id", "led_mode", "buzzer_mode", "remote", "mask")
    GROUP_ID_FIELD_NUMBER: _ClassVar[int]
    LED_MODE_FIELD_NUMBER: _ClassVar[int]
    BUZZER_MODE_FIELD_NUMBER: _ClassVar[int]
    REMOTE_FIELD_NUMBER: _ClassVar[int]
    MASK_FIELD_NUMBER: _ClassVar[int]
    group_id: int
    led_mode: int
    buzzer_mode: int
    remote: RemoteControl
    mask: int
    def __init__(self, group_id: _Optional[int] = ..., led_mode: _Optional[int] = ..., buzzer_mode: _Optional[int] = ..., remote: _Optional[_Union[RemoteControl, _Mapping]] = ..., mask: _Optional[int] = ...) -> None: ...

class GroupDetailRequest(_message.Message):
    __slots__ = ("group_id",)
    GROUP_ID_FIELD_NUMBER: _ClassVar[int]
    group_id: int
    def __init__(self, group_id: _Optional[int] = ...) -> None: ...

class GroupDetail(_message.Message):
    __slots__ = ("schedule_a", "enable_schedule", "name", "remote", "led_mode", "buzzer_mode", "profile", "changed_at", "group_id", "schedule_b", "live_cycle_a", "live_cycle_b", "trailing")
    SCHEDULE_A_FIELD_NUMBER: _ClassVar[int]
    ENABLE_SCHEDULE_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    REMOTE_FIELD_NUMBER: _ClassVar[int]
    LED_MODE_FIELD_NUMBER: _ClassVar[int]
    BUZZER_MODE_FIELD_NUMBER: _ClassVar[int]
    PROFILE_FIELD_NUMBER: _ClassVar[int]
    CHANGED_AT_FIELD_NUMBER: _ClassVar[int]
    GROUP_ID_FIELD_NUMBER: _ClassVar[int]
    SCHEDULE_B_FIELD_NUMBER: _ClassVar[int]
    LIVE_CYCLE_A_FIELD_NUMBER: _ClassVar[int]
    LIVE_CYCLE_B_FIELD_NUMBER: _ClassVar[int]
    TRAILING_FIELD_NUMBER: _ClassVar[int]
    schedule_a: bytes
    enable_schedule: int
    name: str
    remote: RemoteControl
    led_mode: int
    buzzer_mode: int
    profile: GroupProfile
    changed_at: int
    group_id: int
    schedule_b: bytes
    live_cycle_a: int
    live_cycle_b: int
    trailing: int
    def __init__(self, schedule_a: _Optional[bytes] = ..., enable_schedule: _Optional[int] = ..., name: _Optional[str] = ..., remote: _Optional[_Union[RemoteControl, _Mapping]] = ..., led_mode: _Optional[int] = ..., buzzer_mode: _Optional[int] = ..., profile: _Optional[_Union[GroupProfile, _Mapping]] = ..., changed_at: _Optional[int] = ..., group_id: _Optional[int] = ..., schedule_b: _Optional[bytes] = ..., live_cycle_a: _Optional[int] = ..., live_cycle_b: _Optional[int] = ..., trailing: _Optional[int] = ...) -> None: ...
