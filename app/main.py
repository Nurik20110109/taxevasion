from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Dict, Tuple
from uuid import uuid4

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .parse_csv import normalize_schema, parse_csv, sniff_headers
from .risk import compute_flags, summarize


app = FastAPI(title="Tax Self-Audit (KZ) — consent-based")
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

# Simple in-memory cache for uploaded files (demo). In production, replace with DB/object storage.
_UPLOAD_CACHE: Dict[str, Tuple[bytes, str]] = {}  # token -> (bytes, filename)
_UPLOAD_CACHE_MAX = 25


def _cache_put(token: str, content: bytes, filename: str) -> None:
    if len(_UPLOAD_CACHE) >= _UPLOAD_CACHE_MAX:
        # Drop an arbitrary old item (demo simplicity)
        _UPLOAD_CACHE.pop(next(iter(_UPLOAD_CACHE.keys())))
    _UPLOAD_CACHE[token] = (content, filename)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "time": datetime.utcnow().isoformat() + "Z"}


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
        },
    )


@app.post("/upload", response_class=HTMLResponse)
async def upload(
    request: Request,
    file: UploadFile = File(...),
    encoding: str = Form("utf-8"),
):
    content = await file.read()
    token = uuid4().hex
    _cache_put(token, content, file.filename or "transactions.csv")

    headers = sniff_headers(content, encoding=encoding)
    if not headers:
        return templates.TemplateResponse(
            "index.html",
            {
                "request": request,
                "error": "CSV тақырыптарын (header) оқу мүмкін болмады. Файлды/кодтауды тексеріңіз.",
            },
        )

    return templates.TemplateResponse(
        "map_columns.html",
        {
            "request": request,
            "token": token,
            "filename": file.filename or "transactions.csv",
            "headers": headers,
            "encoding": encoding,
        },
    )


@app.post("/analyze/{token}", response_class=HTMLResponse)
async def analyze(
    token: str,
    request: Request,
    encoding: str = Form("utf-8"),
    delimiter: str = Form(","),
    date_col: str = Form(...),
    description_col: str = Form(...),
    amount_col: str = Form(""),
    inflow_col: str = Form(""),
    outflow_col: str = Form(""),
    date_format: str = Form("auto"),
):
    cached = _UPLOAD_CACHE.get(token)
    if not cached:
        return RedirectResponse("/", status_code=303)

    content, filename = cached

    schema = normalize_schema(
        {
            "date_col": date_col,
            "description_col": description_col,
            "amount_col": amount_col,
            "inflow_col": inflow_col,
            "outflow_col": outflow_col,
            "date_format": date_format,
        }
    )

    txns, warnings = parse_csv(content, schema=schema, encoding=encoding, delimiter=delimiter)
    s = summarize(txns)
    flags = compute_flags(txns)

    return templates.TemplateResponse(
        "results.html",
        {
            "request": request,
            "filename": filename,
            "summary": s,
            "flags": [asdict(f) for f in flags],
            "warnings": warnings[:50],
            "txn_count": len(txns),
        },
    )

