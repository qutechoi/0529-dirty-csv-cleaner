from __future__ import annotations

import pandas as pd


def _empty_as_na(df: pd.DataFrame) -> pd.DataFrame:
    return df.replace(r"^\s*$", pd.NA, regex=True)


def _bad_column_name_count(df: pd.DataFrame) -> int:
    from app.cleaner import normalize_column_name

    return sum(1 for column in df.columns if str(column) != normalize_column_name(column))


def _numeric_inconsistency_count(df: pd.DataFrame) -> int:
    count = 0
    for column in df.columns:
        series = df[column]
        if pd.api.types.is_numeric_dtype(series):
            continue
        non_empty = series.dropna()
        non_empty = non_empty[~non_empty.map(lambda value: isinstance(value, str) and value.strip() == "")]
        if non_empty.empty:
            continue
        numeric = pd.to_numeric(
            non_empty.map(lambda value: value.strip() if isinstance(value, str) else value),
            errors="coerce",
        )
        if numeric.notna().all():
            count += 1
    return count


def score_dataframe_quality(df: pd.DataFrame) -> dict:
    """Return a simple deterministic data quality score from 0 to 100."""
    if df.empty and len(df.columns) == 0:
        return {"score": 100, "factors": {}}

    normalized = _empty_as_na(df)
    row_count = max(len(df), 1)
    cell_count = max(int(df.shape[0] * df.shape[1]), 1)

    empty_rows = int(normalized.isna().all(axis=1).sum())
    empty_columns = int(normalized.isna().all(axis=0).sum())
    duplicate_rows = int(normalized.dropna(how="all").duplicated().sum())
    missing_cells = int(normalized.isna().sum().sum())
    whitespace_cells = 0
    for column in df.columns:
        whitespace_cells += int(
            df[column]
            .map(lambda value: isinstance(value, str) and value != value.strip())
            .sum()
        )
    bad_column_names = _bad_column_name_count(df)
    numeric_inconsistencies = _numeric_inconsistency_count(df)

    penalties = {
        "empty_rows": min(20.0, empty_rows / row_count * 20),
        "empty_columns": min(20.0, empty_columns / max(len(df.columns), 1) * 20),
        "duplicate_rows": min(20.0, duplicate_rows / row_count * 20),
        "missing_cells": min(20.0, missing_cells / cell_count * 20),
        "whitespace_cells": min(10.0, whitespace_cells / cell_count * 10),
        "bad_column_names": min(10.0, bad_column_names / max(len(df.columns), 1) * 10),
        "numeric_inconsistencies": min(10.0, numeric_inconsistencies / max(len(df.columns), 1) * 10),
    }
    score = max(0, round(100 - sum(penalties.values())))
    return {
        "score": int(score),
        "factors": {
            "empty_rows": empty_rows,
            "empty_columns": empty_columns,
            "duplicate_rows": duplicate_rows,
            "missing_cells": missing_cells,
            "whitespace_cells": whitespace_cells,
            "bad_column_names": bad_column_names,
            "numeric_inconsistencies": numeric_inconsistencies,
            "penalties": {key: round(value, 2) for key, value in penalties.items()},
        },
    }
