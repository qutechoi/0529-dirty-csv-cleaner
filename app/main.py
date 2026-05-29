from __future__ import annotations

import io

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.cleaner import clean_csv_dataframe, read_csv_with_fallback

app = FastAPI(title="dirty.csv Cleaner", version="0.1.0")
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse("app/static/index.html")


@app.post("/api/clean")
async def clean_csv(file: UploadFile = File(...)) -> dict:
    filename = file.filename or ""
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a CSV file.")

    try:
        contents = await file.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded CSV is empty.")
        dataframe, encoding = read_csv_with_fallback(io.BytesIO(contents))
        cleaned, report = clean_csv_dataframe(dataframe)
    except HTTPException:
        raise
    except Exception as exc:  # pragma: no cover - exact parser messages vary
        raise HTTPException(status_code=400, detail=f"Could not clean CSV: {exc}") from exc

    csv_buffer = io.StringIO()
    cleaned.to_csv(csv_buffer, index=False)

    preview = cleaned.head(50).where(cleaned.notna(), None).to_dict(orient="records")
    return {
        "columns": list(cleaned.columns),
        "preview": preview,
        "report": {**report, "input_encoding": encoding, "preview_rows": len(preview)},
        "csv": csv_buffer.getvalue(),
        "download_filename": "cleaned.csv",
    }
