
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "Step_4_Data_Transformation" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from validate_data_quality import classify_results


class TestQualityValidation(unittest.TestCase):

    def test_informational_counts_are_not_quality_failures(self):
        statuses = classify_results({
            "Total observations": 56138,
            "Total measurements": 155954,
            "Total sensors": 200,
            "Total locations": 100,
        })

        self.assertTrue(
            all(status == "INFO" for status in statuses.values())
        )

    def test_pm_range_review_is_a_validation_check(self):
        check_name = "PM measurements outside review range (<0 or >1000)"

        statuses = classify_results({check_name: 1})

        self.assertEqual(statuses[check_name], "REVIEW")

    def test_zero_issues_pass_validation(self):
        statuses = classify_results({
            "Measurements with missing or non-finite values": 0,
            "Locations with invalid latitude": 0,
            "Locations with invalid longitude": 0,
            "Duplicate observations": 0,
            "Duplicate measurements": 0,
        })

        self.assertTrue(
            all(status == "PASS" for status in statuses.values())
        )

    def test_nonzero_issues_require_review(self):
        statuses = classify_results({
            "Placeholder (0,0) locations": 2,
            "PM measurements outside review range (<0 or >1000)": 5,
            "Measurements with missing or non-finite values": 1,
        })

        self.assertTrue(
            all(status == "REVIEW" for status in statuses.values())
        )

    def test_mixed_results_are_classified_independently(self):
        statuses = classify_results({
            "Total observations": 56138,
            "Measurements with missing or non-finite values": 0,
            "Placeholder (0,0) locations": 1,
        })

        self.assertEqual(statuses["Total observations"], "INFO")
        self.assertEqual(
            statuses["Measurements with missing or non-finite values"],
            "PASS",
        )
        self.assertEqual(
            statuses["Placeholder (0,0) locations"],
            "REVIEW",
        )

    def test_empty_results_return_empty_statuses(self):
        statuses = classify_results({})

        self.assertEqual(statuses, {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
