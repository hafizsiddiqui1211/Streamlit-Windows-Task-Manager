import subprocess
import sys
import time

import psutil
import pytest

from os_project import core


@pytest.fixture
def child():
    p = subprocess.Popen([sys.executable, "-c", "while True: pass"])
    yield psutil.Process(p.pid)
    p.kill()
    p.wait()


def test_safe_mode_only_simulates(child):
    assert core.act_on_process(child.pid, child.create_time(), "kill", False)[0]
    assert child.status() != psutil.STATUS_ZOMBIE


def test_real_kill(child):
    assert core.act_on_process(child.pid, child.create_time(), "kill", True)[0]
    child.wait(5)


def test_reused_pid_is_refused(child):
    assert not core.act_on_process(child.pid, child.create_time() - 1, "kill", True)[0]
    assert child.is_running()


def test_own_process_is_protected():
    me = psutil.Process()
    assert not core.act_on_process(me.pid, me.create_time(), "resume", True)[0]


def test_cpu_percent_sees_a_busy_process(child):
    core.list_processes()
    time.sleep(1)
    row = next(r for r in core.list_processes() if r["PID"] == child.pid)
    assert row["CPU %"] * psutil.cpu_count() > 50


def test_secrets_are_masked():
    assert core.SECRET.sub(r"\1***", "app --token=abc123") == "app --token=***"
