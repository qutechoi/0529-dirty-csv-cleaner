from __future__ import annotations

from datetime import UTC, datetime


def generate_cleaning_plan(profile: dict) -> dict:
    """Generate a reviewable deterministic cleaning plan from a dataset profile."""
    steps: list[dict] = []

    if "normalize_column_names" in profile["issues"]:
        steps.append(
            {
                "id": "normalize-column-names",
                "op": "normalize_column_names",
                "title": "Normalize column names",
                "reason": "Column names contain spaces, mixed case, special characters, or duplicates.",
                "params": {"columns": profile["renamed_columns"]},
                "enabled": True,
            }
        )
    if "trim_strings" in profile["issues"]:
        steps.append(
            {
                "id": "trim-strings",
                "op": "trim_strings",
                "title": "Trim string cells",
                "reason": f"Found {profile['whitespace_cell_count']} cells with leading or trailing whitespace.",
                "params": {},
                "enabled": True,
            }
        )
    if "drop_empty_rows" in profile["issues"]:
        steps.append(
            {
                "id": "drop-empty-rows",
                "op": "drop_empty_rows",
                "title": "Drop empty rows",
                "reason": f"Found {profile['empty_row_count']} fully empty rows.",
                "params": {},
                "enabled": True,
            }
        )
    if "drop_empty_columns" in profile["issues"]:
        empty_columns = [
            name for name, column in profile["columns"].items() if column["is_empty"]
        ]
        steps.append(
            {
                "id": "drop-empty-columns",
                "op": "drop_empty_columns",
                "title": "Drop empty columns",
                "reason": f"Found {profile['empty_column_count']} fully empty columns.",
                "params": {"columns": empty_columns},
                "enabled": True,
            }
        )
    if "drop_duplicates" in profile["issues"]:
        steps.append(
            {
                "id": "drop-duplicates",
                "op": "drop_duplicates",
                "title": "Remove duplicate rows",
                "reason": f"Found {profile['duplicate_row_count']} fully duplicated rows.",
                "params": {},
                "enabled": True,
            }
        )
    if "convert_numeric_columns" in profile["issues"]:
        numeric_columns = [
            name
            for name, column in profile["columns"].items()
            if column["suggested_type"] == "number"
        ]
        steps.append(
            {
                "id": "convert-numeric-columns",
                "op": "convert_numeric_columns",
                "title": "Convert numeric-looking columns",
                "reason": "Some columns contain only numeric-looking values after trimming.",
                "params": {"columns": numeric_columns},
                "enabled": True,
            }
        )

    issue_count = len(steps)
    return {
        "kind": "cleaning_plan",
        "version": 1,
        "created_at": datetime.now(UTC).isoformat(),
        "summary": f"Agent found {issue_count} recommended cleaning steps for this CSV.",
        "steps": steps,
    }
