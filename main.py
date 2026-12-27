"""Interactive local CLI for exercising pyivent against a real i-Vent location."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from pyivent import (
    DEFAULT_PORT,
    BuzzerWorkMode,
    BypassRotation,
    Device,
    DeviceStatus,
    FanSpeed,
    Group,
    GroupStateUpdate,
    IVentClient,
    IVentError,
    LedWorkMode,
    RemoteControl,
    SpecialMode,
    WorkModeFamily,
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
        description=(
            "Discover an i-Vent master, then open a small interactive menu "
            "to call library methods against live devices."
        ),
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
    return parser.parse_args()


async def _ask(prompt: str) -> str:
    return (await asyncio.to_thread(input, prompt)).strip()


async def _pick_index(prompt: str, count: int) -> int | None:
    raw = await _ask(prompt)
    if not raw:
        return None
    try:
        index = int(raw)
    except ValueError:
        print("  Not a number.")
        return None
    if not 1 <= index <= count:
        print(f"  Pick 1..{count}.")
        return None
    return index - 1


def _print_groups(groups: list[Group]) -> None:
    print(f"\n=== Groups ({len(groups)}) ===")
    for i, group in enumerate(groups, start=1):
        print(
            f"  [{i}] 0x{group.id:08x} {group.name} "
            f"(live_cycle={group.live_cycle_a}/{group.live_cycle_b}s)"
        )
        print(f"      remote: {_format_remote(group.remote)}")


def _print_devices(devices: list[Device], groups_by_id: dict[int, Group]) -> None:
    print(f"\n=== Devices ({len(devices)}) ===")
    for i, device in enumerate(devices, start=1):
        group = groups_by_id.get(device.group_id)
        group_label = (
            f"{group.name} (0x{device.group_id:08x})"
            if group is not None
            else f"0x{device.group_id:08x}"
        )
        dirty = bool(device.status & DeviceStatus.FILTER_DIRTY)
        print(
            f"  [{i}] {device.name} | mac={device.mac} | ip={device.ip} | "
            f"group={group_label} | rssi={device.rssi} dBm | "
            f"alive={device.alive} | reverse_flow={device.reverse_flow} | "
            f"filter_dirty={dirty} | fw={device.firmware_version} | "
            f"status={int(device.status)}"
        )


async def _refresh(
    client: IVentClient,
) -> tuple[list[Group], list[Device], dict[int, Group]]:
    groups, devices = await asyncio.gather(client.get_groups(), client.get_devices())
    return groups, devices, {group.id: group for group in groups}


async def _set_group_remote_menu(
    client: IVentClient,
    groups: list[Group],
) -> list[Group]:
    if not groups:
        print("  No groups loaded. Refresh first.")
        return groups

    _print_groups(groups)
    picked = await _pick_index("Group # (empty cancels): ", len(groups))
    if picked is None:
        return groups
    group = groups[picked]
    remote = group.remote

    print(
        "\n  Edit: [1] power  [2] speed  [3] family  [4] rotation  "
        "[5] special  [Enter] cancel"
    )
    choice = await _ask("  Choice: ")
    updated: RemoteControl | None = None

    if choice == "1":
        on = (await _ask("  Power on? [y/N]: ")).lower().startswith("y")
        updated = remote.with_power(on)
    elif choice == "2":
        print("  Speed: [1] low  [2] medium  [3] high")
        speed_pick = await _pick_index("  Speed #: ", 3)
        if speed_pick is not None:
            updated = remote.with_speed(FanSpeed(speed_pick + 1))
    elif choice == "3":
        print("  Family: [1] Heat Recovery  [2] Bypass")
        fam_pick = await _pick_index("  Family #: ", 2)
        if fam_pick is not None:
            updated = remote.with_family(WorkModeFamily(fam_pick + 1))
    elif choice == "4":
        print("  Rotation: [1] Forward  [2] Reverse")
        rot_pick = await _pick_index("  Rotation #: ", 2)
        if rot_pick is not None:
            updated = remote.with_bypass_rotation(BypassRotation(rot_pick + 1))
    elif choice == "5":
        print("  Special: [1] off  [2] Boost  [3] Snooze  [4] Night")
        sp_pick = await _pick_index("  Special #: ", 4)
        if sp_pick is not None:
            updated = remote.with_special_mode(SpecialMode(sp_pick))
    else:
        print("  Cancelled.")
        return groups

    if updated is None:
        return groups

    print(f"  Writing: {_format_remote(updated)}")
    await client.modify_group(group.id).with_remote(updated)
    print("  Ack OK. Refreshing groups...")
    groups, _, _ = await _refresh(client)
    return groups


async def _mark_filter_cleaned_menu(
    client: IVentClient,
    devices: list[Device],
    groups_by_id: dict[int, Group],
) -> list[Device]:
    if not devices:
        print("  No devices loaded. Refresh first.")
        return devices

    _print_devices(devices, groups_by_id)
    picked = await _pick_index("Device # (empty cancels): ", len(devices))
    if picked is None:
        return devices
    device = devices[picked]
    dirty = bool(device.status & DeviceStatus.FILTER_DIRTY)
    print(
        f"  {device.name} ({device.mac} @ {device.ip}): "
        f"filter_dirty={dirty} status={int(device.status)}"
    )
    confirm = (await _ask("  Mark filter cleaned? [y/N]: ")).lower()
    if not confirm.startswith("y"):
        print("  Cancelled.")
        return devices
    before_hash = await client.get_network_hash()
    print("  Sending SlavePing flag=18...")
    await client.mark_filter_cleaned(device)
    print("  Ack OK. Refreshing devices (hash should change)...")
    _, devices, _ = await _refresh(client)
    after_hash = await client.get_network_hash()
    updated = next((d for d in devices if d.mac == device.mac), None)
    if updated is not None:
        dirty_now = bool(updated.status & DeviceStatus.FILTER_DIRTY)
        print(
            f"  filter_dirty now={dirty_now} status={int(updated.status)} | "
            f"hash 0x{before_hash:016x} -> 0x{after_hash:016x}"
        )
    else:
        print(f"  hash 0x{before_hash:016x} -> 0x{after_hash:016x}")
    return devices


_LED_CHOICES: list[tuple[str, LedWorkMode]] = [
    ("OFF", LedWorkMode.OFF),
    ("ON", LedWorkMode.ON),
    ("OFF / ERROR ON", LedWorkMode.OFF_WITH_ERR),
]
_BUZZER_CHOICES: list[tuple[str, BuzzerWorkMode]] = [
    ("OFF", BuzzerWorkMode.OFF),
    ("ON", BuzzerWorkMode.ON),
    ("OFF / ERROR ON", BuzzerWorkMode.OFF_WITH_ERR),
    ("ON / ERROR OFF", BuzzerWorkMode.ON_MUTE_ERR),
]


async def _pick_enum_choice[EnumT](
    prompt: str,
    choices: list[tuple[str, EnumT]],
) -> EnumT | None:
    for i, (label, _) in enumerate(choices, start=1):
        print(f"    [{i}] {label}")
    picked = await _pick_index(prompt, len(choices))
    if picked is None:
        return None
    return choices[picked][1]


async def _group_detail_menu(client: IVentClient, groups: list[Group]) -> None:
    if not groups:
        print("  No groups loaded. Refresh first.")
        return
    _print_groups(groups)
    picked = await _pick_index("Group # for detail (empty cancels): ", len(groups))
    if picked is None:
        return
    group = groups[picked]
    detail = await client.get_group_detail(group.id)
    led = getattr(detail.led_mode, "name", str(detail.led_mode))
    buzzer = getattr(detail.buzzer_mode, "name", str(detail.buzzer_mode))
    print(
        f"  {detail.name} (0x{detail.id:08x}): "
        f"led={led} | buzzer={buzzer} | "
        f"enable_schedule={detail.enable_schedule} | "
        f"changed_at={detail.changed_at} | "
        f"cycles={detail.live_cycle_a}/{detail.live_cycle_b}s"
    )
    print(f"  remote: {_format_remote(detail.remote)}")


async def _set_group_led_buzzer_menu(
    client: IVentClient,
    groups: list[Group],
) -> None:
    if not groups:
        print("  No groups loaded. Refresh first.")
        return
    _print_groups(groups)
    picked = await _pick_index("Group # (empty cancels): ", len(groups))
    if picked is None:
        return
    group = groups[picked]
    detail = await client.get_group_detail(group.id)
    print(
        f"  Current: led={getattr(detail.led_mode, 'name', detail.led_mode)} "
        f"buzzer={getattr(detail.buzzer_mode, 'name', detail.buzzer_mode)}"
    )
    print("  LED (empty keeps current):")
    led = await _pick_enum_choice("  LED # (empty skips): ", _LED_CHOICES)
    print("  Buzzer (empty keeps current):")
    buzzer = await _pick_enum_choice("  Buzzer # (empty skips): ", _BUZZER_CHOICES)
    if led is None and buzzer is None:
        print("  Nothing to write.")
        return
    print(f"  Writing led={led} buzzer={buzzer}...")
    builder = client.modify_group(group.id)
    if led is not None:
        builder = builder.with_led(led)
    if buzzer is not None:
        builder = builder.with_buzzer(buzzer)
    await builder
    updated = await client.get_group_detail(group.id)
    print(
        f"  Now: led={getattr(updated.led_mode, 'name', updated.led_mode)} "
        f"buzzer={getattr(updated.buzzer_mode, 'name', updated.buzzer_mode)}"
    )


async def _set_device_reverse_flow_menu(
    client: IVentClient,
    devices: list[Device],
    groups_by_id: dict[int, Group],
) -> list[Device]:
    if not devices:
        print("  No devices loaded. Refresh first.")
        return devices

    _print_devices(devices, groups_by_id)
    picked = await _pick_index("Device # (empty cancels): ", len(devices))
    if picked is None:
        return devices
    device = devices[picked]
    print(
        f"  {device.name} ({device.mac} @ {device.ip}): "
        f"reverse_flow={device.reverse_flow}"
    )
    answer = (await _ask("  Set reverse_flow on? [y/N] (empty cancels): ")).lower()
    if not answer:
        print("  Cancelled.")
        return devices
    reverse_flow = answer.startswith("y")
    before_hash = await client.get_network_hash()
    print(f"  Writing reverse_flow={reverse_flow}...")
    await client.modify_device(device).with_reverse_flow(reverse_flow)
    print("  Ack OK. Refreshing devices (hash should change)...")
    _, devices, _ = await _refresh(client)
    after_hash = await client.get_network_hash()
    updated = next((d for d in devices if d.mac == device.mac), None)
    shown = updated.reverse_flow if updated is not None else "?"
    print(
        f"  reverse_flow now={shown} | hash 0x{before_hash:016x} -> 0x{after_hash:016x}"
    )
    return devices


async def _repl(client: IVentClient) -> None:
    groups, devices, groups_by_id = await _refresh(client)
    _print_groups(groups)
    _print_devices(devices, groups_by_id)

    def _on_push(update: GroupStateUpdate) -> None:
        name = (
            groups_by_id[update.group_id].name
            if update.group_id in groups_by_id
            else f"0x{update.group_id:08x}"
        )
        print(
            f"\n  [push] {name} (0x{update.group_id:08x}): "
            f"{_format_remote(update.remote)}"
        )

    unsub_push = client.on_group_state(_on_push)
    print("\nGroupState pushes print live while you use the menu.")
    print("Ctrl+C or [0] to quit.")

    try:
        while True:
            print(
                "\n"
                "  [1] Refresh directory\n"
                "  [2] Show groups\n"
                "  [3] Show devices\n"
                "  [4] Identify device\n"
                "  [5] Network hash\n"
                "  [6] Master info\n"
                "  [7] Time config\n"
                "  [8] Set group remote\n"
                "  [9] Set device reverse_flow\n"
                "  [a] Mark filter cleaned\n"
                "  [b] Group detail (LED/buzzer)\n"
                "  [c] Set group LED/buzzer\n"
                "  [0] Quit"
            )
            choice = await _ask("> ")

            try:
                if choice in {"0", "q", "quit", "exit"}:
                    return
                if choice == "1":
                    groups, devices, groups_by_id = await _refresh(client)
                    net_hash = await client.get_network_hash()
                    print(
                        f"  Reloaded {len(groups)} groups, {len(devices)} devices, "
                        f"hash=0x{net_hash:016x}"
                    )
                elif choice == "2":
                    _print_groups(groups)
                elif choice == "3":
                    _print_devices(devices, groups_by_id)
                elif choice == "4":
                    if not devices:
                        print("  No devices loaded. Refresh first.")
                        continue
                    _print_devices(devices, groups_by_id)
                    picked = await _pick_index(
                        "Device # to identify (empty cancels): ",
                        len(devices),
                    )
                    if picked is None:
                        continue
                    device = devices[picked]
                    print(
                        f"  Identifying {device.name} ({device.mac} @ {device.ip})..."
                    )
                    await client.identify_device(device)
                    print("  Ack OK.")
                elif choice == "5":
                    net_hash = await client.get_network_hash()
                    print(f"  network_hash=0x{net_hash:016x} ({net_hash})")
                elif choice == "6":
                    info = await client.get_master_info()
                    print(
                        f"  {info.name} | mac={info.mac} | role={info.role} | "
                        f"fw={info.firmware_version} "
                        f"({info.version_string} {info.build})"
                    )
                elif choice == "7":
                    cfg = await client.get_time_config()
                    print(f"  tz={cfg.tz}")
                elif choice == "8":
                    groups = await _set_group_remote_menu(client, groups)
                    groups_by_id = {group.id: group for group in groups}
                elif choice == "9":
                    devices = await _set_device_reverse_flow_menu(
                        client, devices, groups_by_id
                    )
                elif choice in {"a", "A"}:
                    devices = await _mark_filter_cleaned_menu(
                        client, devices, groups_by_id
                    )
                elif choice in {"b", "B"}:
                    await _group_detail_menu(client, groups)
                elif choice in {"c", "C"}:
                    await _set_group_led_buzzer_menu(client, groups)
                else:
                    print("  Unknown choice.")
            except IVentError as err:
                print(f"  Error: {err}")
    finally:
        unsub_push()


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

        master_info, time_config, net_hash = await asyncio.gather(
            client.get_master_info(),
            client.get_time_config(),
            client.get_network_hash(),
        )
        print("\n=== Master ===")
        print(
            f"  {master_info.name} | ip={client.master_ip} | mac={master_info.mac} | "
            f"fw={master_info.firmware_version} ({master_info.version_string} "
            f"{master_info.build}) | tz={time_config.tz} | hash=0x{net_hash:016x}"
        )

        await _repl(client)


def main() -> int:
    args = _parse_args()
    try:
        asyncio.run(_run(args))
    except KeyboardInterrupt:
        print()
        return 0
    except IVentError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
