import shlex
from pathlib import PurePosixPath

from fastapi import APIRouter, HTTPException, Query

from app.sandbox.docker_backend import get_sandbox_backend

router = APIRouter(prefix="/api/workspace", tags=["workspace"])
WORKSPACE_ROOT = PurePosixPath("/workspace")
MAX_PREVIEW_BYTES = 256_000


@router.get("")
async def list_workspace() -> dict[str, list[dict[str, str | int]]]:
    command = (
        "find /workspace -mindepth 1 -maxdepth 5 "
        "-not -path '*/.git/*' -not -path '*/__pycache__/*' "
        "\\( -type d -o -type f \\) -printf '%y\\t%p\\t%s\\n' | sort"
    )
    result = get_sandbox_backend().execute(command, timeout=15)
    if result.exit_code != 0:
        raise HTTPException(status_code=502, detail="Could not list the sandbox workspace.")

    entries = []
    for line in result.output.splitlines():
        parts = line.split("\t", maxsplit=2)
        if len(parts) != 3:
            continue
        kind, path, size = parts
        entries.append(
            {
                "path": path,
                "name": PurePosixPath(path).name,
                "type": "directory" if kind == "d" else "file",
                "size": int(size) if size.isdigit() else 0,
            }
        )
    return {"entries": entries}


@router.get("/file")
async def read_workspace_file(
    path: str = Query(min_length=1, max_length=2048),
) -> dict[str, str | int]:
    requested = PurePosixPath(path)
    if (
        not requested.is_absolute()
        or ".." in requested.parts
        or not requested.is_relative_to(WORKSPACE_ROOT)
    ):
        raise HTTPException(status_code=400, detail="File path must be inside /workspace.")

    backend = get_sandbox_backend()
    resolved = backend.execute(f"realpath -e -- {shlex.quote(str(requested))}", timeout=10)
    if resolved.exit_code != 0:
        raise HTTPException(status_code=404, detail="File not found in the sandbox workspace.")

    canonical_path = PurePosixPath(resolved.output.strip())
    if not canonical_path.is_relative_to(WORKSPACE_ROOT):
        raise HTTPException(status_code=400, detail="File path must resolve inside /workspace.")

    is_file = backend.execute(f"test -f {shlex.quote(str(canonical_path))}", timeout=10)
    if is_file.exit_code != 0:
        raise HTTPException(status_code=400, detail="Path is not a regular file.")

    downloads = backend.download_files([str(canonical_path)])
    if not downloads or downloads[0].error or downloads[0].content is None:
        raise HTTPException(status_code=404, detail="Could not read the sandbox file.")

    content = downloads[0].content
    if len(content) > MAX_PREVIEW_BYTES:
        raise HTTPException(status_code=413, detail="File is too large to preview (256 KB limit).")
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=415, detail="Binary files cannot be previewed.") from exc

    return {"path": str(canonical_path), "content": text, "size": len(content)}
