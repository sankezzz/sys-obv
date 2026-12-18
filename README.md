# Sys-Obv

A local FastAPI backend for experimenting with a Deep Agent. It uses Gemini and
provides command execution through a persistent Docker sandbox.

## Setup

Set `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in the project `.env` file. The `.env`
file is ignored by Git.

Install dependencies and start the API:

```bash
uv sync
uv run uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/> for the terminal-style console, or
<http://127.0.0.1:8000/docs> for the API. The console sends goals to
`POST /chat/stream`, displays live tool activity, and lets you browse and preview
text files in `/workspace`. The workspace API is `GET /api/workspace` and
`GET /api/workspace/file?path=/workspace/example.py`; file previews are limited
to 256 KB. The health endpoint is `GET /health`.

Example using curl:

```bash
curl -N http://127.0.0.1:8000/chat/stream \\
  -H "Content-Type: application/json" \\
  -d '{"message":"Create a hello.py file and run it"}'
```

## Docker sandbox

Docker Desktop must be running, and the `docker` CLI must be available on `PATH`.
At startup, the API creates or starts `sys-obv-agent-sandbox` from
`python:3.12-slim`. Deep Agents' filesystem tools and shell execution use the
same Docker-backed backend, so files created with `write_file` are visible to
`execute` and vice versa. The container has internet access and a persistent
named volume mounted at `/workspace`; it does not mount the host project or
Docker socket. CPU, memory, process count, Linux capabilities, and command
duration are limited. Commands can still modify or delete anything inside the
sandbox and can access network services, so run the API locally and do not
expose it to untrusted users. Containers share the host kernel; Docker is not a
VM boundary.
