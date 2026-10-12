# Telemetry unavailable

Treat SLO state as UNKNOWN. Check Prometheus targets, exporter readiness, scheduler heartbeat, DB, Alloy and Loki/Grafana health. `TelemetryUnavailable` aggregates missing/down exporter, missing heartbeat and scheduler staleness >30s for 1m. Search app logs for telemetry.write_failed. Metrics share PostgreSQL so database outage is a shared failure domain; exporter up alone is not proof of complete request capture.

Restore only dedicated lab resources, then verify a new accepted/completed report increments metrics and its request/report IDs are searchable in Loki. Check kubelet and kube-state-metrics targets separately; missing resource metrics impair bottleneck analysis. Preserve the missing interval in validation/incident reports. Do not interpolate success, remove samples or claim 30-day results from recovered partial history. Local Grafana uses lab user and ignored LAB_TOKEN as password; never save password/screenshots containing secrets to Git.

G3 adds two DNS-discovered native API FPM targets and bounded PostgreSQL/Redis diagnostics. Missing pool metrics are unknown; transient extra targets during a rollout require stabilization before the exact two-pool check. See [the overload runbook](overload.md).

## Report snapshot SQL pressure

Inspect exporter up and scrape_duration_seconds first, then lab_report_query_seconds and time() - lab_report_snapshot_seconds. The latter two are returned only on successful uncached collection; absent gauges during failure are unknown, not zero query time or a current snapshot. Grafana infrastructure panels show SQL/scrape duration and snapshot age. A healthy process or sparse historical samples do not establish continuous request capture.

G5 uses one grouped native SQL report snapshot with microsecond boundaries. It still scans historical report rows, so inspect report cardinality, PostgreSQL CPU/quota and bounded wait diagnostics before proposing another change. Do not increase scrape timeout or add a cache to hide the gap. Preserve up/scrape-timestamp/alert histories, client results and direct SQL cohort counts. Use make g5-load only for an authorized bounded experiment after business and physical notification drain; no simultaneous generators or live resets. See ADR 014 and docs/goals/G5.md for limits.
