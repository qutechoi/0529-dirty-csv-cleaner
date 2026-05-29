import io

from fastapi.testclient import TestClient

from app.main import app


def test_clean_endpoint_returns_preview_report_and_downloadable_csv():
    client = TestClient(app)
    csv_content = " Name ,Email\n Alice , alice@example.com \n Alice , alice@example.com \n"

    response = client.post(
        "/api/clean",
        files={"file": ("dirty.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["columns"] == ["name", "email"]
    assert payload["preview"] == [{"name": "Alice", "email": "alice@example.com"}]
    assert payload["report"]["duplicate_rows_removed"] == 1
    assert "name,email" in payload["csv"]
    assert "Alice,alice@example.com" in payload["csv"]
    assert payload["download_filename"] == "cleaned.csv"


def test_clean_endpoint_rejects_non_csv_filename():
    client = TestClient(app)

    response = client.post(
        "/api/clean",
        files={"file": ("dirty.txt", io.BytesIO(b"a,b\n1,2\n"), "text/plain")},
    )

    assert response.status_code == 400
    assert "CSV" in response.json()["detail"]
