import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "Step_4_Data_Transformation" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from transform_sensor_data import (
    normalize_timestamp,
    to_number,
    transform_record,
    validate_timestamp,
)


class TestDataTransformation(unittest.TestCase):
    def setUp(self):
        self.valid_record = {
            "id": 12345,
            "timestamp": "2026-12-01 22:37:23",
            "sampling_rate": "60",
            "location": {
                "latitude": "48.53",
                "longitude": "9.20",
                "altitude": "250",
                "country": "DE",
            },
            "sensor": {
                "id": 1001,
                "sensor_type": {"name": "SDS011", "manufacturer": "Nova Fitness"},
            },
            "sensordatavalues": [
                {"id": 1, "value_type": "P1", "value": "12.5"},
                {"id": 2, "value_type": "P2", "value": "8.4"},
            ],
        }

    def test_numeric_conversion(self):
        self.assertEqual(to_number("12.5"), 12.5)
        self.assertIsNone(to_number("invalid"))

    def test_nan_and_infinity_rejected(self):
        for value in ("NaN", "Infinity", "-Infinity", float("nan"), float("inf")):
            with self.subTest(value=value):
                self.assertIsNone(to_number(value))

    def test_valid_timestamp(self):
        self.assertTrue(validate_timestamp("2026-12-01 22:37:23"))

    def test_invalid_timestamp(self):
        self.assertFalse(validate_timestamp("invalid-date"))

    def test_timezone_offsets_normalize_to_same_utc_instant(self):
        plus = normalize_timestamp("2026-12-01T23:00:00+01:00")
        utc = normalize_timestamp("2026-12-01T22:00:00Z")
        minus = normalize_timestamp("2026-12-01T17:00:00-05:00")
        self.assertEqual(plus, utc)
        self.assertEqual(minus, utc)

    def test_json_flattening_and_provenance(self):
        rows = transform_record(self.valid_record, "V2", "sensor_community_v2_sample.json")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["measurement_type"], "P1")
        self.assertEqual(rows[1]["measurement_type"], "P2")
        self.assertEqual(rows[0]["source_version"], "V2")
        self.assertEqual(rows[0]["source_filename"], "sensor_community_v2_sample.json")

    def test_valid_measurement(self):
        rows = transform_record(self.valid_record)
        self.assertEqual(rows[0]["quality_status"], "valid")

    def test_non_numeric_measurement(self):
        record = {**self.valid_record, "sensordatavalues": [{"id": 3, "value_type": "P1", "value": "not-a-number"}]}
        rows = transform_record(record)
        self.assertIsNone(rows[0]["measurement_value"])
        self.assertEqual(rows[0]["quality_status"], "needs_review")

    def test_non_finite_measurement_needs_review(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value):
                record = {**self.valid_record, "sensordatavalues": [{"value_type": "P1", "value": value}]}
                row = transform_record(record)[0]
                self.assertIsNone(row["measurement_value"])
                self.assertEqual(row["quality_status"], "needs_review")
                self.assertIn("missing_or_non_finite_value", row["quality_issues"])

    def test_invalid_coordinates(self):
        record = {**self.valid_record, "location": {"latitude": "120", "longitude": "200", "country": "DE"}}
        rows = transform_record(record)
        self.assertEqual(rows[0]["quality_status"], "needs_review")
        self.assertIn("invalid_latitude", rows[0]["quality_issues"])
        self.assertIn("invalid_longitude", rows[0]["quality_issues"])

    def test_placeholder_coordinates_need_review(self):
        record = {**self.valid_record, "location": {"latitude": "0", "longitude": "0", "country": "DE"}}
        row = transform_record(record)[0]
        self.assertIn("placeholder_coordinates", row["quality_issues"])
        self.assertEqual(row["quality_status"], "needs_review")

    def test_out_of_scope_country_needs_review(self):
        record = {**self.valid_record, "location": {**self.valid_record["location"], "country": "FR"}}
        row = transform_record(record)[0]
        self.assertIn("outside_project_country_scope", row["quality_issues"])

    def test_oversized_measurement_type_needs_review(self):
        record = {**self.valid_record, "sensordatavalues": [{"value_type": "X" * 51, "value": "1"}]}
        row = transform_record(record)[0]
        self.assertIn("measurement_type_exceeds_50_characters", row["quality_issues"])

    def test_negative_pm_measurement_needs_review(self):
        record = {
            **self.valid_record,
            "sensordatavalues": [{"id": 3, "value_type": "P2", "value": "-0.1"}],
        }
        row = transform_record(record)[0]
        self.assertEqual(row["quality_status"], "needs_review")
        self.assertIn("pm_value_outside_review_range", row["quality_issues"])

    def test_extreme_pm_measurement_needs_review(self):
        record = {
            **self.valid_record,
            "sensordatavalues": [{"id": 4, "value_type": "P1", "value": "1200"}],
        }
        row = transform_record(record)[0]
        self.assertEqual(row["quality_status"], "needs_review")
        self.assertIn("pm_value_outside_review_range", row["quality_issues"])

    def test_non_pm_measurement_is_not_subject_to_pm_range_rule(self):
        record = {
            **self.valid_record,
            "sensordatavalues": [{"id": 5, "value_type": "temperature", "value": "-5"}],
        }
        row = transform_record(record)[0]
        self.assertEqual(row["quality_status"], "valid")

    def test_negative_sampling_rate_needs_review(self):
        record = {**self.valid_record, "sampling_rate": "-1"}
        row = transform_record(record)[0]
        self.assertIn("negative_sampling_rate", row["quality_issues"])

    def test_coordinates_that_round_to_zero_are_rejected(self):
        record = {**self.valid_record, "location": {"latitude": "0.0000004", "longitude": "-0.0000004", "country": "DE"}}
        row = transform_record(record)[0]
        self.assertIn("placeholder_coordinates_after_rounding", row["quality_issues"])
        self.assertEqual(row["quality_status"], "needs_review")

    def test_invalid_optional_numeric_fields_need_review(self):
        record = {**self.valid_record, "sampling_rate": "Infinity", "location": {**self.valid_record["location"], "altitude": "NaN"}}
        row = transform_record(record)[0]
        self.assertIn("invalid_sampling_rate", row["quality_issues"])
        self.assertIn("invalid_altitude", row["quality_issues"])

    def test_invalid_record_id(self):
        record = {**self.valid_record, "id": "abc"}
        row = transform_record(record)[0]

        self.assertIn("invalid_record_id", row["quality_issues"])
        self.assertEqual(row["quality_status"], "needs_review")

    def test_zero_and_negative_record_ids(self):
        for record_id in (0, -1, "-5"):
            with self.subTest(record_id=record_id):
                record = {**self.valid_record, "id": record_id}
                row = transform_record(record)[0]
                self.assertIn("invalid_record_id", row["quality_issues"])

    def test_invalid_sensor_id(self):
        record = {
            **self.valid_record,
            "sensor": {**self.valid_record["sensor"], "id": "abc"}
        }
        row = transform_record(record)[0]

        self.assertIn("invalid_sensor_id", row["quality_issues"])
        self.assertEqual(row["quality_status"], "needs_review")

    def test_zero_and_negative_sensor_ids(self):
        for sensor_id in (0, -1, "-5"):
            with self.subTest(sensor_id=sensor_id):
                record = {
                    **self.valid_record,
                    "sensor": {**self.valid_record["sensor"], "id": sensor_id}
                }
                row = transform_record(record)[0]
                self.assertIn("invalid_sensor_id", row["quality_issues"])

    def test_missing_record_and_sensor_ids(self):
        record = {
            **self.valid_record,
            "id": None,
            "sensor": {**self.valid_record["sensor"], "id": None}
        }
        row = transform_record(record)[0]

        self.assertIn("missing_record_id", row["quality_issues"])
        self.assertIn("missing_sensor_id", row["quality_issues"])

    def test_valid_numeric_string_ids(self):
        record = {
            **self.valid_record,
            "id": "12345",
            "sensor": {**self.valid_record["sensor"], "id": "1001"}
        }
        row = transform_record(record)[0]

        self.assertEqual(row["quality_status"], "valid")

    def test_missing_location_needs_review(self):
        record = {**self.valid_record, "location": None}

        row = transform_record(record)[0]

        self.assertEqual(row["quality_status"], "needs_review")
        self.assertIn("invalid_latitude", row["quality_issues"])
        self.assertIn("invalid_longitude", row["quality_issues"])
        self.assertIn("outside_project_country_scope", row["quality_issues"])

    def test_missing_sensor_needs_review(self):
        record = {**self.valid_record, "sensor": None}

        row = transform_record(record)[0]

        self.assertEqual(row["quality_status"], "needs_review")
        self.assertIn("missing_sensor_id", row["quality_issues"])

    def test_invalid_nested_structures_are_handled(self):
        record = {
            **self.valid_record,
            "location": "invalid",
            "sensor": "invalid",
        }

        row = transform_record(record)[0]

        self.assertEqual(row["quality_status"], "needs_review")
        self.assertIn("invalid_latitude", row["quality_issues"])
        self.assertIn("missing_sensor_id", row["quality_issues"])

    def test_non_list_measurements_returns_empty_rows(self):
        record = {
            **self.valid_record,
            "sensordatavalues": "invalid",
        }

        rows = transform_record(record)

        self.assertEqual(rows, [])

    def test_non_dictionary_measurements_are_skipped(self):
        record = {
            **self.valid_record,
            "sensordatavalues": [
                "invalid",
                None,
                {"id": 1, "value_type": "P1", "value": "12.5"},
            ],
        }

        rows = transform_record(record)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["measurement_type"], "P1")

    def test_empty_measurements_returns_empty_rows(self):
        record = {
            **self.valid_record,
            "sensordatavalues": [],
        }

        rows = transform_record(record)

        self.assertEqual(rows, [])

if __name__ == "__main__":
    unittest.main(verbosity=2)
