"""HTTP API. Run with:  uvicorn app.main:app --reload   then open http://127.0.0.1:8000/docs"""
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel

from app import config, storage
from app.audit import AuditError, make_client, run_audit

app = FastAPI(title="SEO Audit API", version="1.0")


class AuditRequest(BaseModel):
    url: str
    max_pages: int = config.DEFAULT_MAX_PAGES

class ErrorResponse(BaseModel):
    error: str


# Tell /docs the real error format, otherwise it shows FastAPI's default 422 {"detail": [...]}.
AUDIT_ERRORS = {
    400: {"model": ErrorResponse, "description": "Invalid URL or max_pages"},
    422: {"model": ErrorResponse, "description": "No HTML page to audit, or robots.txt blocks it"},
    502: {"model": ErrorResponse, "description": "Site could not be reached"},
}


def get_client():
    """One HTTP client per request. Tests replace this with a fake website."""
    with make_client() as client:
        yield client


@app.exception_handler(AuditError)
def audit_error_handler(_request: Request, exc: AuditError):
    return JSONResponse(status_code=exc.status, content={"error": exc.message})


@app.exception_handler(RequestValidationError)
def validation_error_handler(_request: Request, exc: RequestValidationError):
    """FastAPI's default 422 body is hard to read; return one clear sentence instead."""
    first = exc.errors()[0]
    field = ".".join(str(part) for part in first["loc"] if part != "body") or "body"
    return JSONResponse(status_code=400, content={"error": f"{field}: {first['msg']}"})


@app.get("/", include_in_schema=False)
def index():
    return RedirectResponse("/docs")


@app.get("/health")
def health():
    return {"status": "ok", "llm_configured": bool(config.GROQ_API_KEY)}


@app.post("/audit", responses=AUDIT_ERRORS)
def audit(body: AuditRequest, client=Depends(get_client)):
    report = run_audit(body.url, client, max_pages=body.max_pages)
    report["id"] = storage.save_audit(report)
    return report


@app.get("/audits")
def audits(limit: int = 20):
    """Past audits, newest first (summary only)."""
    return storage.list_audits(limit=max(1, min(limit, 100)))


@app.get("/audits/{audit_id}")
def audit_by_id(audit_id: int):
    report = storage.get_audit(audit_id)
    if report is None:
        raise AuditError(f"No audit with id {audit_id}", status=404)
    return report
