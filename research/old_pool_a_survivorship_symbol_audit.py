"""Canonical Old Pool A survivorship/symbol audit entrypoint.

This module intentionally delegates to the forensics implementation so the
requested command path stays stable while preserving one audit implementation.
Audit/report only: no live trading, broker/execution calls, production JSON
mutation, or approved_universe.json edits.
"""

from __future__ import annotations

try:
    from .old_pool_a_survivorship_symbol_forensics import (  # type: ignore
        NEEDS_CONFIRMATION,
        PIT_UNIVERSE_UNKNOWN,
        POINT_IN_TIME_UNSAFE,
        RESOLVED,
        SURVIVORSHIP_RISK,
        SURVIVORSHIP_SAFE,
        SURVIVORSHIP_UNKNOWN,
        UNRESOLVED,
        build_audit,
        classify_pit_universe,
        classify_survivorship,
        main,
        source_contains_static_universe_filter,
    )
except ImportError:
    from old_pool_a_survivorship_symbol_forensics import (  # type: ignore  # noqa: F401
        NEEDS_CONFIRMATION,
        PIT_UNIVERSE_UNKNOWN,
        POINT_IN_TIME_UNSAFE,
        RESOLVED,
        SURVIVORSHIP_RISK,
        SURVIVORSHIP_SAFE,
        SURVIVORSHIP_UNKNOWN,
        UNRESOLVED,
        build_audit,
        classify_pit_universe,
        classify_survivorship,
        main,
        source_contains_static_universe_filter,
    )


if __name__ == "__main__":
    main()
