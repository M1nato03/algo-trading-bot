# Gold Benchmark Cache Repair Audit

## Scope
Research-only verification of the GOLDBEES benchmark cache anomaly around 2019-12-19 to 2019-12-23.

## Decision
`SPLIT_REBASE_OLD_CACHE`.

## Rule
Keep `gold_benchmark_cache.csv` unchanged until a separate promotion task explicitly switches downstream research to the repaired cache.

## Next Task
Rerun dividend/corporate-action verification with repaired-cache detection enabled.