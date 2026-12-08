import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from kipy import KiCad
from kipy.proto.common.types import DocumentType

import bridge_core

PID_FILE = Path(tempfile.gettempdir()) / "jumperless_kicad10_sync.pid"


def get_active_schematic_path() -> Path | None:
    """Queries KiCad 10 IPC API for the currently open schematic file."""
    kicad = KiCad()
    docs = kicad.get_open_documents(DocumentType.DOCTYPE_SCHEMATIC)
    if not docs:
        return None
    doc = docs[0]
    project_dir = Path(doc.project.path)
    return project_dir / doc.board_filename


def run_daemon(sch_path: Path):
    """Background watcher loop that routes changes whenever Ctrl+S is pressed in KiCad."""
    PID_FILE.write_text(str(os.getpid()))
    last_mtime = 0.0
    last_state = None

    try:
        while PID_FILE.exists():
            if sch_path.exists():
                mtime = sch_path.stat().st_mtime
                if mtime != last_mtime:
                    last_mtime = mtime
                    time.sleep(0.2)
                    xml_out = sch_path.with_suffix(".net.xml")
                    if bridge_core.export_kicad_netlist(sch_path, xml_out):
                        bridges, voltage_cmds = bridge_core.parse_netlist(xml_out)
                        state = (bridges, voltage_cmds)
                        if state != last_state:
                            last_state = state
                            bridge_core.send_to_jumperless(bridges, voltage_cmds)
            time.sleep(0.4)
    finally:
        if PID_FILE.exists():
            PID_FILE.unlink(missing_ok=True)


def is_daemon_running() -> int | None:
    if not PID_FILE.exists():
        return None
    try:
        pid = int(PID_FILE.read_text().strip())
        os.kill(pid, 0)
        return pid
    except (ValueError, OSError):
        PID_FILE.unlink(missing_ok=True)
        return None


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--daemon":
        run_daemon(Path(sys.argv[2]))
        return

    # Toggle: If already syncing, stop the background process
    running_pid = is_daemon_running()
    if running_pid:
        PID_FILE.unlink(missing_ok=True)
        try:
            os.kill(running_pid, signal.SIGTERM)
        except OSError:
            pass
        print("[Jumperless Sync] Stopped.")
        return

    # Start: Grab the open schematic path directly via KiCad 10 IPC API
    sch_path = get_active_schematic_path()
    if not sch_path or not sch_path.exists():
        print("[Jumperless Sync] No open schematic found in KiCad 10.")
        return

    creationflags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "--daemon", str(sch_path)],
        creationflags=creationflags,
    )
    print(f"[Jumperless Sync] Started watching {sch_path.name}")


if __name__ == "__main__":
    main()
