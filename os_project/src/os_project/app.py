"""Web control panel. Run with `uv run os-project`."""
import hmac
import os
import time
from collections import deque

import pandas as pd
import psutil
import streamlit as st

import core

PASSWORD = os.getenv("TM_PASSWORD", "")

st.set_page_config(page_title="Task Manager", page_icon="🖥️", layout="wide")


@st.cache_resource
def failed_logins():
    return deque(maxlen=5)


def require_login():
    local = st.get_option("server.address") in ("localhost", "127.0.0.1", "::1")
    if not PASSWORD:
        if local:
            return
        st.error("Set TM_PASSWORD before opening this app to the network, "
                 "or run it with --server.address localhost.")
        st.stop()
    if st.session_state.get("signed_in"):
        return
    st.title("Sign in")
    with st.form("login", clear_on_submit=True):
        entry = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in")
    if submitted:
        failures = failed_logins()
        if len(failures) == 5 and time.time() - failures[0] < 60:
            st.error("Too many attempts. Wait a minute, then try again.")
        elif hmac.compare_digest(entry.encode(), PASSWORD.encode()):
            st.session_state.signed_in = True
            st.rerun()
        else:
            failures.append(time.time())
            st.error("Wrong password.")
    st.stop()


@st.cache_resource
def sampler():
    return core.Sampler()


@st.cache_data(ttl=2, show_spinner=False)
def processes():
    return pd.DataFrame(core.list_processes())


@st.cache_data(ttl=10, show_spinner=False)
def services():
    return pd.DataFrame(core.list_services())


def table(rows, empty="Nothing to show."):
    df = pd.DataFrame(rows)
    if df.empty:
        st.info(empty if core.IS_WINDOWS else "This page needs Windows.")
    else:
        st.dataframe(df, hide_index=True)


def search(df, key):
    query = st.text_input("Search", key=key)
    if query and not df.empty:
        hits = df.astype(str).apply(lambda c: c.str.contains(query, case=False, regex=False))
        df = df[hits.any(axis=1)]
    return df


def confirm_and_run(label, key, run):
    mode = "real" if ALLOW else "simulated"
    sure = st.checkbox(f"Confirm: {label} ({mode})", key=f"{key}-{mode}")
    if st.button("Run action", type="primary", disabled=not sure):
        ok, message = run()
        (st.success if ok else st.error)(message)
        st.cache_data.clear()


def process_table():
    df = search(processes(), "process_search")
    st.dataframe(
        df.sort_values("CPU %", ascending=False), hide_index=True,
        column_config={"CPU %": st.column_config.ProgressColumn(
            min_value=0, max_value=100, format="%.1f%%")},
    )
    st.download_button("Download CSV", df.to_csv(index=False), "processes.csv")


def processes_page(every):
    st.fragment(process_table, run_every=every)()
    st.subheader("Manage a process")
    pid = st.number_input("PID", min_value=0, step=1, value=None)
    if pid is None:
        st.session_state.pop("target", None)
        return
    pid = int(pid)
    try:
        # Pin the process when the PID is entered, not when the button is pressed.
        if st.session_state.get("target", (None,))[0] != pid:
            st.session_state.target = (pid, psutil.Process(pid).create_time())
        info = core.process_details(pid)
    except (psutil.Error, ValueError, OverflowError):
        st.warning("No accessible process has that PID.")
        return
    st.write(f"Selected: {info['name']}, user {info['username']}, memory {info['memory_info']}")
    action = st.selectbox("Action", ["kill", "suspend", "resume"], format_func=str.title)
    created = st.session_state.target[1]
    confirm_and_run(f"{action} PID {pid}", f"ok-{pid}-{action}",
                    lambda: core.act_on_process(pid, created, action, ALLOW))


def performance():
    rows = sampler().snapshot()
    if not rows:
        st.info("Collecting the first sample. It appears on the next refresh.")
        return
    df = pd.DataFrame(rows).set_index("time")
    cores = pd.DataFrame(df.pop("cores").tolist(), index=df.index).rename(columns=lambda i: f"Core {i}")
    for column, name in zip(st.columns(len(df.columns)), df.columns):
        column.metric(name, f"{df[name].iloc[-1]:.1f}")
    st.line_chart(df[["CPU %", "Memory %"]])
    st.line_chart(df[["Disk MB/s", "Network MB/s"]])
    if st.toggle("Show each core"):
        st.line_chart(cores)
    st.download_button("Download history (CSV)", df.join(cores).to_csv(), "performance.csv")


def details_page():
    pid = st.number_input("PID", min_value=0, step=1, value=None)
    if pid is not None:
        try:
            table([{"Property": k, "Value": v} for k, v in core.process_details(int(pid)).items()])
        except (psutil.Error, ValueError, OverflowError):
            st.warning("No accessible process has that PID.")


def services_page():
    df = services()
    if df.empty:
        table(df)
        return
    st.dataframe(search(df, "service_search"), hide_index=True)
    name = st.selectbox("Service", df["Name"], index=None)
    if name:
        action = st.selectbox("Action", ["start", "stop", "restart"], format_func=str.title)
        confirm_and_run(f"{action} {name}", f"ok-{name}-{action}",
                        lambda: core.act_on_service(name, action, ALLOW))


require_login()
sampler()

PAGES = ["Processes", "Performance", "App history", "Startup", "Users",
         "Details", "Services", "Event viewer"]
page = st.sidebar.radio("Page", PAGES)
live = st.sidebar.toggle("Live refresh", value=True)
seconds = st.sidebar.slider("Refresh every (seconds)", 2, 10, 3)
every = seconds if live else None
ALLOW = st.sidebar.toggle("Real actions", value=True)
if ALLOW:
    st.sidebar.warning("Real mode: actions change this PC.")
else:
    st.sidebar.info("Simulated mode: nothing is changed.")
st.sidebar.caption("Running as Administrator" if core.is_admin() else "Not running as Administrator")

st.title(page)
if page == "Processes":
    processes_page(every)
elif page == "Performance":
    st.fragment(performance, run_every=every)()
elif page == "App history":
    st.caption("Totals since each process started.")
    table(sorted(core.usage_history(), key=lambda r: r["CPU seconds"] or 0, reverse=True))
elif page == "Startup":
    table(core.startup_entries(), "No startup entries found.")
elif page == "Users":
    table([{"User": u.name, "Terminal": u.terminal, "Host": u.host,
            "Signed in": pd.Timestamp.fromtimestamp(u.started)} for u in psutil.users()],
          "No signed-in users found.")
elif page == "Details":
    details_page()
elif page == "Services":
    services_page()
else:
    log = st.selectbox("Log", ["System", "Application"])
    try:
        table(core.recent_events(log), "No events found.")
    except Exception as e:  # pywintypes.error
        st.error(f"Can't read the {log} log: {e}")
