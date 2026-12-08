import os
import threading
import time
from pathlib import Path
import pcbnew
import wx

# Import your parsing & serial functions (place bridge_core.py inside plugins/)
from . import bridge_core

_SYNC_THREAD = None
_STOP_EVENT = threading.Event()


def _watch_loop(sch_path: Path):
    """Background polling loop that watches .kicad_sch mtime without needing watchdog."""
    last_mtime = 0.0
    last_state = None

    while not _STOP_EVENT.is_set():
        try:
            if sch_path.exists():
                mtime = sch_path.stat().st_mtime
                if mtime != last_mtime:
                    last_mtime = mtime
                    time.sleep(0.2)  # Wait briefly for KiCad to finish writing file
                    xml_out = sch_path.with_suffix(".net.xml")
                    if bridge_core.export_kicad_netlist(sch_path, xml_out):
                        bridges, voltage_cmds = bridge_core.parse_netlist(xml_out)
                        state = (bridges, voltage_cmds)
                        if state != last_state:
                            last_state = state
                            bridge_core.send_to_jumperless(bridges, voltage_cmds, None, False)
        except Exception as e:
            print(f"[Jumperless Sync Error] {e}")

        _STOP_EVENT.wait(0.5)


class JumperlessSyncPlugin(pcbnew.ActionPlugin):
    def defaults(self):
        self.name = "Jumperless V5 Live Sync"
        self.category = "Hardware Prototyping"
        self.description = "Auto-routes KiCad schematic changes to Jumperless V5 on save"
        self.show_toolbar_button = True
        self.icon_file_name = os.path.join(os.path.dirname(__file__), "icon_24.png")

    def Run(self):
        global _SYNC_THREAD

        # Find the .kicad_sch file matching the currently open KiCad project
        board = pcbnew.GetBoard()
        pcb_file = Path(board.GetFileName()) if board and board.GetFileName() else None

        if not pcb_file or not pcb_file.exists():
            wx.MessageBox(
                "Please open a saved KiCad project before starting Jumperless Live Sync.",
                "Jumperless V5 Sync",
                wx.OK | wx.ICON_WARNING,
            )
            return

        sch_path = pcb_file.with_suffix(".kicad_sch")
        if not sch_path.exists():
            wx.MessageBox(
                f"Could not find matching schematic:\n{sch_path}",
                "Jumperless V5 Sync",
                wx.OK | wx.ICON_ERROR,
            )
            return

        # Toggle Live Sync ON / OFF when clicking the toolbar button
        if _SYNC_THREAD and _SYNC_THREAD.is_alive():
            _STOP_EVENT.set()
            _SYNC_THREAD.join(timeout=1.5)
            wx.MessageBox("Jumperless V5 Live Sync STOPPED.", "Jumperless V5 Sync", wx.OK | wx.ICON_INFORMATION)
        else:
            _STOP_EVENT.clear()
            _SYNC_THREAD = threading.Thread(target=_watch_loop, args=(sch_path,), daemon=True)
            _SYNC_THREAD.start()
            wx.MessageBox(
                f"Jumperless V5 Live Sync STARTED!\n\nWatching:\n{sch_path.name}\n\nPress Ctrl+S in the Schematic Editor to auto-route.",
                "Jumperless V5 Sync",
                wx.OK | wx.ICON_INFORMATION,
            )
