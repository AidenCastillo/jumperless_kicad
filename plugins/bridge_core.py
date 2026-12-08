import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import serial
import serial.tools.list_ports

JUMPERLESS_DIRECT_NODES = {
    "TOP_RAIL", "BOTTOM_RAIL", "GND",
    "DAC0", "DAC1", "ADC0", "ADC1", "ADC2", "ADC3",
    "GPIO_1", "GPIO_2", "GPIO_3", "GPIO_4", "GPIO_5", "GPIO_6", "GPIO_7", "GPIO_8",
    "UART_TX", "UART_RX",
    "D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10", "D11", "D12", "D13",
    "A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7",
}


def find_kicad_cli() -> str:
    """Finds kicad-cli in PATH or standard Windows/macOS/Linux install paths."""
    cli = shutil.which("kicad-cli")
    if cli:
        return cli
    for ver in ("10.0", "9.0", "8.0", "7.0"):
        win_path = Path(rf"C:\Program Files\KiCad\{ver}\bin\kicad-cli.exe")
        if win_path.exists():
            return str(win_path)
    mac_path = Path("/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")
    if mac_path.exists():
        return str(mac_path)
    raise FileNotFoundError("Could not find kicad-cli.")


def resolve_dip_pin(pin_num: int, pin_count: int, pin1_row: int) -> int:
    """Calculates physical breadboard row for a standard DIP IC straddling the trench."""
    half = pin_count // 2
    if 1 <= pin_num <= half:
        return pin1_row + (pin_num - 1)
    elif half < pin_num <= pin_count:
        offset_from_end = pin_count - pin_num
        return (pin1_row + 30) + offset_from_end
    raise ValueError(f"Pin {pin_num} out of range for DIP-{pin_count}")


def parse_voltage_net(net_name: str) -> float | None:
    """Detects KiCad power nets like '+5V', '+3V3', '+3.3V', '-5V' -> float volts."""
    clean = net_name.strip().lstrip("/").upper()
    m = re.search(r"([+-]?\d+)(?:[V\.](\d+))?V?$", clean)
    if not m:
        return None
    if not (clean.startswith(("+", "-")) or clean.endswith("V") or "V" in clean):
        return None
    whole = m.group(1)
    frac = m.group(2) or "0"
    try:
        val = float(f"{whole}.{frac}")
        if -8.0 <= val <= 8.0 and val != 0.0:
            return val
    except ValueError:
        pass
    return None


def build_pin_lookup_from_xml(root: ET.Element) -> dict[tuple[str, str], str]:
    """Reads JL_DIP, JL_PINS, and JL_MAP custom fields directly from KiCad XML components."""
    lookup: dict[tuple[str, str], str] = {}

    for comp in root.findall("./components/comp"):
        ref = comp.attrib.get("ref", "")
        fields = {
            f.attrib.get("name", "").upper(): (f.text or "").strip()
            for f in comp.findall("./fields/field")
        }

        xml_pins = [p.attrib.get("num", "") for p in comp.findall("./pins/pin")]
        numeric_pins = sorted([int(p) for p in xml_pins if p.isdigit()])

        # 1. Handle JL_DIP="10" or JL_DIP="10,8"
        if "JL_DIP" in fields and fields["JL_DIP"]:
            parts = [x.strip() for x in fields["JL_DIP"].split(",")]
            pin1_row = int(parts[0])
            pin_count = int(parts[1]) if len(parts) > 1 else (max(numeric_pins) if numeric_pins else 8)
            for p in range(1, pin_count + 1):
                lookup[(ref, str(p))] = str(resolve_dip_pin(p, pin_count, pin1_row))

        # 2. Handle JL_PINS="20,21"
        if "JL_PINS" in fields and fields["JL_PINS"]:
            targets = [x.strip().upper() for x in fields["JL_PINS"].split(",") if x.strip()]
            for idx, target in enumerate(targets, start=1):
                lookup[(ref, str(idx))] = target

        # 3. Handle JL_MAP="1:ADC0, 2:25"
        if "JL_MAP" in fields and fields["JL_MAP"]:
            pairs = [x.strip() for x in fields["JL_MAP"].split(",") if ":" in x]
            for pair in pairs:
                pin_id, target = [x.strip() for x in pair.split(":", 1)]
                lookup[(ref, pin_id)] = target.upper()

    return lookup


def export_kicad_netlist(sch_path: Path, xml_out: Path) -> bool:
    """Runs kicad-cli headlessly to dump the XML netlist (hides console popup on Windows)."""
    cmd = [
        find_kicad_cli(),
        "sch",
        "export",
        "netlist",
        "--format",
        "kicadxml",
        "--output",
        str(xml_out),
        str(sch_path),
    ]
    # Prevent brief black console window flashes on Windows whenever Ctrl+S triggers
    creationflags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    result = subprocess.run(cmd, capture_output=True, text=True, creationflags=creationflags)
    if result.returncode != 0:
        print(f"[Jumperless Sync] kicad-cli error:\n{result.stderr}")
        return False
    return True


def parse_netlist(xml_path: Path) -> tuple[list[str], list[str]]:
    """Returns (bridge_pairs, rail_voltage_commands) extracted from KiCad XML."""
    tree = ET.parse(xml_path)
    root = tree.getroot()

    pin_lookup = build_pin_lookup_from_xml(root)
    bridges: list[str] = []
    rail_assignments: dict[str, tuple[str, float]] = {}
    available_rails = ["TOP_RAIL", "BOTTOM_RAIL"]

    for net in root.findall("./nets/net"):
        raw_name = net.attrib.get("name", "")
        clean_name = raw_name.strip().lstrip("/").upper()
        resolved_nodes: list[str] = []

        if clean_name in ("GND", "AGND", "DGND", "VSS"):
            resolved_nodes.append("GND")
        elif clean_name in JUMPERLESS_DIRECT_NODES:
            resolved_nodes.append(clean_name)
        else:
            volts = parse_voltage_net(raw_name)
            if volts is not None:
                if raw_name not in rail_assignments and available_rails:
                    assigned_rail = available_rails.pop(0)
                    rail_assignments[raw_name] = (assigned_rail, volts)
                if raw_name in rail_assignments:
                    resolved_nodes.append(rail_assignments[raw_name][0])

        for node in net.findall("node"):
            ref = node.attrib.get("ref", "")
            pin = node.attrib.get("pin", "")
            if (ref, pin) in pin_lookup:
                resolved_nodes.append(pin_lookup[(ref, pin)])

        unique_nodes = list(dict.fromkeys(resolved_nodes))
        if len(unique_nodes) >= 2:
            for i in range(len(unique_nodes) - 1):
                bridges.append(f"{unique_nodes[i]}-{unique_nodes[i + 1]}")

    voltage_cmds = [f"{rail}>{volts:.1f}V" for rail, volts in rail_assignments.values()]
    return bridges, voltage_cmds


def find_jumperless_port() -> str | None:
    """Finds the primary Jumperless V5 USB serial port (Interface 0 of 1D50:ACAB)."""
    jl_ports = [
        p for p in serial.tools.list_ports.comports()
        if (p.vid == 0x1D50 and p.pid == 0xACAB)
        or "JLV5PORT" in (p.hwid or "")
    ]
    if not jl_ports:
        return None
    for p in jl_ports:
        if ":x." not in (p.hwid or "").lower():
            return p.device
    return jl_ports[0].device


def send_to_jumperless(
    bridges: list[str],
    voltage_cmds: list[str],
    port_name: str | None = None,
    dry_run: bool = False,
) -> tuple[bool, str]:
    """Transmits the netlist string to Jumperless V5 and returns (success, status_message)."""
    all_tokens = bridges + voltage_cmds
    payload = f"f {{ {', '.join(all_tokens)} }}\n"
    print(f"[Jumperless Sync] {payload.strip()}")

    if dry_run:
        return True, f"Dry-run: {payload.strip()}"

    if not port_name:
        port_name = find_jumperless_port()
    if not port_name:
        msg = "Jumperless V5 not detected on USB."
        print(f"[Jumperless Sync] {msg}")
        return False, msg

    try:
        with serial.Serial(port_name, 115200, timeout=1) as ser:
            ser.write(payload.encode("utf-8"))
            time.sleep(0.12)
            response = ser.read_all().decode("utf-8", errors="ignore").strip()
            msg = f"Sent to {port_name}: {payload.strip()}"
            print(f"[Jumperless Sync] {msg} | Reply: {response.splitlines()[0] if response else 'OK'}")
            return True, msg
    except serial.SerialException as e:
        msg = f"Serial error on {port_name}: {e}"
        print(f"[Jumperless Sync] {msg}")
        return False, msg
