# G5 validation

## Original lab run — 2026-10-12 UTC

G4 PR #4 merged at 2026-10-12T00:36:49Z, squash 797a516ff5960d08db4d79367cfb9dc61bee4065, after both hosted validate runs succeeded for source 806cf97d171900650b9b1d183a6a9052c5593dfd. The original G5 run was local. The [publication review](#publication-review) below records the later checks.

Application source 2294e28, primary experiment harness 7756bebb05d5be76a1ad89d74c6835df91fbea35, lower confirmation 106edc178c87dab300ed2ac64f6f5e3e0e9c111e. Later commits record fixtures/documentation/evidence; application checksum/resources/dependencies remain the same. Actual image IDs and pinned dependency/tool versions are in runtime-versions.json and runtime-final.json. The local Docker tag is reused; image IDs/source checksums identify what actually ran.

## Passed

| Check | Actual result | Evidence under evidence/g5/ |
|---|---|---|
| Native SQL profile/series contract | Same 162,643 reports/whole-second snapshot, 63 report series equal, report statements 63 to one, total SQL 66 to four; ten-run median 0.974 to 0.055 seconds | profile-*-whole-second.json, profile-comparison.json |
| Precise/zero/failure contracts and existing reliability tests | 23 tests/268 assertions; all windows/traffic, microsecond/exact edges, expired failed/unfinished/late reports, empty populations and failed HTTP scrape without fresh series; existing business/real-Redis recovery cases | verify-final.log |
| Rule/runtime/Terraform/manifests | 13 deterministic short/long-window fixtures, independent restricted native probe contract, format/validation/deterministic generation | verify-final.log |
| Schema/server dry-run | 63 strict objects, zero invalid/errors/skips; server validation passed | schema-validation.log, server-dry-run.log |
| Increasing short load steps | 10/30/60 requests/s × 180 seconds passed; zero errors, all timely, no generator limitation; 60 had 99.685% <=500 ms | comparison-20261012T004243Z/ |
| Sustained lower confirmation | 30 requests/s × 600 seconds, 18,000 acknowledged/committed/on-time, zero errors, p99 HTTP 68.13 ms, all <=500 ms, processing p99 0.181 seconds; both pods; physical/business drain | lower-confirmation-20261012T011052Z/ |
| Evaluated telemetry coverage | First comparison 278 and lower confirmation 133 five-second evaluations, all exporter up=1; scrape timestamp gaps <=5.003 seconds, no active TelemetryUnavailable series; no missing required histories | Both result.json/resource_history and telemetry_summary |
| Current Kubernetes dashboards/logs | Fresh eight-way idempotent journey, nine healthy targets, all 66 metric/log panel queries and correlated worker logs; checked again after load | smoke-postload.json, observability-postload.json and logs |
| Compose | Current image started with stores preserved; committed synthetic report completed on attempt one | dev-up.log, dev-smoke.json |
| Boundaries | Actual credential/private identity exclusion, image context, 15 deployments ready/four project units active | safety-final.log, private-identity-check.log, runtime-final.json |

## Failed, retained and corrected

The initial boundary fixture failed (22 tests/263 assertions) because its expectation ignored simultaneous upper/lower-edge movement; corrected suite passed. The fixed-microsecond profile equality check failed, exposing old query-builder timestamp truncation (17 load rows at the 1h lower edge); both raw profiles and profile-microsecond-difference.json remain. The new precision matches the documented deadline contract; whole-second comparison isolates query efficiency.

The added failed-scrape fixture initially errored (23 tests/266 assertions, one error/one risky test) because facade partialMock removed connection configuration. verify-failed-scrape-fixture-error.log is retained; the native beforeExecuting hook now fails only the snapshot query, and final 23/268 passed. This fixture error was not a live collector outage.

Sustained 60 requests/s failed processing timeliness and make g5-load exited nonzero: 36,000 committed/acknowledged, zero HTTP errors, p99 463.03 ms, 99.328% <=500 ms, no generator limitation; only 15,579 timely (43.275%), 20,421 misses, 5,662 unfinished at deadline observation. All later completed with misses unchanged. Its failed result remains separate from the passing lower confirmation; no failure is relabeled or suppressed. Available telemetry does not make processing reliable at that rate.

## Limits and unexecuted checks

The original measurement did not cover hosted CI, publication, actual thirty-day attainment, exact capacity ceiling, independent-host generator, longer-duration soak, rates between 30 and 60, index/retention/resource/worker/scheduler redesign, tracing, new cloud/public route, external SMTP or disaster recovery. Profile is API-pod CLI execution; HTTP scrape duration is measured separately. Query-range evaluations are not independent raw scrape counts; alignment differs by one point for subintervals. Unmeasured time and healthy exporter up do not prove every request instrumentation event was captured. Shared host, data growth, cache state and sparse diagnostics limit root-cause attribution.

Commands and observed exit codes are in commands.json; load/profile raw outputs retain exact UTC/epoch durations and source. Other command wall duration was not separately recorded; artifact mtime is explicitly not treated as command start. G1–G4 raw folders remain unchanged; root smoke/observability outputs were copied here and restored. Scope stayed in the dedicated lab, with no reset/flush/live restore/privileged system package/cloud provisioning. See capacity.md and ADR 014. Resume from docs/status.md rather than repeating completed discovery/experiments.


## Publication review

Reviewed on 2026-12-26 from 23:30:01 to 23:30:22 UTC on `160c1622dfb394b81c51092390e22088168b37dc`. The application code and original evidence are unchanged. These checks are separate from the October load experiment.

| Check | Observed result |
| --- | --- |
| `python3 -m unittest discover -s tests -p 'test_g5.py' -v` | 7 tests passed on Python 3.15.3. Checked 72,000 recorded HTTP samples, deadline counts, both profiles and 278 + 133 five-second evaluations. Negative cases cover partial histories, stale data, alert state, invalid input and incomplete drain. |
| `make build`, `make test` | PHP 8.4.26, PostgreSQL 18.0, Redis 8.2.2. 23 tests, 274 assertions passed, including the additional checks when the deadline window advances by one microsecond. |
| PHP-FPM and NGINX configuration, `make g3-runtime`, `python3 scripts/verify-safety.py` | Passed, including independent liveness with all four application children suspended and runtime credential exclusion. |
| `make rules`, Alertmanager configuration, `python3 scripts/check-manifests.py`, strict kubeconform for Kubernetes 1.34.0 | Both rule files passed. Configuration and generation passed. All 63 objects valid, zero skipped. |
| Terraform 1.16.5 `fmt -check` and `validate` | Passed in an isolated copy using the local provider. No apply. |

For new G5 runs, `confirmation_passed` describes the load thresholds. The separate `validation_passed` flag also requires the full five-second telemetry grid and a drained business cohort and notification queue for a successful confirmation. The preserved October JSON files predate that flag. The CI replay validates the recorded data and does not generate new load.

The December review did not repeat the Kubernetes smoke, dashboards, server-side dry run or live load. For hosted checks and the review outcome, use the GitHub PR for this revision. The seven original logs with terminal whitespace remain byte-for-byte intact.
