"""Typed domain models and enums for the i-Vent local protocol."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import IntEnum, IntFlag

DEFAULT_PORT = 1028
# ModifyGroup.mask bit N = field N. group_id is always included (bit 1).
MODIFY_GROUP_REMOTE_MASK = 0x102  # group_id + remote
MODIFY_GROUP_LED_MASK = 0x42  # group_id + led_mode
MODIFY_GROUP_BUZZER_MASK = 0x82  # group_id + buzzer_mode
MODIFY_GROUP_LED_BUZZER_MASK = 0xC2  # group_id + led_mode + buzzer_mode
# ModifyDevice.mask bit 1 = reverse_flow (field 1).
MODIFY_DEVICE_REVERSE_FLOW_MASK = 0x2


class SlavePingFlag(IntEnum):
    """SlavePing field 1 — device action selector (app: UDPCReq_SlavePing)."""

    IDENTIFY = 1
    FILTER_CLEANED = 18  # 0x12; marks filter cleaned / clears filterDirty


# Back-compat alias for identify.
SLAVE_PING_FLAG = SlavePingFlag.IDENTIFY


class WorkModeFamily(IntEnum):
    """Active ventilation family (RemoteControl field 4)."""

    HEAT_RECOVERY = 1
    BYPASS = 2


class FanSpeed(IntEnum):
    """Persisted fan speed level (RemoteControl field 5)."""

    LOW = 1
    MEDIUM = 2
    HIGH = 3


class WorkMode(IntEnum):
    """Combined work mode and speed wire code (RemoteControl field 2)."""

    OFF = 0
    HEAT_RECOVERY_LOW = 0x10
    HEAT_RECOVERY_MEDIUM = 0x11
    HEAT_RECOVERY_HIGH = 0x12
    BYPASS_LOW = 0x20
    BYPASS_MEDIUM = 0x21
    BYPASS_HIGH = 0x22

    @classmethod
    def from_family_and_speed(
        cls,
        family: WorkModeFamily,
        speed: FanSpeed,
    ) -> WorkMode:
        """Compute the wire work_mode from a family and fan speed."""
        base = 0x10 if family is WorkModeFamily.HEAT_RECOVERY else 0x20
        return cls(base | (int(speed) - 1))


class SpecialMode(IntEnum):
    """Temporary special operating mode (RemoteControl field 1)."""

    OFF = 0
    BOOST = 1
    SNOOZE = 2
    NIGHT = 3


class BypassRotation(IntEnum):
    """Airflow rotation direction in Bypass mode (RemoteControl field 3)."""

    FORWARD = 1
    REVERSE = 2


class DeviceStatus(IntFlag):
    """Device status bitfield (Device field 12 / cloud status_esp).

    App name for 0x400: filterDirty. Unknown bits are preserved.
    """

    FILTER_DIRTY = 0x400


class LedWorkMode(IntEnum):
    """Group LED mode (ModifyGroup field 6 / GroupDetail field 5)."""

    OFF = 0
    ON = 1
    DEBUG = 2
    OFF_WITH_ERR = 3


class BuzzerWorkMode(IntEnum):
    """Group buzzer mode (ModifyGroup field 7 / GroupDetail field 6)."""

    OFF = 0
    ON = 1
    DEBUG = 2
    OFF_WITH_ERR = 3
    ON_MUTE_ERR = 4


@dataclass(frozen=True, slots=True)
class Hello:
    """Master identity announcement (type 2)."""

    location_id: int
    mac: str
    ip: str
    stamp: int


@dataclass(frozen=True, slots=True)
class RemoteControl:
    """Group remote-control state."""

    special_mode: SpecialMode | int
    work_mode: WorkMode | int
    bypass_rotation: BypassRotation | int
    family: WorkModeFamily | int
    speed: FanSpeed | int
    special_mode_ends_at: int = 0
    work_mode_changed_at: int | None = None
    current_mode_duration_in: int | None = None
    current_mode_duration_out: int | None = None

    @property
    def is_on(self) -> bool:
        """Return True when the group is powered on."""
        return int(self.work_mode) != WorkMode.OFF

    def with_power(
        self,
        on: bool,
        *,
        family: WorkModeFamily | None = None,
    ) -> RemoteControl:
        """Return a copy with power turned on or off, preserving persisted speed."""
        if not on:
            return replace(self, work_mode=WorkMode.OFF)
        target_family = family if family is not None else WorkModeFamily(self.family)
        target_speed = FanSpeed(self.speed)
        return replace(
            self,
            family=target_family,
            work_mode=WorkMode.from_family_and_speed(target_family, target_speed),
        )

    def with_speed(
        self,
        speed: FanSpeed,
        *,
        family: WorkModeFamily | None = None,
    ) -> RemoteControl:
        """Return a copy set to the given speed (and optionally family)."""
        target_family = family if family is not None else WorkModeFamily(self.family)
        return replace(
            self,
            family=target_family,
            speed=speed,
            work_mode=WorkMode.from_family_and_speed(target_family, speed),
        )

    def with_family(self, family: WorkModeFamily) -> RemoteControl:
        """Return a copy switched to Heat Recovery or Bypass at the current speed."""
        if not self.is_on:
            return replace(self, family=family)
        return replace(
            self,
            family=family,
            work_mode=WorkMode.from_family_and_speed(family, FanSpeed(self.speed)),
        )

    def with_bypass_rotation(self, rotation: BypassRotation) -> RemoteControl:
        """Return a copy with the requested Bypass airflow direction."""
        return replace(self, bypass_rotation=rotation)

    def with_special_mode(self, mode: SpecialMode) -> RemoteControl:
        """Return a copy with Boost/Snooze/Night enabled or cleared."""
        return replace(self, special_mode=mode)


@dataclass(frozen=True, slots=True)
class GroupProfile:
    """Timing profile reported on a group."""

    special_mode_duration: int
    heat_recovery_cycles: tuple[int, ...]
    bypass_period: int


@dataclass(frozen=True, slots=True)
class Group:
    """Ventilation group reported by the master."""

    id: int
    name: str
    remote: RemoteControl
    profile: GroupProfile | None = None
    live_cycle_a: int = 0
    live_cycle_b: int = 0
    trailing: int = 0


@dataclass(frozen=True, slots=True)
class GroupDetail:
    """Full per-group config from 0x0113 (LED, buzzer, remote, cycles)."""

    id: int
    name: str
    remote: RemoteControl
    led_mode: LedWorkMode | int
    buzzer_mode: BuzzerWorkMode | int
    enable_schedule: bool = True
    profile: GroupProfile | None = None
    changed_at: int = 0
    live_cycle_a: int = 0
    live_cycle_b: int = 0
    trailing: int = 0


@dataclass(frozen=True, slots=True)
class FirmwareVersion:
    """Firmware identifier packed as major*1e8 + minor*1e6 + patch*1e4 + build."""

    major: int
    minor: int
    patch: int
    build: int

    def __post_init__(self) -> None:
        if (
            self.major < 0
            or not 0 <= self.minor < 100
            or not 0 <= self.patch < 100
            or not 0 <= self.build < 10_000
        ):
            text = f"{self.major}.{self.minor}.{self.patch}+{self.build}"
            raise ValueError(f"invalid firmware version {text}")

    @classmethod
    def from_int(cls, value: int) -> FirmwareVersion:
        """Decode the packed wire integer."""
        if value < 0:
            raise ValueError(f"invalid firmware version {value}")
        return cls(
            value // 100_000_000,
            (value // 1_000_000) % 100,
            (value // 10_000) % 100,
            value % 10_000,
        )

    def __int__(self) -> int:
        return (
            self.major * 100_000_000
            + self.minor * 1_000_000
            + self.patch * 10_000
            + self.build
        )

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}+{self.build}"


@dataclass(frozen=True, slots=True)
class Device:
    """Individual ventilation unit reported in DeviceList."""

    mac: str
    group_id: int
    rssi: int
    alive: bool
    reverse_flow: bool
    name: str
    firmware_version: FirmwareVersion
    ip: str
    status: DeviceStatus


@dataclass(frozen=True, slots=True)
class MasterInfo:
    """Identity information reported by the location master."""

    mac: str
    role: int
    firmware_version: FirmwareVersion
    version_string: str
    build: str
    name: str


@dataclass(frozen=True, slots=True)
class TimeConfig:
    """POSIX time-zone configuration reported by the master."""

    tz: str


@dataclass(frozen=True, slots=True)
class GroupStateUpdate:
    """Unsolicited group state push broadcast by the master (type 6)."""

    location_id: int
    group_id: int
    remote: RemoteControl


@dataclass(frozen=True, slots=True)
class AutoDiscoverResult:
    """First valid GroupState captured while listening for an unknown location."""

    location_id: int
    source_host: str
