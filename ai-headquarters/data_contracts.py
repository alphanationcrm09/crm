#!/usr/bin/env python3
"""Strict aggregate-only data contracts for Alpha Nation AI Headquarters.

This module does not connect to Supabase. It validates already-aggregated rows
from a future authenticated server-side connector and rejects row-level payloads.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

CRM_METRICS = {
    "policies",
    "draft_status",
    "commission_status",
    "retention_status",
}
WEBSITE_METRICS = {
    "appointments",
    "inquiries",
    "agents",
}
ALLOWED_METRICS = {
    "crm": CRM_METRICS,
    "website": WEBSITE_METRICS,
}
MAX_CATEGORY_LENGTH = 80
MAX_ROWS_PER_SOURCE = 100


class DataContractError(ValueError):
    """Raised when a source response violates the aggregate-only contract."""


def _validate_source(source: str) -> None:
    if source not in ALLOWED_METRICS:
        raise DataContractError("Unknown data source.")


def validate_aggregate_rows(source: str, rows: Any) -> list[dict[str, Any]]:
    """Validate strict {metric, category, total} rows; reject all extra fields."""
    _validate_source(source)
    if not isinstance(rows, list) or len(rows) > MAX_ROWS_PER_SOURCE:
        raise DataContractError("Aggregate response must be a bounded list.")
    clean: list[dict[str, Any]] = []
    allowed = ALLOWED_METRICS[source]
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"metric", "category", "total"}:
            raise DataContractError("Only metric, category and total fields are permitted.")
        metric, category, total = row["metric"], row["category"], row["total"]
        if not isinstance(metric, str) or metric not in allowed:
            raise DataContractError("Metric is not allowlisted for this source.")
        if not isinstance(category, str) or not category or len(category) > MAX_CATEGORY_LENGTH:
            raise DataContractError("Invalid aggregate category.")
        if isinstance(total, bool) or not isinstance(total, int) or total < 0:
            raise DataContractError("Aggregate total must be a non-negative integer.")
        clean.append({"metric": metric, "category": category, "total": total})
    return clean


def build_source_summary(source: str, rows: Any, generated_at: str | None = None) -> dict[str, Any]:
    """Return a non-identifying source summary; caller supplies validated aggregates."""
    clean = validate_aggregate_rows(source, rows)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in clean:
        grouped.setdefault(row["metric"], []).append(
            {"category": row["category"], "total": row["total"]}
        )
    for values in grouped.values():
        values.sort(key=lambda item: item["category"].casefold())
    return {
        "source": source,
        "status": "available",
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "metrics": grouped,
        "record_level_data_included": False,
    }


def unavailable_source_summary(source: str, reason: str = "not_connected") -> dict[str, Any]:
    """Represent unavailable data explicitly; never convert failure into zero counts."""
    _validate_source(source)
    safe_reasons = {"not_connected", "permission_denied", "source_error", "timeout"}
    if reason not in safe_reasons:
        reason = "source_error"
    return {
        "source": source,
        "status": "unavailable",
        "reason": reason,
        "metrics": None,
        "record_level_data_included": False,
    }


def build_headquarters_snapshot(
    crm_rows: Any | None = None,
    website_rows: Any | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Combine independent source summaries without joining customer records."""
    crm = (
        build_source_summary("crm", crm_rows, generated_at)
        if crm_rows is not None
        else unavailable_source_summary("crm")
    )
    website = (
        build_source_summary("website", website_rows, generated_at)
        if website_rows is not None
        else unavailable_source_summary("website")
    )
    return {
        "report_type": "alpha_nation_aggregate_snapshot",
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources": {"crm": crm, "website": website},
        "customer_level_data_included": False,
        "automated_actions_executed": 0,
    }
