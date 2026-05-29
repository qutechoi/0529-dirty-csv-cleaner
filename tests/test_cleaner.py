import io

import pandas as pd

from app.cleaner import clean_csv_dataframe, read_csv_with_fallback


def test_clean_csv_dataframe_normalizes_columns_drops_empty_data_and_reports_changes():
    df = pd.DataFrame(
        {
            " Name ": [" Alice ", "Bob", "Bob", None],
            "E-mail Address": [" alice@example.com ", "bob@example.com", "bob@example.com", None],
            "AGE": [" 30 ", "41", "41", None],
            " Empty Column ": [None, None, None, None],
        }
    )

    cleaned, report = clean_csv_dataframe(df)

    assert list(cleaned.columns) == ["name", "e_mail_address", "age"]
    assert cleaned.to_dict(orient="records") == [
        {"name": "Alice", "e_mail_address": "alice@example.com", "age": 30},
        {"name": "Bob", "e_mail_address": "bob@example.com", "age": 41},
    ]
    assert report["original_rows"] == 4
    assert report["original_columns"] == 4
    assert report["cleaned_rows"] == 2
    assert report["cleaned_columns"] == 3
    assert report["empty_rows_removed"] == 1
    assert report["empty_columns_removed"] == 1
    assert report["duplicate_rows_removed"] == 1
    assert report["renamed_columns"] == {
        " Name ": "name",
        "E-mail Address": "e_mail_address",
        "AGE": "age",
        " Empty Column ": "empty_column",
    }


def test_clean_csv_dataframe_makes_duplicate_column_names_unique():
    df = pd.DataFrame([[" Alice ", " alice@example.com "]], columns=["Name", "Name"])

    cleaned, _ = clean_csv_dataframe(df)

    assert list(cleaned.columns) == ["name", "name_2"]
    assert cleaned.iloc[0].to_dict() == {"name": "Alice", "name_2": "alice@example.com"}


def test_read_csv_with_fallback_supports_cp949_encoded_korean_csv():
    csv_bytes = " 이름 ,나이\n 홍길동 , 33\n".encode("cp949")

    df, encoding = read_csv_with_fallback(io.BytesIO(csv_bytes))

    assert encoding == "cp949"
    assert df.iloc[0].to_dict() == {" 이름 ": " 홍길동 ", "나이": 33}
