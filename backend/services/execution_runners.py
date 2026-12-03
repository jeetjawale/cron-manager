import json
import logging
import os
import re
import shlex
import shutil
import socket
import subprocess
import time
import uuid
from datetime import datetime, timezone

import psutil
import requests as req_lib
from config import Config
from models.database import get_connection

from services.execution_crypto import decrypt_field
from services.execution_persistence import save_and_notify
from services.execution_runtime import deregister_proc, emit_log, register_proc
from services.job_queue import is_cancel_requested
from services.sanitizer import get_warnings, requires_shell_parsing, sanitize_command
from services.ssh_credentials import load_accessible_credential, materialize_private_key

log = logging.getLogger(__name__)
_ENV_VAR_PATTERN = re.compile(r"\$(\w+|\{[^}]+\})")
_ESCAPED_DOLLAR_SENTINEL = "__CM_ESCAPED_DOLLAR__"


def _utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def _expand_env_references(command, env):
    result = []
    i = 0
    in_single = False
    in_double = False

    while i < len(command):
        ch = command[i]
        if ch == "'" and not in_double:
            in_single = not in_single
            result.append(ch)
            i += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            result.append(ch)
            i += 1
            continue
        if ch == "\\":
            if i + 1 < len(command) and command[i + 1] == "$":
                result.append(_ESCAPED_DOLLAR_SENTINEL)
                i += 2
                continue
            if i + 1 < len(command):
                result.append(ch)
                result.append(command[i + 1])
                i += 2
                continue
        if ch == "$" and not in_single:
            match = _ENV_VAR_PATTERN.match(command, i)
            if match:
                token = match.group(1)
                key = token[1:-1] if token.startswith("{") and token.endswith("}") else token
                val = str(env.get(key, ""))
                if in_double:
                    # Inside double quotes: escape backslashes and double quotes
                    # to ensure they are treated as literals by shlex.split.
                    safe_val = val.replace("\\", "\\\\").replace('"', '\\"')
                    result.append(safe_val)
                else:
                    # Unquoted: perform word splitting and quote each part to
                    # prevent shell injection or accidental quote interpretation.
                    parts = val.split()
                    if parts:
                        quoted_parts = [shlex.quote(p) for p in parts]
                        result.append(" ".join(quoted_parts))
                i = match.end()
                continue
        result.append(ch)
        i += 1

    return "".join(result)


def _load_ssh_target(job):
    connect_args = {
        "hostname": job.get("ssh_host", ""),
        "port": int(job.get("ssh_port") or 22),
        "username": job.get("ssh_user", ""),
    }
    key_path = job.get("ssh_key_path", "")
    password = decrypt_field(job.get("ssh_password", ""))
    credential_id = job.get("ssh_credential_id")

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
            credential_id = node.get("ssh_credential_id")

    credential = None
    if credential_id:
        credential = load_accessible_credential(credential_id, include_secret=True)

    return connect_args, key_path, password, credential


def _run_ssh_with_system_client(job, triggered_by, queue_id=None):
    job_id = job["id"]
    started_at = _utc_now_iso()
    connect_args, key_path, _password, credential = _load_ssh_target(job)
    timeout = int(job.get("timeout_seconds") or 30) or 30
    remote_command = f"sh -lc {shlex.quote(job.get('command', ''))}"
    with materialize_private_key(credential) as credential_path:
        active_key_path = credential_path or key_path
        ssh_command = [
            "ssh",
            "-i",
            active_key_path,
            "-o",
            "BatchMode=yes",
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "IdentityAgent=none",
            "-o",
            "StrictHostKeyChecking=no",
            "-o",
            "UserKnownHostsFile=/dev/null",
            "-o",
            f"ConnectTimeout={min(timeout, 10)}",
            "-p",
            str(connect_args["port"]),
            f"{connect_args['username']}@{connect_args['hostname']}",
            remote_command,
        ]
        emit_log(
            job_id,
            {
                "type": "stdout",
                "data": (
                    f"→ SSH {connect_args['username']}@{connect_args['hostname']}:"
                    f"{connect_args['port']} [system ssh]\n"
                ),
            },
        )
        exec_result = run_monitored_subprocess(
            job_id,
            ssh_command,
            timeout=timeout,
            queue_id=queue_id,
        )
        return _finalize_shell_result(job, triggered_by, exec_result, started_at, timeout)


def run_monitored_subprocess(
    job_id,
    popen_args,
    timeout=None,
    env=None,
    container_name=None,
    queue_id=None,
):
    cpu_s, mem_s = [], []
    all_stdout = []
    exit_code = -1
    timed_out = False
    cancelled = False
    stderr = ""

    try:
        proc = subprocess.Popen(
            popen_args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            start_new_session=True,
        )
        register_proc(job_id, proc, container_name=container_name)
        import select as _select
        import time as _time_mod

        _start = _time_mod.time()

        try:
            ps = psutil.Process(proc.pid)
            while proc.poll() is None:
                if queue_id and is_cancel_requested(queue_id):
                    cancelled = True
                    break
                if timeout and (_time_mod.time() - _start) >= timeout:
                    break
                cpu_s.append(ps.cpu_percent(interval=0.2))
                mem_s.append(ps.memory_info().rss / 1024 / 1024)
                if proc.stdout and _select.select([proc.stdout], [], [], 0.3)[0]:
                    line = proc.stdout.readline()
                    if line:
                        decoded = line.decode(errors="replace")
                        all_stdout.append(decoded)
                        emit_log(job_id, {"type": "stdout", "data": decoded})
        except psutil.NoSuchProcess:
            pass

        remaining_timeout = None
        if timeout:
            elapsed = _time_mod.time() - _start
            remaining_timeout = max(0.05, timeout - elapsed)

        try:
            stdout, stderr = proc.communicate(timeout=remaining_timeout)
        except subprocess.TimeoutExpired:
            if container_name:
                try:
                    subprocess.run(
                        ["docker", "rm", "-f", container_name],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                        timeout=10,
                    )
                except Exception:
                    pass
            try:
                import os as _os
                import signal as _sig

                _os.killpg(_os.getpgid(proc.pid), _sig.SIGKILL)
            except Exception:
                proc.kill()
            stdout, stderr = proc.communicate()
            timed_out = True
            exit_code = -9

        if cancelled:
            if container_name:
                try:
                    subprocess.run(
                        ["docker", "rm", "-f", container_name],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                        timeout=10,
                    )
                except Exception:
                    pass
            try:
                import os as _os
                import signal as _sig

                _os.killpg(_os.getpgid(proc.pid), _sig.SIGKILL)
            except Exception:
                proc.kill()
            stdout, stderr = proc.communicate()
            exit_code = -4
            stderr = "Cancelled"

        remaining = stdout.decode(errors="replace")
        if remaining:
            all_stdout.append(remaining)
            emit_log(job_id, {"type": "stdout", "data": remaining})

        if not timed_out:
            exit_code = proc.returncode

    except Exception as exc:
        stderr = str(exc)
    finally:
        deregister_proc(job_id)

    stderr_str = stderr.decode(errors="replace") if isinstance(stderr, bytes) else stderr
    return {
        "stdout": "".join(all_stdout),
        "stderr": stderr_str,
        "exit_code": exit_code,
        "cpu_used": round(sum(cpu_s) / len(cpu_s), 2) if cpu_s else 0,
        "mem_used": round(sum(mem_s) / len(mem_s), 2) if mem_s else 0,
        "timed_out": timed_out,
        "cancelled": cancelled,
    }


def _docker_is_available():
    return shutil.which("docker") is not None


def ensure_docker_sandbox_ready():
    if Config.SHELL_RUNNER != "docker":
        return
    if not _docker_is_available():
        raise RuntimeError("Docker CLI is not installed on the server")

    inspect = subprocess.run(
        ["docker", "image", "inspect", Config.DOCKER_SANDBOX_IMAGE],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=15,
    )
    if inspect.returncode == 0:
        return

    log.info("Pulling Docker sandbox image %s", Config.DOCKER_SANDBOX_IMAGE)
    pull = subprocess.run(
        ["docker", "pull", Config.DOCKER_SANDBOX_IMAGE],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        check=False,
        timeout=300,
    )
    if pull.returncode != 0:
        stderr = pull.stderr.decode(errors="replace").strip()
        raise RuntimeError(
            f"Failed to pull Docker sandbox image {Config.DOCKER_SANDBOX_IMAGE}: {stderr}"
        )


def _build_sandboxed_shell_command(job):
    command = job.get("command", "")
    env_vars = []
    try:
        extra = json.loads(decrypt_field(job.get("env_vars") or "{}") or "{}")
        env_vars = [
            f"{str(key).strip()}={str(value)}" for key, value in extra.items() if str(key).strip()
        ]
    except Exception:
        env_vars = []

    container_name = f"cm-job-{job['id']}-{uuid.uuid4().hex[:12]}"
    docker_cmd = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        container_name,
        "--network",
        "none",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--pids-limit",
        str(Config.DOCKER_SANDBOX_PIDS_LIMIT),
        "--cpus",
        str(Config.DOCKER_SANDBOX_CPUS),
        "--memory",
        str(Config.DOCKER_SANDBOX_MEMORY),
        "--read-only",
        "--tmpfs",
        f"/tmp:rw,noexec,nosuid,size={Config.DOCKER_SANDBOX_TMPFS_SIZE}",
        "--user",
        "65534:65534",
        "--workdir",
        "/tmp",
    ]
    for item in env_vars:
        docker_cmd.extend(["--env", item])
    docker_cmd.extend([Config.DOCKER_SANDBOX_IMAGE, "/bin/sh", "-lc", command])
    return docker_cmd, container_name


def _finalize_shell_result(
    job, triggered_by, exec_result, started_at, timeout, persist_result=True
):
    job_id = job["id"]
    if exec_result["cancelled"]:
        emit_log(job_id, {"type": "stderr", "data": "Cancelled\n"})
        exec_result["stderr"] = "Cancelled"
    if exec_result["timed_out"]:
        emit_log(
            job_id,
            {"type": "stderr", "data": f"⏱ Killed: exceeded {timeout}s timeout\n"},
        )
        exec_result["stderr"] = (
            f"⏱ Killed: exceeded {timeout}s timeout\n{exec_result['stderr']}"
        ).strip()
    if exec_result["stderr"]:
        emit_log(job_id, {"type": "stderr", "data": exec_result["stderr"]})

    result = {
        "job_id": job_id,
        "started_at": started_at,
        "ended_at": _utc_now_iso(),
        "exit_code": exec_result["exit_code"],
        "stdout": exec_result["stdout"],
        "stderr": exec_result["stderr"],
        "cpu_used": exec_result["cpu_used"],
        "mem_used": exec_result["mem_used"],
        "triggered_by": triggered_by,
    }
    emit_log(job_id, {"type": "done", "exit_code": exec_result["exit_code"]})
    if persist_result:
        save_and_notify(job, result)
    return result


def _run_shell_locally(job, triggered_by, queue_id=None, persist_result=True):
    job_id = job["id"]
    command = job.get("command", "")
    started_at = _utc_now_iso()

    env = os.environ.copy()
    try:
        extra = json.loads(decrypt_field(job.get("env_vars") or "{}") or "{}")
        env.update({str(k): str(v) for k, v in extra.items()})
    except Exception:
        pass

    if requires_shell_parsing(command):
        reason = (
            "Complex shell syntax is only allowed with the Docker sandbox runner. "
            "Use a simple argv-style command or enable SHELL_RUNNER=docker."
        )
        result = {
            "job_id": job_id,
            "started_at": started_at,
            "ended_at": _utc_now_iso(),
            "exit_code": -2,
            "stdout": "",
            "stderr": f"BLOCKED: {reason}",
            "cpu_used": 0,
            "mem_used": 0,
            "triggered_by": triggered_by,
        }
        emit_log(job_id, {"type": "stderr", "data": f"⛔ Command blocked: {reason}"})
        emit_log(job_id, {"type": "done", "exit_code": -2})
        if persist_result:
            save_and_notify(job, result)
        return result

    timeout = int(job.get("timeout_seconds") or 0) or None
    argv = [
        token.replace(_ESCAPED_DOLLAR_SENTINEL, "$")
        for token in shlex.split(_expand_env_references(command, env))
    ]
    exec_result = run_monitored_subprocess(
        job_id,
        argv,
        timeout=timeout,
        env=env,
        queue_id=queue_id,
    )
    return _finalize_shell_result(
        job,
        triggered_by,
        exec_result,
        started_at,
        timeout,
        persist_result=persist_result,
    )


def _run_shell_in_docker(job, triggered_by, queue_id=None, persist_result=True):
    job_id = job["id"]
    started_at = _utc_now_iso()
    timeout = int(job.get("timeout_seconds") or 0) or None

    if not _docker_is_available():
        raise RuntimeError("Docker CLI is not installed on the server")

    docker_cmd, container_name = _build_sandboxed_shell_command(job)
    emit_log(
        job_id,
        {
            "type": "stdout",
            "data": (
                "→ Running in Docker sandbox "
                f"[image={Config.DOCKER_SANDBOX_IMAGE}, "
                f"cpus={Config.DOCKER_SANDBOX_CPUS}, "
                f"memory={Config.DOCKER_SANDBOX_MEMORY}]\n"
            ),
        },
    )
    exec_result = run_monitored_subprocess(
        job_id,
        docker_cmd,
        timeout=timeout,
        container_name=container_name,
        queue_id=queue_id,
    )
    return _finalize_shell_result(
        job,
        triggered_by,
        exec_result,
        started_at,
        timeout,
        persist_result=persist_result,
    )


def run_shell(job, triggered_by, queue_id=None, persist_result=True):
    job_id = job["id"]
    command = job.get("command", "")
    started_at = _utc_now_iso()

    is_safe, reason = sanitize_command(command)
    if not is_safe:
        result = {
            "job_id": job_id,
            "started_at": started_at,
            "ended_at": _utc_now_iso(),
            "exit_code": -2,
            "stdout": "",
            "stderr": f"BLOCKED: {reason}",
            "cpu_used": 0,
            "mem_used": 0,
            "triggered_by": triggered_by,
        }
        emit_log(job_id, {"type": "stderr", "data": f"⛔ Command blocked: {reason}"})
        emit_log(job_id, {"type": "done", "exit_code": -2})
        if persist_result:
            save_and_notify(job, result)
        return result

    for warning in get_warnings(command):
        emit_log(job_id, {"type": "stdout", "data": f"⚠️  Warning: {warning}\n"})
    try:
        if Config.SHELL_RUNNER == "docker":
            return _run_shell_in_docker(
                job,
                triggered_by,
                queue_id=queue_id,
                persist_result=persist_result,
            )
        return _run_shell_locally(
            job,
            triggered_by,
            queue_id=queue_id,
            persist_result=persist_result,
        )
    except Exception as exc:
        log.exception("Shell execution failed for job %s", job_id)
        result = {
            "job_id": job_id,
            "started_at": started_at,
            "ended_at": _utc_now_iso(),
            "exit_code": -1,
            "stdout": "",
            "stderr": str(exc),
            "cpu_used": 0,
            "mem_used": 0,
            "triggered_by": triggered_by,
        }
        emit_log(job_id, {"type": "stderr", "data": str(exc)})
        emit_log(job_id, {"type": "done", "exit_code": -1})
        if persist_result:
            save_and_notify(job, result)
        return result


def run_http(job, triggered_by, queue_id=None):
    del queue_id
    job_id = job["id"]
    url = job.get("http_url", "")
    method = job.get("http_method", "GET").upper()
    started_at = _utc_now_iso()

    try:
        headers = json.loads(job.get("http_headers") or "{}")
    except Exception:
        headers = {}

    body = job.get("http_body", "")
    emit_log(job_id, {"type": "stdout", "data": f"→ {method} {url}\n"})

    try:
        t0 = time.time()
        resp = req_lib.request(method, url, headers=headers, data=body or None, timeout=30)
        elapsed = round(time.time() - t0, 3)
        exit_code = 0 if resp.status_code < 400 else 1
        stdout = f"HTTP {resp.status_code} {resp.reason}\nTime: {elapsed}s\n\n{resp.text[:4000]}"
        stderr = "" if exit_code == 0 else f"HTTP {resp.status_code}"
    except Exception as exc:
        exit_code, stdout, stderr = 1, "", str(exc)

    emit_log(job_id, {"type": "stdout", "data": stdout})
    if stderr:
        emit_log(job_id, {"type": "stderr", "data": stderr})

    result = {
        "job_id": job_id,
        "started_at": started_at,
        "ended_at": _utc_now_iso(),
        "exit_code": exit_code,
        "stdout": stdout,
        "stderr": stderr,
        "cpu_used": 0,
        "mem_used": 0,
        "triggered_by": triggered_by,
    }
    emit_log(job_id, {"type": "done", "exit_code": exit_code})
    save_and_notify(job, result)
    return result


def run_ssh(job, triggered_by, queue_id=None):
    connect_args, key_path, password, credential = _load_ssh_target(job)
    if key_path or credential:
        return _run_ssh_with_system_client(job, triggered_by, queue_id=queue_id)
    job_id = job["id"]
    started_at = _utc_now_iso()
    if password:
        message = (
            "Password-based SSH is no longer supported. Configure ssh_key_path on the job or node."
        )
    elif not connect_args.get("hostname"):
        message = "SSH host is required for remote SSH execution."
    elif not connect_args.get("username"):
        message = "SSH username is required for remote SSH execution."
    else:
        message = "SSH key path is required for remote SSH execution."
    emit_log(job_id, {"type": "stderr", "data": message})
    result = {
        "job_id": job_id,
        "started_at": started_at,
        "ended_at": _utc_now_iso(),
        "exit_code": -1,
        "stdout": "",
        "stderr": message,
        "cpu_used": 0,
        "mem_used": 0,
        "triggered_by": triggered_by,
    }
    emit_log(job_id, {"type": "done", "exit_code": result["exit_code"]})
    save_and_notify(job, result)
    return result


def run_port(job, triggered_by, queue_id=None):
    del queue_id
    job_id = job["id"]
    host = job.get("ssh_host", "")
    port = int(job.get("ssh_port") or 80)
    timeout = int(job.get("timeout_seconds") or 10) or 10
    started_at = _utc_now_iso()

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
    except Exception as exc:
        exit_code, stdout_str, stderr_str = 1, "", str(exc)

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
        "ended_at": _utc_now_iso(),
        "exit_code": exit_code,
        "stdout": stdout_str,
        "stderr": stderr_str,
        "cpu_used": 0,
        "mem_used": 0,
        "triggered_by": triggered_by,
    }
    emit_log(job_id, {"type": "done", "exit_code": exit_code})
    save_and_notify(job, result)
    return result
