"""LogSense AI web API (FastAPI).

Run from the project root:
    uvicorn api.main:app --reload
Then open http://127.0.0.1:8000/docs to try the endpoints in the browser.
"""

from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from pipeline.ask import ask
from pipeline.chunk_store import store_chunks
from pipeline.chunks import make_incident_chunks
from pipeline.graph import load_records, review_log
app = FastAPI(title="LogSense AI")
TIME = r"^\d{2}:\d{2}:\d{2}$"  # HH:MM:SS, for example 09:20:00


@app.get("/logs")
def read_logs(
    start: str = Query("00:00:00", pattern=TIME, description="From this time (UTC), included"),
    end: str = Query("24:00:00", pattern=TIME, description="Up to this time (UTC), not included"),
    level: Literal["INFO", "WARN", "ERROR"] | None = None,
    limit: int = Query(100, ge=1, le=1000, description="Return at most this many records"),
) -> dict:
    ##Read log records in a time window, optionally only one level (e.g. ERROR).
    records = load_records(start, end)
    if level:
        records = [r for r in records if r["level"] == level]
    return {"total": len(records), "logs": records[:limit]}


@app.get("/logs/{log_id}/review")
def review(log_id: int) -> dict:
    ##Analyze the logs around one record: similar past incidents + the LLM's root cause and fix.
    ##Slow: one LLM call, about 30 seconds on a laptop CPU.
    result = review_log(log_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No log with id {log_id}")
    return result


@app.get("/chunks")
def chunks() -> dict:
    ##Group all errors in the log file into incident chunks. Only shows them: nothing is stored.
    ##Fast: no LLM and no embedding calls.
    incident_chunks = make_incident_chunks(load_records("00:00:00", "24:00:00"))
    return {"total": len(incident_chunks), "chunks": incident_chunks}


@app.post("/chunks")
def save_chunks() -> dict:
    ##Make the incident chunks, embed them and store them in Qdrant (Ollama and Qdrant must be running).
    ##Safe to call again: the same chunk is updated, not duplicated.
    incident_chunks = make_incident_chunks(load_records("00:00:00", "24:00:00"))
    total = store_chunks(incident_chunks)
    return {"stored": len(incident_chunks), "total_in_db": total, "chunks": incident_chunks}


class Question(BaseModel):
    """The JSON body of POST /ask."""

    question: str = Field(min_length=1, max_length=500)


@app.post("/ask")
def ask_question(body: Question) -> dict:
    ##Answer a question about the saved logs (Ollama and Qdrant must be running).
    ##Slow: one LLM call, about 1-2 minutes on a laptop CPU.
    return ask(body.question)
