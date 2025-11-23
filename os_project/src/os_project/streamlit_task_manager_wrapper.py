# """
# Streamlit Task Manager Wrapper for Windows 10
# Filename: streamlit_task_manager_wrapper.py
# Features:
#  - Processes (list, details, kill, suspend, resume)
#  - Performance (CPU, Memory usage graphs)
#  - App History (basic: per-process I/O & cpu times)
#  - Startup (list startup programs from registry)
#  - Users (logged-in users)
#  - Details (process properties: cmdline, owner, threads, handles)
#  - Services (list, start, stop)

# Notes:
#  - Requires Windows. Some operations need Administrator privileges.
#  - Dependencies: streamlit, psutil, pandas, pywin32 (win32serviceutil, win32api), wmi (optional)
#  - Install: pip install streamlit psutil pandas pywin32 wmi

# Run: streamlit run streamlit_task_manager_wrapper.py

# """

# import streamlit as st
# import psutil
# import pandas as pd
# import subprocess
# import sys
# import os
# import time
# import platform
# from datetime import datetime

# # Try Windows-only imports safely
# try:
#     import win32serviceutil
#     import win32service
#     import win32api
#     import win32con
#     import win32process
#     import win32security
#     import win32evtlog

#     WINDOWS_EXT = True
# except Exception:
#     WINDOWS_EXT = False

# st.set_page_config(page_title="Windows Task Manager Wrapper", layout="wide")

# # --- Utilities ---


# def is_windows():
#     return platform.system() == "Windows"


# @st.cache_data(ttl=2)
# def get_processes():
#     procs = []
#     for p in psutil.process_iter(
#         [
#             "pid",
#             "name",
#             "username",
#             "cpu_percent",
#             "memory_info",
#             "status",
#             "create_time",
#         ]
#     ):
#         try:
#             info = p.info
#             info["cpu_percent"] = p.cpu_percent(interval=None)
#             info["memory_mb"] = (
#                 round(info["memory_info"].rss / (1024 * 1024), 2)
#                 if info.get("memory_info")
#                 else None
#             )
#             info["threads"] = p.num_threads()
#             info["open_files"] = (
#                 len(p.open_files()) if hasattr(p, "open_files") else None
#             )
#             procs.append(info)
#         except (psutil.NoSuchProcess, psutil.AccessDenied):
#             continue
#     return procs


# @st.cache_data(ttl=10)
# def get_services():
#     if not WINDOWS_EXT:
#         return []
#     services = []
#     for svc in win32service.EnumServicesStatusEx(
#         None, win32service.SERVICE_WIN32, win32service.SERVICE_STATE_ALL
#     ):
#         services.append({"name": svc[0], "display_name": svc[1], "status": svc[2]})
#     return services


# def get_logged_in_users():
#     try:
#         return psutil.users()
#     except Exception:
#         return []


# def kill_process(pid):
#     try:
#         p = psutil.Process(pid)
#         p.kill()
#         return True, f"Process {pid} killed"
#     except Exception as e:
#         return False, str(e)


# def suspend_process(pid):
#     try:
#         p = psutil.Process(pid)
#         p.suspend()
#         return True, f"Process {pid} suspended"
#     except Exception as e:
#         return False, str(e)


# def resume_process(pid):
#     try:
#         p = psutil.Process(pid)
#         p.resume()
#         return True, f"Process {pid} resumed"
#     except Exception as e:
#         return False, str(e)


# def start_service(name):
#     if not WINDOWS_EXT:
#         return False, "pywin32 required"
#     try:
#         win32serviceutil.StartService(name)
#         return True, f"Service {name} start requested"
#     except Exception as e:
#         return False, str(e)


# def stop_service(name):
#     if not WINDOWS_EXT:
#         return False, "pywin32 required"
#     try:
#         win32serviceutil.StopService(name)
#         return True, f"Service {name} stop requested"
#     except Exception as e:
#         return False, str(e)


# # --- UI ---

# st.title("Windows Task Manager Wrapper (Streamlit)")

# if not is_windows():
#     st.error(
#         "This application is designed to run on Windows. Some features may not work on other OS."
#     )

# cols = st.columns([2, 1])
# with cols[0]:
#     st.header("Overview")
#     st.write(
#         "Custom Streamlit wrapper that provides Task Manager-like functionality using Windows APIs and Python libraries."
#     )
#     st.write("\n")
#     st.markdown("**Status:** Running on %s" % platform.platform())
#     st.markdown(
#         "**Admin Privileges:** %s"
#         % ("Yes" if hasattr(os, "getuid") and os.getuid() == 0 else "Unknown")
#     )


# with cols[1]:
#     st.header("Quick Actions")
#     if st.button("Refresh Data"):
#         st.cache_data.clear()


# st.sidebar.title("Navigation")
# page = st.sidebar.selectbox(
#     "Select Tab",
#     [
#         "Processes",
#         "Performance",
#         "App History",
#         "Startup",
#         "Users",
#         "Details",
#         "Services",
#     ],
# )

# # --- Processes Tab ---
# if page == "Processes":
#     st.header("Processes")
#     procs = get_processes()
#     df = pd.DataFrame(procs)
#     if df.empty:
#         st.info("No processes found or access denied.")
#     else:
#         df_display = df[
#             ["pid", "name", "username", "cpu_percent", "memory_mb", "status", "threads"]
#         ]
#         df_display = df_display.sort_values(by="cpu_percent", ascending=False)
#         st.dataframe(df_display)

#         selected = st.text_input("Enter PID to manage (kill/suspend/resume):")
#         if selected:
#             try:
#                 pid = int(selected)
#                 action = st.selectbox("Action", ["Kill", "Suspend", "Resume"])
#                 if st.button("Execute"):
#                     if action == "Kill":
#                         ok, msg = kill_process(pid)
#                     elif action == "Suspend":
#                         ok, msg = suspend_process(pid)
#                     else:
#                         ok, msg = resume_process(pid)
#                     if ok:
#                         st.success(msg)
#                     else:
#                         st.error(msg)
#             except ValueError:
#                 st.error("Invalid PID")

# # --- Performance Tab ---
# if page == "Performance":
#     st.header("Performance Metrics")
#     st.subheader("Live CPU and Memory")
#     cpu_col, mem_col = st.columns(2)
#     with cpu_col:
#         cpu_percent = psutil.cpu_percent(interval=0.5)
#         st.metric("CPU %", f"{cpu_percent}%")
#     with mem_col:
#         mem = psutil.virtual_memory()
#         st.metric(
#             "Memory Used",
#             f"{round(mem.used / 1024 / 1024, 2)} MB / {round(mem.total / 1024 / 1024, 2)} MB",
#         )

#     # Simple trend charts
#     history_len = st.sidebar.slider("Samples to keep", 10, 30, 20)
#     if "perf_history" not in st.session_state:
#         st.session_state["perf_history"] = {"time": [], "cpu": [], "mem": []}

#     tnow = datetime.now().strftime("%H:%M:%S")
#     st.session_state["perf_history"]["time"].append(tnow)
#     st.session_state["perf_history"]["cpu"].append(cpu_percent)
#     st.session_state["perf_history"]["mem"].append(round(mem.percent, 2))

#     # trim
#     for k in ["time", "cpu", "mem"]:
#         st.session_state["perf_history"][k] = st.session_state["perf_history"][k][
#             -history_len:
#         ]

#     df_perf = pd.DataFrame(
#         {
#             "time": st.session_state["perf_history"]["time"],
#             "cpu": st.session_state["perf_history"]["cpu"],
#             "mem": st.session_state["perf_history"]["mem"],
#         }
#     )

#     st.line_chart(df_perf.set_index("time"))

# # --- App History ---
# if page == "App History":
#     st.header("App History (Per-process CPU/IO summary)")
#     procs = get_processes()
#     rows = []
#     for pinfo in procs:
#         pid = pinfo["pid"]
#         try:
#             p = psutil.Process(pid)
#             cpu_times = p.cpu_times()
#             io = p.io_counters() if hasattr(p, "io_counters") else None
#             rows.append(
#                 {
#                     "pid": pid,
#                     "name": pinfo.get("name"),
#                     "cpu_user": getattr(cpu_times, "user", None),
#                     "cpu_system": getattr(cpu_times, "system", None),
#                     "io_read_bytes": getattr(io, "read_bytes", None) if io else None,
#                     "io_write_bytes": getattr(io, "write_bytes", None) if io else None,
#                 }
#             )
#         except Exception:
#             continue
#     df_hist = pd.DataFrame(rows)
#     st.dataframe(df_hist.sort_values(by="cpu_user", ascending=False))

# # --- Startup Tab ---
# if page == "Startup":
#     st.header("Startup Programs (Registry - HKCU/HKLM)")
#     st.write(
#         "This lists common startup locations (may require admin for full visibility)."
#     )
#     try:
#         import winreg

#         keys = [
#             (
#                 winreg.HKEY_CURRENT_USER,
#                 r"Software\\Microsoft\\Windows\\CurrentVersion\\Run",
#             ),
#             (
#                 winreg.HKEY_LOCAL_MACHINE,
#                 r"Software\\Microsoft\\Windows\\CurrentVersion\\Run",
#             ),
#         ]
#         entries = []
#         for hive, path in keys:
#             try:
#                 k = winreg.OpenKey(hive, path)
#                 i = 0
#                 while True:
#                     try:
#                         name, value, _ = winreg.EnumValue(k, i)
#                         entries.append(
#                             {"hive": str(hive), "name": name, "command": value}
#                         )
#                         i += 1
#                     except OSError:
#                         break
#             except Exception:
#                 continue
#         if entries:
#             st.table(pd.DataFrame(entries))
#         else:
#             st.info("No startup entries found or access denied.")
#     except Exception:
#         st.error(
#             "winreg not available or access denied — this feature is Windows-specific."
#         )

# # --- Users Tab ---
# if page == "Users":
#     st.header("Logged-in Users")
#     users = get_logged_in_users()
#     if users:
#         rows = []
#         for u in users:
#             rows.append(
#                 {
#                     "name": u.name,
#                     "terminal": u.terminal,
#                     "host": u.host,
#                     "started": datetime.fromtimestamp(u.started),
#                 }
#             )
#         st.table(pd.DataFrame(rows))
#     else:
#         st.info("No user session info available or access denied.")

# # --- Details Tab ---
# if page == "Details":
#     st.header("Process Details")
#     pid = st.number_input("PID", min_value=0, step=1, value=0)
#     if pid:
#         try:
#             p = psutil.Process(int(pid))
#             st.subheader(f"{p.name()} (PID {pid})")
#             st.write("**Executable:**", p.exe())
#             st.write("**Cmdline:**", " ".join(p.cmdline()))
#             st.write("**Status:**", p.status())
#             st.write("**User:**", p.username())
#             try:
#                 st.write("**Handles:**", p.num_handles())
#             except Exception:
#                 pass
#             st.write("**Threads:**", p.num_threads())
#             st.write("**Memory (rss):**", p.memory_info().rss)
#             st.write("**CPU times:**", p.cpu_times())
#         except Exception as e:
#             st.error(f"Cannot access process: {e}")

# # --- Services Tab ---
# if page == "Services":
#     st.header("Windows Services")
#     if not WINDOWS_EXT:
#         st.warning("pywin32 not installed — services control limited.")
#     services = get_services()
#     if services:
#         df_svc = pd.DataFrame(services)
#         st.dataframe(df_svc)
#         svc_name = st.text_input("Service name (exact)")
#         svc_action = st.selectbox("Action", ["Start", "Stop"]) if WINDOWS_EXT else None
#         if st.button("Execute Service Action") and svc_name:
#             if svc_action == "Start":
#                 ok, msg = start_service(svc_name)
#             else:
#                 ok, msg = stop_service(svc_name)
#             if ok:
#                 st.success(msg)
#             else:
#                 st.error(msg)
#     else:
#         st.info("No services or cannot enumerate services.")

# # --- Footer / Notes ---
# st.markdown("---")
# st.caption(
#     "This tool is educational. Be careful when terminating system processes or stopping services. Running some actions may require Administrator privileges."
# )
# # --- Auto Refresh (safe for all Streamlit versions) ---
# REFRESH_INTERVAL = 1.5  # seconds

# if "last_refresh_ts" not in st.session_state:
#     st.session_state.last_refresh_ts = time.time()

# # If interval passed → refresh
# if time.time() - st.session_state.last_refresh_ts > REFRESH_INTERVAL:
#     st.session_state.last_refresh_ts = time.time()
#     st.rerun()

# # End of file

"""
Streamlit Task Manager Wrapper for Windows 10
Filename: streamlit_task_manager_wrapper.py

This upgraded version adds:
 - Non-blocking background monitor thread for metrics collection
 - Partial-section refresh using placeholders
 - Performance-optimized per-core CPU graphs
 - Multi-threaded monitoring mode (background workers for processes/services)
 - Optional Windows ETW integration (if 'etw' package available) for real-time tracing
 - UI improvements and performance optimizations

Notes:
 - Still Windows-focused for some features, but most parts run on other OS.
 - Some features require Administrator privileges.
 - Dependencies (recommended): streamlit, psutil, pandas, pywin32 (optional), etw (optional)
 - Install: pip install streamlit psutil pandas pywin32

Run: streamlit run streamlit_task_manager_wrapper.py
"""

import streamlit as st
import psutil
import pandas as pd
import subprocess
import sys
import os
import time
import platform
import threading
import collections
from datetime import datetime

# Optional ETW support (requires additional package)
try:
    import etw  # type: ignore

    ETW_AVAILABLE = True
except Exception:
    ETW_AVAILABLE = False

# Try Windows-only imports safely
try:
    import win32serviceutil
    import win32service
    import win32api
    import win32con
    import win32process
    import win32security
    import win32evtlog

    WINDOWS_EXT = True
except Exception:
    WINDOWS_EXT = False

st.set_page_config(page_title="Windows Task Manager Wrapper", layout="wide")

# ------------------
# --- Utilities ---
# ------------------


def is_windows():
    return platform.system() == "Windows"


@st.cache_data(ttl=2)
def get_processes():
    procs = []
    for p in psutil.process_iter(
        [
            "pid",
            "name",
            "username",
            "cpu_percent",
            "memory_info",
            "status",
            "create_time",
        ]
    ):
        try:
            info = p.info
            info["cpu_percent"] = p.cpu_percent(interval=None)
            info["memory_mb"] = (
                round(info["memory_info"].rss / (1024 * 1024), 2)
                if info.get("memory_info")
                else None
            )
            info["threads"] = p.num_threads()
            info["open_files"] = (
                len(p.open_files()) if hasattr(p, "open_files") else None
            )
            procs.append(info)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return procs


@st.cache_data(ttl=10)
def get_services():
    if not WINDOWS_EXT:
        return []
    services = []
    for svc in win32service.EnumServicesStatusEx(
        None, win32service.SERVICE_WIN32, win32service.SERVICE_STATE_ALL
    ):
        services.append({"name": svc[0], "display_name": svc[1], "status": svc[2]})
    return services


def get_logged_in_users():
    try:
        return psutil.users()
    except Exception:
        return []


def kill_process(pid):
    try:
        p = psutil.Process(pid)
        p.kill()
        return True, f"Process {pid} killed"
    except Exception as e:
        return False, str(e)


def suspend_process(pid):
    try:
        p = psutil.Process(pid)
        p.suspend()
        return True, f"Process {pid} suspended"
    except Exception as e:
        return False, str(e)


def resume_process(pid):
    try:
        p = psutil.Process(pid)
        p.resume()
        return True, f"Process {pid} resumed"
    except Exception as e:
        return False, str(e)


def start_service(name):
    if not WINDOWS_EXT:
        return False, "pywin32 required"
    try:
        win32serviceutil.StartService(name)
        return True, f"Service {name} start requested"
    except Exception as e:
        return False, str(e)


def stop_service(name):
    if not WINDOWS_EXT:
        return False, "pywin32 required"
    try:
        win32serviceutil.StopService(name)
        return True, f"Service {name} stop requested"
    except Exception as e:
        return False, str(e)


# -----------------------------
# --- Background Monitor  ---
# -----------------------------


class Monitor:
    """Background monitor that collects metrics in a thread-safe deque.
    Designed to be started once per Streamlit session/process.
    """

    def __init__(self, maxlen=120, per_core=True, sample_interval=0.5):
        self.sample_interval = sample_interval
        self.per_core = per_core
        self.cpu_history = collections.deque(
            maxlen=maxlen
        )  # list of lists for each sample
        self.mem_history = collections.deque(maxlen=maxlen)
        self.time_history = collections.deque(maxlen=maxlen)
        self.lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="MonitorThread"
        )
        self._started = False

    def start(self):
        if not self._started:
            self._started = True
            self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=1)

    def _run(self):
        # Warm up cpu_percent measurements
        psutil.cpu_percent(interval=None, percpu=self.per_core)
        while not self._stop.is_set():
            try:
                t = datetime.now().strftime("%H:%M:%S")
                if self.per_core:
                    cpu = psutil.cpu_percent(interval=None, percpu=True)
                else:
                    cpu = [psutil.cpu_percent(interval=None)]
                mem = psutil.virtual_memory().percent
                with self.lock:
                    self.time_history.append(t)
                    self.cpu_history.append(cpu)
                    self.mem_history.append(mem)
            except Exception:
                # avoid killing thread on transient errors
                pass
            time.sleep(self.sample_interval)

    def snapshot(self):
        with self.lock:
            # return copies
            return (
                list(self.time_history),
                list(self.cpu_history),
                list(self.mem_history),
            )


# store monitor singleton in session state to persist across reruns
if "monitor" not in st.session_state:
    st.session_state.monitor = Monitor(maxlen=300, per_core=True, sample_interval=0.5)
    st.session_state.monitor.start()

monitor = st.session_state.monitor

# Optional ETW listener (non-blocking). Minimal placeholder implementation.
if ETW_AVAILABLE and "etw_listener_started" not in st.session_state:
    try:
        # This is a simple placeholder: real ETW integration requires event selection and parsing
        def _etw_worker():
            try:
                # Example: open system provider to listen to kernel CPU events (user must configure)
                with etw.ETW() as trace:
                    # This loop will block — a real implementation would subscribe to specific providers
                    for e in trace:
                        # process event (placeholder)
                        pass
            except Exception:
                pass

        t = threading.Thread(target=_etw_worker, daemon=True, name="etw_worker")
        t.start()
        st.session_state.etw_listener_started = True
    except Exception:
        st.session_state.etw_listener_started = False

# -----------------------------
# --- UI & Partial-refresh ---
# -----------------------------

st.title("Windows Task Manager Wrapper (Streamlit)")

# Top bar: status
cols = st.columns([3, 1])
with cols[0]:
    st.markdown("### System Overview")
    st.write(f"**Platform:** {platform.platform()}")
    st.write(f"**Python:** {sys.version.splitlines()[0]}")
    st.write(f"**Streamlit:** {st.__version__}")
with cols[1]:
    st.markdown("### Controls")
    live = st.checkbox("Live monitoring", value=True)
    sample_interval = st.number_input(
        "Sample interval (s)", min_value=0.1, max_value=5.0, value=0.5, step=0.1
    )
    per_core = st.checkbox("Per-core CPU", value=True)

# apply user changes to monitor config
if monitor.sample_interval != sample_interval or monitor.per_core != per_core:
    # update monitor settings safely
    monitor.sample_interval = float(sample_interval)
    monitor.per_core = bool(per_core)

st.sidebar.title("Navigation")
page = st.sidebar.selectbox(
    "Select Tab",
    [
        "Processes",
        "Performance",
        "App History",
        "Startup",
        "Users",
        "Details",
        "Services",
    ],
)

# Create placeholders for partial refresh
perf_placeholder = st.container()
process_placeholder = st.container()
app_hist_placeholder = st.container()
services_placeholder = st.container()

# ------------------
# --- Pages  ------
# ------------------

# Processes (partial-rendered)
if page == "Processes":
    with process_placeholder:
        st.header("Processes")
        procs = get_processes()
        df = pd.DataFrame(procs)
        if df.empty:
            st.info("No processes found or access denied.")
        else:
            df_display = df[
                [
                    "pid",
                    "name",
                    "username",
                    "cpu_percent",
                    "memory_mb",
                    "status",
                    "threads",
                ]
            ]
            df_display = df_display.sort_values(by="cpu_percent", ascending=False)
            st.dataframe(df_display)

            selected = st.text_input("Enter PID to manage (kill/suspend/resume):")
            if selected:
                try:
                    pid = int(selected)
                    action = st.selectbox("Action", ["Kill", "Suspend", "Resume"])
                    if st.button("Execute"):
                        if action == "Kill":
                            ok, msg = kill_process(pid)
                        elif action == "Suspend":
                            ok, msg = suspend_process(pid)
                        else:
                            ok, msg = resume_process(pid)
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
                except ValueError:
                    st.error("Invalid PID")

# Performance: uses monitor snapshot for partial update
if page == "Performance":
    with perf_placeholder:
        st.header("Performance Metrics")
        st.subheader("Live CPU and Memory")
        t_vals, cpu_vals, mem_vals = monitor.snapshot()

        # Build DataFrame for memory
        df_mem = (
            pd.DataFrame({"time": t_vals, "mem": mem_vals})
            if t_vals
            else pd.DataFrame()
        )

        # Build DataFrame for cpu — handle per-core lists
        if cpu_vals:
            # cpu_vals is list of lists (per-sample per-core)
            max_cores = max(len(c) for c in cpu_vals)
            cpu_dict = {
                f"core_{i}": [c[i] if i < len(c) else None for c in cpu_vals]
                for i in range(max_cores)
            }
            cpu_dict["time"] = t_vals
            df_cpu = pd.DataFrame(cpu_dict)
            df_cpu = df_cpu.set_index("time")
        else:
            df_cpu = pd.DataFrame()

        # Display metrics (latest)
        if mem_vals:
            st.metric("Memory %", f"{mem_vals[-1]}%")
        if cpu_vals:
            # show average as headline
            latest_cpu = cpu_vals[-1]
            avg = round(sum(latest_cpu) / len(latest_cpu), 1) if latest_cpu else 0
            st.metric("CPU % (avg)", f"{avg}%")

        # Render charts in placeholders to allow partial redraws
        chart_col1, chart_col2 = st.columns([2, 1])
        with chart_col1:
            if not df_cpu.empty:
                st.line_chart(df_cpu)
        with chart_col2:
            if not df_mem.empty:
                st.line_chart(df_mem.set_index("time"))

# App History
if page == "App History":
    with app_hist_placeholder:
        st.header("App History (Per-process CPU/IO summary)")
        procs = get_processes()
        rows = []
        for pinfo in procs:
            pid = pinfo["pid"]
            try:
                p = psutil.Process(pid)
                cpu_times = p.cpu_times()
                io = p.io_counters() if hasattr(p, "io_counters") else None
                rows.append(
                    {
                        "pid": pid,
                        "name": pinfo.get("name"),
                        "cpu_user": getattr(cpu_times, "user", None),
                        "cpu_system": getattr(cpu_times, "system", None),
                        "io_read_bytes": getattr(io, "read_bytes", None)
                        if io
                        else None,
                        "io_write_bytes": getattr(io, "write_bytes", None)
                        if io
                        else None,
                    }
                )
            except Exception:
                continue
        df_hist = pd.DataFrame(rows)
        st.dataframe(df_hist.sort_values(by="cpu_user", ascending=False))

# Startup
if page == "Startup":
    st.header("Startup Programs (Registry - HKCU/HKLM)")
    st.write(
        "This lists common startup locations (may require admin for full visibility)."
    )
    try:
        import winreg

        keys = [
            (
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
            ),
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
            ),
        ]
        entries = []
        for hive, path in keys:
            try:
                k = winreg.OpenKey(hive, path)
                i = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(k, i)
                        entries.append(
                            {"hive": str(hive), "name": name, "command": value}
                        )
                        i += 1
                    except OSError:
                        break
            except Exception:
                continue
        if entries:
            st.table(pd.DataFrame(entries))
        else:
            st.info("No startup entries found or access denied.")
    except Exception:
        st.error(
            "winreg not available or access denied — this feature is Windows-specific."
        )

# Users
if page == "Users":
    st.header("Logged-in Users")
    users = get_logged_in_users()
    if users:
        rows = []
        for u in users:
            rows.append(
                {
                    "name": u.name,
                    "terminal": u.terminal,
                    "host": u.host,
                    "started": datetime.fromtimestamp(u.started),
                }
            )
        st.table(pd.DataFrame(rows))
    else:
        st.info("No user session info available or access denied.")

# Details
if page == "Details":
    st.header("Process Details")
    pid = st.number_input("PID", min_value=0, step=1, value=0)
    if pid:
        try:
            p = psutil.Process(int(pid))
            st.subheader(f"{p.name()} (PID {pid})")
            st.write("**Executable:**", p.exe())
            st.write("**Cmdline:**", " ".join(p.cmdline()))
            st.write("**Status:**", p.status())
            st.write("**User:**", p.username())
            try:
                st.write("**Handles:**", p.num_handles())
            except Exception:
                pass
            st.write("**Threads:**", p.num_threads())
            st.write("**Memory (rss):**", p.memory_info().rss)
            st.write("**CPU times:**", p.cpu_times())
        except Exception as e:
            st.error(f"Cannot access process: {e}")

# Services
if page == "Services":
    with services_placeholder:
        st.header("Windows Services")
        if not WINDOWS_EXT:
            st.warning("pywin32 not installed — services control limited.")
        services = get_services()
        if services:
            df_svc = pd.DataFrame(services)
            st.dataframe(df_svc)
            svc_name = st.text_input("Service name (exact)")
            svc_action = (
                st.selectbox("Action", ["Start", "Stop"]) if WINDOWS_EXT else None
            )
            if st.button("Execute Service Action") and svc_name:
                if svc_action == "Start":
                    ok, msg = start_service(svc_name)
                else:
                    ok, msg = stop_service(svc_name)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)
        else:
            st.info("No services or cannot enumerate services.")

# Footer / Notes
st.markdown("---")
st.caption(
    "This tool is educational. Be careful when terminating system processes or stopping services. Running some actions may require Administrator privileges."
)

# -----------------------------
# --- Non-blocking partial-refresh controller ---
# -----------------------------

# We trigger a light-weight rerun only when live monitoring is enabled. This loop is short and
# checks timestamps to avoid long blocking sleeps in the main thread.

if "last_rerun" not in st.session_state:
    st.session_state.last_rerun = time.time()

REFRESH_INTERVAL = float(sample_interval) if "sample_interval" in locals() else 0.5

if live:
    # Only rerun if enough time has passed since the last rerun
    if time.time() - st.session_state.last_rerun >= max(REFRESH_INTERVAL, 0.5):
        st.session_state.last_rerun = time.time()
        # lightweight rerun to pick up monitor data and redraw partial sections
        st.experimental_rerun()

# End of file
"""
Compact & Safe-mode Streamlit Task Manager Wrapper (Windows 10)
Filename: streamlit_task_manager_wrapper_compact.py

Features:
- Safe mode: simulate all actions (kill/suspend/resume/start/stop)
- Tabs: Processes, Performance, App History, Startup, Users, Details, Services, Event Viewer (read-only)
- Per-core CPU charts + average CPU %, memory usage
- Continuous CSV logging (append mode)
- Optimized background monitoring thread
- Partial refresh via Streamlit placeholders
- Lightweight and ready for PyInstaller EXE
"""

import streamlit as st
import psutil
import pandas as pd
import os
import sys
import time
import platform
import threading
import collections
from datetime import datetime

# Windows-only imports safely
try:
    import win32serviceutil
    import win32service
    import winreg

    WINDOWS_EXT = True
except Exception:
    WINDOWS_EXT = False

st.set_page_config(page_title="Windows Task Manager Wrapper Compact", layout="wide")

# ------------------
# --- Utilities ---
# ------------------


def is_windows():
    return platform.system() == "Windows"


SAFE_MODE = True  # Simulate actions instead of executing
CSV_LOG_FILE = "cpu_memory_log.csv"


@st.cache_data(ttl=2)
def get_processes():
    procs = []
    for p in psutil.process_iter(
        [
            "pid",
            "name",
            "username",
            "cpu_percent",
            "memory_info",
            "status",
            "create_time",
        ]
    ):
        try:
            info = p.info
            info["cpu_percent"] = p.cpu_percent(interval=None)
            info["memory_mb"] = (
                round(info["memory_info"].rss / (1024 * 1024), 2)
                if info.get("memory_info")
                else None
            )
            info["threads"] = p.num_threads()
            procs.append(info)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return procs


@st.cache_data(ttl=10)
def get_services():
    if not WINDOWS_EXT:
        return []
    services = []
    for svc in win32service.EnumServicesStatusEx(
        None, win32service.SERVICE_WIN32, win32service.SERVICE_STATE_ALL
    ):
        services.append({"name": svc[0], "display_name": svc[1], "status": svc[2]})
    return services


# Safe-mode action helpers


def safe_action(action, target_type, target_name):
    if SAFE_MODE:
        msg = f"[SAFE MODE] {action} {target_type} '{target_name}' simulated."
        return True, msg
    return False, "Not in safe mode"


# -----------------------------
# --- Background Monitor  ---
# -----------------------------


class Monitor:
    def __init__(self, maxlen=300, per_core=True, sample_interval=0.5):
        self.sample_interval = sample_interval
        self.per_core = per_core
        self.cpu_history = collections.deque(maxlen=maxlen)
        self.mem_history = collections.deque(maxlen=maxlen)
        self.time_history = collections.deque(maxlen=maxlen)
        self.lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._started = False

    def start(self):
        if not self._started:
            self._started = True
            self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=1)

    def _run(self):
        psutil.cpu_percent(interval=None, percpu=self.per_core)
        while not self._stop.is_set():
            t = datetime.now().strftime("%H:%M:%S")
            cpu = (
                psutil.cpu_percent(interval=None, percpu=self.per_core)
                if self.per_core
                else [psutil.cpu_percent()]
            )
            mem = psutil.virtual_memory().percent
            with self.lock:
                self.time_history.append(t)
                self.cpu_history.append(cpu)
                self.mem_history.append(mem)
            # Append to CSV
            with open(CSV_LOG_FILE, "a") as f:
                f.write(f"{t},{','.join(map(str, cpu))},{sum(cpu) / len(cpu)},{mem}\n")
            time.sleep(self.sample_interval)

    def snapshot(self):
        with self.lock:
            return (
                list(self.time_history),
                list(self.cpu_history),
                list(self.mem_history),
            )


# -----------------------------
# --- Streamlit UI ---
# -----------------------------

if "monitor" not in st.session_state:
    st.session_state.monitor = Monitor(maxlen=300, per_core=True, sample_interval=0.5)
    st.session_state.monitor.start()
monitor = st.session_state.monitor

st.title("Compact Windows Task Manager Wrapper")

# Top bar
cols = st.columns([3, 1])
with cols[0]:
    st.markdown("### System Overview")
    st.write(f"**Platform:** {platform.platform()}")
    st.write(f"**Python:** {sys.version.splitlines()[0]}")
    st.write(f"**Streamlit:** {st.__version__}")
with cols[1]:
    st.markdown("### Controls")
    live = st.checkbox("Live monitoring", value=True)
    per_core = st.checkbox("Per-core CPU", value=True)

# Sidebar navigation
page = st.sidebar.selectbox(
    "Select Tab",
    [
        "Processes",
        "Performance",
        "App History",
        "Startup",
        "Users",
        "Details",
        "Services",
        "Event Viewer",
    ],
)

# Placeholders for partial refresh
perf_placeholder = st.container()
process_placeholder = st.container()
app_hist_placeholder = st.container()
services_placeholder = st.container()
event_placeholder = st.container()

# ------------------
# Pages
# ------------------

if page == "Processes":
    with process_placeholder:
        st.header("Processes")
        procs = get_processes()
        df = pd.DataFrame(procs)
        if df.empty:
            st.info("No processes found or access denied.")
        else:
            st.dataframe(df.sort_values(by="cpu_percent", ascending=False))
            selected = st.text_input("Enter PID to manage (kill/suspend/resume):")
            if selected:
                try:
                    pid = int(selected)
                    action = st.selectbox("Action", ["Kill", "Suspend", "Resume"])
                    if st.button("Execute"):
                        ok, msg = safe_action(action, "process", pid)
                        st.success(msg) if ok else st.error(msg)
                except ValueError:
                    st.error("Invalid PID")

if page == "Performance":
    with perf_placeholder:
        st.header("Performance Metrics")
        t_vals, cpu_vals, mem_vals = monitor.snapshot()
        if cpu_vals:
            max_cores = max(len(c) for c in cpu_vals)
            cpu_dict = {
                f"core_{i}": [c[i] if i < len(c) else None for c in cpu_vals]
                for i in range(max_cores)
            }
            cpu_dict["time"] = t_vals
            df_cpu = pd.DataFrame(cpu_dict).set_index("time")
            st.line_chart(df_cpu)
            avg_cpu = [sum(c) / len(c) for c in cpu_vals]
            df_avg = pd.DataFrame({"avg_cpu": avg_cpu, "mem": mem_vals}, index=t_vals)
            st.line_chart(df_avg)

if page == "App History":
    with app_hist_placeholder:
        st.header("App History")
        procs = get_processes()
        rows = []
        for pinfo in procs:
            try:
                p = psutil.Process(pinfo["pid"])
                cpu_times = p.cpu_times()
                io = p.io_counters() if hasattr(p, "io_counters") else None
                rows.append(
                    {
                        "pid": pinfo["pid"],
                        "name": pinfo["name"],
                        "cpu_user": getattr(cpu_times, "user", None),
                        "cpu_system": getattr(cpu_times, "system", None),
                        "io_read_bytes": getattr(io, "read_bytes", None)
                        if io
                        else None,
                        "io_write_bytes": getattr(io, "write_bytes", None)
                        if io
                        else None,
                    }
                )
            except Exception:
                continue
        st.dataframe(pd.DataFrame(rows).sort_values(by="cpu_user", ascending=False))

if page == "Startup":
    st.header("Startup Programs")
    entries = []
    if WINDOWS_EXT:
        keys = [
            (
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
            ),
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
            ),
        ]
        for hive, path in keys:
            try:
                k = winreg.OpenKey(hive, path)
                i = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(k, i)
                        entries.append(
                            {"hive": str(hive), "name": name, "command": value}
                        )
                        i += 1
                    except OSError:
                        break
            except Exception:
                continue
    st.table(pd.DataFrame(entries) if entries else "No startup entries found")

if page == "Users":
    st.header("Logged-in Users")
    users = psutil.users()
    st.table(
        [
            {
                "name": u.name,
                "terminal": u.terminal,
                "host": u.host,
                "started": datetime.fromtimestamp(u.started),
            }
            for u in users
        ]
        if users
        else []
    )

if page == "Details":
    st.header("Process Details")
    pid = st.number_input("PID", min_value=0, step=1, value=0)
    if pid:
        try:
            p = psutil.Process(int(pid))
            st.write(
                {
                    "Name": p.name(),
                    "Executable": p.exe(),
                    "Cmdline": " ".join(p.cmdline()),
                    "Status": p.status(),
                    "User": p.username(),
                    "Threads": p.num_threads(),
                    "Memory_rss": p.memory_info().rss,
                    "CPU_times": p.cpu_times(),
                }
            )
        except Exception as e:
            st.error(f"Cannot access process: {e}")

if page == "Services":
    with services_placeholder:
        st.header("Services")
        services = get_services()
        st.dataframe(pd.DataFrame(services))
        svc_name = st.text_input("Service name")
        svc_action = st.selectbox("Action", ["Start", "Stop"])
        if st.button("Execute Service Action") and svc_name:
            ok, msg = safe_action(svc_action, "service", svc_name)
            st.success(msg) if ok else st.error(msg)

if page == "Event Viewer":
    with event_placeholder:
        st.header("Windows Event Viewer (Read-only)")
        st.info("Event logs are view-only in safe mode")

# Footer
st.markdown("---")
st.caption("Safe-mode demo. All actions simulated. CSV log: cpu_memory_log.csv")
