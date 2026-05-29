from __future__ import annotations

import io
import re
from typing import BinaryIO

import pandas as pd


ENCODINGS_TO_TRY = ("utf-8-sig", "utf-8", "cp949", "euc-kr", "latin1")


def normalize_column_name(column: object) -> str:
    """Convert a raw CSV column label into a predictable snake_case name."""
    name = str(column).strip().lower()
    name = re.sub(r"[\s\-]+", "_", name)
    name = re.sub(r"[^0-9a-zA-Z_가-힣]+", "_", name)
    name = re.sub(r"_+", "_", name).strip("_")
    return name or "column"


def make_unique(names: list[str]) -> list[str]:
    """Append _2, _3, ... to duplicate names while preserving order."""
    seen: dict[str, int] = {}
    unique: list[str] = []
    for name in names:
        count = seen.get(name, 0) + 1
        seen[name] = count
        unique.append(name if count == 1 else f"{name}_{count}")
    return unique


def read_csv_with_fallback(file_obj: BinaryIO) -> tuple[pd.DataFrame, str]:
    """Read CSV bytes with common Korean/UTF encodings."""
    raw = file_obj.read()
    last_error: Exception | None = None
    for encoding in ENCODINGS_TO_TRY:
        try:
            return pd.read_csv(io.BytesIO(raw), encoding=encoding), encoding
        except UnicodeDecodeError as exc:
            last_error = exc
    raise ValueError("Unable to decode CSV with supported encodings") from last_error


def _trim_strings_and_empty_to_na(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = df.copy()
    for column in cleaned.columns:
        if cleaned[column].dtype == "object" or pd.api.types.is_string_dtype(cleaned[column]):
            cleaned[column] = cleaned[column].map(
                lambda value: value.strip() if isinstance(value, str) else value
            )
            cleaned[column] = cleaned[column].replace("", pd.NA)
    return cleaned


def _convert_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    converted = df.copy()
    for column in converted.columns:
        series = converted[column]
        if pd.api.types.is_numeric_dtype(series):
            continue
        numeric = pd.to_numeric(series, errors="coerce")
        non_empty = series.notna()
        if bool(non_empty.any()) and numeric[non_empty].notna().all():
            converted[column] = numeric
    return converted


def clean_csv_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Clean a dirty CSV dataframe and return a machine-readable report."""
    original_rows, original_columns = df.shape
    raw_columns = [str(column) for column in df.columns]
    normalized_columns = make_unique([normalize_column_name(column) for column in df.columns])
    renamed_columns = dict(zip(raw_columns, normalized_columns, strict=False))

    cleaned = df.copy()
    cleaned.columns = normalized_columns
    cleaned = _trim_strings_and_empty_to_na(cleaned)

    before_drop_empty_rows = len(cleaned)
    cleaned = cleaned.dropna(how="all")
    empty_rows_removed = before_drop_empty_rows - len(cleaned)

    before_drop_empty_columns = len(cleaned.columns)
    cleaned = cleaned.dropna(axis=1, how="all")
    empty_columns_removed = before_drop_empty_columns - len(cleaned.columns)

    before_drop_duplicates = len(cleaned)
    cleaned = cleaned.drop_duplicates()
    duplicate_rows_removed = before_drop_duplicates - len(cleaned)

    cleaned = _convert_numeric_columns(cleaned)
    cleaned = cleaned.reset_index(drop=True)

    report = {
        "original_rows": int(original_rows),
        "original_columns": int(original_columns),
        "cleaned_rows": int(cleaned.shape[0]),
        "cleaned_columns": int(cleaned.shape[1]),
        "empty_rows_removed": int(empty_rows_removed),
        "empty_columns_removed": int(empty_columns_removed),
        "duplicate_rows_removed": int(duplicate_rows_removed),
        "renamed_columns": renamed_columns,
    }
    return cleaned, report
