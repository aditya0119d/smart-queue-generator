import unittest
from unittest.mock import MagicMock, patch

from modules import analytics, queue_manager


class QueuePerformanceTests(unittest.TestCase):
    def test_wait_estimate_accounts_for_current_and_waiting_tokens(self):
        self.assertEqual(
            queue_manager.estimate_wait_seconds(3, True, 240),
            720,
        )
        self.assertEqual(
            queue_manager.estimate_wait_seconds(1, False, 240),
            0,
        )
        self.assertIsNone(
            queue_manager.estimate_wait_seconds(2, False, None)
        )

    def test_queue_snapshot_uses_one_database_query_and_adds_estimates(self):
        connection = MagicMock()
        connection.execute.return_value.fetchone.return_value = {
            "waiting": [
                {"id": 11, "queue_position": 1},
                {"id": 12, "queue_position": 2},
            ],
            "current": {"id": 10},
            "daily": {"total_tokens": 3, "waiting": 2},
            "average_service_seconds": 180,
        }
        connection_context = MagicMock()
        connection_context.__enter__.return_value = connection

        with patch.object(
            queue_manager, "get_connection", return_value=connection_context
        ):
            snapshot = queue_manager.get_queue_snapshot()

        self.assertEqual(connection.execute.call_count, 1)
        self.assertEqual(
            [token["estimated_wait_seconds"] for token in snapshot["waiting"]],
            [180, 360],
        )
        self.assertEqual(snapshot["next"], snapshot["waiting"])

    def test_analytics_snapshot_uses_one_database_query(self):
        connection = MagicMock()
        connection.execute.return_value.fetchone.return_value = {
            "daily": {"total_tokens": 4},
            "categories": [{"category": "General", "total_tokens": 4}],
            "average_service_seconds": 125.456,
            "hourly": [{"hour": 12, "total_tokens": 4}],
        }
        connection_context = MagicMock()
        connection_context.__enter__.return_value = connection

        with patch.object(
            analytics, "get_connection", return_value=connection_context
        ):
            snapshot = analytics.get_analytics_snapshot()

        self.assertEqual(connection.execute.call_count, 1)
        self.assertEqual(snapshot["average_service_seconds"], 125.46)


if __name__ == "__main__":
    unittest.main()
