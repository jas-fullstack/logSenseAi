"""LogSense AI web API (FastAPI).

Run from the project root:
    uvicorn api.main:app --reload
Then open http://127.0.0.1:8000/docs to try the endpoints in the browser.
"""

from typing import Literal
from fastapi import FastAPI, HTTPException, Query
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
