from datetime import datetime
import time
import uuid
from typing import Any, Dict, List, Optional
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import db
from .schemas import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    Choice,
    ChoiceMessage,
    Config,
    ConfigCreate,
    Usage,
)


app = FastAPI(title="StackAI → OpenAI Proxy")

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

def _format_datetime(ts: int) -> str:
    try:
        return datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return str(ts)

templates.env.filters["datetime"] = _format_datetime

static_dir = str(BASE_DIR / "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.on_event("startup")
def on_startup() -> None:
    db.init_db()


def require_proxy_key(request: Request) -> Dict[str, Any]:
    auth_header = request.headers.get("authorization") or request.headers.get("Authorization")
    if not auth_header or not auth_header.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Authorization: Bearer <proxy_api_key>")
    token = auth_header.split(" ", 1)[1].strip()
    conf = db.get_config_by_proxy_key(token)
    if not conf:
        raise HTTPException(status_code=401, detail="Invalid proxy API key")
    return conf


# Web UI
@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    configs = db.list_configs()
    return templates.TemplateResponse("index.html", {"request": request, "configs": configs})


@app.get("/configs/new", response_class=HTMLResponse)
def new_config_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("new.html", {"request": request})


@app.post("/configs")
def create_config(
    name: Optional[str] = Form(default=None),
    api_url: str = Form(...),
    api_key: str = Form(...),
):
    try:
        payload = ConfigCreate(name=name, api_url=api_url, api_key=api_key)
    except Exception as exc:  # pydantic validation error
        raise HTTPException(status_code=422, detail=str(exc))
    conf = db.create_config(api_url=payload.api_url, api_key=payload.api_key, name=payload.name)
    return RedirectResponse(url=f"/configs/{conf['id']}", status_code=303)


@app.get("/configs/{config_id}", response_class=HTMLResponse)
def config_detail(request: Request, config_id: str) -> HTMLResponse:
    conf = db.get_config_by_id(config_id)
    if not conf:
        raise HTTPException(status_code=404, detail="Config not found")
    return templates.TemplateResponse("detail.html", {"request": request, "conf": conf})


@app.post("/configs/{config_id}/delete")
def config_delete(config_id: str):
    conf = db.get_config_by_id(config_id)
    if not conf:
        raise HTTPException(status_code=404, detail="Config not found")
    db.delete_config(config_id)
    return RedirectResponse(url="/", status_code=303)


# OpenAI-compatible endpoints
@app.get("/v1/models")
def list_models(request: Request, conf: Dict[str, Any] = Depends(require_proxy_key)):
    model = {"id": conf["model_id"], "object": "model", "created": conf["created_at"], "owned_by": "stack-ai"}
    return {"object": "list", "data": [model]}


@app.post("/v1/chat/completions")
async def chat_completions(
    request: Request,
    body: ChatCompletionRequest,
    conf: Dict[str, Any] = Depends(require_proxy_key),
):
    if body.model != conf["model_id"]:
        raise HTTPException(status_code=400, detail="Unknown model for this key")

    # Extract last user message; map to in-0
    user_msg: Optional[str] = None
    for msg in reversed(body.messages):
        if msg.role == "user":
            user_msg = msg.content
            break
    if user_msg is None:
        raise HTTPException(status_code=400, detail="At least one user message is required")

    stack_payload = {"user_id": body.user or "", "in-0": user_msg}
    headers = {"Authorization": f"Bearer {conf['api_key']}", "Content-Type": "application/json"}

    async with httpx.AsyncClient(timeout=60) as client:
        try:
            resp = await client.post(conf["api_url"], headers=headers, json=stack_payload)
        except httpx.RequestError as exc:
            raise HTTPException(status_code=502, detail=f"Upstream error: {exc}")

    if resp.status_code >= 400:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    data = resp.json()
    content = data.get("out-0")
    if content is None:
        raise HTTPException(status_code=502, detail="Upstream response missing 'out-0'")

    completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
    created = int(time.time())
    response = ChatCompletionResponse(
        id=completion_id,
        created=created,
        model=conf["model_id"],
        choices=[
            Choice(index=0, message=ChoiceMessage(role="assistant", content=str(content)))
        ],
        usage=Usage(),
    )
    return JSONResponse(content=response.model_dump())
