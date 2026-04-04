import base64
import hashlib as _hl
import json
import logging
import subprocess
import time
from datetime import datetime

import psutil
import requests as req_lib
from cryptography.fernet import Fernet
from models.database import get_connection

from services.sanitizer import get_warnings, sanitize_command

log = logging.getLogger(__name__)


def _get_fernet():
    from config import Config

    key = Config.FIELD_ENCRYPT_KEY
    if not key:
        return None
    derived = base64.urlsafe_b64encode(_hl.sha256(key.encode()).digest())
    return Fernet(derived)


def decrypt_field(value):
    f = _get_fernet()
    if not f or not value:
        return value
    try:
        return f.decrypt(value.encode()).decode()
    except Exception:
        return value


def encrypt_field(value):
    """Encrypt a sensitive string before storing it in the database.

    Mirrors decrypt_field(). If FIELD_ENCRYPT_KEY is not set the value is
    returned unchanged so existing deployments keep working without the key.
    """
    f = _get_fernet()
    if not f or not value:
        return value
    try:
        return f.encrypt(value.encode()).decode()
    except Exception:
        return value


# ── Active process registry ───────────────────────────────────────────────
# Maps job_id (int) -> subprocess.Popen so cancel_job() can SIGKILL the
# process on demand. Non-shell jobs (http, ssh, docker, port) are not
# registered because they don't expose a local subprocess PID.
import threading as _thr
_ACTIVE_PROCS: dict = {}
_ACTIVE_LOCK = _thr.Lock()
_RUNNING_JOBS: set = set()
_RUNNING_LOCK = _thr.Lock()


def _register_proc(job_id: int, proc) -> None:
    with _ACTIVE_LOCK:
        _ACTIVE_PROCS[job_id] = proc


def _deregister_proc(job_id: int) -> None:
    with _ACTIVE_LOCK:
        _ACTIVE_PROCS.pop(job_id, None)


def is_job_running(job_id: int) -> bool:
    """Return True if this job currently has an active execution."""
    with _RUNNING_LOCK:
        return job_id in _RUNNING_JOBS


def _mark_running(job_id: int) -> bool:
    """Mark job as running. Returns False if already running (skip duplicate)."""
    with _RUNNING_LOCK:
        if job_id in _RUNNING_JOBS:
            return False
        _RUNNING_JOBS.add(job_id)
        return True


def _mark_done(job_id: int) -> None:
    with _RUNNING_LOCK:
        _RUNNING_JOBS.discard(job_id)


def cancel_job(job_id: int) -> tuple:
    """Kill the subprocess running for job_id.

    Returns (True, "") on success, (False, reason) if not cancellable.
    """
    with _ACTIVE_LOCK:
        proc = _ACTIVE_PROCS.get(job_id)
    if proc is None:
        return False, "Job is not currently running"
    try:
        import os as _os, signal as _sig
        _os.killpg(_os.getpgid(proc.pid), _sig.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    return True, ""


socketio = None


def set_socketio(sio):
    global socketio
    socketio = sio


def emit_log(job_id, data):
    if socketio:
        socketio.emit("job_log", {"job_id": job_id, **data})


def run_job(job, triggered_by="scheduler"):
    job_data = job if isinstance(job, dict) else dict(job)
    job_id = job_data["id"]

    if not _mark_running(job_id):
        log.info("Skipping duplicate concurrent run for job %s", job_id)
        return {
            "job_id": job_id,
            "started_at": datetime.now().isoformat(),
            "ended_at": datetime.now().isoformat(),
            "exit_code": -3,
            "stdout": "",
            "stderr": "Skipped duplicate concurrent run",
            "cpu_used": 0,
            "mem_used": 0,
            "triggered_by": triggered_by,
        }

    try:
        job_type = job_data.get("job_type", "shell")
        retry_count = int(job_data.get("retry_count") or 0)
        retry_delay = int(job_data.get("retry_delay") or 60)

        runners = {
            "http": _run_http,
            "ssh": _run_ssh,
            "port": _run_port,
        }
        runner = runners.get(job_type, _run_shell)

        emit_log(job_id, {"type": "start", "triggered_by": triggered_by})
        result = runner(job_data, triggered_by)

        for attempt in range(retry_count):
            if result["exit_code"] == 0:
                break
            emit_log(
                job_id,
                {
                    "type": "stdout",
                    "data": f"\n⟳ Retry {attempt + 1}/{retry_count} — waiting {retry_delay}s...\n",
                },
            )
            time.sleep(retry_delay)
            retry_label = f"retry-{attempt + 1}"
            emit_log(job_id, {"type": "start", "triggered_by": retry_label})
            result = runner(job_data, retry_label)

        return result
    finally:
        _mark_done(job_id)


def _run_shell(job, triggered_by):
    job_id = job["id"]
    command = job.get("command", "")
    started_at = datetime.now().isoformat()

    is_safe, reason = sanitize_command(command)
    if not is_safe:
        result = {
            "job_id": job_id,
            "started_at": started_at,
            "ended_at": datetime.now().isoformat(),
            "exit_code": -2,
            "stdout": "",
            "stderr": f"BLOCKED: {reason}",
            "cpu_used": 0,
            "mem_used": 0,
            "triggered_by": triggered_by,
        }
        emit_log(job_id, {"type": "stderr", "data": f"⛔ Command blocked: {reason}"})
        emit_log(job_id, {"type": "done", "exit_code": -2})
        _save_and_notify(job, result)
        return result

    for w in get_warnings(command):
        emit_log(job_id, {"type": "stdout", "data": f"⚠️  Warning: {w}\n"})

    cpu_s, mem_s = [], []
    all_stdout = []

    import json as _json
    import os as _os

    env = _os.environ.copy()
    try:
        extra = _json.loads(job.get("env_vars") or "{}")
        env.update({str(k): str(v) for k, v in extra.items()})
    except Exception:
        pass

    timeout = int(job.get("timeout_seconds") or 0) or None
    exit_code = -1  # BUG FIX: initialize so it's always defined
    timed_out = False  # initialize here so it's always in scope

    try:
        proc = subprocess.Popen(
            command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=env, start_new_session=True  # needed for process-group kill on timeout
        )
        _register_proc(job_id, proc)  # allow cancel_job() to SIGKILL this proc
        import select as _select, time as _time_mod
        _start = _time_mod.time()

        try:
            ps = psutil.Process(proc.pid)
            while proc.poll() is None:
                # Honour timeout in the monitoring loop — readline() blocks forever
                # on a process that writes nothing to stdout, bypassing timeout.
                if timeout and (_time_mod.time() - _start) >= timeout:
                    break
                cpu_s.append(ps.cpu_percent(interval=0.2))
                mem_s.append(ps.memory_info().rss / 1024 / 1024)
                # Non-blocking stdout read (0.3 s poll) so timeout fires promptly
                if proc.stdout and _select.select([proc.stdout], [], [], 0.3)[0]:
                    line = proc.stdout.readline()
                    if line:
                        decoded = line.decode(errors="replace")
                        all_stdout.append(decoded)
                        emit_log(job_id, {"type": "stdout", "data": decoded})
        except psutil.NoSuchProcess:
            pass

        timed_out = False
        # Use whatever timeout budget is left after the monitoring loop
        remaining_timeout = None
        if timeout:
            elapsed = _time_mod.time() - _start
            remaining_timeout = max(0.05, timeout - elapsed)
        try:
            stdout, stderr = proc.communicate(timeout=remaining_timeout)
        except subprocess.TimeoutExpired:
            # Kill the whole process group so child processes spawned by the
            # shell wrapper (e.g. `sleep 10` inside `bash -c 'sleep 10'`) are
            # also terminated immediately, making proc.communicate() return fast.
            try:
                import os as _os, signal as _sig
                _os.killpg(_os.getpgid(proc.pid), _sig.SIGKILL)
            except Exception:
                proc.kill()
            stdout, stderr = proc.communicate()
            timed_out = True
            # BUG FIX: exit_code was set to -9 then unconditionally overwritten by proc.returncode
            exit_code = -9
            emit_log(
                job_id,
                {"type": "stderr", "data": f"⏱ Killed: exceeded {timeout}s timeout\n"},
            )

        remaining = stdout.decode(errors="replace")
        if remaining:
            all_stdout.append(remaining)
            emit_log(job_id, {"type": "stdout", "data": remaining})

        # BUG FIX: only use returncode if we did NOT time out
        if not timed_out:
            exit_code = proc.returncode

    except Exception as e:
        remaining, stderr, exit_code = "", str(e).encode(), -1
    finally:
        _deregister_proc(job_id)  # always clean up, even on exception or cancel

    stderr_str = (
        stderr.decode(errors="replace") if isinstance(stderr, bytes) else stderr
    )
    # When the job was killed for timeout, append the timeout notice to stderr
    # so it appears in the stored result, not only in the WebSocket stream.
    if timed_out:
        stderr_str = (f"⏱ Killed: exceeded {timeout}s timeout\n" + stderr_str).strip()
    if stderr_str:
        emit_log(job_id, {"type": "stderr", "data": stderr_str})

    result = {
        "job_id": job_id,
        "started_at": started_at,
        "ended_at": datetime.now().isoformat(),
        "exit_code": exit_code,
        "stdout": "".join(all_stdout),
        "stderr": stderr_str,
        "cpu_used": round(sum(cpu_s) / len(cpu_s), 2) if cpu_s else 0,
        "mem_used": round(sum(mem_s) / len(mem_s), 2) if mem_s else 0,
        "triggered_by": triggered_by,
    }
    emit_log(job_id, {"type": "done", "exit_code": exit_code})
    _save_and_notify(job, result)
    return result


def _run_http(job, triggered_by):
    job_id = job["id"]
    url = job.get("http_url", "")
    method = job.get("http_method", "GET").upper()
    started_at = datetime.now().isoformat()

    try:
        headers = json.loads(job.get("http_headers") or "{}")
    except Exception:
        headers = {}

    body = job.get("http_body", "")
    emit_log(job_id, {"type": "stdout", "data": f"→ {method} {url}\n"})

    try:
        t0 = time.time()
        resp = req_lib.request(
            method, url, headers=headers, data=body or None, timeout=30
        )
        elapsed = round(time.time() - t0, 3)
        exit_code = 0 if resp.status_code < 400 else 1
        stdout = f"HTTP {resp.status_code} {resp.reason}\nTime: {elapsed}s\n\n{resp.text[:4000]}"
        stderr = "" if exit_code == 0 else f"HTTP {resp.status_code}"
    except Exception as e:
        exit_code, stdout, stderr = 1, "", str(e)

    emit_log(job_id, {"type": "stdout", "data": stdout})
    if stderr:
        emit_log(job_id, {"type": "stderr", "data": stderr})

    result = {
        "job_id": job_id,
        "started_at": started_at,
        "ended_at": datetime.now().isoformat(),
        "exit_code": exit_code,
        "stdout": stdout,
        "stderr": stderr,
        "cpu_used": 0,
        "mem_used": 0,
        "triggered_by": triggered_by,
    }
    emit_log(job_id, {"type": "done", "exit_code": exit_code})
    _save_and_notify(job, result)
    return result


def _run_ssh(job, triggered_by):
    job_id = job["id"]
    started_at = datetime.now().isoformat()
    stdout_buf = []

    try:
        import paramiko

        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        connect_args = {
            "hostname": job.get("ssh_host", ""),
            "port": int(job.get("ssh_port") or 22),
            "username": job.get("ssh_user", ""),
            "timeout": int(job.get("timeout_seconds") or 30) or 30,
        }

        key_path = job.get("ssh_key_path", "")
        password = decrypt_field(job.get("ssh_password", ""))

        node_id = job.get("node_id")
        if node_id:
            conn = get_connection()
            node = conn.execute("SELECT * FROM nodes WHERE id=?", (node_id,)).fetchone()
            conn.close()
            if node:
                node = dict(node)
                connect_args["hostname"] = node.get("host", "")
                connect_args["port"] = int(node.get("port") or 22)
                connect_args["username"] = node.get("username", "")
                key_path = node.get("ssh_key_path", "")
                password = decrypt_field(node.get("password", ""))

        if key_path:
            connect_args["key_filename"] = key_path
        elif password:
            connect_args["password"] = password

        emit_log(
            job_id,
            {
                "type": "stdout",
                "data": f"→ SSH {connect_args['username']}@{connect_args['hostname']}:{connect_args['port']}\n",
            },
        )

        client.connect(**connect_args)
        stdin, stdout, stderr_stream = client.exec_command(job.get("command", ""))

        for line in stdout:
            stdout_buf.append(line)
            emit_log(job_id, {"type": "stdout", "data": line})

        stderr_buf = "".join(stderr_stream.readlines())
        exit_code = stdout.channel.recv_exit_status()
        client.close()

        if stderr_buf:
            emit_log(job_id, {"type": "stderr", "data": stderr_buf})

        result = {
            "job_id": job_id,
            "started_at": started_at,
            "ended_at": datetime.now().isoformat(),
            "exit_code": exit_code,
            "stdout": "".join(stdout_buf),
            "stderr": stderr_buf,
            "cpu_used": 0,
            "mem_used": 0,
            "triggered_by": triggered_by,
        }

    except Exception as e:
        msg = str(e)
        emit_log(job_id, {"type": "stderr", "data": msg})
        result = {
            "job_id": job_id,
            "started_at": started_at,
            "ended_at": datetime.now().isoformat(),
            "exit_code": -1,
            "stdout": "",
            "stderr": msg,
            "cpu_used": 0,
            "mem_used": 0,
            "triggered_by": triggered_by,
        }

    emit_log(job_id, {"type": "done", "exit_code": result["exit_code"]})
    _save_and_notify(job, result)
    return result



def _run_port(job, triggered_by):
    import socket

    job_id = job["id"]
    host = job.get("ssh_host", "")
    port = int(job.get("ssh_port") or 80)
    timeout = int(job.get("timeout_seconds") or 10) or 10
    started_at = datetime.now().isoformat()

    emit_log(job_id, {"type": "stdout", "data": f"→ Checking {host}:{port}\n"})

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result_code = sock.connect_ex((host, port))
        sock.close()

        if result_code == 0:
            exit_code = 0
            stdout_str = f"✓ {host}:{port} is OPEN"
            stderr_str = ""
        else:
            exit_code = 1
            stdout_str = ""
            stderr_str = f"✗ {host}:{port} is CLOSED (error {result_code})"
    except Exception as e:
        exit_code, stdout_str, stderr_str = 1, "", str(e)

    emit_log(
        job_id,
        {
            "type": "stdout" if exit_code == 0 else "stderr",
            "data": stdout_str or stderr_str,
        },
    )

    result = {
        "job_id": job_id,
        "started_at": started_at,
        "ended_at": datetime.now().isoformat(),
        "exit_code": exit_code,
        "stdout": stdout_str,
        "stderr": stderr_str,
        "cpu_used": 0,
        "mem_used": 0,
        "triggered_by": triggered_by,
    }
    emit_log(job_id, {"type": "done", "exit_code": exit_code})
    _save_and_notify(job, result)
    return result


def _save_and_notify(job, result):
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO executions
        (job_id,started_at,ended_at,exit_code,stdout,stderr,cpu_used,mem_used,triggered_by)
        VALUES (:job_id,:started_at,:ended_at,:exit_code,:stdout,:stderr,:cpu_used,:mem_used,:triggered_by)
    """,
        result,
    )

    prev_status = job.get("last_status", "unknown")
    new_status = "success" if result["exit_code"] == 0 else "failed"
    conn.execute("UPDATE jobs SET last_status=? WHERE id=?", (new_status, job["id"]))
    conn.commit()
    conn.close()

    try:
        from services.notifier import notify_user

        should_notify = (
            (new_status == "failed" and job.get("notify_on_fail"))
            or (new_status == "success" and prev_status == "failed" and job.get("notify_on_recover"))
        )

        if should_notify:
            # Look up the job owner's notification contact details
            owner = None
            if job.get("user_id"):
                nc = get_connection()
                row = nc.execute(
                    "SELECT email, telegram_chat_id FROM users WHERE id=?",
                    (job["user_id"],),
                ).fetchone()
                nc.close()
                owner = dict(row) if row else None

            if new_status == "failed" and job.get("notify_on_fail"):
                target = job.get("command") or job.get("http_url") or job.get("ssh_host") or ""
                notify_user(
                    f"❌ Job Failed: *{job['name']}*\n`{target}`\n\n{result['stderr'][:300]}",
                    owner,
                )
            elif new_status == "success" and prev_status == "failed" and job.get("notify_on_recover"):
                notify_user(
                    f"✅ Job Recovered: *{job['name']}* is working again",
                    owner,
                )
    except Exception as e:
        log.error("Failed to send failure notification for job %s: %s", job.get("id"), e)
