import sys
import unittest
from decimal import Decimal
from pathlib import Path

STEP3_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STEP3_DIR))

from step3_validation import coordinates_are_valid, sampling_rate_is_valid


class TestStep3Validation(unittest.TestCase):
    def test_valid_coordinates(self):
        self.assertTrue(coordinates_are_valid(Decimal("48.5"), Decimal("9.2")))

    def test_out_of_range_coordinates(self):
        self.assertFalse(coordinates_are_valid(Decimal("91"), Decimal("9")))
        self.assertFalse(coordinates_are_valid(Decimal("48"), Decimal("181")))

    def test_placeholder_coordinates(self):
        self.assertFalse(coordinates_are_valid(Decimal("0"), Decimal("0")))

    def test_coordinates_that_round_to_placeholder(self):
        self.assertFalse(coordinates_are_valid(
            Decimal("0.0000004"), Decimal("-0.0000004"), Decimal("0.000000"), Decimal("-0.000000")
        ))

    def test_sampling_rate(self):
        self.assertTrue(sampling_rate_is_valid(None))
        self.assertTrue(sampling_rate_is_valid(Decimal("60")))
        self.assertFalse(sampling_rate_is_valid(Decimal("-1")))
        self.assertFalse(sampling_rate_is_valid(Decimal("NaN")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
