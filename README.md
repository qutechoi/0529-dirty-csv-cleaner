# dirty.csv Cleaner

Upload a messy CSV, preview cleaned rows, inspect a cleanup report, and download the result as `cleaned.csv`.

## Features

- Upload a `.csv` file from the browser
- Normalize column names to predictable snake_case
- Trim string cells
- Remove fully empty rows and columns
- Remove fully duplicated rows
- Conservatively convert numeric columns
- Preview the first 50 cleaned rows
- Download the full result as `cleaned.csv`
- Supports common UTF/Korean encodings including `utf-8-sig` and `cp949`

## Run locally

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e '.[test]'
source .venv/bin/activate
uvicorn app.main:app --reload
```

Open:

```text
http://127.0.0.1:8000
```

Try the sample file:

```text
sample_data/dirty.csv
```

## Test

```bash
source .venv/bin/activate
pytest -q
```

## Cleanup rules

1. Column names are trimmed, lowercased, and converted to snake_case.
2. Duplicate column names become unique with suffixes such as `_2`, `_3`.
3. String cells are trimmed.
4. Empty strings are treated as missing values.
5. Fully empty rows and columns are removed.
6. Fully duplicated rows are removed.
7. Clearly numeric columns are converted to numeric values.
