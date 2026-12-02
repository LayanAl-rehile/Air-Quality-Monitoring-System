import sys
import unittest
from pathlib import Path

# Allow importing the Step 4 transformation script
PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "Step_4_Data_Transformation" / "scripts"

sys.path.insert(0, str(SCRIPTS_DIR))

from transform_sensor_data import (
    transform_record,
    to_number,
    validate_timestamp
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
                "country": "DE"
            },
            "sensor": {
                "id": 1001,
                "sensor_type": {
                    "name": "SDS011",
                    "manufacturer": "Nova Fitness"
                }
            },
            "sensordatavalues": [
                {
                    "id": 1,
                    "value_type": "P1",
                    "value": "12.5"
                },
                {
                    "id": 2,
                    "value_type": "P2",
                    "value": "8.4"
                }
            ]
        }

    def test_numeric_conversion(self):
        self.assertEqual(to_number("12.5"), 12.5)
        self.assertIsNone(to_number("invalid"))

    def test_valid_timestamp(self):
        self.assertTrue(
            validate_timestamp("2026-12-01 22:37:23")
        )

    def test_invalid_timestamp(self):
        self.assertFalse(validate_timestamp("invalid-date"))

    def test_json_flattening(self):
        rows = transform_record(self.valid_record)

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["measurement_type"], "P1")
        self.assertEqual(rows[1]["measurement_type"], "P2")

    def test_valid_measurement(self):
        rows = transform_record(self.valid_record)

        self.assertEqual(rows[0]["quality_status"], "valid")

    def test_non_numeric_measurement(self):
        record = self.valid_record.copy()
        record["sensordatavalues"] = [
            {
                "id": 3,
                "value_type": "P1",
                "value": "not-a-number"
            }
        ]

        rows = transform_record(record)

        self.assertIsNone(rows[0]["measurement_value"])
        self.assertEqual(rows[0]["quality_status"], "needs_review")

    def test_invalid_coordinates(self):
        record = self.valid_record.copy()
        record["location"] = {
            "latitude": "120",
            "longitude": "200"
        }

        rows = transform_record(record)

        self.assertEqual(rows[0]["quality_status"], "needs_review")
        self.assertIn("invalid_latitude", rows[0]["quality_issues"])
        self.assertIn("invalid_longitude", rows[0]["quality_issues"])


if __name__ == "__main__":
    unittest.main(verbosity=2)