from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_dashboard_and_api_endpoints_are_available():
    assert client.get("/").status_code == 200
    assert client.get("/api/records").status_code == 200
    assert client.get("/api/summary").status_code == 200
    assert client.get("/api/quality").status_code == 200


def test_records_are_date_sorted_and_service_filter_is_exact_case():
    all_records = client.get("/api/records").json()["records"]
    dates = [record["source"]["date"] for record in all_records]
    assert dates == sorted(dates)
    lower = client.get("/api/records", params={"service": "payments-api"}).json()["records"]
    upper = client.get("/api/records", params={"service": "Payments-API"}).json()["records"]
    assert len(lower) == 31
    assert len(upper) == 1


def test_summary_excludes_one_duplicate_and_invalid_cost():
    summary = client.get("/api/summary").json()
    assert summary["record_count"] == 241
    assert summary["duplicate_records_excluded"] == 1
    assert summary["invalid_cost_records_excluded"] == 1
    assert summary["total_usage_cost_usd"] > 0
    assert len(summary["daily"]) == 30


def test_quality_endpoint_reports_expected_findings():
    report = client.get("/api/quality").json()
    assert report["source_record_count"] == 241
    assert report["issue_counts"]["exact_duplicate"] == 1
    assert report["issue_counts"]["invalid_cost"] == 1
    assert report["issue_counts"]["missing_latency"] == 2
