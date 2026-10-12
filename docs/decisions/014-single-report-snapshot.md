# ADR 014 — one native report snapshot per scrape

Status: accepted for authorized local G5 implementation. Higher-rate telemetry remained available in the measured comparison; sustained lower-rate confirmation is pending.

The G4 high-rate experiment lost exporter collection in 54 five-second evaluations. PostgreSQL CPU/WAL/lock observations suggest multiple sources of contention, not one established root cause. The G5 baseline directly measured 63 report-count statements per render plus three other SQL reads on 162,643 rows. Repeating state/overdue/window scans is independently avoidable work.

Use PostgreSQL grouped count(*) FILTER aggregates, one statement/MVCC snapshot grouped by bounded traffic, and one bound microsecond timestamp captured before the query. Existing report gauges retain zero defaults for absent normal/load/fault populations. Keep deadline <= snapshot and deadline > snapshot - window; completed_at <= deadline_at defines a met outcome. Every expired accepted report contributes to the denominator, including failed and unfinished reports. Late completion cannot erase a miss. State counts include historical rows outside the SLO window. Metrics/counter writes remain unchanged.

A live comparison at a microsecond snapshot exposed the old Laravel query-builder parameter formatting truncating fractional seconds: the 1h lower edge differed by 17 load records. Preserve the documented precise deadline contract rather than reproduce that truncation. Whole-second before/after profiles match all 63 report series. Tests cover every window, both boundaries, microsecond-late completion, failed/unfinished work and absent populations.

Expose lab_report_query_seconds and lab_report_snapshot_seconds with no identifier labels. The timestamp is captured before the aggregate; the heartbeat is emitted only after all required reads succeed. No cache, background snapshot job, increased scrape timeout or new exporter replica is added. Query failure fails the scrape; absent telemetry remains UNKNOWN. All report-derived gauges agree on one snapshot, while counters/native statistics/Redis remain separately read; this does not claim a transactionally atomic snapshot of the entire exporter.

The ten-run CLI profile reduced median render time from 0.974 seconds to 0.055 seconds and report queries from 63 to one. It is a profile of redundant work, not proof of improved service capacity or continuous overload telemetry. The query still scans historical reports and evaluates several filters; continued data growth, scheduler transactions and counter-row contention can still saturate the local database. No index/resource/retention/scheduler redesign is inferred under this goal.

Native compatibility references: [PostgreSQL 18 aggregate expressions](https://www.postgresql.org/docs/18/sql-expressions.html#SYNTAX-AGGREGATES) and [timestamp precision](https://www.postgresql.org/docs/18/datatype-datetime.html). Pinned dependency versions remain unchanged.
