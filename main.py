"""Local CLI script for exercising pyivent against a real i-Vent location."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from pyivent import (
    DEFAULT_PORT,
    Group,
    GroupStateUpdate,
    IVentClient,
    IVentError,
    RemoteControl,
)


def _format_remote(remote: RemoteControl) -> str:
    work_mode = getattr(remote.work_mode, "name", str(remote.work_mode))
    family = getattr(remote.family, "name", str(remote.family))
    speed = getattr(remote.speed, "name", str(remote.speed))
    rotation = getattr(remote.bypass_rotation, "name", str(remote.bypass_rotation))
    special = getattr(remote.special_mode, "name", str(remote.special_mode))
    durations = (
        f"{remote.current_mode_duration_in}/{remote.current_mode_duration_out}s"
        if remote.current_mode_duration_in is not None
        else "unset"
    )
    return (
        f"power={'ON' if remote.is_on else 'OFF'}, "
        f"work_mode={work_mode}, "
        f"family={family}, "
        f"speed={speed}, "
        f"rotation={rotation}, "
        f"special={special}, "
        f"special_ends_at={remote.special_mode_ends_at}, "
        f"changed_at={remote.work_mode_changed_at}, "
        f"cycle_in/out={durations}"
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Discover an i-Vent master and print groups, devices, and remotes.",
    )
    env_loc = os.environ.get("IVENT_LOCATION_ID")
    parser.add_argument(
        "--location-id",
        type=int,
        default=int(env_loc) if env_loc is not None else None,
        required=env_loc is None,
        help="i-Vent location ID (or set IVENT_LOCATION_ID)",
    )
    parser.add_argument(
        "--broadcast",
        default="255.255.255.255",
        help="Broadcast IPv4 for discovery (e.g. 192.168.1.255; default: %(default)s)",
    )
    parser.add_argument(
        "--bind",
        default="0.0.0.0",
        help="Local IPv4 address to bind (default: %(default)s)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help="UDP port (default: %(default)s)",
    )
    parser.add_argument(
        "--local-ip",
        default=None,
        help="Explicit local IPv4 advertised in Seek (auto-detected if omitted)",
    )
    parser.add_argument(
        "--master-ip",
        default=None,
        help="Skip discovery by specifying the master IPv4 directly",
    )
    parser.add_argument(
        "--master-mac",
        default=None,
        help="Master MAC address (required with --master-ip)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=3.0,
        help="RPC / discovery timeout in seconds (default: %(default)s)",
    )
    parser.add_argument(
        "--listen",
        action="store_true",
        help="Stay connected and print live GroupState broadcasts until Ctrl+C",
    )
    return parser.parse_args()


async def _run(args: argparse.Namespace) -> None:
    async with IVentClient(
        args.location_id,
        master_ip=args.master_ip,
        master_mac=args.master_mac,
        local_addr=(args.bind, args.port),
        broadcast_addr=args.broadcast,
        port=args.port,
        local_ip=args.local_ip,
        timeout=args.timeout,
    ) as client:
        if client.master_ip is None or client.master_mac is None:
            print(
                f"Discovering master for location {args.location_id} "
                f"via {args.broadcast}:{args.port}..."
            )
            hello = await client.discover()
            print(f"Found master: {hello.ip} ({hello.mac}), stamp={hello.stamp}")

        master_info, time_config, net_hash, groups, devices = await asyncio.gather(
            client.get_master_info(),
            client.get_time_config(),
            client.get_network_hash(),
            client.get_groups(),
            client.get_devices(),
        )

        print("\n=== Master ===")
        print(
            f"  {master_info.name} | ip={client.master_ip} | mac={master_info.mac} | "
            f"fw={master_info.firmware_version} ({master_info.version_string} "
            f"{master_info.build}) | tz={time_config.tz} | hash=0x{net_hash:016x}"
        )

        groups_by_id: dict[int, Group] = {group.id: group for group in groups}

        print(f"\n=== Groups & Remotes ({len(groups)}) ===")
        for group in groups:
            print(
                f"  [0x{group.id:08x}] {group.name} "
                f"(live_cycle={group.live_cycle_a}/{group.live_cycle_b}s)"
            )
            print(f"    remote: {_format_remote(group.remote)}")

        print(f"\n=== Devices ({len(devices)}) ===")
        for device in devices:
            group_name = (
                groups_by_id[device.group_id].name
                if device.group_id in groups_by_id
                else f"0x{device.group_id:08x}"
            )
            print(
                f"  {device.name} | mac={device.mac} | ip={device.ip} | "
                f"group={group_name} (0x{device.group_id:08x}) | "
                f"rssi={device.rssi} dBm | alive={device.alive} | "
                f"reverse_flow={device.reverse_flow} | fw={device.firmware_version} | "
                f"status={device.status}"
            )

        if args.listen:
            print("\nListening for GroupState broadcasts (Ctrl+C to stop)...")

            def _on_push(update: GroupStateUpdate) -> None:
                name = (
                    groups_by_id[update.group_id].name
                    if update.group_id in groups_by_id
                    else f"0x{update.group_id:08x}"
                )
                print(
                    f"  [push] {name} (0x{update.group_id:08x}): "
                    f"{_format_remote(update.remote)}"
                )

            client.on_group_state(_on_push)
            await asyncio.Event().wait()


def main() -> int:
    args = _parse_args()
    try:
        asyncio.run(_run(args))
    except KeyboardInterrupt:
        return 0
    except IVentError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
