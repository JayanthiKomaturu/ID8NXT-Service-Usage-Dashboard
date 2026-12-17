"""Load source rows, annotate data quality, and calculate dashboard metrics."""

import json
import math
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "service-usage.json"
REQUIRED_FIELDS = ("date", "service", "region", "requests", "errors", "p95_ms", "cost_usd")


def _number(value: Any) -> bool:
    """True for finite JSON numbers (booleans are not considered numbers here)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _issue(code: str, message: str, severity: str = "warning") -> dict[str, str]:
    return {"code": code, "message": message, "severity": severity}


def load_records(path: Path = DATA_PATH) -> list[dict[str, Any]]:
    """Read JSON rows unchanged, adding metadata outside each source object."""
    with path.open("r", encoding="utf-8") as source_file:
        raw_rows = json.load(source_file)
    if not isinstance(raw_rows, list):
        raise ValueError("The JSON root must be an array of usage records.")

    # Build duplicate and service spelling lookups before annotating each row.
    first_exact: dict[str, int] = {}
    service_spellings: dict[str, set[str]] = defaultdict(set)
    for row in raw_rows:
        if isinstance(row, dict) and isinstance(row.get("service"), str):
            service_spellings[row["service"].casefold()].add(row["service"])

    seen_services = {key for key, spellings in service_spellings.items() if len(spellings) > 1}
    records: list[dict[str, Any]] = []
    for index, row in enumerate(raw_rows, start=1):
        if not isinstance(row, dict):
            row = {"_invalid_source_value": row}
        issues: list[dict[str, Any]] = []

        for field in REQUIRED_FIELDS:
            if field not in row:
                issues.append(_issue("missing_field", f"Required field '{field}' is missing.", "error"))

        service = row.get("service")
        if not isinstance(service, str) or not service.strip():
            issues.append(_issue("invalid_service", "Service name is missing or is not text.", "error"))
        elif service.casefold() in seen_services and service != service.casefold():
            issues.append(_issue(
                "service_spelling_variation",
                f"Service spelling '{service}' differs only by letter case from another source label; review manually.",
                "review",
            ))

        record_date = row.get("date")
        try:
            if not isinstance(record_date, str):
                raise ValueError
            date.fromisoformat(record_date)
        except ValueError:
            issues.append(_issue("invalid_date", "Date is not a valid ISO calendar date.", "error"))

        for field in ("requests", "errors"):
            value = row.get(field)
            if not _number(value) or value < 0 or int(value) != value:
                issues.append(_issue("invalid_count", f"'{field}' must be a non-negative whole number.", "error"))

        latency = row.get("p95_ms")
        if latency is None:
            issues.append(_issue("missing_latency", "p95 latency is missing; request and error totals remain usable."))
        elif not _number(latency) or latency < 0:
            issues.append(_issue("invalid_latency", "p95 latency must be a non-negative number or null.", "error"))

        cost = row.get("cost_usd")
        if not _number(cost) or cost < 0:
            issues.append(_issue("invalid_cost", "Cost is missing, non-numeric, or negative; excluded from cost totals.", "error"))

        # JSON object key order does not change whether two source rows match.
        fingerprint = json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        duplicate_of = first_exact.get(fingerprint)
        if duplicate_of is None:
            first_exact[fingerprint] = index
        else:
            issues.append(_issue("exact_duplicate", f"Exact duplicate of source record #{duplicate_of}; excluded from KPI and chart calculations."))

        records.append({
            "record_id": index,
            "source": row,
            "quality_issues": issues,
            "included_in_totals": duplicate_of is None,
        })

    # Stable sort means same-day records retain their original order.
    records.sort(key=lambda record: (
        0 if _valid_date(record["source"].get("date")) else 1,
        record["source"].get("date", "") if isinstance(record["source"].get("date", ""), str) else "",
    ))
    return records


def _valid_date(value: Any) -> bool:
    try:
        date.fromisoformat(value)
        return isinstance(value, str)
    except (TypeError, ValueError):
        return False


def filter_records(records: list[dict[str, Any]], service: str | None = None) -> list[dict[str, Any]]:
    """Filter by the exact source service label, preserving case distinctions."""
    if service is None:
        return records
    return [record for record in records if record["source"].get("service") == service]


def summarize(records: list[dict[str, Any]], service: str | None = None) -> dict[str, Any]:
    selected = filter_records(records, service)
    usable = [record for record in selected if record["included_in_totals"]]
    request_rows = [r for r in usable if _number(r["source"].get("requests")) and r["source"]["requests"] >= 0]
    error_rows = [r for r in usable if _number(r["source"].get("errors")) and r["source"]["errors"] >= 0]
    cost_rows = [r for r in usable if _number(r["source"].get("cost_usd")) and r["source"]["cost_usd"] >= 0]
    total_requests = sum(r["source"]["requests"] for r in request_rows)
    total_errors = sum(r["source"]["errors"] for r in error_rows)

    daily_values: dict[str, dict[str, float]] = defaultdict(lambda: {"requests": 0, "errors": 0, "cost_usd": 0})
    for record in usable:
        row = record["source"]
        day = row.get("date")
        if not _valid_date(day):
            continue
        if _number(row.get("requests")) and row["requests"] >= 0:
            daily_values[day]["requests"] += row["requests"]
        if _number(row.get("errors")) and row["errors"] >= 0:
            daily_values[day]["errors"] += row["errors"]
        if _number(row.get("cost_usd")) and row["cost_usd"] >= 0:
            daily_values[day]["cost_usd"] += row["cost_usd"]

    return {
        "service": service,
        "record_count": len(selected),
        "included_record_count": len(usable),
        "duplicate_records_excluded": sum(any(i["code"] == "exact_duplicate" for i in r["quality_issues"]) for r in selected),
        "total_requests": total_requests,
        "total_errors": total_errors,
        "error_rate": round((total_errors / total_requests * 100), 2) if total_requests else 0,
        "total_usage_cost_usd": round(sum(r["source"]["cost_usd"] for r in cost_rows), 2),
        "invalid_cost_records_excluded": sum(
            any(i["code"] == "invalid_cost" for i in r["quality_issues"]) and r["included_in_totals"]
            for r in selected
        ),
        "daily": [
            {"date": day, **values, "cost_usd": round(values["cost_usd"], 2)}
            for day, values in sorted(daily_values.items())
        ],
    }


def quality_report(records: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(issue["code"] for record in records for issue in record["quality_issues"])
    flagged = [record for record in records if record["quality_issues"]]
    return {
        "source_record_count": len(records),
        "issue_count": sum(counts.values()),
        "issue_counts": dict(sorted(counts.items())),
        "flagged_records": flagged,
    }
