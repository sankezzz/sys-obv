import shlex
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path, PurePosixPath

from deepagents.backends.sandbox import BaseSandbox
from deepagents.backends.protocol import (
    ExecuteResponse,
    FileDownloadResponse,
    FileUploadResponse,
)

from app.sandbox.docker_runner import CONTAINER_NAME, OUTPUT_LIMIT

DEFAULT_COMMAND_TIMEOUT_SECONDS = 120
MAX_COMMAND_TIMEOUT_SECONDS = 300
HOST_COMMAND_TIMEOUT_PADDING_SECONDS = 10


@lru_cache(maxsize=1)
def get_sandbox_backend() -> "DockerSandboxBackend":
    return DockerSandboxBackend()


class DockerSandboxBackend(BaseSandbox):
    """Deep Agents sandbox backend that operates in the local Docker container."""

    @property
    def id(self) -> str:
        return CONTAINER_NAME

    def execute(
        self,
        command: str,
        *,
        timeout: int | None = None,
    ) -> ExecuteResponse:
        timeout_seconds = min(
            max(timeout or DEFAULT_COMMAND_TIMEOUT_SECONDS, 1),
            MAX_COMMAND_TIMEOUT_SECONDS,
        )
        try:
            result = subprocess.run(
                [
                    "docker",
                    "exec",
                    CONTAINER_NAME,
                    "timeout",
                    "--signal=TERM",
                    "--kill-after=5s",
                    f"{timeout_seconds}s",
                    "sh",
                    "-lc",
                    command,
                ],
                capture_output=True,
                text=True,
                timeout=timeout_seconds + HOST_COMMAND_TIMEOUT_PADDING_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout or ""
            stderr = exc.stderr or ""
            if isinstance(stdout, bytes):
                stdout = stdout.decode(errors="replace")
            if isinstance(stderr, bytes):
                stderr = stderr.decode(errors="replace")
            output = stdout + stderr
            return ExecuteResponse(
                output=(output + "\nDocker command timed out.")[-OUTPUT_LIMIT:],
                exit_code=124,
                truncated=len(output) > OUTPUT_LIMIT,
            )
        except OSError as exc:
            return ExecuteResponse(output=f"Docker execution failed: {exc}", exit_code=127)

        output = result.stdout + result.stderr
        truncated = len(output) > OUTPUT_LIMIT
        if truncated:
            output = output[:OUTPUT_LIMIT] + "\n[output truncated]"
        return ExecuteResponse(output=output, exit_code=result.returncode, truncated=truncated)

    def upload_files(self, files: list[tuple[str, bytes]]) -> list[FileUploadResponse]:
        responses = []
        for container_path, content in files:
            try:
                target = PurePosixPath(container_path)
                self.execute(f"mkdir -p -- {shlex.quote(str(target.parent))}")
                with tempfile.TemporaryDirectory(prefix="sys-obv-upload-") as temp_dir:
                    local_path = Path(temp_dir) / "upload"
                    local_path.write_bytes(content)
                    result = subprocess.run(
                        ["docker", "cp", str(local_path), f"{CONTAINER_NAME}:{container_path}"],
                        capture_output=True,
                        text=True,
                        timeout=60,
                        check=False,
                    )
                if result.returncode:
                    responses.append(
                        FileUploadResponse(
                            path=container_path,
                            error=result.stderr.strip() or "Docker file upload failed.",
                        )
                    )
                else:
                    responses.append(FileUploadResponse(path=container_path))
            except (OSError, subprocess.TimeoutExpired) as exc:
                responses.append(FileUploadResponse(path=container_path, error=str(exc)))
        return responses

    def download_files(self, paths: list[str]) -> list[FileDownloadResponse]:
        responses = []
        for container_path in paths:
            try:
                with tempfile.TemporaryDirectory(prefix="sys-obv-download-") as temp_dir:
                    local_path = Path(temp_dir) / "download"
                    result = subprocess.run(
                        ["docker", "cp", f"{CONTAINER_NAME}:{container_path}", str(local_path)],
                        capture_output=True,
                        text=True,
                        timeout=60,
                        check=False,
                    )
                    if result.returncode:
                        responses.append(
                            FileDownloadResponse(
                                path=container_path,
                                error=result.stderr.strip() or "Docker file download failed.",
                            )
                        )
                    elif not local_path.is_file():
                        responses.append(
                            FileDownloadResponse(path=container_path, error="Requested path is not a file.")
                        )
                    else:
                        responses.append(
                            FileDownloadResponse(path=container_path, content=local_path.read_bytes())
                        )
            except (OSError, subprocess.TimeoutExpired) as exc:
                responses.append(FileDownloadResponse(path=container_path, error=str(exc)))
        return responses
