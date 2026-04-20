from __future__ import annotations

# Docker-backed runner for learner-submitted Python.
#
# This is the actual trust boundary — see docs/security.md. Every kwarg passed
# to `containers.run` below is load-bearing for that boundary. Adding,
# removing, or relaxing one of them is a security review, not a refactor.
#
# Flow per submission:
#   1. validator (early reject — defense in depth, not the boundary)
#   2. materialize per-run host dir under /tmp/codecoach/runs/<uuid>
#      with user_code.py + runner.json
#   3. docker run python sandbox image, mounting that dir read-only at /work
#   4. host wall-clock cap via container.wait(timeout=...)
#   5. read stdout, parse single-line JSON emitted by sandbox/runner.py
#   6. always remove the container and the host dir
import asyncio
import json
import logging
import shutil
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

import docker
from docker.errors import APIError, ImageNotFound
from docker.models.containers import Container
from requests.exceptions import ConnectionError as RequestsConnectionError, ReadTimeout

from app.core.config import Settings
from app.schemas.run import RunResponse, RunStatus, TestResult
from app.services.validator import ValidationError, validate_python

logger = logging.getLogger(__name__)

# Per-run host dirs live under the system tempdir (so macOS Docker Desktop's
# default file-sharing config picks them up without extra setup) under a
# codecoach-owned subtree we can recursively wipe on demand.
_RUNS_ROOT = Path(tempfile.gettempdir()) / "codecoach" / "runs"


class SandboxRunner:
    def __init__(self, settings: Settings, client: docker.DockerClient | None = None) -> None:
        self._settings = settings
        # docker.from_env() honours DOCKER_HOST + Docker Desktop's socket.
        # Construction is cheap (no HTTP yet); a real call hits the daemon.
        self._client = client or docker.from_env()

    async def run_python(
        self,
        *,
        user_code: str,
        entrypoint: str,
        test_cases: list[dict[str, Any]],
    ) -> RunResponse:
        started = time.perf_counter()
        try:
            validate_python(user_code)
        except ValidationError as e:
            return RunResponse(
                status=RunStatus.rejected,
                message=str(e),
                total_duration_ms=int((time.perf_counter() - started) * 1000),
            )

        run_dir = _RUNS_ROOT / uuid.uuid4().hex
        try:
            await asyncio.to_thread(
                self._materialize_run_dir, run_dir, user_code, entrypoint, test_cases
            )
            response = await asyncio.to_thread(self._run_container, run_dir)
        finally:
            await asyncio.to_thread(shutil.rmtree, run_dir, ignore_errors=True)
        response.total_duration_ms = int((time.perf_counter() - started) * 1000)
        return response

    def _materialize_run_dir(
        self,
        run_dir: Path,
        user_code: str,
        entrypoint: str,
        test_cases: list[dict[str, Any]],
    ) -> None:
        run_dir.mkdir(parents=True, exist_ok=False, mode=0o755)
        code_path = run_dir / "user_code.py"
        config_path = run_dir / "runner.json"
        code_path.write_text(user_code, encoding="utf-8")
        config_path.write_text(
            json.dumps(
                {
                    "entrypoint": entrypoint,
                    "test_cases": test_cases,
                    "per_test_seconds": self._settings.SANDBOX_WALL_TIMEOUT_SECONDS,
                }
            ),
            encoding="utf-8",
        )
        # Files are read-only inside the container; 0o644 is enough and avoids
        # uid-mismatch headaches between host writer and container UID 1000.
        code_path.chmod(0o644)
        config_path.chmod(0o644)

    def _run_container(self, run_dir: Path) -> RunResponse:
        cfg = self._settings
        try:
            container: Container = self._client.containers.run(
                image=cfg.SANDBOX_PYTHON_IMAGE,
                detach=True,
                # Hardening kwargs — see docs/security.md. DO NOT relax these
                # without a security review:
                user="1000:1000",
                network_disabled=True,
                read_only=True,
                # `/tmp` is the in-container mount target (a private tmpfs),
                # not a host path — bandit's S108 doesn't apply.
                tmpfs={"/tmp": f"size={cfg.SANDBOX_TMPFS_MB}m,mode=1777"},  # noqa: S108
                mem_limit=f"{cfg.SANDBOX_MEMORY_MB}m",
                memswap_limit=f"{cfg.SANDBOX_MEMORY_MB}m",
                nano_cpus=int(cfg.SANDBOX_CPU * 1_000_000_000),
                pids_limit=cfg.SANDBOX_PIDS_LIMIT,
                cap_drop=["ALL"],
                security_opt=["no-new-privileges:true"],
                volumes={str(run_dir): {"bind": "/work", "mode": "ro"}},
                working_dir="/work",
                # auto_remove=False so we can read logs after exit; we always
                # remove the container ourselves in the finally below.
                auto_remove=False,
            )
        except ImageNotFound:
            return RunResponse(
                status=RunStatus.harness_error,
                message=(
                    f"sandbox image '{cfg.SANDBOX_PYTHON_IMAGE}' not found. "
                    "Build it once with: "
                    f"docker build -f backend/sandbox/python.Dockerfile "
                    f"-t {cfg.SANDBOX_PYTHON_IMAGE} backend/sandbox"
                ),
            )
        except APIError as e:
            return RunResponse(status=RunStatus.harness_error, message=f"docker API error: {e!s}")

        timed_out = False
        try:
            try:
                container.wait(timeout=cfg.SANDBOX_WALL_TIMEOUT_SECONDS)
            except (ReadTimeout, RequestsConnectionError):
                timed_out = True
                try:
                    container.kill()
                except APIError:
                    # Already gone — fine, we still want to collect logs below.
                    logger.debug("kill() failed for %s", container.id, exc_info=True)
            stdout_bytes: bytes = container.logs(stdout=True, stderr=False)
            stderr_bytes: bytes = container.logs(stdout=False, stderr=True)
        finally:
            try:
                container.remove(force=True)
            except APIError:
                logger.warning("failed to remove sandbox container %s", container.id, exc_info=True)

        if timed_out:
            return RunResponse(
                status=RunStatus.overall_timeout,
                message=(
                    f"submission exceeded the {cfg.SANDBOX_WALL_TIMEOUT_SECONDS}s "
                    "wall-clock cap; container was terminated"
                ),
            )

        return self._parse_harness_output(stdout_bytes, stderr_bytes)

    @staticmethod
    def _parse_harness_output(stdout: bytes, stderr: bytes) -> RunResponse:
        stdout_text = stdout.decode("utf-8", errors="replace").strip()
        # The harness writes one JSON object on its last line. Tolerate stray
        # leading output (shouldn't happen, but cheap to be defensive).
        last_line = stdout_text.rsplit("\n", 1)[-1] if stdout_text else ""
        try:
            payload = json.loads(last_line)
        except json.JSONDecodeError:
            stderr_text = stderr.decode("utf-8", errors="replace")
            return RunResponse(
                status=RunStatus.harness_error,
                message=(
                    "could not parse harness output.\n"
                    f"--- stdout ---\n{stdout_text[:2000]}\n"
                    f"--- stderr ---\n{stderr_text[:2000]}"
                ),
            )
        status_str = str(payload.get("status", "harness_error"))
        try:
            status = RunStatus(status_str)
        except ValueError:
            return RunResponse(
                status=RunStatus.harness_error,
                message=f"unknown harness status: {status_str!r}",
            )
        raw_results = payload.get("results", []) or []
        results = [TestResult(**r) for r in raw_results]
        error = payload.get("error")
        message = error if isinstance(error, str) else None
        return RunResponse(status=status, results=results, message=message)
