"""G5 acceptance checks shared by both confirmation paths and offline replay."""
import math
import re
import time


def lower_rate(previous):
    """Validate the saved experiment before it can drive SQL or new load."""
    if (previous['goal'] != 'g5' or previous['mode'] != 'comparison'
            or previous['confirmation_passed'] is not False):
        raise ValueError('Expected a failed G5 comparison')
    steps, high = previous['steps'], previous['confirmation']
    for run in [*steps, high]:
        if not re.fullmatch(r'g2-load-[0-9a-f]{32}-', run['prefix']):
            raise ValueError('Invalid load cohort prefix')
        if type(run['offered_rate_rps']) is not int or run['offered_rate_rps'] not in (10, 30, 60):
            raise ValueError('Rate outside the bounded G5 sweep')
    rates = [s['offered_rate_rps'] for s in steps
             if s['duration_seconds'] == 180 and s['both_replicas_used']
             and not s['saturation_observed'] and not s['generator_limited']
             and s['offered_rate_rps'] < high['offered_rate_rps']]
    if not rates:
        raise ValueError('No lower passing rate observed')
    return max(rates)


def check_telemetry(history, begin, end):
    """Check the full query_range grid, not independently aligned subintervals."""
    # Prometheus rounds the requested bounds to milliseconds.
    expected = range(round(begin * 1000), round(end * 1000) + 1, 5000)
    if not expected:
        raise ValueError('Empty measurement interval')
    for name in ('exporter_up', 'exporter_scrape_timestamp', 'exporter_scrape_seconds',
                 'report_query_seconds', 'report_snapshot_age'):
        series = history[name]
        if len(series) != 1:
            raise ValueError(f'{name}: expected one exporter series')
        points = series[0]['values']
        if [round(t * 1000) for t, _ in points] != list(expected):
            raise ValueError(f'{name}: incomplete or misaligned five-second history')
        for t, raw in points:
            value = float(raw)
            if not math.isfinite(value) or (name == 'exporter_up' and value != 1):
                raise ValueError(f'{name}: non-finite value or exporter unavailable')
            if name == 'report_snapshot_age' and not 0 <= value <= 10:
                raise ValueError('Missing or stale report snapshot')
            if name == 'exporter_scrape_timestamp' and not 0 <= t - value <= 10:
                raise ValueError('Missing or stale exporter scrape')
    if history['telemetry_alert']:
        raise ValueError('TelemetryUnavailable was active during the experiment')


def wait_for_drain(runs, cohort, notification_depth, *, timeout=300):
    """Check the same accepted population and all three physical queue states."""
    deadline = time.monotonic() + timeout
    while True:
        rows = [cohort(run['prefix']) for run in runs]
        depth = notification_depth()
        if any(row['accepted'] != run['cohort']['accepted'] for row, run in zip(rows, runs)):
            raise ValueError('Accepted cohort changed or unavailable')
        if (all(row['unfinished'] == 0 for row in rows)
                and depth == {'ready': 0, 'reserved': 0, 'delayed': 0}):
            return rows, depth
        if time.monotonic() >= deadline:
            raise TimeoutError('Business or notification backlog did not drain')
        time.sleep(3)
