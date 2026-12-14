"""Execution environments for the single bash primitive.

`DockerSandbox` is what experiments use: every run gets a fresh container, so an agent with an
unrestricted shell can't touch the host. `LocalSandbox` runs `bash` on the host and exists
for offline unit tests driven by a scripted model.
"""

from __future__ import annotations

import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ExecResult:
    output: str  # combined stdout + stderr
    exit_code: int
    timed_out: bool
    duration_s: float


class Sandbox:
    workdir: str
    session_dir: str

    def run(self, command: str, timeout_s: int) -> ExecResult:  # pragma: no cover - interface
        raise NotImplementedError

    def read_file(self, path: str) -> bytes | None:  # pragma: no cover - interface
        raise NotImplementedError

    def write_file(self, path: str, data: bytes) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def close(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def _run_with_timeout(argv: list[str], timeout_s: float, cwd: str | None = None,
                      env: dict | None = None, stdin: bytes | None = None) -> ExecResult:
    start = time.monotonic()
    kwargs: dict = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    proc = subprocess.Popen(
        argv,
        cwd=cwd,
        env=env,
        stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        **kwargs,
    )
    timed_out = False
    try:
        out, _ = proc.communicate(input=stdin, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_tree(proc)
        try:
            out, _ = proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:  # grandchildren still hold the pipe
            out = b""
    return ExecResult(
        output=(out or b"").decode("utf-8", errors="replace"),
        exit_code=proc.returncode if proc.returncode is not None else -1,
        timed_out=timed_out,
        duration_s=time.monotonic() - start,
    )


def _find_bash() -> str:
    """On Windows `bash` on PATH is often the WSL launcher; prefer Git Bash (or $FREEHAND_BASH)."""
    if os.environ.get("FREEHAND_BASH"):
        return os.environ["FREEHAND_BASH"]
    if sys.platform == "win32":
        for c in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files (x86)\Git\bin\bash.exe"):
            if os.path.exists(c):
                return c
    return "bash"


class LocalSandbox(Sandbox):
    """Host bash. Only for tests with a scripted model; never give a real model this."""

    def __init__(self, root: str | None = None, login_shell: bool = False):
        self.root = Path(root or tempfile.mkdtemp(prefix="freehand-"))
        (self.root / "workspace").mkdir(parents=True, exist_ok=True)
        (self.root / "session").mkdir(parents=True, exist_ok=True)
        self.workdir = str(self.root / "workspace")
        self.session_dir = str(self.root / "session")
        self.login_shell = login_shell

    def run(self, command: str, timeout_s: int) -> ExecResult:
        env = dict(os.environ, FREEHAND_SESSION=self.session_dir)
        flag = "-lc" if self.login_shell else "-c"
        return _run_with_timeout([_find_bash(), flag, command], timeout_s, cwd=self.workdir, env=env)

    def read_file(self, path: str) -> bytes | None:
        p = Path(path)
        return p.read_bytes() if p.exists() else None

    def write_file(self, path: str, data: bytes) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


class DockerSandbox(Sandbox):
    """A throwaway container; commands run via `docker exec ... bash -lc` (Appendix B)."""

    def __init__(self, image: str = "python:3.12-slim", workdir: str = "/workspace",
                 session_dir: str = "/freehand", cpus: float = 2.0, memory: str = "4g",
                 network: str = "bridge", name_prefix: str = "freehand"):
        self.image = image
        self.workdir = workdir
        self.session_dir = session_dir
        self.name = f"{name_prefix}-{uuid.uuid4().hex[:10]}"
        argv = [
            "docker", "run", "-d", "--rm", "--name", self.name,
            "--cpus", str(cpus), "--memory", memory, "--network", network,
            "-e", f"FREEHAND_SESSION={session_dir}", "-w", workdir,
            image, "sleep", "infinity",
        ]
        r = subprocess.run(argv, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"docker run failed: {r.stderr.strip()}")
        self._exec_root(f"mkdir -p {shlex.quote(workdir)} {shlex.quote(session_dir)}")

    def _exec_root(self, command: str, timeout_s: int = 120, stdin: bytes | None = None) -> ExecResult:
        argv = ["docker", "exec"] + (["-i"] if stdin is not None else []) + [self.name, "bash", "-c", command]
        return _run_with_timeout(argv, timeout_s, stdin=stdin)

    def run(self, command: str, timeout_s: int) -> ExecResult:
        # The kill happens *inside* the container (coreutils `timeout`), so the agent's process
        # really dies; the host-side timeout is only a backstop.
        inner = f"timeout -s KILL {int(timeout_s)} bash -lc {shlex.quote(command)}"
        argv = ["docker", "exec", "-w", self.workdir, self.name, "bash", "-c", inner]
        res = _run_with_timeout(argv, timeout_s + 15)
        if res.exit_code in (124, 137) and res.duration_s >= timeout_s - 0.5:
            res.timed_out = True
        return res

    def read_file(self, path: str) -> bytes | None:
        argv = ["docker", "exec", self.name, "bash", "-c", f"test -f {shlex.quote(path)} && cat {shlex.quote(path)}"]
        r = subprocess.run(argv, capture_output=True)
        return r.stdout if r.returncode == 0 else None

    def write_file(self, path: str, data: bytes) -> None:
        d = shlex.quote(str(Path(path).parent.as_posix()))
        r = self._exec_root(f"mkdir -p {d} && cat > {shlex.quote(path)}", stdin=data)
        if r.exit_code != 0:
            raise RuntimeError(f"write_file failed: {r.output}")

    def copy_in(self, host_path: str, container_path: str) -> None:
        self._exec_root(f"mkdir -p {shlex.quote(container_path)}")
        r = subprocess.run(["docker", "cp", f"{host_path}/.", f"{self.name}:{container_path}"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"docker cp failed: {r.stderr.strip()}")

    def exec_as_root(self, command: str, timeout_s: int = 600) -> ExecResult:
        return self._exec_root(command, timeout_s)

    def close(self) -> None:
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)
