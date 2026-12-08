Here is the updated README.md covering both the KiCad Action Plugin and the Standalone CLI, followed by a structured TODO list for your next development milestones.

Updated README.md

markdown

# KiCad to Jumperless V5 Live Sync Bridge

Turn **KiCad** into a live, schematic-driven router for the **[Jumperless V5](https://github.com)**.

Plug your physical components into the Jumperless V5 breadboard once, tag their row locations inside KiCad's symbol properties, and press **`Ctrl+S`**—every wire, power rail, and instrument connection you draw in KiCad immediately updates on your hardware over USB serial.

---

## Features

- **Two Ways to Run:** Use it as a **one-click KiCad Toolbar Plugin** or as a **standalone background CLI daemon**.
- **Live Auto-Routing on Save:** Watches your active `.kicad_sch` file and updates the Jumperless V5 crossbar matrix immediately when you press `Ctrl+S`.
- **Self-Contained KiCad Schematics (No Config Files):** Reads physical breadboard coordinates directly from custom fields inside your KiCad symbols (`JL_DIP`, `JL_PINS`, `JL_MAP`).
- **Automatic Power Rail & Voltage Detection:** Automatically detects KiCad power symbols (`+5V`, `+3V3`, `-5V`, `+8V`, `GND`), assigns them to `TOP_RAIL` / `BOTTOM_RAIL`, and sets their output voltages (`TOP_RAIL>5.0V`).
- **Built-In Instrument & Nano Header Routing:** Attach standard KiCad net labels (`ADC0`, `DAC0`, `GPIO_1`, `D2`, `UART_TX`, etc.) to route wires directly to Jumperless V5's internal hardware.
- **Smart USB Auto-Detection:** Automatically identifies the primary Jumperless V5 command terminal (`VID:PID 1D50:ACAB`, Interface 0) across Windows, macOS, and Linux without colliding with the MicroPython REPL or auxiliary serial ports.

---

## 1. Schematic Setup Guide

### Tag Component Rows in KiCad

Insert your real parts into the Jumperless V5 breadboard (rows `1–30` on the bottom half, `31–60` on the top half). In KiCad's **Schematic Editor**, select a component, press **`E`** (_Symbol Properties_), and add **one** of these custom fields:

| Component Type                        | Field Name | Example Value      | Behavior                                                                                                                                     |
| :------------------------------------ | :--------- | :----------------- | :------------------------------------------------------------------------------------------------------------------------------------------- |
| **DIP IC** (straddling center trench) | `JL_DIP`   | `10` _(or `10,8`)_ | Maps Pin 1 to **Row 10** and calculates all remaining pins around the trench. Auto-detects pin count from the symbol, or override with `,8`. |
| **2-Pin / Multi-Pin Parts**           | `JL_PINS`  | `20,21`            | Maps Pin 1 \(\rightarrow\) **Row 20**, Pin 2 \(\rightarrow\) **Row 21**, etc.                                                                |
| **Specific Pin Overrides**            | `JL_MAP`   | `1:ADC0, 2:25`     | Maps individual pin numbers directly to Jumperless nodes or row numbers.                                                                     |

### Add Power Symbols (`P`)

- **`GND` / `AGND` / `DGND` / `VSS`** \(\rightarrow\) Routes to Jumperless `GND`.
- **First voltage symbol** (e.g., `+5V`) \(\rightarrow\) Routes to `TOP_RAIL` and enables `TOP_RAIL>5.0V`.
- **Second voltage symbol** (e.g., `+3V3` or `-5V`) \(\rightarrow\) Routes to `BOTTOM_RAIL` and enables `BOTTOM_RAIL>3.3V` (or `-5.0V`).

### Route to Internal Hardware via Net Labels (`L`)

Attach a KiCad net label (`L`) with any of these exact names to connect a wire straight to Jumperless V5 hardware:

- **Analog:** `ADC0`–`ADC3`, `DAC0`–`DAC1`
- **GPIO & UART:** `GPIO_1`–`GPIO_8`, `UART_TX`, `UART_RX`
- **Arduino Nano Header:** `D0`–`D13`, `A0`–`A7`

---

## 2. Installation & Usage

### Option A: Native KiCad Action Plugin (Toolbar Button)

1. **Install `pyserial` into KiCad's bundled Python:**
   Open **KiCad Command Prompt** (or run KiCad's `python.exe` directly) and run:
    ```bash
    python -m pip install pyserial
    Use code with caution.
    ```
2. Generate the toolbar icons (optional, if building from source):bash
   python make_icons.py
   Use code with caution.
3. Copy the plugin folder (**init**.py, plugin_action.py, bridge_core.py, icon_24.png) into your KiCad user plugins folder:
   • Windows: Documents\KiCad\<version>\scripting\plugins\jumperless_sync\
   • macOS: ~/Documents/KiCad/<version>/scripting/plugins/jumperless_sync/
   • Linux: ~/.local/share/kicad/<version>/scripting/plugins/jumperless_sync/
4. Activate in KiCad:
   Open your project's PCB Editor \(\rightarrow \) Tools \(\rightarrow \) External Plugins \(\rightarrow \) Refresh Plugins. Click the Jumperless V5 Live Sync toolbar icon once to start syncing, then switch to the Schematic Editor and press Ctrl+S whenever you edit wires.

Option B: Standalone CLI Daemon

1. Install dependencies:bash
   pip install pyserial watchdog
   Use code with caution.
2. Run the watcher:bash
   python bridge.py path/to/your_project.kicad_sch
   Use code with caution.

Flag Description
--dry-run
Parses the schematic and prints the f { ... } command without transmitting over USB.
--port COM11
Manually specify the Jumperless serial port if needed.

## Project Structure

### Project `TODO` List

#### Phase 1: Core UX & KiCad Integration

- [ ] **Migrate Plugin to KiCad 9/10 IPC API (`kicad-python`):** Move the toolbar button from the PCB Editor (`pcbnew.ActionPlugin`) directly into the **Schematic Editor (`eeschema`)** toolbar using `"scopes": ["schematic"]` in `plugin.json`, removing the requirement to have a `.kicad_pcb` file open.
- [ ] **Modeless Status Panel / Tray Indicator:** Replace popup `wx.MessageBox` alerts with a compact, non-blocking status window (or status bar message) showing the active COM port, last synced timestamp, and last transmitted `f { ... }` string.
- [ ] **Auto-Reconnecting Serial Handler:** Gracefully recover if the Jumperless V5 is unplugged, reset, or power-cycled while KiCad remains open.

#### Phase 2: Breadboard Visuals & Guided Setup

- [ ] **Interactive Component Placement Guide (`--guide`):** Add a step-by-step mode that reads all `JL_DIP` and `JL_PINS` components in the schematic and lights up their target rows on the Jumperless (e.g., Pin 1 in green, remaining pins in cyan) so users can plug in physical parts without counting breadboard holes.
- [ ] **Custom Net RGB Colors (`JL_COLOR`):** Support custom LED wire colors per net (e.g., auto-coloring `+5V` red, `GND` blue, and reading optional `JL_COLOR` net labels) using Jumperless V5's net color serial commands.
- [ ] **Crossbar Routing Conflict Parser:** Read the full serial response from Jumperless after sending `f { ... }` and surface a clear warning in KiCad/terminal if a dense circuit hits a CH446Q crossbar routing conflict.

#### Phase 3: Ecosystem & Packaging

- [ ] **Create `JumperlessV5.kicad_sym` Symbol Library:** Build a reusable KiCad symbol library with pre-configured symbols for the Jumperless V5 Header (`ADC0–3`, `DAC0–1`, `GPIO_1–8`, `TOP_RAIL`, `BOTTOM_RAIL`), Arduino Nano footprint, and standard DIP-8/14/16 templates with `JL_DIP` fields pre-populated.
- [ ] **Build PCM `.zip` Release Script (`build_pcm.py`):** Automate packaging `metadata.json`, `plugins/`, and `resources/` into a versioned `.zip` with SHA256 hashes for one-click installation via KiCad's **Plugin and Content Manager**.
- [ ] **Save Slot Selection (`--slot 0..7`):** Allow mapping schematics to specific Jumperless V5 hardware slots so users can switch between multiple circuits using the physical click wheel.

Which item from the TODO list would you like to tackle first? Tell me if you want to:
Convert the extension to KiCad 10's IPC API so the button sits directly in the Schematic Editor toolbarBuild the JumperlessV5.kicad_sym symbol library with pre-tagged headers and DIP templatesAdd the interactive --guide mode for LED-assisted physical component placement
