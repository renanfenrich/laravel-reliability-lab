"""Replay the frozen G5 evidence without Docker, network access or a running lab."""
import json
import statistics
import unittest
from pathlib import Path

from scripts.g5_checks import check_telemetry, lower_rate, wait_for_drain

ROOT = Path(__file__).resolve().parents[1] / 'evidence/g5'
SWEEP = ROOT / 'comparison-20261012T004243Z'
LOWER = ROOT / 'lower-confirmation-20261012T011052Z'


def read(path):
    return json.loads(path.read_text())


class EvidenceTest(unittest.TestCase):
    def test_whole_second_profiles(self):
        before, after = [read(ROOT / f'profile-{stage}-whole-second.json')
                         for stage in ('before', 'after')]
        self.assertEqual(before['snapshot'], after['snapshot'])
        self.assertEqual(before['report_metric_lines'], after['report_metric_lines'])
        self.assertEqual(len(set(after['report_metric_lines'])), 63)
        for profile, count, millis in [(before, 63, 974), (after, 1, 55)]:
            self.assertEqual(profile['reports'], 162643)
            self.assertEqual([r['reports_sql_count'] for r in profile['runs']], [count] * 10)
            median = statistics.median(r['duration_seconds'] for r in profile['runs'])
            self.assertEqual(round(median * 1000), millis)

    def test_load_and_deadlines(self):
        sweep, lower = read(SWEEP / 'result.json'), read(LOWER / 'result.json')
        self.assertFalse(sweep['confirmation_passed'])
        self.assertTrue(lower['confirmation_passed'])
        self.assertEqual(lower_rate(sweep), lower['rate'])
        for folder, name, rps, seconds, timely in [
            (SWEEP, 'step-10', 10, 180, 1800),
            (SWEEP, 'step-30', 30, 180, 5400),
            (SWEEP, 'step-60', 60, 180, 10800),
            (SWEEP, 'confirmation', 60, 600, 15579),
            (LOWER, 'confirmation', 30, 600, 18000),
        ]:
            with self.subTest(folder=folder.name, run=name):
                run = read(folder / (name + '.json'))
                samples = run.pop('samples')
                summary = sweep if folder == SWEEP else lower
                if name == 'confirmation':
                    self.assertEqual(run, summary['confirmation'])
                else:
                    self.assertIn(run, summary['steps'])
                self.assertEqual((run['offered_rate_rps'], run['duration_seconds']), (rps, seconds))
                self.assertEqual(len(samples), rps * seconds)
                self.assertTrue(all(s['status'] == 202 and s['id'] for s in samples))
                self.assertEqual(len({s['id'] for s in samples}), len(samples))
                self.assertEqual(len({s['api_pod'] for s in samples}), 2)
                self.assertFalse(run['generator_limited'])
                latencies = sorted(s['latency_seconds'] for s in samples)
                self.assertEqual(latencies[int((len(samples) - 1) * .99)], run['client_latency_p99_seconds'])
                self.assertEqual(sum(t <= .5 for t in latencies) / len(samples),
                                 run['client_latency_within_500ms_ratio'])
                cohort = run['cohort']
                self.assertEqual(cohort['expired'], len(samples))
                self.assertEqual(cohort['accepted'], len(samples))
                self.assertEqual(cohort['deadline_met'], timely)
                self.assertEqual(cohort['deadline_miss'], len(samples) - timely)
        drained = read(ROOT / 'higher-confirmation-cohort-after-drain.json')
        self.assertEqual(drained['completed'], 36000)
        self.assertEqual(drained['deadline_miss'], 20421)
        wait_for_drain([lower['confirmation']], lambda _: lower['confirmation']['cohort'],
                       lambda: lower['notification_depth_after'], timeout=0)

    def test_complete_five_second_histories(self):
        for folder, expected in [(SWEEP, 278), (LOWER, 133)]:
            data = read(folder / 'result.json')
            history = data['resource_history']
            bounds = data['telemetry_summary']['all'] if folder == SWEEP else data['confirmation']
            check_telemetry(history, bounds['start_epoch'], bounds['end_epoch'])
            self.assertEqual(len(history['exporter_up'][0]['values']), expected)


class GuardTest(unittest.TestCase):
    def test_lower_rate_requires_both_replicas_and_valid_input(self):
        previous = read(SWEEP / 'result.json')
        previous['steps'][1]['both_replicas_used'] = False
        self.assertEqual(lower_rate(previous), 10)
        previous['steps'][0]['generator_limited'] = True
        with self.assertRaises(ValueError):
            lower_rate(previous)
        for field, value in [('prefix', 'invalid'), ('offered_rate_rps', 120)]:
            previous = read(SWEEP / 'result.json')
            previous['confirmation'][field] = value
            with self.assertRaises(ValueError):
                lower_rate(previous)

    def test_incomplete_or_unhealthy_history(self):
        for name, value in [('exporter_up', '0'), ('exporter_scrape_timestamp', '0'),
                            ('report_query_seconds', 'NaN'), ('exporter_scrape_seconds', None),
                            ('report_snapshot_age', None), ('report_snapshot_age', '20')]:
            with self.subTest(name=name):
                run = read(LOWER / 'result.json')
                points = run['resource_history'][name][0]['values']
                if value is None:
                    points.pop(1)
                else:
                    points[1][1] = value
                c = run['confirmation']
                with self.assertRaises(ValueError):
                    check_telemetry(run['resource_history'], c['start_epoch'], c['end_epoch'])

    def test_active_telemetry_alert_fails_validation(self):
        run = read(LOWER / 'result.json')
        run['resource_history']['telemetry_alert'] = [{'metric': {'alertstate': 'pending'}}]
        c = run['confirmation']
        with self.assertRaises(ValueError):
            check_telemetry(run['resource_history'], c['start_epoch'], c['end_epoch'])

    def test_reject_unfinished_or_missing_cohorts_and_physical_backlog(self):
        run = read(LOWER / 'result.json')['confirmation']
        empty = {'ready': 0, 'delayed': 0, 'reserved': 0}
        for row, depth in [({'unfinished': 1}, empty), ({}, {}), ({}, dict(empty, reserved=1))]:
            with self.assertRaises(TimeoutError):
                wait_for_drain([run], lambda _: dict(run['cohort'], **row), lambda: depth, timeout=0)
        with self.assertRaises(ValueError):
            wait_for_drain([run], lambda _: {'accepted': 0}, lambda: empty, timeout=0)
