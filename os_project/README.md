# Windows Task Manager (web control panel)

A Windows 10/11 task manager built with Python, Streamlit and psutil: processes, live performance,
usage totals, startup entries, users, process details, services and event logs.

## Run

```powershell
uv sync
uv run os-project        # opens on http://localhost:8501
```

| Variable | Effect |
|---|---|
| `TM_PASSWORD=...` | Require sign-in; mandatory when not bound to localhost |

Actions are real by default. Turn off **Real actions** in the sidebar to simulate them.
Some actions need an Administrator terminal.

## Remote use

Set a long `TM_PASSWORD`, then `uv run os-project --server.address=0.0.0.0`.
Traffic is plain HTTP, so use it only over a VPN such as Tailscale. Never port-forward it to the internet.

## Safety

Critical system processes and services, and the app itself, are protected. Actions need confirmation
and are written to `task_manager_audit.log`.

## Test

```powershell
uv run pytest
```
