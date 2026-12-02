import subprocess

from langchain_core.tools import tool

CONTAINER_NAME = "sys-obv-agent-sandbox"
IMAGE = "python:3.12-slim"
COMMAND_TIMEOUT_SECONDS = 30
DOCKER_EXEC_TIMEOUT_SECONDS = COMMAND_TIMEOUT_SECONDS + 10
OUTPUT_LIMIT = 20_000


def _docker(
    *args: str, timeout: int = 60, allow_nonzero: bool = False
) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(
            ["docker", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "Docker CLI was not found. Install Docker Desktop and ensure `docker` "
            "is on PATH."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Docker command timed out.") from exc

    if result.returncode != 0 and not allow_nonzero:
        message = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(message or f"Docker exited with {result.returncode}.")
    return result


def start_sandbox() -> None:
    """Create or restart the persistent, resource-limited agent container."""
    inspect = subprocess.run(
        ["docker", "inspect", "--format", "{{.State.Running}}", CONTAINER_NAME],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )

    if inspect.returncode == 0:
        if inspect.stdout.strip().lower() != "true":
            _docker("start", CONTAINER_NAME)
        return

    _docker(
        "run",
        "--detach",
        "--name",
        CONTAINER_NAME,
        "--network",
        "bridge",
        "--cpus",
        "2",
        "--memory",
        "2g",
        "--pids-limit",
        "256",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,size=512m",
        "--volume",
        "sys-obv-agent-workspace:/workspace",
        "--workdir",
        "/workspace",
        IMAGE,
        "sleep",
        "infinity",
        timeout=180,
    )


@tool
def run_command(command: str) -> str:
    """Run a shell command inside the isolated Linux Docker sandbox.

    The command can freely modify files under /workspace and install software
    inside the container. It cannot access the host project through a mount.
    Commands are terminated after 30 seconds.
    """
    result = _docker(
        "exec",
        CONTAINER_NAME,
        "timeout",
        "--signal=TERM",
        f"{COMMAND_TIMEOUT_SECONDS}s",
        "sh",
        "-lc",
        command,
        timeout=DOCKER_EXEC_TIMEOUT_SECONDS,
        allow_nonzero=True,
    )
    output = result.stdout + result.stderr
    if len(output) > OUTPUT_LIMIT:
        output = output[:OUTPUT_LIMIT] + "\n[output truncated]"
    if not output:
        output = "Command completed with no output."
    return f"Exit code: {result.returncode}\n{output}"
