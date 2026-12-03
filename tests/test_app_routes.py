import unittest
from datetime import date
from unittest.mock import MagicMock, patch

import app as app_module
from modules import service_manager


class AppRouteTests(unittest.TestCase):
    def setUp(self):
        self.original_database_ready = app_module._database_ready
        app_module._database_ready = True
        self.client = app_module.app.test_client()

    def tearDown(self):
        app_module._database_ready = self.original_database_ready

    def test_health_reports_connected_database(self):
        connection = MagicMock()
        connection_context = MagicMock()
        connection_context.__enter__.return_value = connection

        with patch.object(
            app_module, "get_connection", return_value=connection_context
        ):
            response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"status": "ok", "db": "connected"},
        )
        connection.execute.assert_called_once_with("SELECT 1")

    def test_health_reports_database_unavailable(self):
        with patch.object(
            app_module,
            "get_connection",
            side_effect=ValueError("database is not configured"),
        ):
            response = self.client.get("/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"status": "error", "db": "disconnected"},
        )

    def test_token_response_contains_estimated_queue_position(self):
        token = {"id": 41, "token_label": "T-041", "category": "General"}
        with (
            patch.object(app_module, "generate_token", return_value=token),
            patch.object(app_module, "get_queue_position", return_value=3),
        ):
            response = self.client.post(
                "/api/tokens",
                json={"category": "General"},
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["queue_position"], 3)

    def test_waiting_status_includes_each_queue_position(self):
        waiting = [
            {"id": 21, "token_label": "T-021"},
            {"id": 22, "token_label": "T-022"},
        ]
        with (
            patch.object(app_module, "get_daily_analytics", return_value={}),
            patch.object(app_module, "get_waiting_queue", return_value=waiting),
            patch.object(app_module, "get_current_token", return_value=None),
            patch.object(app_module, "get_next_tokens", return_value=[]),
        ):
            response = self.client.get("/api/status")

        self.assertEqual(
            [token["queue_position"] for token in response.get_json()["waiting"]],
            [1, 2],
        )

    def test_history_filters_by_requested_date(self):
        with patch.object(
            app_module, "get_service_history", return_value=[]
        ) as history:
            response = self.client.get("/api/history?date=2026-04-15")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["date"], "2026-04-15")
        history.assert_called_once_with(date(2026, 4, 15))

    def test_history_rejects_invalid_date(self):
        with patch.object(app_module, "get_service_history") as history:
            response = self.client.get("/api/history?date=not-a-date")

        self.assertEqual(response.status_code, 400)
        history.assert_not_called()

    def test_history_page_defaults_to_today(self):
        response = self.client.get("/history")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            f'value="{app_module.local_today().isoformat()}"',
            response.get_data(as_text=True),
        )

    def test_history_query_uses_date_parameter(self):
        connection = MagicMock()
        connection_context = MagicMock()
        connection_context.__enter__.return_value = connection

        with patch.object(
            service_manager, "get_connection", return_value=connection_context
        ):
            service_manager.get_service_history(date(2026, 4, 15))

        query, parameters = connection.execute.call_args.args
        self.assertIn("service_history.action_time::date = %s", query)
        self.assertEqual(parameters, (date(2026, 4, 15),))


if __name__ == "__main__":
    unittest.main()
