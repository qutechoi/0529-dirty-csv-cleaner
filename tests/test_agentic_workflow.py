import io

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.planner import generate_cleaning_plan
from app.profiler import profile_dataframe
from app.quality import score_dataframe_quality
from app.recipe import apply_recipe


def dirty_dataframe() -> pd.DataFrame:
    return pd.DataFrame(
        {
            " Name ": [" Alice ", "Bob", "Bob", None],
            "E-mail Address": [" ALICE@EXAMPLE.COM ", "bob@example.com", "bob@example.com", None],
            "AGE": [" 30 ", "41", "41", None],
            " Empty Column ": [None, None, None, None],
        }
    )


def test_profile_dataframe_detects_cleaning_opportunities():
    profile = profile_dataframe(dirty_dataframe())

    assert profile["row_count"] == 4
    assert profile["column_count"] == 4
    assert profile["duplicate_row_count"] == 1
    assert profile["empty_row_count"] == 1
    assert profile["empty_column_count"] == 1
    assert profile["whitespace_cell_count"] == 3
    assert profile["quality_score"] < 100
    assert profile["columns"]["AGE"]["suggested_type"] == "number"
    assert "normalize_column_names" in profile["issues"]


def test_generate_cleaning_plan_is_reviewable_and_reasoned():
    profile = profile_dataframe(dirty_dataframe())

    plan = generate_cleaning_plan(profile)

    step_ops = [step["op"] for step in plan["steps"]]
    assert step_ops == [
        "normalize_column_names",
        "trim_strings",
        "drop_empty_rows",
        "drop_empty_columns",
        "drop_duplicates",
        "convert_numeric_columns",
    ]
    assert all(step["reason"] for step in plan["steps"])
    assert plan["steps"][0]["params"]["columns"][" Name "] == "name"
    assert plan["summary"].startswith("Agent found")


def test_apply_recipe_executes_selected_steps_and_records_audit_trail():
    profile = profile_dataframe(dirty_dataframe())
    plan = generate_cleaning_plan(profile)

    cleaned, report = apply_recipe(dirty_dataframe(), plan["steps"])

    assert list(cleaned.columns) == ["name", "e_mail_address", "age"]
    assert cleaned.to_dict(orient="records") == [
        {"name": "Alice", "e_mail_address": "ALICE@EXAMPLE.COM", "age": 30},
        {"name": "Bob", "e_mail_address": "bob@example.com", "age": 41},
    ]
    assert report["steps_applied"] == [
        "normalize_column_names",
        "trim_strings",
        "drop_empty_rows",
        "drop_empty_columns",
        "drop_duplicates",
        "convert_numeric_columns",
    ]
    assert report["duplicate_rows_removed"] == 1
    assert report["empty_columns_removed"] == 1
    assert report["quality_before"] < report["quality_after"]


def test_quality_score_improves_after_recipe_application():
    before = score_dataframe_quality(dirty_dataframe())
    plan = generate_cleaning_plan(profile_dataframe(dirty_dataframe()))
    cleaned, _ = apply_recipe(dirty_dataframe(), plan["steps"])
    after = score_dataframe_quality(cleaned)

    assert before["score"] < after["score"]
    assert after["score"] >= 90


def test_agentic_api_analyze_then_apply_plan():
    client = TestClient(app)
    csv_content = " Name ,E-mail Address,AGE, Empty Column\n Alice , ALICE@EXAMPLE.COM , 30,\nBob,bob@example.com,41,\nBob,bob@example.com,41,\n,,,\n"

    analyze_response = client.post(
        "/api/analyze",
        files={"file": ("dirty.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )

    assert analyze_response.status_code == 200
    analyzed = analyze_response.json()
    assert analyzed["profile"]["duplicate_row_count"] == 1
    assert analyzed["plan"]["steps"][0]["op"] == "normalize_column_names"
    assert analyzed["quality"]["before"] < 100

    apply_response = client.post(
        "/api/apply-plan",
        json={"csv": analyzed["source_csv"], "steps": analyzed["plan"]["steps"]},
    )

    assert apply_response.status_code == 200
    applied = apply_response.json()
    assert applied["columns"] == ["name", "e_mail_address", "age"]
    assert applied["report"]["quality_after"] > applied["report"]["quality_before"]
    assert applied["recipe"]["steps"] == analyzed["plan"]["steps"]
    assert applied["download_filename"] == "cleaned.csv"
    assert applied["recipe_filename"] == "recipe.json"
