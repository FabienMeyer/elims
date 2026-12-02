"""Notification and Stop hook that alerts a human at ELIMS approval gates.

- ``Notification`` event: Claude Code is waiting for input or a permission
  decision, for example an ``ask`` from the delivery-gate guard. The hook
  forwards the message to a desktop notification.
- ``Stop`` event: Claude finished its turn. When the last assistant message
  hands off to a human gate (PRD approval, ``rdy-to-implement``, acceptance,
  merge), the hook sends a desktop notification and shows a status message.

The hook never blocks Claude. Set ``ELIMS_NOTIFY=0`` to turn it off.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TITLE = "ELIMS"
TAIL_BYTES = 500_000
GATE_PATTERNS = (
    r"human (?:prd |specification |architecture )?approval",
    r"needs? (?:your |explicit )?(?:human )?(?:approval|authori[sz]ation)",
    r"next gate",
    r"definition approval",
    r"/approve\b",
    r"/accept\b",
    r"rdy-to-implement",
    r"human acceptance",
    r"ready to merge",
    r"awaiting (?:your )?(?:approval|review|decision)",
)
GATE_REGEX = re.compile("|".join(GATE_PATTERNS), re.IGNORECASE)


def last_assistant_text(transcript_path: str | None) -> str:
    if not transcript_path:
        return ""
    path = Path(transcript_path)
    try:
        with path.open("rb") as handle:
            handle.seek(max(0, path.stat().st_size - TAIL_BYTES))
            lines = handle.read().decode("utf-8", errors="ignore").splitlines()
    except OSError:
        return ""
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        message = entry.get("message", {})
        if entry.get("type") != "assistant" or not isinstance(message, dict):
            continue
        content = message.get("content")
        texts = [
            block.get("text", "")
            for block in (content if isinstance(content, list) else [])
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        if texts:
            return "\n".join(texts)
    return ""


def gate_line(text: str) -> str | None:
    """Return the first line that names a human gate, if any."""
    for line in text.splitlines():
        if GATE_REGEX.search(line):
            return line.strip(" -*#>`")[:180]
    return None


def desktop_notify(message: str) -> None:
    try:
        if sys.platform == "darwin" and shutil.which("osascript"):
            script = f"display notification {json.dumps(message)} with title {json.dumps(TITLE)}"
            subprocess.run(["osascript", "-e", script], timeout=5, check=False)  # noqa: S603, S607
        elif os.name == "nt":
            safe = message.replace("'", "''")
            script = (
                "Add-Type -AssemblyName System.Windows.Forms;"
                "$n=New-Object System.Windows.Forms.NotifyIcon;"
                "$n.Icon=[System.Drawing.SystemIcons]::Information;$n.Visible=$true;"
                f"$n.ShowBalloonTip(8000,'{TITLE}','{safe}',"
                "[System.Windows.Forms.ToolTipIcon]::Info);Start-Sleep -Seconds 8;$n.Dispose()"
            )
            subprocess.Popen(  # noqa: S603 - fixed PowerShell notification
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", script],  # noqa: S607
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        elif shutil.which("notify-send"):
            subprocess.run(["notify-send", TITLE, message], timeout=5, check=False)  # noqa: S603, S607
        else:
            print("\a", end="", file=sys.stderr)
    except (OSError, subprocess.SubprocessError):
        return


def main() -> int:
    if os.environ.get("ELIMS_NOTIFY") == "0":
        return 0
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    event = payload.get("hook_event_name")
    if event == "Notification":
        desktop_notify(str(payload.get("message") or "Claude is waiting for you."))
    elif event == "Stop" and not payload.get("stop_hook_active"):
        line = gate_line(last_assistant_text(payload.get("transcript_path")))
        if line:
            desktop_notify(f"Gate reached: {line}")
            print(json.dumps({"systemMessage": f"ELIMS gate reached: {line}"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
