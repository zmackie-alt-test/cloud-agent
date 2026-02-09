from __future__ import annotations

import selectors
import shlex
import subprocess
from pathlib import Path

from harness.protocol import encode_observation, parse_agent_action
from harness.types import AgentAction, Observation


class AgentProcessError(RuntimeError):
    pass


class AgentProcess:
    def __init__(self, command: str, cwd: str | Path | None = None):
        self._command = shlex.split(command)
        self._cwd = str(cwd) if cwd is not None else None
        self._proc: subprocess.Popen[str] | None = None

    def start(self) -> None:
        self._proc = subprocess.Popen(
            self._command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=self._cwd,
            bufsize=1,
        )

    def send_observation(self, observation: Observation) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise AgentProcessError("Agent process not started")
        self._proc.stdin.write(encode_observation(observation) + "\n")
        self._proc.stdin.flush()

    def read_action(self, timeout_seconds: float = 30.0) -> AgentAction:
        if self._proc is None or self._proc.stdout is None:
            raise AgentProcessError("Agent process not started")

        selector = selectors.DefaultSelector()
        selector.register(self._proc.stdout, selectors.EVENT_READ)
        ready = selector.select(timeout=timeout_seconds)
        selector.close()

        if not ready:
            raise AgentProcessError(f"Agent timed out after {timeout_seconds} seconds")

        line = self._proc.stdout.readline()
        if not line:
            stderr = ""
            if self._proc.stderr is not None:
                stderr = self._proc.stderr.read().strip()
            raise AgentProcessError(f"Agent terminated unexpectedly. stderr={stderr}")
        return parse_agent_action(line.strip())

    def terminate(self) -> None:
        if self._proc is None:
            return
        if self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
                self._proc.wait(timeout=5)
        for handle in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
            if handle is not None and not handle.closed:
                handle.close()
