from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd

from app.cleaner import make_unique, normalize_column_name
from app.quality import score_dataframe_quality


def _trim_strings(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = df.copy()
    for column in cleaned.columns:
        if cleaned[column].dtype == "object" or pd.api.types.is_string_dtype(cleaned[column]):
            cleaned[column] = cleaned[column].map(
                lambda value: value.strip() if isinstance(value, str) else value
            )
            cleaned[column] = cleaned[column].replace("", pd.NA)
    return cleaned


def _convert_numeric_columns(df: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    converted = df.copy()
    target_columns = list(converted.columns) if columns is None else [c for c in columns if c in converted.columns]
    for column in target_columns:
        series = converted[column]
        if pd.api.types.is_numeric_dtype(series):
            continue
        numeric = pd.to_numeric(series, errors="coerce")
        non_empty = series.notna()
        if bool(non_empty.any()) and numeric[non_empty].notna().all():
            converted[column] = numeric
    return converted


def apply_recipe(df: pd.DataFrame, steps: list[dict]) -> tuple[pd.DataFrame, dict]:
    """Apply enabled deterministic cleaning recipe steps and return an audit report."""
    original = df.copy()
    cleaned = df.copy()
    quality_before = score_dataframe_quality(original)["score"]
    report: dict = {
        "original_rows": int(original.shape[0]),
        "original_columns": int(original.shape[1]),
        "renamed_columns": {},
        "empty_rows_removed": 0,
        "empty_columns_removed": 0,
        "duplicate_rows_removed": 0,
        "steps_applied": [],
        "quality_before": quality_before,
    }

    for step in steps:
        if step.get("enabled") is False:
            continue
        op = step["op"]
        if op == "normalize_column_names":
            old_columns = [str(column) for column in cleaned.columns]
            new_columns = make_unique([normalize_column_name(column) for column in cleaned.columns])
            cleaned.columns = new_columns
            report["renamed_columns"] = dict(zip(old_columns, new_columns, strict=False))
        elif op == "trim_strings":
            cleaned = _trim_strings(cleaned)
        elif op == "drop_empty_rows":
            before = len(cleaned)
            cleaned = cleaned.dropna(how="all")
            report["empty_rows_removed"] += int(before - len(cleaned))
        elif op == "drop_empty_columns":
            before = len(cleaned.columns)
            cleaned = cleaned.dropna(axis=1, how="all")
            report["empty_columns_removed"] += int(before - len(cleaned.columns))
        elif op == "drop_duplicates":
            before = len(cleaned)
            cleaned = cleaned.drop_duplicates()
            report["duplicate_rows_removed"] += int(before - len(cleaned))
        elif op == "convert_numeric_columns":
            requested = step.get("params", {}).get("columns")
            # Columns may have been renamed by an earlier step, so allow full-frame conversion.
            cleaned = _convert_numeric_columns(cleaned, requested if requested else None)
            cleaned = _convert_numeric_columns(cleaned)
        else:
            raise ValueError(f"Unsupported recipe operation: {op}")
        report["steps_applied"].append(op)

    cleaned = cleaned.reset_index(drop=True)
    report["cleaned_rows"] = int(cleaned.shape[0])
    report["cleaned_columns"] = int(cleaned.shape[1])
    report["quality_after"] = score_dataframe_quality(cleaned)["score"]
    return cleaned, report


def build_recipe_document(steps: list[dict], report: dict) -> dict:
    return {
        "kind": "cleaning_recipe",
        "version": 1,
        "created_at": datetime.now(UTC).isoformat(),
        "steps": steps,
        "report": report,
    }
