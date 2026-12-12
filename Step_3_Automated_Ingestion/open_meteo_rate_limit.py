"""Local, persistent Open-Meteo request budget shared by both weather loaders.

Counts estimated location-based calls BEFORE every HTTP attempt, including retries.
It cannot account for calls made outside this project directory / shared mount.
"""
import math
import sqlite3
import time
from contextlib import closing
from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

LEDGER = Path(__file__).resolve().parents[1] / "data" / "runtime" / "open_meteo_budget.sqlite3"
LIMITS = ((60, 450), (3600, 4500), (86400, 8000), (30 * 86400, 250000))
TRANSIENT = {429, 500, 502, 503, 504}


class BudgetDeferred(RuntimeError):
    """A longer-window local quota has been reached; defer until a later cycle."""


class Budget:
    def __init__(self, path=LEDGER, limits=LIMITS, clock=time.time, sleep=time.sleep):
        self.path = Path(path)
        self.limits = tuple(limits)
        self.clock = clock
        self.sleep = sleep

    def reserve(self, cost):
        if not isinstance(cost, int) or cost < 1 or any(cost > cap for _, cap in self.limits):
            raise ValueError("Invalid estimated request cost for local budget.")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        while True:
            now = self.clock()
            wait = 0.0
            with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
                db.execute("CREATE TABLE IF NOT EXISTS attempts (at REAL NOT NULL, cost INTEGER NOT NULL)")
                db.execute("CREATE INDEX IF NOT EXISTS attempts_at ON attempts(at)")
                db.execute("BEGIN IMMEDIATE")
                db.execute("DELETE FROM attempts WHERE at <= ?", (now - max(w for w, _ in self.limits),))
                for window, cap in self.limits:
                    used = db.execute("SELECT COALESCE(SUM(cost),0) FROM attempts WHERE at > ?", (now-window,)).fetchone()[0]
                    if used + cost <= cap:
                        continue
                    if window > 60:
                        raise BudgetDeferred(f"OPEN-METEO LOCAL BUDGET: deferred; rolling {window}s used={used}, requested={cost}, cap={cap}.")
                    oldest = db.execute("SELECT MIN(at) FROM attempts WHERE at > ?", (now-window,)).fetchone()[0]
                    wait = max(wait, oldest + window - now + 0.05)
                if wait == 0:
                    db.execute("INSERT INTO attempts(at,cost) VALUES (?,?)", (now,cost))
                    return
            print(f"OPEN-METEO LOCAL BUDGET: pacing; waiting {wait:.2f}s", flush=True)
            self.sleep(wait)


def estimate_cost(locations, days=1):
    """One model, four variables. Longer than 14 days uses a conservative estimate."""
    if locations < 1 or days < 1:
        raise ValueError("Locations and days must be positive.")
    return locations * (1 if days <= 14 else math.ceil(days / 7))


def retry_delay(response, attempt):
    delay = min(60, 2 ** attempt)
    if response is not None:
        if response.status_code == 429:
            delay = max(delay, 60)
        header = response.headers.get("Retry-After")
        if header:
            try:
                seconds = float(header)
            except ValueError:
                try:
                    dt = parsedate_to_datetime(header)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    seconds = dt.timestamp() - time.time()
                except (ValueError, TypeError, OverflowError):
                    seconds = 0
            delay = max(delay, seconds)
    return delay


def budgeted_get(session, url, *, cost, params, timeout, retries=4, budget=None):
    """Session must not have transport-level retries; all retries occur here."""
    budget = budget if budget is not None else Budget()
    for attempt in range(retries + 1):
        budget.reserve(cost)
        print(f"OPEN-METEO HTTP ATTEMPT {attempt+1}/{retries+1}; estimated calls reserved: {cost}", flush=True)
        response = None
        try:
            response = session.get(url, params=params, timeout=timeout, allow_redirects=False)
            if 300 <= response.status_code < 400:
                raise RuntimeError("Unexpected Open-Meteo redirect; not followed automatically.")
            if response.status_code not in TRANSIENT or attempt == retries:
                response.raise_for_status()
                return response
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
            if attempt == retries:
                raise
        delay = retry_delay(response, attempt)
        print(f"OPEN-METEO RETRY: waiting {delay:.2f}s", flush=True)
        if response is not None:
            response.close()
        time.sleep(delay)
    raise RuntimeError("Unreachable retry state")
