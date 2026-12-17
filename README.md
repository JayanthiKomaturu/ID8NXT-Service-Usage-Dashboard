# Service Usage Analytics Dashboard

A small FastAPI application that serves the supplied service usage JSON and a browser dashboard with request, error, and cost summaries.

## Requirements

- Python 3.10 or newer
- Internet access in the browser for Chart.js and Google Fonts (the API and tests run locally)

## Setup and run

From the project folder, create and activate a virtual environment, then install the dependencies once:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

With the environment active, start the dashboard and API with one command:

```powershell
python -m uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Interactive API documentation is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## API routes

- `GET /api/services` returns source service labels. Case variants remain separate.
- `GET /api/records` returns source records with quality flags and calculation status. Add `?service=payments-api` to filter by the exact label.
- `GET /api/summary` returns KPI values and sorted daily chart values. It accepts the same exact service filter.
- `GET /api/quality` returns issue counts and all flagged records.

## Data handling

The project data file is a byte-for-byte copy of the attached source; the source in Downloads is not changed. Source fields are retained as provided. Each API record adds a `record_id`, a `quality_issues` list, and `included_in_totals` metadata outside the original `source` object.

- One extra exact duplicate is kept visible and flagged, but excluded from KPI and chart calculations.
- `Payments-API` remains separate from `payments-api`; the case variation is flagged for manual review.
- Negative or non-numeric costs are flagged and excluded from cost totals and chart values.
- Missing p95 latency is flagged and does not change request or error totals.
- Records are sorted by date; ties retain their source order.
- Request and error totals use valid non-negative counts. The error rate is total errors divided by total requests.

## Tests

Run the data and API tests with:

```powershell
python -m pytest
```
