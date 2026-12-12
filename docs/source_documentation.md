# Data Source Documentation

## 1. Sources

### 1.1 Sensor.Community
The project uses:
- V1: `https://data.sensor.community/static/v1/data.json`
- V2: `https://data.sensor.community/static/v2/data.json`

The endpoints return nested JSON sensor records with identifiers, timestamps, sensor metadata, location, and measurement arrays. The project maps:
- P1 to PM10.
- P2 to PM2.5.
- Additional sensor fields such as temperature, humidity, and pressure are retained where available.

The raw responses are preserved before geographic filtering. Germany (`country == DE`) is the processing/database scope.

### 1.2 Open-Meteo Forecast (reference point)
Endpoint:
`https://api.open-meteo.com/v1/forecast`

Collects hourly `temperature_2m`, `relative_humidity_2m`, `wind_speed_10m` (km/h) and `surface_pressure` in UTC for one fixed reference point in Germany (48.53, 9.20), one UTC forecast day per request. Stored under the source `Open-Meteo Weather`.

### 1.3 Open-Meteo Historical Forecast (per sensor location)
Endpoint:
`https://historical-forecast-api.open-meteo.com/v1/forecast`

Collects the same four hourly variables from the ICON-D2 model for German sensor coordinates (latitude 47–56, longitude 5–16). Identical coordinates are grouped and normally batched 25 coordinate pairs per request; groups with complete hourly coverage are skipped. Stored under the source `Open-Meteo Historical Weather` (`HISTORICAL_ICON_D2`). Raw responses are saved in `data/raw/open_meteo_historical/`.

Open-Meteo weather is model-derived data, not a direct reading from each Sensor.Community device.

## 2. Collection and scheduling
Sensor.Community raw JSON snapshots are saved without applying the Germany filter at collection time. Step 3 applies the Germany scope when ingesting sensor observations.

The scheduled pipeline:
1. registers data sources;
2. collects V1/V2 snapshots;
3. ingests Germany-scoped sensor observations and measurements;
4. collects and upserts the reference-point Open-Meteo forecast;
5. collects and upserts historical weather for sensor locations for the latest completed UTC day.

The configured interval is 3,600 seconds (one hour). The scheduler targets this interval between cycle starts; if a cycle runs longer than the interval, the next cycle starts after the current cycle finishes.

Sensor.Community endpoints expose a recent five-minute window. An hourly polling schedule therefore does not guarantee that every sensor update is captured.

Update frequency and rate limits: Sensor.Community static files are refreshed continuously (five-minute window). Open-Meteo requests are controlled by a shared local budget ledger (`data/runtime/open_meteo_budget.sqlite3`) with internal limits of 450 estimated calls per minute, 4,500 per hour, 8,000 per day and 250,000 per 30 days. Cost is reserved before every HTTP attempt, including retries. See `Step_3_Automated_Ingestion/README_Step_3.md`, Section 6.

## 3. Current raw inventory
| Source | Files |
|---|---:|
| Sensor.Community V1 | 28 |
| Sensor.Community V2 | 27 |
| Open-Meteo Forecast (reference point) | 33 |
| Open-Meteo Historical Forecast batches | 345 |
| **Total** | **433** |

All included raw JSON files parse successfully.

## 4. Latest collection results
Three automated Docker cycles on 9 December 2026 (09:34, 10:34, 11:34 UTC):
| Metric | Cycle 1 | Cycle 2 | Cycle 3 | Total |
|---|---:|---:|---:|---:|
| Raw V1 records | 38,787 | 38,831 | 38,802 | 116,420 |
| Raw V2 records | 17,581 | 17,550 | 17,558 | 52,689 |
| New observations | 21,409 | 21,423 | 21,404 | 64,236 |
| New measurements | 56,014 | 55,875 | 55,937 | 167,826 |
| Insertion errors | 0 | 0 | 0 | 0 |
| Historical weather rows inserted/updated | 96 | 48 | 0 | 144 |
| Reference weather rows inserted/updated | 24 | 0 | 14 | 38 |

## 5. Provenance and data quality
Known issues and limitations:
1. Sensor types and manufacturers vary.
2. Some records omit measurement types or contain non-finite values.
3. Nested measurement arrays require flattening.
4. Repeated V2 identifiers may represent repeated or conflicting measurements.
5. V1/V2 observations can overlap. The project retains source identity and does not automatically discard cross-source records.
6. Sensor values can be abnormal and require quality review.
7. Raw snapshots contain global records; Germany filtering occurs in Step 3/Step 4.
8. Snapshots are point-in-time responses, not a complete historical archive.

The final transformation marked 8,118 measurement rows for review: 3,720 PM-range flags, 2,243 missing/non-finite values, 2,009 placeholder-coordinate rows, and 146 conflicting-measurement rows.

## 6. Weather coverage and limitations
The final database (`air_quality_final_after_step3_20261209_145816.dump`) contains 1,509,528 weather rows:
- 1,509,456 location-specific historical rows for 4,206 locations, 24 November – 8 December 2026;
- 72 reference-point forecast rows, 3 – 9 December 2026.

Limitations:
- Weather values are model-derived, not measured by the air-quality sensors.
- The scheduled historical window covers the latest completed UTC day; the current day may not have matching historical weather yet, and older gaps are not repaired automatically by the one-day window.
- Records outside the historical weather area (Germany, latitude 47–56, longitude 5–16) have no weather match.
- Reference-point forecasts can be revised between snapshots; earlier snapshots may hold prior forecast versions.

## 7. Responsible API usage
The collector uses a controlled hourly schedule and bounded retries with exponential backoff for transient GET failures. It respects `Retry-After` when supplied. Avoid unnecessary repeated API requests and consult the providers' current usage terms before changing collection frequency.

References:
- Sensor.Community API documentation: `https://github.com/opendata-stuttgart/meta/wiki/EN-APIs`
- Open-Meteo API documentation: `https://open-meteo.com/en/docs`
- Open-Meteo Historical Forecast API: `https://open-meteo.com/en/docs/historical-forecast-api`
- Open-Meteo terms: `https://open-meteo.com/en/terms`
