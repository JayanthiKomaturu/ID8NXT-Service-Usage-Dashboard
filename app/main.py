"""FastAPI routes and static dashboard hosting."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.data_service import DATA_PATH, filter_records, load_records, quality_report, summarize


app = FastAPI(title="Service Usage Analytics", version="1.0.0")
STATIC_PATH = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_PATH), name="static")


def get_records():
    """Load source records per request so source edits appear without a restart."""
    try:
        return load_records(DATA_PATH)
    except (OSError, ValueError) as error:
        raise HTTPException(status_code=500, detail=f"Could not load usage data: {error}") from error


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC_PATH / "index.html")


@app.get("/api/records")
def records(service: str | None = Query(default=None)):
    return {"records": filter_records(get_records(), service)}


@app.get("/api/services")
def services():
    records = get_records()
    names = sorted({r["source"]["service"] for r in records if isinstance(r["source"].get("service"), str)})
    return {"services": names}


@app.get("/api/summary")
def summary(service: str | None = Query(default=None)):
    return summarize(get_records(), service)


@app.get("/api/quality")
def quality():
    return quality_report(get_records())
