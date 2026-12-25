"""Local, explicitly confirmed Windows operations."""
from __future__ import annotations
import json
import os
from pathlib import Path
import re
import uuid
from .monitor import command

DATA = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "ARGUS System"
SETTINGS = DATA / "settings.json"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

def settings():
    try:
        data = json.loads(SETTINGS.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}

def save(data):
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    temporary = SETTINGS.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary.replace(SETTINGS)

def startup_entries():
    if os.name != "nt":
        return []
    import winreg
    rows = []
    for hive, scope in ((winreg.HKEY_CURRENT_USER, "Current user"), (winreg.HKEY_LOCAL_MACHINE, "All users")):
        for path in (RUN_KEY, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"):
            try:
                with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as key:
                    for i in range(winreg.QueryInfoKey(key)[1]):
                        name, value, kind = winreg.EnumValue(key, i)
                        rows.append({"name": name, "scope": scope, "command": str(value), "key": path, "state": "Enabled", "editable": scope == "Current user" and path == RUN_KEY and kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ)})
            except OSError:
                pass
    for name, record in settings().get("disabled_startup", {}).items():
        # If the same name was recreated externally, keep the backup but flag it.
        conflict = any(r["name"].casefold() == name.casefold() and r["editable"] for r in rows)
        rows.append({"name": name, "scope": "Current user", "command": record["command"],
                     "key": RUN_KEY, "state": "Backup conflict" if conflict else "Disabled", "editable": not conflict})
    for scope, base in (("Current user", os.getenv("APPDATA")), ("All users", os.getenv("PROGRAMDATA"))):
        if base:
            folder = Path(base) / "Microsoft/Windows/Start Menu/Programs/Startup"
            try:
                for child in folder.iterdir():
                    if child.is_file() and child.name.lower() != "desktop.ini":
                        rows.append({"name": child.name, "scope": scope, "command": str(child), "key": "Startup folder", "state": "Enabled", "editable": False})
            except OSError:
                pass
    return rows

def set_startup(entry, enabled):
    if os.name != "nt" or not entry.get("editable") or entry.get("key") != RUN_KEY or entry.get("scope") != "Current user":
        raise ValueError("Only supported current-user Run entries can be modified.")
    import winreg
    name = entry["name"]
    data = settings()
    backups = data.setdefault("disabled_startup", {})
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
        if enabled:
            record = backups.get(name)
            if record is None:
                raise ValueError("No recovery copy is saved.")
            try:
                winreg.QueryValueEx(key, name)
            except FileNotFoundError:
                pass
            else:
                raise ValueError("An entry already exists; refusing to overwrite.")
            winreg.SetValueEx(key, name, 0, record["kind"], record["command"])
            del backups[name]
            save(data)
        else:
            if any(n.casefold() == name.casefold() for n in backups):
                raise ValueError("A backup already exists; refusing to overwrite.")
            value, kind = winreg.QueryValueEx(key, name)
            if not isinstance(value, str) or kind not in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
                raise ValueError("Unsupported startup value.")
            if value != entry["command"]:
                raise ValueError("Entry changed; refresh the list.")
            backups[name] = {"command": value, "kind": kind}
            save(data)  # Recovery is persisted before any deletion.
            winreg.DeleteValue(key, name)

def parse_plans(text):
    result = []
    for line in (text or "").splitlines():
        m = re.search(r"([\da-fA-F-]{36})\s*\((.*?)\)\s*(\*)?\s*$", line)
        if m:
            result.append({"guid": m[1].lower(), "name": m[2], "active": bool(m[3])})
    return result

def plans():
    return parse_plans(command(["powercfg", "/list"])) if os.name == "nt" else []

def apply_plan(guid):
    guid = str(uuid.UUID(guid))
    available = plans()
    if guid not in {p["guid"] for p in available}:
        raise ValueError("This power plan is not installed.")
    previous = next((p["guid"] for p in available if p["active"]), None)
    data = settings()
    if previous and not data.get("restore_plan"):
        data["restore_plan"] = previous
        save(data)
    if command(["powercfg", "/setactive", guid]) is None:
        raise RuntimeError("Windows did not accept the power-plan change.")
    if not any(p["guid"] == guid and p["active"] for p in plans()):
        raise RuntimeError("Could not verify the active Windows plan.")

def restore_plan():
    data = settings()
    guid = data.get("restore_plan")
    if not guid:
        raise ValueError("No previous plan saved.")
    apply_plan(guid)
    data = settings()
    data.pop("restore_plan", None)
    save(data)
