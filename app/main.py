from __future__ import annotations

import io

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.cleaner import read_csv_with_fallback
from app.planner import generate_cleaning_plan
from app.profiler import profile_dataframe
from app.quality import score_dataframe_quality
from app.recipe import apply_recipe, build_recipe_document

app = FastAPI(title="Agentic CSV Cleaner", version="0.2.0")
app.mount("/static", StaticFiles(directory="app/static"), name="static")


class ApplyPlanRequest(BaseModel):
    csv: str = Field(..., description="Original source CSV text returned by /api/analyze")
    steps: list[dict] = Field(..., description="Reviewable cleaning plan steps")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse("app/static/index.html")


def _dataframe_to_csv(df: pd.DataFrame) -> str:
    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)
    return csv_buffer.getvalue()


def _preview(df: pd.DataFrame) -> list[dict]:
    return df.head(50).where(df.notna(), None).to_dict(orient="records")


async def _read_upload(file: UploadFile) -> tuple[pd.DataFrame, str, str]:
    filename = file.filename or ""
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a CSV file.")
    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded CSV is empty.")
    try:
        dataframe, encoding = read_csv_with_fallback(io.BytesIO(contents))
    except Exception as exc:  # pragma: no cover - parser errors vary
        raise HTTPException(status_code=400, detail=f"Could not parse CSV: {exc}") from exc
    source_csv = contents.decode(encoding, errors="replace")
    return dataframe, encoding, source_csv


@app.post("/api/analyze")
async def analyze_csv(file: UploadFile = File(...)) -> dict:
    dataframe, encoding, source_csv = await _read_upload(file)
    profile = profile_dataframe(dataframe)
    plan = generate_cleaning_plan(profile)
    return {
        "profile": {**profile, "input_encoding": encoding},
        "plan": plan,
        "quality": {"before": profile["quality_score"]},
        "source_csv": source_csv,
        "columns": list(dataframe.columns),
        "preview": _preview(dataframe),
    }


@app.post("/api/apply-plan")
async def apply_plan(request: ApplyPlanRequest) -> dict:
    try:
        dataframe = pd.read_csv(io.StringIO(request.csv))
        cleaned, report = apply_recipe(dataframe, request.steps)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not apply cleaning plan: {exc}") from exc

    recipe = build_recipe_document(request.steps, report)
    return {
        "columns": list(cleaned.columns),
        "preview": _preview(cleaned),
        "report": report,
        "quality": {
            "before": report["quality_before"],
            "after": report["quality_after"],
        },
        "csv": _dataframe_to_csv(cleaned),
        "recipe": recipe,
        "download_filename": "cleaned.csv",
        "recipe_filename": "recipe.json",
    }


@app.post("/api/clean")
async def clean_csv(file: UploadFile = File(...)) -> dict:
    """Backward-compatible one-shot endpoint using the generated plan."""
    dataframe, encoding, _source_csv = await _read_upload(file)
    profile = profile_dataframe(dataframe)
    plan = generate_cleaning_plan(profile)
    cleaned, report = apply_recipe(dataframe, plan["steps"])
    recipe = build_recipe_document(plan["steps"], report)
    return {
        "columns": list(cleaned.columns),
        "preview": _preview(cleaned),
        "report": {**report, "input_encoding": encoding, "preview_rows": min(len(cleaned), 50)},
        "csv": _dataframe_to_csv(cleaned),
        "recipe": recipe,
        "download_filename": "cleaned.csv",
        "recipe_filename": "recipe.json",
    }
