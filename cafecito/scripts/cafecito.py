#!/usr/bin/env python3
"""Calls Cafecito's command line from any shell (bash, PowerShell, Python) and waits for it.

cafecito.exe is a window app: PowerShell does not wait for it and prints nothing unless its output is piped. This
wrapper finds the exe, runs it with pipes, prints its output and returns its exit code.

    python cafecito.py status --json
    python cafecito.py hold <id> --minutes 120 --reason "..." [--pid N]
    python cafecito.py unhold <id>
    python cafecito.py holds --json
    python cafecito.py always on|off --json
    python cafecito.py where            print the exe being used

Exit codes are Cafecito's (0 ok, 1 error, 2 usage, 3 not running) plus 4: cafecito.exe not found.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

NOT_FOUND = 4


def running_exe():
    """Path of the running cafecito.exe, if any (the copy the user actually uses)."""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-Process cafecito -ErrorAction SilentlyContinue | Select-Object -First 1).Path"],
            capture_output=True, text=True, timeout=20).stdout.strip()
        return Path(out) if out and Path(out).is_file() else None
    except (OSError, subprocess.SubprocessError):
        return None


def find_exe():
    if os.environ.get("CAFECITO_EXE") and Path(os.environ["CAFECITO_EXE"]).is_file():
        return Path(os.environ["CAFECITO_EXE"])
    exe = running_exe()
    if exe:
        return exe
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    for candidate in (local / "Programs" / "Cafecito" / "cafecito.exe", Path(r"D:\Installers\Cafecito\cafecito.exe")):
        if candidate.is_file():
            return candidate
    return None


def run(args, timeout=60):
    """Runs a command; returns (exit code, stdout text). Never raises."""
    exe = find_exe()
    if exe is None:
        return NOT_FOUND, json.dumps({"ok": False, "code": NOT_FOUND, "error": "cafecito.exe not found (set CAFECITO_EXE)"})
    try:
        p = subprocess.run([str(exe), *args], capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 1, json.dumps({"ok": False, "code": 1, "error": f"cafecito.exe did not answer in {timeout} s"})
    except OSError as e:
        return 1, json.dumps({"ok": False, "code": 1, "error": str(e)})
    return p.returncode, p.stdout.decode("utf-8", "replace").strip()


def run_json(args, timeout=60):
    """Runs a command with --json; returns (exit code, parsed object or {"ok": False, ...})."""
    code, text = run([*args, "--json"], timeout)
    try:
        return code, json.loads(text)
    except ValueError:
        return code, {"ok": False, "code": code, "error": text or "no output"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    if args[:1] == ["where"]:
        exe = find_exe()
        print(exe or "not found")
        return 0 if exe else NOT_FOUND
    code, text = run(args or ["help"])
    print(text)
    return code


if __name__ == "__main__":
    sys.exit(main())
