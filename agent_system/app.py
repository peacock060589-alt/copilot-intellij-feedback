from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from .models import ApprovalRequest, ProcessRequest
from .orchestrator import ProcessOrchestrator
from .storage import Storage


storage = Storage(str(Path(__file__).parent.parent / "agent_system.db"))
orchestrator = ProcessOrchestrator(storage)

app = FastAPI(
    title="Enterprise Agent System",
    description="Structured multi-agent orchestration for enterprise processes",
    version="1.0.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}


@app.post("/processes", status_code=202)
def submit_process(request: ProcessRequest):
    process = orchestrator.submit(request)
    return process


@app.get("/processes")
def list_processes():
    return {"processes": orchestrator.list()}


@app.get("/processes/{process_id}")
def get_process(process_id: str):
    process = orchestrator.get(process_id)
    if process is None:
        raise HTTPException(status_code=404, detail="Process not found")
    return process


@app.post("/processes/{process_id}/approval")
def approve_process(process_id: str, request: ApprovalRequest):
    try:
        return orchestrator.approve(
            process_id,
            request.approver,
            request.approved,
            request.comment,
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="Process not found")
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))


@app.get("/audit")
def audit(process_id: str | None = None):
    return {"events": storage.list_audit_events(process_id)}


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard() -> str:
    return """<!doctype html>
<html lang="de">
<head><meta charset="utf-8"><title>Enterprise Agent System</title>
<style>body{font-family:system-ui;max-width:900px;margin:3rem auto;padding:0 1rem}
.card{border:1px solid #ddd;border-radius:10px;padding:1rem;margin:1rem 0}
code{background:#f4f4f4;padding:.2rem}</style></head>
<body><h1>Enterprise Agent System</h1>
<div class="card"><h2>API</h2><p>Dokumentation: <a href="/docs">/docs</a></p>
<p>Gesundheit: <code>GET /health</code></p>
<p>Prozess starten: <code>POST /processes</code></p>
<p>Audit lesen: <code>GET /audit</code></p></div></body></html>"""
