
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

import requests
import src.ingest_sensor_data as collector


class TestSensorIngestionRetry(unittest.TestCase):

    # Test 1: Retry after connection error
    @patch("src.ingest_sensor_data.time.sleep")
    @patch("src.ingest_sensor_data.requests.Session")
    def test_retries_after_connection_error(
        self,
        mock_session,
        mock_sleep
    ):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = [
            {"sensor": {"id": 123}, "value": "12.5"}
        ]

        session_instance = MagicMock()
        session_instance.get.side_effect = [
            requests.exceptions.ConnectionError(
                "Simulated connection failure"
            ),
            response
        ]

        mock_session.return_value.__enter__.return_value = (
            session_instance
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(
                collector,
                "RAW_DIR",
                Path(temp_dir)
            ):
                result = collector.ingest_source(
                    "V1",
                    "https://example.test/data.json"
                )

                self.assertTrue(result)
                self.assertEqual(
                    session_instance.get.call_count,
                    2
                )
                mock_sleep.assert_called_once_with(2)

                saved_files = list(
                    Path(temp_dir).glob("*.json")
                )
                self.assertEqual(len(saved_files), 1)

                with open(
                    saved_files[0],
                    "r",
                    encoding="utf-8"
                ) as file:
                    saved_data = json.load(file)

                self.assertEqual(
                    saved_data,
                    [{"sensor": {"id": 123}, "value": "12.5"}]
                )

                self.assertFalse(
                    list(Path(temp_dir).glob("*.partial"))
                )

    # Test 2: All retry attempts fail
    @patch("src.ingest_sensor_data.time.sleep")
    @patch("src.ingest_sensor_data.requests.Session")
    def test_returns_false_after_all_attempts_fail(
        self,
        mock_session,
        mock_sleep
    ):
        session_instance = MagicMock()
        session_instance.get.side_effect = [
            requests.exceptions.ConnectionError("Failure 1"),
            requests.exceptions.ConnectionError("Failure 2"),
            requests.exceptions.ConnectionError("Failure 3"),
            requests.exceptions.ConnectionError("Failure 4"),
        ]

        mock_session.return_value.__enter__.return_value = (
            session_instance
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(
                collector,
                "RAW_DIR",
                Path(temp_dir)
            ):
                result = collector.ingest_source(
                    "V1",
                    "https://example.test/data.json"
                )

                self.assertFalse(result)
                self.assertEqual(
                    session_instance.get.call_count,
                    4
                )

                self.assertEqual(
                    [
                        call.args[0]
                        for call in mock_sleep.call_args_list
                    ],
                    [2, 4, 8]
                )

                self.assertEqual(
                    list(Path(temp_dir).iterdir()),
                    []
                )

    # Test 3: Respect HTTP 429 Retry-After header
    @patch("src.ingest_sensor_data.time.sleep")
    @patch("src.ingest_sensor_data.requests.Session")
    def test_respects_retry_after_header(
        self,
        mock_session,
        mock_sleep
    ):
        rate_limit_response = Mock()
        rate_limit_response.status_code = 429
        rate_limit_response.headers = {"Retry-After": "7"}

        rate_limit_response.raise_for_status.side_effect = (
            requests.exceptions.HTTPError(
                response=rate_limit_response
            )
        )

        success_response = Mock()
        success_response.raise_for_status.return_value = None
        success_response.json.return_value = [
            {"sensor": {"id": 456}, "value": "15.2"}
        ]

        session_instance = MagicMock()
        session_instance.get.side_effect = [
            rate_limit_response,
            success_response
        ]

        mock_session.return_value.__enter__.return_value = (
            session_instance
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(
                collector,
                "RAW_DIR",
                Path(temp_dir)
            ):
                result = collector.ingest_source(
                    "V1",
                    "https://example.test/data.json"
                )

                self.assertTrue(result)
                self.assertEqual(
                    session_instance.get.call_count,
                    2
                )
                mock_sleep.assert_called_once_with(7)

                saved_files = list(
                    Path(temp_dir).glob("*.json")
                )
                self.assertEqual(len(saved_files), 1)

    # Test 4: Retry after invalid API response
    @patch("src.ingest_sensor_data.time.sleep")
    @patch("src.ingest_sensor_data.requests.Session")
    def test_retries_after_invalid_api_response(
        self,
        mock_session,
        mock_sleep
    ):
        invalid_response = Mock()
        invalid_response.raise_for_status.return_value = None
        invalid_response.json.return_value = {
            "error": "Unexpected response format"
        }

        valid_response = Mock()
        valid_response.raise_for_status.return_value = None
        valid_response.json.return_value = [
            {"sensor": {"id": 789}, "value": "18.5"}
        ]

        session_instance = MagicMock()
        session_instance.get.side_effect = [
            invalid_response,
            valid_response
        ]

        mock_session.return_value.__enter__.return_value = (
            session_instance
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(
                collector,
                "RAW_DIR",
                Path(temp_dir)
            ):
                result = collector.ingest_source(
                    "V1",
                    "https://example.test/data.json"
                )

                self.assertTrue(result)
                self.assertEqual(
                    session_instance.get.call_count,
                    2
                )
                mock_sleep.assert_called_once_with(2)

                saved_files = list(
                    Path(temp_dir).glob("*.json")
                )
                self.assertEqual(len(saved_files), 1)

                with open(
                    saved_files[0],
                    "r",
                    encoding="utf-8"
                ) as file:
                    saved_data = json.load(file)

                self.assertEqual(
                    saved_data,
                    [{"sensor": {"id": 789}, "value": "18.5"}]
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
