import html
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

app = FastAPI(title="API de teste de comunicação")

MAX_BODY_SIZE = 1_048_576
latest_payload: Any = None
latest_received_at: str | None = None


@app.get("/", response_class=HTMLResponse)
async def homepage() -> str:
    if latest_received_at is None:
        content = "<p>Nenhum JSON recebido ainda. Envie um POST para <code>/api/receive</code>.</p>"
    else:
        formatted_payload = html.escape(
            json.dumps(latest_payload, ensure_ascii=False, indent=2)
        )
        content = (
            f"<p>Último JSON recebido em <time>{latest_received_at}</time>:</p>"
            f"<pre>{formatted_payload}</pre>"
        )

    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>API de teste de comunicação</title>
  <style>
    body {{ font: 16px system-ui, sans-serif; margin: 2rem auto; max-width: 800px; padding: 0 1rem; }}
    pre {{ background: #f3f4f6; border-radius: 6px; overflow-x: auto; padding: 1rem; }}
  </style>
</head>
<body>
  <h1>Comunicação com a API</h1>
  {content}
</body>
</html>"""


@app.post("/api/receive")
async def receive_json(request: Request) -> JSONResponse:
    global latest_payload, latest_received_at

    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY_SIZE:
            raise HTTPException(status_code=413, detail="O JSON deve ter no máximo 1 MiB.")
        body.extend(chunk)

    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="O corpo da requisição deve ser um JSON válido.")

    latest_payload = payload
    latest_received_at = datetime.now(timezone.utc).isoformat()
    return JSONResponse(
        {
            "status": "received",
            "received_at": latest_received_at,
        }
    )
