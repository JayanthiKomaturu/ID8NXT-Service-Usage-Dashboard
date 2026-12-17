import json

from app.data_service import load_records, summarize


def test_source_rows_are_preserved_and_sorted():
    records = load_records()
    assert len(records) == 241
    dates = [record["source"]["date"] for record in records]
    assert dates == sorted(dates)
    assert records[0]["source"]["date"] == "2026-10-01"


def test_actual_source_quality_findings():
    records = load_records()
    all_issues = [issue["code"] for record in records for issue in record["quality_issues"]]
    service_labels = {record["source"]["service"] for record in records}
    assert len(service_labels) == 9  # Eight intended services plus the case-variant source label.
    assert all_issues.count("exact_duplicate") == 1
    assert all_issues.count("service_spelling_variation") == 1
    assert all_issues.count("invalid_cost") == 1
    assert all_issues.count("missing_latency") == 2


def test_duplicate_and_invalid_cost_handling(tmp_path):
    source_rows = [
        {"date": "2026-01-01", "service": "payments-api", "region": "x", "requests": 10, "errors": 1, "p95_ms": None, "cost_usd": 1.25},
        {"date": "2026-01-01", "service": "payments-api", "region": "x", "requests": 10, "errors": 1, "p95_ms": None, "cost_usd": 1.25},
        {"date": "2026-01-02", "service": "payments-api", "region": "x", "requests": 5, "errors": 2, "p95_ms": 5, "cost_usd": -4},
        {"date": "2026-01-03", "service": "Payments-API", "region": "x", "requests": 2, "errors": 1, "p95_ms": 8, "cost_usd": 0.75},
    ]
    path = tmp_path / "fixture.json"
    path.write_text(json.dumps(source_rows), encoding="utf-8")

    records = load_records(path)
    summary = summarize(records)
    assert len(records) == 4  # Source records remain present.
    assert summary["duplicate_records_excluded"] == 1
    assert summary["total_requests"] == 17
    assert summary["total_errors"] == 4
    assert summary["total_usage_cost_usd"] == 2.0
    assert summary["invalid_cost_records_excluded"] == 1
    assert records[0]["source"]["p95_ms"] is None
    assert any(issue["code"] == "missing_latency" for issue in records[0]["quality_issues"])
    assert records[-1]["source"]["service"] == "Payments-API"


def test_invalid_cost_is_not_added_to_daily_chart_values(tmp_path):
    path = tmp_path / "cost.json"
    path.write_text(json.dumps([
        {"date": "2026-01-01", "service": "x", "region": "x", "requests": 3, "errors": 1, "p95_ms": 5, "cost_usd": -1},
    ]), encoding="utf-8")
    summary = summarize(load_records(path))
    assert summary["daily"][0]["cost_usd"] == 0

