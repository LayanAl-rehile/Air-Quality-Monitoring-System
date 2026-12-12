
import sys
import unittest
import pandas as pd
import pandera.pandas as pa
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "Step_4_Data_Transformation" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from validation_schemas import measurement_schema


class TestPanderaSchemas(unittest.TestCase):

    def setUp(self):
        self.valid_data = pd.DataFrame({
            "record_id": [123],
            "sensor_id": [1001],
            "timestamp": ["2026-12-01 22:37:23"],
            "sampling_rate": [60.0],
            "latitude": [48.53],
            "longitude": [9.20],
            "altitude": [250.0],
            "country": ["DE"],
            "sensor_type": ["SDS011"],
            "manufacturer": ["Nova Fitness"],
            "measurement_id": [1.0],
            "measurement_type": ["P1"],
            "measurement_value": [12.5],
            "source_version": ["V2"],
            "source_filename": ["sensor_community_v2_sample.json"],
            "quality_status": ["valid"],
            "quality_issues": [""],
        })

    def test_valid_dataframe_passes(self):
        result = measurement_schema.validate(self.valid_data)
        self.assertEqual(len(result), 1)

    def test_missing_required_column_fails(self):
        data = self.valid_data.drop(columns=["sensor_id"])

        with self.assertRaises(pa.errors.SchemaError):
            measurement_schema.validate(data)

    def test_invalid_quality_status_fails(self):
        data = self.valid_data.copy()
        data.loc[0, "quality_status"] = "unknown"

        with self.assertRaises(pa.errors.SchemaError):
            measurement_schema.validate(data)

    def test_inconsistent_quality_status_fails(self):
        data = self.valid_data.copy()
        data.loc[0, "quality_status"] = "valid"
        data.loc[0, "quality_issues"] = "invalid_timestamp"

        with self.assertRaises(pa.errors.SchemaError):
            measurement_schema.validate(data)

    def test_needs_review_record_is_preserved(self):
        data = self.valid_data.copy()
        data.loc[0, "quality_status"] = "needs_review"
        data.loc[0, "quality_issues"] = "invalid_timestamp"
        data.loc[0, "measurement_value"] = None
        data.loc[0, "latitude"] = None

        result = measurement_schema.validate(data)

        self.assertEqual(len(result), 1)
        self.assertEqual(result.loc[0, "quality_status"], "needs_review")
        self.assertTrue(pd.isna(result.loc[0, "measurement_value"]))
        self.assertTrue(pd.isna(result.loc[0, "latitude"]))

    def test_invalid_source_version_fails(self):
        data = self.valid_data.copy()
        data.loc[0, "source_version"] = "V3"

        with self.assertRaises(pa.errors.SchemaError):
            measurement_schema.validate(data)

    def test_non_germany_record_fails(self):
        data = self.valid_data.copy()
        data.loc[0, "country"] = "NL"

        with self.assertRaises(pa.errors.SchemaError):
            measurement_schema.validate(data)

    def test_null_quality_issues_fails(self):
        data = self.valid_data.copy()
        data.loc[0, "quality_issues"] = None

        with self.assertRaises(pa.errors.SchemaError):
            measurement_schema.validate(data)

    def test_empty_source_filename_fails(self):
        data = self.valid_data.copy()
        data.loc[0, "source_filename"] = ""

        with self.assertRaises(pa.errors.SchemaError):
            measurement_schema.validate(data)

    def test_null_source_filename_fails(self):
        data = self.valid_data.copy()
        data.loc[0, "source_filename"] = None

        with self.assertRaises(pa.errors.SchemaError):
            measurement_schema.validate(data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
