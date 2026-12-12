import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "Step_4_Data_Transformation" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from update_historical_data import (
    decimal_value,
    get_or_create_location,
    _validate_record,
    parse_timestamp,
    upsert_measurements,
    upsert_sensor,
    upsert_observation,
)


class FakeCursor:
    def __init__(self, responses):
        self.responses = list(responses)
        self.executed = []

    def execute(self, query, params=None):
        self.executed.append((query, params))

    def fetchone(self):
        if not self.responses:
            return None
        return self.responses.pop(0)


class TestHistoricalDataHelpers(unittest.TestCase):
    def setUp(self):
        self.valid_record = {
            "id": 123,
            "timestamp": "2026-12-01T22:00:00Z",
            "sampling_rate": "60",
            "location": {"latitude": "48.5", "longitude": "9.2", "altitude": "250", "country": "DE"},
            "sensor": {"id": 1001, "sensor_type": {"name": "SDS011", "manufacturer": "Nova"}},
            "sensordatavalues": [{"value_type": "P1", "value": "2.5"}],
        }

    def test_record_prevalidation_accepts_valid_german_record(self):
        self.assertIsNone(_validate_record(self.valid_record))

    def test_record_prevalidation_rejects_invalid_sampling_rate(self):
        record = {**self.valid_record, "sampling_rate": "Infinity"}
        self.assertEqual(_validate_record(record), "invalid_sampling_rate")

    def test_record_prevalidation_rejects_invalid_altitude(self):
        record = {**self.valid_record, "location": {**self.valid_record["location"], "altitude": "NaN"}}
        self.assertEqual(_validate_record(record), "invalid_altitude")

    def test_record_prevalidation_rejects_invalid_measurement_structure(self):
        record = {**self.valid_record, "sensordatavalues": {"value": "1"}}
        self.assertEqual(_validate_record(record), "invalid_measurements_structure")

    def test_record_rejects_missing_measurements(self):
        record = self.valid_record.copy()
        record.pop("sensordatavalues")

        self.assertEqual(
            _validate_record(record),
            "missing_measurements_structure"
        )

    def test_record_rejects_none_measurements(self):
        record = {
            **self.valid_record,
            "sensordatavalues": None
        }

        self.assertEqual(
            _validate_record(record),
            "missing_measurements_structure"
        )

    def test_record_rejects_empty_measurements(self):
        record = {
            **self.valid_record,
            "sensordatavalues": []
        }

        self.assertEqual(
            _validate_record(record),
            "empty_measurements_list"
        )

    def test_record_rejects_all_invalid_measurements(self):
        record = {
            **self.valid_record,
            "sensordatavalues": [
                {"value_type": "P1", "value": "NaN"},
                {"value_type": "P2", "value": "Infinity"}
            ]
        }

        self.assertEqual(
            _validate_record(record),
            "no_valid_measurements"
        )

    def test_record_accepts_mixed_valid_and_invalid_measurements(self):
        record = {
            **self.valid_record,
            "sensordatavalues": [
                {"value_type": "P1", "value": "12.5"},
                {"value_type": "P2", "value": "NaN"}
            ]
        }

        self.assertIsNone(_validate_record(record))

    def test_record_prevalidation_rejects_raw_coordinate_outside_range(self):
        record = {**self.valid_record, "location": {**self.valid_record["location"], "latitude": "90.0000001"}}
        self.assertEqual(_validate_record(record), "coordinates_out_of_range")
    def test_decimal_rejects_non_finite_values(self):
        for value in ("NaN", "Infinity", "-Infinity", "bad"):
            with self.subTest(value=value):
                self.assertIsNone(decimal_value(value))

    def test_decimal_normalizes_database_precision(self):
        self.assertEqual(decimal_value("48.1234567", "0.000001"), Decimal("48.123457"))
        self.assertEqual(decimal_value("100.126", "0.01"), Decimal("100.13"))

    def test_timestamp_offsets_normalize_to_utc(self):
        self.assertEqual(
            parse_timestamp("2026-12-01T23:00:00+01:00"),
            datetime(2026, 12, 1, 22, 0, 0),
        )
        self.assertEqual(
            parse_timestamp("2026-12-01T22:00:00Z"),
            datetime(2026, 12, 1, 22, 0, 0),
        )

    def test_location_lookup_uses_step3_precision(self):
        cursor = FakeCursor([None, (42,)])
        location_id = get_or_create_location(cursor, {
            "latitude": "48.1234567",
            "longitude": "9.1234567",
            "altitude": "100.126",
            "country": "DE",
        })
        self.assertEqual(location_id, 42)
        self.assertEqual(cursor.executed[0][1], (
            Decimal("48.123457"), Decimal("9.123457"), Decimal("100.13")
        ))

    def test_repeated_normalized_location_reuses_existing_row(self):
        cursor = FakeCursor([(42,)])
        location_id = get_or_create_location(cursor, {
            "latitude": "48.1234567",
            "longitude": "9.1234567",
            "altitude": "100.126",
            "country": "DE",
        })
        self.assertEqual(location_id, 42)
        self.assertEqual(len(cursor.executed), 1)  # SELECT only; no duplicate INSERT.

    def test_location_rejects_placeholder_and_out_of_scope(self):
        cursor = FakeCursor([])
        self.assertIsNone(get_or_create_location(cursor, {"latitude": "0", "longitude": "0", "country": "DE"}))
        self.assertIsNone(get_or_create_location(cursor, {"latitude": "91", "longitude": "9", "country": "DE"}))
        self.assertIsNone(get_or_create_location(cursor, {"latitude": "48", "longitude": "9", "country": "FR"}))
        self.assertEqual(cursor.executed, [])

    def test_location_rejects_coordinates_rounding_to_placeholder(self):
        cursor = FakeCursor([])
        self.assertIsNone(get_or_create_location(cursor, {"latitude": "0.0000004", "longitude": "-0.0000004", "country": "DE"}))
        self.assertEqual(cursor.executed, [])

    def test_existing_sensor_is_reused_without_overwriting_location(self):
        cursor = FakeCursor([(9, "SDS011", "Nova", 44)])
        record = {"id": 123, "sensor": {"id": 1001, "sensor_type": {"name": "SDS011", "manufacturer": "Nova"}}}
        self.assertEqual(upsert_sensor(cursor, record, 2, 55, []), 9)
        self.assertIn("DO NOTHING", cursor.executed[0][0])
        self.assertNotIn("DO UPDATE", cursor.executed[0][0])

    def test_existing_observation_identity_is_reused(self):
        cursor = FakeCursor([(
            7, datetime(2026, 12, 1, 22, 0, 0), 12, 1001, Decimal("60"), 2
        )])
        record = {
            "id": 123,
            "timestamp": "2026-12-01T22:00:00Z",
            "sampling_rate": "60",
            "sensor": {"id": 1001},
        }
        self.assertEqual(upsert_observation(cursor, record, 3, 2, 12, []), 7)

    def test_observation_identity_conflict_is_not_overwritten(self):
        issues = []
        cursor = FakeCursor([(
            7, datetime(2026, 12, 1, 22, 0, 0), 12, 1001, Decimal("60"), 2
        )])
        record = {
            "id": 123,
            "timestamp": "2026-12-02T22:00:00Z",
            "sampling_rate": "60",
            "sensor": {"id": 1001},
        }
        self.assertIsNone(upsert_observation(cursor, record, 3, 2, 12, issues))
        self.assertEqual(issues[0]["reason"], "observation_identity_conflict")
        self.assertEqual(len(cursor.executed), 1)  # SELECT only; no UPDATE/INSERT.

    def test_observation_sensor_source_mismatch_is_not_reused(self):
        issues = []
        cursor = FakeCursor([(
            7, datetime(2026, 12, 1, 22, 0, 0), 12, 1001, Decimal("60"), 99
        )])
        record = {
            "id": 123,
            "timestamp": "2026-12-01T22:00:00Z",
            "sampling_rate": "60",
            "sensor": {"id": 1001},
        }
        self.assertIsNone(upsert_observation(cursor, record, 3, 2, 12, issues))
        self.assertEqual(issues[0]["reason"], "observation_identity_conflict")

    def test_measurement_conflict_is_preserved_and_reported(self):
        issues = []
        cursor = FakeCursor([None, (Decimal("2.0"),)])
        record = {"id": 123, "sensordatavalues": [{"value_type": "P1", "value": "3.0"}]}
        self.assertEqual(upsert_measurements(cursor, record, 7, issues), 0)
        self.assertEqual(issues[0]["reason"], "conflicting_measurement_value_preserved_existing")

    def test_new_measurement_is_inserted(self):
        cursor = FakeCursor([(101,)])
        record = {"id": 123, "sensordatavalues": [{"value_type": "P1", "value": "3.0"}]}
        self.assertEqual(upsert_measurements(cursor, record, 7, []), 1)

    def test_distinct_v2_measurement_types_can_be_added_to_same_observation(self):
        cursor = FakeCursor([(101,), (102,)])
        first = {"id": 123, "sensordatavalues": [{"value_type": "P1", "value": "3.0"}]}
        second = {"id": 123, "sensordatavalues": [{"value_type": "P2", "value": "1.5"}]}
        self.assertEqual(upsert_measurements(cursor, first, 7, []), 1)
        self.assertEqual(upsert_measurements(cursor, second, 7, []), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
