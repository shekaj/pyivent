"""Async Python library for local control of i-Vent ventilation devices."""

from __future__ import annotations

from pyivent.client import IVentClient
from pyivent.discover import auto_discover
from pyivent.exceptions import (
    IVentAckError,
    IVentConnectionError,
    IVentError,
    IVentProtocolError,
    IVentTimeoutError,
)
from pyivent.models import (
    DEFAULT_PORT,
    AutoDiscoverResult,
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
from pyivent.transport import UdpTransport, create_udp_socket

__version__ = "0.3.0"

__all__ = [
    "DEFAULT_PORT",
    "AutoDiscoverResult",
    "BuzzerWorkMode",
    "BypassRotation",
    "Device",
    "DeviceStatus",
    "FanSpeed",
    "FirmwareVersion",
    "Group",
    "GroupDetail",
    "GroupProfile",
    "GroupStateUpdate",
    "Hello",
    "IVentAckError",
    "IVentClient",
    "IVentConnectionError",
    "IVentError",
    "IVentProtocolError",
    "IVentTimeoutError",
    "LedWorkMode",
    "MasterInfo",
    "RemoteControl",
    "SlavePingFlag",
    "SpecialMode",
    "TimeConfig",
    "UdpTransport",
    "WorkMode",
    "WorkModeFamily",
    "__version__",
    "auto_discover",
    "create_udp_socket",
]
