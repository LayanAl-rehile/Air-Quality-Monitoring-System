import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from open_meteo_rate_limit import Budget, BudgetDeferred, budgeted_get, estimate_cost

class RateLimitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'budget.sqlite3'
        self.now = 100000.0
    def clock(self):
        return self.now
    def sleep(self, seconds):
        self.now += seconds
    def budget(self, limits=((60, 50), (3600, 100), (86400, 150))):
        return Budget(self.path, limits, self.clock, self.sleep)
    def test_location_cost(self):
        self.assertEqual(estimate_cost(25, 1), 25)
        self.assertEqual(estimate_cost(10, 28), 40)
    def test_minute_pacing(self):
        b = self.budget(); b.reserve(25); b.reserve(25); b.reserve(25)
        self.assertGreaterEqual(self.now, 100060)
    def test_hour_cap_persists_between_instances(self):
        b = self.budget(); b.reserve(50); self.sleep(61); b.reserve(50)
        with self.assertRaises(BudgetDeferred): self.budget().reserve(1)
    def test_daily_cap(self):
        b = self.budget(); b.reserve(50); self.sleep(3601); b.reserve(50); self.sleep(3601); b.reserve(50)
        self.sleep(3601)
        with self.assertRaises(BudgetDeferred): b.reserve(1)
    @patch('open_meteo_rate_limit.time.sleep')
    def test_retry_is_charged(self, sleep):
        session = Mock(); bad = Mock(status_code=503, headers={}); ok = Mock(status_code=200, headers={})
        session.get.side_effect = [bad, ok]
        self.assertIs(budgeted_get(session,'https://example.invalid',cost=25,params={},timeout=1,budget=self.budget()),ok)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT SUM(cost) FROM attempts').fetchone()[0],50)
        self.assertEqual(session.get.call_count,2)
    @patch('open_meteo_rate_limit.time.sleep')
    def test_retry_after(self, sleep):
        session = Mock(); bad = Mock(status_code=429, headers={'Retry-After':'120'}); ok = Mock(status_code=200,headers={})
        session.get.side_effect=[bad,ok]
        budgeted_get(session,'https://example.invalid',cost=1,params={},timeout=1,budget=self.budget())
        sleep.assert_called_once_with(120.0)

if __name__ == '__main__': unittest.main()
