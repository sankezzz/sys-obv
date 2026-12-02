# Sys-Obv

A local FastAPI backend for experimenting with a Deep Agent. The initial version
uses Gemini 4 Hydrogen and does not grant the agent shell or Docker access.

## Setup

Set `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in the project `.env` file. The `.env`
file is ignored by Git.

Install dependencies and start the API:

```bash
uv sync
uv run uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/docs> to try `POST /chat`. The health endpoint is
`GET /health`.
