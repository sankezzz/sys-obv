import subprocess


CONTAINER_NAME = "sys-obv-agent-sandbox"
IMAGE = "python:3.12-slim"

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


