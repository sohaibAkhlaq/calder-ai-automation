from __future__ import annotations

import csv
import io
import os
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field

from .classifier import classifier
from .database import (
    analytics_summary,
    create_ticket,
    delete_ticket,
    get_ticket,
    init_db,
    list_tickets,
    mark_response_submitted,
    update_ticket_status,
)
from .logger import logger
from .mock_responses import build_response, simulate_email_send


BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


class ClassifyRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=5000)


class SubmitTicketRequest(ClassifyRequest):
    customer_email: EmailStr = "customer@example.com"


class TicketStatusRequest(BaseModel):
    status: str = Field(..., min_length=2, max_length=40)


app = FastAPI(
    title="Calder AI Workflow Automation System",
    description="AI-powered customer support ticket classification and auto-response workflow.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("CALDER_RATE_LIMIT_WINDOW", "60"))
RATE_LIMIT_MAX_REQUESTS = int(os.getenv("CALDER_RATE_LIMIT_MAX", "1000"))
request_log: dict[str, deque[float]] = defaultdict(deque)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if os.getenv("CALDER_DISABLE_RATE_LIMIT", "").lower() in {"1", "true", "yes"}:
        return await call_next(request)

    if request.url.path.startswith(("/assets", "/style.css", "/script.js")):
        return await call_next(request)

    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    events = request_log[client_ip]
    while events and now - events[0] > RATE_LIMIT_WINDOW_SECONDS:
        events.popleft()
    if len(events) >= RATE_LIMIT_MAX_REQUESTS:
        return JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded. Please try again soon."},
        )
    events.append(now)
    return await call_next(request)


@app.on_event("startup")
async def startup_event() -> None:
    init_db()
    logger.info("Calder automation API started.")


@app.get("/health")
async def health() -> dict[str, Any]:
    summary = analytics_summary()
    return {
        "status": "ok",
        "service": "calder-ai-automation",
        "version": app.version,
        "total_tickets": summary["total_tickets"],
        "timestamp": int(time.time()),
    }


def classification_payload(text: str, ticket_id: str = "TKT-PREVIEW") -> dict[str, Any]:
    started = time.perf_counter()
    result = classifier.classify(text)
    payload = {
        "category": result.category,
        "confidence": result.confidence,
        "sentiment": result.sentiment,
        "urgency": result.urgency,
        "tags": result.tags,
        "scores": result.scores,
    }
    payload["suggested_response"] = build_response(result.category, ticket_id, result.tags)
    payload["processing_time_ms"] = int((time.perf_counter() - started) * 1000)
    return payload


@app.post("/classify")
async def classify_ticket(request: ClassifyRequest) -> dict[str, Any]:
    try:
        return classification_payload(request.text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Classification failed.")
        raise HTTPException(status_code=500, detail="Classification failed.") from exc


@app.post("/submit-ticket")
async def submit_ticket(request: SubmitTicketRequest) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        result = classifier.classify(request.text)
        provisional = {
            "category": result.category,
            "confidence": result.confidence,
            "sentiment": result.sentiment,
            "urgency": result.urgency,
            "tags": result.tags,
            "scores": result.scores,
        }
        response_time_ms = int((time.perf_counter() - started) * 1000)
        ticket = create_ticket(
            text=request.text,
            customer_email=str(request.customer_email),
            classification=provisional,
            response_text="",
            response_time_ms=response_time_ms,
        )
        response_text = build_response(result.category, ticket["ticket_id"], result.tags)

        # Replace the placeholder response with a ticket-aware response.
        from .database import get_connection

        with get_connection() as conn:
            conn.execute(
                "UPDATE responses SET response_text = ? WHERE ticket_id = ?",
                (response_text, ticket["ticket_id"]),
            )
        ticket["suggested_response"] = response_text
        simulate_email_send(str(request.customer_email), ticket["ticket_id"], response_text)
        return {"ticket_id": ticket["ticket_id"], "classification": ticket["classification"], **ticket}
    except Exception as exc:
        logger.exception("Ticket submission failed.")
        raise HTTPException(status_code=500, detail="Ticket submission failed.") from exc


@app.post("/bulk-process")
async def bulk_process(file: UploadFile = File(...)) -> dict[str, Any]:
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a CSV file.")

    content = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file is empty.")

    text_field = "text" if "text" in reader.fieldnames else "message"
    if text_field not in reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV must include a text or message column.")

    results = []
    for row in reader:
        text = (row.get(text_field) or "").strip()
        if not text:
            continue
        email = row.get("customer_email") or row.get("email") or "bulk.customer@example.com"
        submitted = await submit_ticket(SubmitTicketRequest(text=text, customer_email=email))
        results.append(submitted)

    return {"processed": len(results), "results": results}


@app.get("/analytics")
async def analytics() -> dict[str, Any]:
    return analytics_summary()


@app.get("/history")
async def history(
    page: int = 1,
    page_size: int = 10,
    category: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    return list_tickets(page=page, page_size=page_size, category=category, search=search)


@app.get("/tickets/{ticket_id}")
async def read_ticket(ticket_id: str) -> dict[str, Any]:
    try:
        return get_ticket(ticket_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.patch("/tickets/{ticket_id}/status")
async def update_status(ticket_id: str, request: TicketStatusRequest) -> dict[str, Any]:
    allowed = {"auto-responded", "open", "resolved", "escalated", "deleted"}
    status = request.status.lower().strip()
    if status not in allowed:
        raise HTTPException(status_code=400, detail=f"Status must be one of: {', '.join(sorted(allowed))}")
    try:
        return update_ticket_status(ticket_id, status)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.delete("/tickets/{ticket_id}")
async def remove_ticket(ticket_id: str) -> dict[str, str]:
    try:
        delete_ticket(ticket_id)
        return {"status": "deleted", "ticket_id": ticket_id}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/responses/{ticket_id}/submit")
async def submit_response(ticket_id: str) -> dict[str, str]:
    mark_response_submitted(ticket_id)
    logger.info("Response marked as submitted for %s", ticket_id)
    return {"status": "submitted", "ticket_id": ticket_id}


@app.get("/export-report")
async def export_report():
    summary = analytics_summary()
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer, pagesize=letter)
        width, height = letter
        pdf.setTitle("Calder AI Automation Analytics Report")
        pdf.setFont("Helvetica-Bold", 18)
        pdf.drawString(48, height - 56, "Calder AI Automation Analytics Report")
        pdf.setFont("Helvetica", 11)
        y = height - 92
        lines = [
            f"Total tickets: {summary['total_tickets']}",
            f"Average confidence: {summary['avg_confidence']}",
            f"Average response time: {summary['avg_response_time_ms']} ms",
            "",
            "Category distribution:",
            *[f"- {k}: {v}" for k, v in summary["category_counts"].items()],
            "",
            "Top keywords:",
            ", ".join(item["text"] for item in summary["top_keywords"][:12]) or "No keywords yet.",
        ]
        for line in lines:
            pdf.drawString(48, y, line)
            y -= 18
        pdf.showPage()
        pdf.save()
        buffer.seek(0)
        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=calder-analytics-report.pdf"},
        )
    except Exception as exc:
        logger.warning("PDF export unavailable, returning text report: %s", exc)
        text = io.StringIO()
        text.write("Calder AI Automation Analytics Report\n")
        text.write(f"Total tickets: {summary['total_tickets']}\n")
        text.write(f"Average confidence: {summary['avg_confidence']}\n")
        text.write(f"Categories: {summary['category_counts']}\n")
        text.seek(0)
        return StreamingResponse(
            iter([text.getvalue()]),
            media_type="text/plain",
            headers={"Content-Disposition": "attachment; filename=calder-analytics-report.txt"},
        )


app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")


@app.get("/style.css")
async def styles():
    return FileResponse(FRONTEND_DIR / "style.css")


@app.get("/script.js")
async def script():
    return FileResponse(FRONTEND_DIR / "script.js")


@app.get("/")
async def index():
    return FileResponse(FRONTEND_DIR / "index.html")
