from __future__ import annotations

import re

import pandas as pd

from app.cleaner import make_unique, normalize_column_name
from app.quality import score_dataframe_quality


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _is_empty_string(value: object) -> bool:
    return isinstance(value, str) and value.strip() == ""


def _suggest_type(series: pd.Series) -> str:
    non_empty = series.dropna()
    non_empty = non_empty[~non_empty.map(_is_empty_string)]
    if non_empty.empty:
        return "empty"

    as_string = non_empty.map(lambda value: value.strip() if isinstance(value, str) else value)
    numeric = pd.to_numeric(as_string, errors="coerce")
    if numeric.notna().all():
        return "number"

    sample = as_string.astype(str).head(50)
    if len(sample) > 0 and sample.map(lambda value: bool(EMAIL_RE.match(value))).mean() >= 0.8:
        return "email"

    unique_ratio = as_string.nunique(dropna=True) / max(len(as_string), 1)
    if unique_ratio <= 0.2:
        return "category"
    return "text"


def profile_dataframe(df: pd.DataFrame) -> dict:
    """Produce a deterministic dataset profile for agentic cleaning decisions."""
    normalized_columns = make_unique([normalize_column_name(column) for column in df.columns])
    renamed_columns = {
        str(raw): normalized
        for raw, normalized in zip(df.columns, normalized_columns, strict=False)
        if str(raw) != normalized
    }

    whitespace_cell_count = 0
    empty_string_count = 0
    column_profiles: dict[str, dict] = {}
    for column in df.columns:
        series = df[column]
        string_values = series[series.map(lambda value: isinstance(value, str))]
        whitespace_count = int(
            string_values.map(lambda value: value != value.strip()).sum()
        )
        empty_count = int(string_values.map(lambda value: value.strip() == "").sum())
        whitespace_cell_count += whitespace_count
        empty_string_count += empty_count
        missing_count = int(series.isna().sum() + empty_count)
        column_profiles[str(column)] = {
            "missing_count": missing_count,
            "missing_percent": round(missing_count / max(len(df), 1) * 100, 2),
            "unique_count": int(series.nunique(dropna=True)),
            "whitespace_cell_count": whitespace_count,
            "suggested_type": _suggest_type(series),
            "normalized_name": normalized_columns[list(df.columns).index(column)],
            "is_empty": bool(missing_count == len(df)),
        }

    df_with_empty_as_na = df.replace(r"^\s*$", pd.NA, regex=True)
    duplicate_row_count = int(df_with_empty_as_na.dropna(how="all").duplicated().sum())
    empty_row_count = int(df_with_empty_as_na.isna().all(axis=1).sum())
    empty_column_count = int(df_with_empty_as_na.isna().all(axis=0).sum())

    issues: list[str] = []
    if renamed_columns:
        issues.append("normalize_column_names")
    if whitespace_cell_count:
        issues.append("trim_strings")
    if empty_row_count:
        issues.append("drop_empty_rows")
    if empty_column_count:
        issues.append("drop_empty_columns")
    if duplicate_row_count:
        issues.append("drop_duplicates")
    if any(profile["suggested_type"] == "number" for profile in column_profiles.values()):
        issues.append("convert_numeric_columns")

    quality = score_dataframe_quality(df)
    return {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "duplicate_row_count": duplicate_row_count,
        "empty_row_count": empty_row_count,
        "empty_column_count": empty_column_count,
        "whitespace_cell_count": int(whitespace_cell_count),
        "empty_string_count": int(empty_string_count),
        "renamed_columns": renamed_columns,
        "columns": column_profiles,
        "issues": issues,
        "quality_score": quality["score"],
        "quality_factors": quality["factors"],
    }
