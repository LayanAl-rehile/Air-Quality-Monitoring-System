"""Replay saved Open-Meteo historical weather JSON, without API requests.
Place in Step_3_Automated_Ingestion. Default mode is a read-only audit.
--apply inserts missing historical rows only; existing rows are preserved.
"""
import argparse
import json
import math
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import psycopg
from db_config import get_db_config
from step3_ingest_historical_weather_by_location import (
    API_URL, MODEL, VARIABLES, SOURCE_NAME, SOURCE_VERSION,
    RAW_DIR, normalize_response,
)

UNITS = {"time": "iso8601", "temperature_2m": "°C",
         "relative_humidity_2m": "%", "wind_speed_10m": "km/h",
         "surface_pressure": "hPa"}
ELIGIBLE = """
    l.country_code = 'DE' AND l.latitude BETWEEN 47 AND 56
    AND l.longitude BETWEEN 5 AND 16
    AND EXISTS (SELECT 1 FROM observations o WHERE o.location_id = l.location_id)
"""


def coordinate(lat, lon):
    return tuple(Decimal(str(v)).quantize(Decimal('0.000001')) for v in (lat, lon))


def read_batch(path):
    with path.open(encoding='utf-8') as f:
        wrapper = json.load(f)
    meta = wrapper['request_metadata']
    if (meta['endpoint'] != API_URL or meta['model'] != MODEL
            or meta['timezone'] != 'UTC'
            or set(meta['hourly_variables']) != set(VARIABLES)):
        raise ValueError(f'{path.name}: unexpected source/model/timezone/variables')
    coords = meta['coordinates']
    responses = normalize_response(wrapper['response'], len(coords))
    start, end = date.fromisoformat(meta['start_date']), date.fromisoformat(meta['end_date'])
    for item, response in zip(coords, responses):
        if response.get('utc_offset_seconds') != 0:
            raise ValueError(f'{path.name}: unexpected UTC offset')
        if any(response['hourly_units'].get(k) != v for k, v in UNITS.items()):
            raise ValueError(f'{path.name}: unexpected units')
        hourly = response['hourly']
        times = hourly['time']
        if any(len(hourly[v]) != len(times) for v in VARIABLES):
            raise ValueError(f'{path.name}: unequal hourly arrays')
        # Use requested coordinates, not returned model-grid coordinates or old IDs.
        key = coordinate(item['latitude'], item['longitude'])
        rows = []
        for i, t in enumerate(times):
            stamp = datetime.fromisoformat(t.replace('Z', '+00:00'))
            if stamp.tzinfo is not None:
                stamp = stamp.astimezone(timezone.utc).replace(tzinfo=None)
            if not start <= stamp.date() <= end or any((stamp.minute, stamp.second, stamp.microsecond)):
                raise ValueError(f'{path.name}: unexpected timestamp {t}')
            values = tuple(float(hourly[v][i]) for v in VARIABLES)
            if not all(math.isfinite(v) for v in values):
                raise ValueError(f'{path.name}: invalid weather value')
            rows.append((stamp, *values))
        if len({r[0] for r in rows}) != len(rows):
            raise ValueError(f'{path.name}: repeated timestamp within response')
        yield key, rows


def run(apply):
    files = sorted(RAW_DIR.rglob('*.json'), key=lambda p: p.name, reverse=True)
    if not files:
        raise RuntimeError('No saved historical JSON files found.')
    print('OFFLINE HISTORICAL WEATHER REPLAY', flush=True)
    print('Mode:', 'INSERT MISSING ROWS' if apply else 'READ-ONLY AUDIT')
    with psycopg.connect(**get_db_config(), connect_timeout=10) as conn:
        if not apply:
            conn.read_only = True
        with conn.cursor() as cur:
            cur.execute('SELECT current_database()')
            print('Database:', cur.fetchone()[0])
            cur.execute(f'SELECT l.location_id, l.latitude, l.longitude FROM locations l WHERE {ELIGIBLE}')
            by_coord = defaultdict(list)
            by_id = {}
            for lid, lat, lon in cur:
                key = coordinate(lat, lon)
                by_coord[key].append(lid)
                by_id[lid] = key
            if not by_id:
                raise RuntimeError('No eligible locations.')
            cur.execute(f"""SELECT DISTINCT o.location_id, date_trunc('hour', o.observed_at)
                FROM observations o JOIN locations l ON l.location_id = o.location_id
                WHERE {ELIGIBLE}""")
            needed = defaultdict(set)
            for lid, hour in cur:
                needed[by_id[lid]].add((lid, hour))
            first = min(hour.date() for pairs in needed.values() for _, hour in pairs)
            last = max(hour.date() for pairs in needed.values() for _, hour in pairs)
            cur.execute('SELECT source_id, api_version FROM data_sources WHERE source_name=%s', (SOURCE_NAME,))
            source = cur.fetchone()
            if source and source[1] != SOURCE_VERSION:
                raise RuntimeError('Existing historical source version differs; no writes made.')
            sid = source[0] if source else None
            seen = defaultdict(set)
            unmatched = set()
            planned = 0
            # Validate all files first and compute unique location-hours, newest file first.
            for path in files:
                for key, rows in read_batch(path):
                    if key not in by_coord:
                        unmatched.add(key)
                        continue
                    for stamp, *_ in rows:
                        if first <= stamp.date() <= last and stamp not in seen[key]:
                            seen[key].add(stamp)
                            planned += len(by_coord[key])
            matched_hours = sum(sum(hour in seen[key] for _, hour in pairs) for key, pairs in needed.items())
            total_hours = sum(map(len, needed.values()))
            print('Historical JSON files validated:', len(files))
            print('Eligible database locations:', len(by_id))
            print('Coordinate groups with replayable hours:', sum(bool(v) for v in seen.values()))
            print('Unmatched raw coordinate groups:', len(unmatched))
            print('Sensor observation date range:', first, 'to', last)
            print('Unique weather location-hour rows available:', planned)
            print('Distinct eligible sensor location-hours:', total_hours)
            print('Sensor location-hours matched by saved weather:', matched_hours)
            print('Sensor location-hours without saved weather:', total_hours - matched_hours)
            if not apply:
                print('API requests: 0')
                print('Database writes: 0')
                print('READ-ONLY REPLAY AUDIT COMPLETED')
                return
            if not planned:
                raise RuntimeError('No weather rows available; nothing inserted.')
            if sid is None:
                cur.execute('INSERT INTO data_sources (source_name, api_version) VALUES (%s,%s) RETURNING source_id', (SOURCE_NAME, SOURCE_VERSION))
                sid = cur.fetchone()[0]
            # Only commit after all files have been validated. Each file is a batch.
            # Existing weather rows are preserved, even if newer than the archive.
            seen.clear()
            inserted = 0
            for index, path in enumerate(files, 1):
                batch = []
                for key, rows in read_batch(path):
                    if key not in by_coord:
                        continue
                    for stamp, *values in rows:
                        if not first <= stamp.date() <= last or stamp in seen[key]:
                            continue
                        seen[key].add(stamp)
                        batch.extend((lid, sid, stamp, *values) for lid in by_coord[key])
                if batch:
                    cur.executemany('''INSERT INTO weather_observations
                        (location_id, source_id, observed_at, temperature_2m,
                         relative_humidity_2m, wind_speed_10m, surface_pressure)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (location_id, source_id, observed_at) DO NOTHING''', batch)
                    inserted += cur.rowcount
                conn.commit()
                if index % 10 == 0 or index == len(files):
                    print(f'Files processed: {index}/{len(files)}; rows inserted: {inserted}', flush=True)
            print('Weather rows inserted:', inserted)
            print('API requests: 0')
            print('OFFLINE REPLAY COMPLETED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Insert missing historical rows into configured database')
    run(parser.parse_args().apply)
