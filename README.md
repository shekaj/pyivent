# pyivent

Vibe-coded async Python library for local control of i-Vent devices.

Designed to be used for Home Assistant integration: pure `asyncio`, injectable raw UDP sockets, typed immutable state models, push callbacks for unsolicited `GroupState` broadcasts, and coordinator-friendly read RPCs.

## Features

- **Auto discovery**: given a location, find its groups and devices on the local network.
- **Remote control**: power, speed, mode, and airflow direction. Reads device diagnostic information. Not the full surface.
- **Local only**: talks to the primary node on your LAN and does not connect to any cloud.

## Requirements

- Python `>= 3.12`
- `protobuf >= 6.30.2, < 8`
- `protoc` (`libprotoc 30.x`, only needed when regenerating bindings from `proto/ivent.proto`)

## Usage

### Basic async client

```python
import asyncio
from pyivent import (
    BypassRotation,
    FanSpeed,
    GroupStateUpdate,
    IVentClient,
    SpecialMode,
    WorkModeFamily,
)


async def main() -> None:
    async with IVentClient(
        location_id=123456789,
        broadcast_addr="192.0.2.255",  # or "255.255.255.255"
    ) as client:
        hello = await client.discover()
        print(f"Master: {hello.ip} ({hello.mac})")

        def on_push(update: GroupStateUpdate) -> None:
            print(f"Push for group 0x{update.group_id:08x}: {update.remote}")

        unsub = client.on_group_state(on_push)

        groups = await client.get_groups()
        devices = await client.get_devices()
        print(f"Found {len(groups)} groups and {len(devices)} devices")

        # Update a group's speed while preserving echoed fields
        target = groups[0]
        await client.set_group_remote(
            target.id,
            target.remote.with_speed(FanSpeed.HIGH),
        )

        # Other transitions
        _ = target.remote.with_power(False)
        _ = target.remote.with_family(WorkModeFamily.BYPASS)
        _ = target.remote.with_bypass_rotation(BypassRotation.REVERSE)
        _ = target.remote.with_special_mode(SpecialMode.BOOST)

        unsub()


asyncio.run(main())
```

### Injecting a custom socket (e.g. Home Assistant)

If you already know the master IP/MAC or want full control over socket options and interface binding:

```python
from pyivent import IVentClient, create_udp_socket

sock = create_udp_socket(("192.0.2.20", 1028), allow_broadcast=True)
client = IVentClient(
    location_id=123456789,
    sock=sock,
)
```

### Local test CLI (`main.py`)

A small script at the repository root prints primary node info, groups, remotes, and devices for a live location on your LAN:

```bash
uv run python main.py --location-id <YOUR_LOCATION_ID> --broadcast <SUBNET>.255

# Also stay connected and print live GroupState pushes until Ctrl+C
uv run python main.py --location-id <YOUR_LOCATION_ID> --broadcast <SUBNET>.255 --listen
```

You can also pass `--master-ip` and `--master-mac` to skip discovery, or set `IVENT_LOCATION_ID` in the environment.

## Building & Installation

```bash
# Build wheel and source distribution into dist/
uv build

# Install into another environment (or reference in Home Assistant manifest.json)
pip install .
```

## Development

The repository includes a `flake.nix` + `.envrc` providing Python 3.12, `uv`, and `protoc`.

```bash
# Enter the dev shell (or run `direnv allow`)
nix develop

# Install package and dev dependencies into .venv
uv sync

# Run tests, linter, formatter check, and strict type checks
uv run pytest
uv run ruff check
uv run ruff format --check
uv run mypy
```

### Regenerating protobuf bindings

If you modify `proto/ivent.proto`, recompile the private wire module and stubs:

```bash
protoc --python_out=src/pyivent/_proto --pyi_out=src/pyivent/_proto -I proto proto/ivent.proto
```
