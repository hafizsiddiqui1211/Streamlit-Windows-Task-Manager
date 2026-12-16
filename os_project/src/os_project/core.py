"""System operations for the task manager. No Streamlit code here, so it is testable."""
import logging
import os
import platform
import re
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import psutil

IS_WINDOWS = platform.system() == "Windows"
PROTECTED_NAMES = {
    "system", "registry", "memory compression", "smss.exe", "csrss.exe", "wininit.exe",
    "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe", "dwm.exe", "fontdrvhost.exe",
}
PROTECTED_SERVICES = {"rpcss", "dcomlaunch", "samss", "lsm", "plugplay", "power", "eventlog", "winmgmt"}
SECRET = re.compile(r"(?i)((?:password|passwd|token|secret|api[-_]?key)[=: ]+)\S+")
MB = 1024 * 1024

audit = logging.getLogger("task_manager.audit")
if not audit.handlers:
    handler = logging.FileHandler("task_manager_audit.log", delay=True, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    audit.addHandler(handler)
    audit.setLevel(logging.INFO)

_primed = False


def is_admin():
    if IS_WINDOWS:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    return os.geteuid() == 0


def list_processes():
    """CPU % is measured since the previous call and normalised to all cores."""
    global _primed
    if not _primed:
        for p in psutil.process_iter():
            try:
                p.cpu_percent()
            except psutil.Error:
                pass
        time.sleep(0.3)
        _primed = True
    cores, rows = psutil.cpu_count() or 1, []
    for p in psutil.process_iter(["name", "username", "status", "num_threads", "memory_info"]):
        if p.pid == 0:  # the idle "process" is not real load
            continue
        try:
            cpu = round(p.cpu_percent() / cores, 1)
        except psutil.Error:
            cpu = 0.0
        i = p.info
        rows.append({
            "PID": p.pid, "Name": i["name"] or "?", "User": i["username"] or "",
            "CPU %": cpu,
            "Memory MB": round(i["memory_info"].rss / MB, 1) if i["memory_info"] else None,
            "Threads": i["num_threads"], "Status": i["status"],
        })
    return rows


def process_details(pid):
    attrs = ["name", "exe", "cmdline", "status", "username", "num_threads",
             "create_time", "memory_info", "cpu_times"]
    if IS_WINDOWS:
        attrs.append("num_handles")
    d = psutil.Process(pid).as_dict(attrs, ad_value="Access denied")
    if isinstance(d["cmdline"], list):
        d["cmdline"] = SECRET.sub(r"\1***", " ".join(d["cmdline"]))
    if isinstance(d["create_time"], float):
        d["create_time"] = datetime.fromtimestamp(d["create_time"]).strftime("%Y-%m-%d %H:%M:%S")
    if hasattr(d["memory_info"], "rss"):
        d["memory_info"] = f"{d['memory_info'].rss / MB:.1f} MB"
    if hasattr(d["cpu_times"], "user"):
        d["cpu_times"] = f"user {d['cpu_times'].user:.1f}s, system {d['cpu_times'].system:.1f}s"
    return {k: str(v) for k, v in d.items()}


def is_protected(pid, name):
    own = {os.getpid(), *(p.pid for p in psutil.Process().parents())}
    return pid in {0, 1, 4} or pid in own or name.lower() in PROTECTED_NAMES


def act_on_process(pid, created, action, allow):
    """`created` pins the exact process the user saw, so a reused PID is never hit."""
    if action not in ("kill", "suspend", "resume"):
        return False, "Unknown action."
    try:
        p = psutil.Process(pid)
        if p.create_time() != created:
            return False, f"PID {pid} now belongs to a different process. Clear the PID and enter it again."
        name = p.name()
        if is_protected(pid, name):
            return False, f"{name} is protected and can't be changed from here."
        if allow:
            getattr(p, action)()
        audit.info("%s process=%s pid=%s real=%s", action, name, pid, allow)
        prefix = "" if allow else "Safe mode, simulated only: "
        return True, f"{prefix}{action} {name} (PID {pid})."
    except psutil.NoSuchProcess:
        return False, "That process has already exited."
    except psutil.AccessDenied:
        return False, "Access denied. Run the app as Administrator."


def usage_history():
    rows = []
    for p in psutil.process_iter(["name", "cpu_times"]):
        try:
            io = p.io_counters() if hasattr(p, "io_counters") else None
        except psutil.Error:
            io = None
        t = p.info["cpu_times"]
        rows.append({
            "PID": p.pid, "Name": p.info["name"],
            "CPU seconds": round(t.user + t.system, 1) if t else None,
            "Read MB": round(io.read_bytes / MB, 1) if io else None,
            "Written MB": round(io.write_bytes / MB, 1) if io else None,
        })
    return rows


def list_services():
    if not IS_WINDOWS:
        return []
    rows = []
    for s in psutil.win_service_iter():
        try:
            rows.append({"Name": s.name(), "Display name": s.display_name(),
                         "Status": s.status(), "Startup": s.start_type()})
        except (psutil.Error, OSError):
            continue
    return rows


def act_on_service(name, action, allow):
    if not IS_WINDOWS:
        return False, "Services are only available on Windows."
    if action not in ("start", "stop", "restart"):
        return False, "Unknown action."
    if action != "start" and name.lower() in PROTECTED_SERVICES:
        return False, f"{name} is protected and can't be stopped from here."
    try:
        if allow:
            import win32serviceutil
            run = {"start": win32serviceutil.StartService, "stop": win32serviceutil.StopService,
                   "restart": win32serviceutil.RestartService}[action]
            run(name)
        audit.info("%s service=%s real=%s", action, name, allow)
        prefix = "" if allow else "Safe mode, simulated only: "
        return True, f"{prefix}{action} requested for {name}."
    except Exception as e:  # pywintypes.error has no narrower public base
        return False, str(e)


def startup_entries():
    if not IS_WINDOWS:
        return []
    import winreg
    rows = []
    base = r"Software\Microsoft\Windows\CurrentVersion"
    keys = [("HKCU", winreg.HKEY_CURRENT_USER, base), ("HKLM", winreg.HKEY_LOCAL_MACHINE, base),
            ("HKLM (32-bit)", winreg.HKEY_LOCAL_MACHINE,
             r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion")]
    for label, hive, root in keys:
        for sub in ("Run", "RunOnce"):
            try:
                with winreg.OpenKey(hive, rf"{root}\{sub}") as key:
                    for i in range(winreg.QueryInfoKey(key)[1]):
                        name, value, _ = winreg.EnumValue(key, i)
                        rows.append({"Location": rf"{label}\{sub}", "Name": name, "Command": str(value)})
            except OSError:
                continue
    for env in ("APPDATA", "PROGRAMDATA"):
        folder = Path(os.getenv(env, "")) / r"Microsoft\Windows\Start Menu\Programs\Startup"
        if folder.is_dir():
            rows += [{"Location": "Startup folder", "Name": f.name, "Command": str(f)}
                     for f in folder.iterdir() if f.name.lower() != "desktop.ini"]
    return rows


def recent_events(log="System", limit=100):
    if not IS_WINDOWS:
        return []
    import win32evtlog
    levels = {1: "Error", 2: "Warning", 4: "Information", 8: "Audit success", 16: "Audit failure"}
    flags = win32evtlog.EVENTLOG_BACKWARDS_READ | win32evtlog.EVENTLOG_SEQUENTIAL_READ
    handle, rows = win32evtlog.OpenEventLog(None, log), []
    try:
        while len(rows) < limit:
            batch = win32evtlog.ReadEventLog(handle, flags, 0)
            if not batch:
                break
            rows += [{"Time": str(e.TimeGenerated), "Level": levels.get(e.EventType, "Other"),
                      "Source": e.SourceName, "Event ID": e.EventID & 0xFFFF} for e in batch]
    finally:
        win32evtlog.CloseEventLog(handle)
    return rows[:limit]


def _io_totals():
    disk, net = psutil.disk_io_counters(), psutil.net_io_counters()
    return (disk.read_bytes + disk.write_bytes if disk else 0,
            net.bytes_sent + net.bytes_recv if net else 0)


class Sampler:
    """One background thread shared by all sessions; bounded in-memory history."""

    def __init__(self, interval=1.0, size=300):
        self.interval = interval
        self.rows = deque(maxlen=size)
        self.lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        psutil.cpu_percent(percpu=True)
        last, then = _io_totals(), time.monotonic()
        while True:
            time.sleep(self.interval)
            try:
                cores = psutil.cpu_percent(percpu=True)
                now_io, now = _io_totals(), time.monotonic()
                disk, net = ((a - b) / MB / (now - then) for a, b in zip(now_io, last))
                last, then = now_io, now
                with self.lock:
                    self.rows.append({
                        "time": datetime.now(), "CPU %": sum(cores) / len(cores),
                        "Memory %": psutil.virtual_memory().percent,
                        "Disk MB/s": disk, "Network MB/s": net, "cores": cores,
                    })
            except Exception:
                logging.exception("Sampling failed")

    def snapshot(self):
        with self.lock:
            return list(self.rows)
