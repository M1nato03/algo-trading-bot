from __future__ import annotations

from datetime import date

import pandas as pd

from research.data_freshness_guard import (
    DATA_FRESH,
    DATA_MISSING,
    DATA_STALE,
    FRESH,
    MISSING,
    NEEDS_MARKET_CALENDAR,
    NOT_PROMOTABLE_DUE_TO_STALE_DATA,
    PROMOTION_BLOCKED_STALE_DATA,
    STALE,
    compare_to_status_date,
    format_markdown_freshness_section,
    not_promotable_label,
    standard_freshness_result,
)


def test_standard_schema_fresh_data_passes_promotion():
    result = standard_freshness_result("2026-05-29", "2026-05-29", max_allowed_lag_days=0)

    assert result["freshness_status"] == FRESH
    assert result["promotable"] is True
    assert DATA_FRESH in result["reason_codes"]


def test_standard_schema_stale_data_blocks_promotion():
    result = standard_freshness_result("2026-05-26", "2026-05-29", max_allowed_lag_days=1)

    assert result["freshness_status"] == STALE
    assert result["promotable"] is False
    assert DATA_STALE in result["reason_codes"]
    assert PROMOTION_BLOCKED_STALE_DATA in result["reason_codes"]
    assert not_promotable_label(result) == NOT_PROMOTABLE_DUE_TO_STALE_DATA


def test_standard_schema_missing_data_blocks_promotion():
    result = standard_freshness_result(None, "2026-05-29")

    assert result["freshness_status"] == MISSING
    assert result["promotable"] is False
    assert DATA_MISSING in result["reason_codes"]


def test_weekend_or_holiday_ambiguity_needs_market_calendar():
    result = standard_freshness_result("2026-05-29", "2026-05-31")

    assert result["freshness_status"] == NEEDS_MARKET_CALENDAR
    assert result["promotable"] is False
    assert "WEEKEND_OR_HOLIDAY_AMBIGUOUS" in result["reason_codes"]


def test_stale_report_can_be_written_but_is_marked_not_promotable():
    summary = pd.DataFrame(
        [
            {
                "symbol": "ITC",
                "status_date": date(2026, 5, 29).isoformat(),
                "latest_available_date": date(2026, 5, 26).isoformat(),
                "lag_days": 3,
                "stale_data": True,
                "missing_data": False,
                "freshness_status": STALE,
                "promotable": False,
                "reason_codes": DATA_STALE,
                "forward_5d_available": False,
                "forward_10d_available": False,
                "forward_20d_available": False,
            }
        ]
    )

    text = format_markdown_freshness_section(summary)

    assert "NOT_PROMOTABLE_DUE_TO_STALE_DATA" in text
    assert "ITC" in text


def test_compare_to_status_date_exposes_dashboard_reader_fields():
    result = compare_to_status_date("2026-05-26", "2026-05-29", max_allowed_lag_trading_days=1)

    assert result["freshness_status"] == STALE
    assert result["promotable"] is False
    assert PROMOTION_BLOCKED_STALE_DATA in result["reason_codes"]
