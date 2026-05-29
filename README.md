# Agentic CSV Cleaner

Upload a messy CSV, let a deterministic data-cleaning agent inspect it, review the proposed plan, then download both `cleaned.csv` and a reusable `recipe.json`.

## What makes it agentic?

The app no longer jumps directly from upload to hardcoded cleanup. It uses a human-in-the-loop agent workflow:

1. **Analyze** — profile the dataset for quality issues.
2. **Plan** — generate a reviewable cleaning recipe with reasons.
3. **Approve** — let the user enable/disable each proposed step.
4. **Execute** — run deterministic pandas transformations.
5. **Explain** — report before/after quality and exact changes.
6. **Export** — download `cleaned.csv` and `recipe.json` for reproducibility.

The implementation intentionally keeps LLMs out of the data path for now. The “agent” is rule-based and deterministic, so private CSV data is not sent to an external model. A future LLM layer can translate natural-language user instructions into the same recipe schema.

## Features

- Upload a `.csv` file from the browser
- Profile row/column counts, duplicates, empty rows/columns, whitespace cells, suggested types, and quality score
- Generate a reviewable cleaning plan with step-level reasons
- Toggle individual recipe steps before applying
- Normalize column names to predictable snake_case
- Trim string cells
- Remove fully empty rows and columns
- Remove fully duplicated rows
- Conservatively convert numeric columns
- Preview the first 50 cleaned rows
- Download the full result as `cleaned.csv`
- Download a reproducible `recipe.json`
- Supports common UTF/Korean encodings including `utf-8-sig` and `cp949`
- Backward-compatible one-shot `POST /api/clean` endpoint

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

## API

### `POST /api/analyze`

Multipart upload with field `file`.

Returns:

- `profile`: dataset profile and quality factors
- `plan`: reviewable cleaning steps
- `quality.before`: quality score before cleanup
- `source_csv`: CSV text to send back to `/api/apply-plan`

### `POST /api/apply-plan`

JSON body:

```json
{
  "csv": " Name ,Email\n Alice , alice@example.com \n",
  "steps": [
    {
      "op": "normalize_column_names",
      "enabled": true,
      "params": {}
    }
  ]
}
```

Returns:

- `preview`
- `report`
- `quality.before` / `quality.after`
- `csv`
- `recipe`

## Test

```bash
source .venv/bin/activate
pytest -q
```

## Cleaning recipe operations

1. `normalize_column_names`
2. `trim_strings`
3. `drop_empty_rows`
4. `drop_empty_columns`
5. `drop_duplicates`
6. `convert_numeric_columns`
