"""Flask API tests; all chat requests are forced into offline mode."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

import app as web


class ChatApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.environment = patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""},
        )
        self.environment.start()
        with web._state_lock:
            web.sessions.clear()
        with web._rate_lock:
            web.rate_windows.clear()
        self.client = web.app.test_client()

    def tearDown(self) -> None:
        self.environment.stop()

    def test_health_reports_offline_mode_and_model(self) -> None:
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["mode"], "offline")
        self.assertTrue(payload["model"])

    def test_index_is_served(self) -> None:
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"WorkRights Guide", response.data)
        response.close()

    def test_empty_message_returns_400(self) -> None:
        response = self.client.post("/api/chat", json={"message": "  "})
        self.assertEqual(response.status_code, 400)
        self.assertIn("message", response.get_json()["error"].casefold())

    def test_message_over_limit_returns_400(self) -> None:
        response = self.client.post(
            "/api/chat",
            json={"message": "x" * (web.MAX_MESSAGE_LENGTH + 1)},
        )
        self.assertEqual(response.status_code, 400)

    def test_session_id_is_returned_and_reused(self) -> None:
        first = self.client.post(
            "/api/chat",
            json={"message": "When should wages be paid?"},
        )
        self.assertEqual(first.status_code, 200)
        first_id = first.get_json()["session_id"]
        self.assertTrue(first_id)

        second = self.client.post(
            "/api/chat",
            json={
                "message": "What leave may apply?",
                "session_id": first_id,
            },
        )
        self.assertEqual(second.get_json()["session_id"], first_id)

    def test_three_topics_return_three_distinct_answers(self) -> None:
        questions = (
            "When should wages be paid?",
            "What leave may apply in Karnataka?",
            "What does POSH say about sexual harassment?",
        )
        session_id = None
        answers = []
        for question in questions:
            response = self.client.post(
                "/api/chat",
                json={"message": question, "session_id": session_id},
            )
            self.assertEqual(response.status_code, 200)
            payload = response.get_json()
            self.assertEqual(payload["mode"], "offline")
            session_id = payload["session_id"]
            answers.append(payload["answer"])

        self.assertEqual(len(set(answers)), 3)

    def test_reset_returns_a_fresh_session_id(self) -> None:
        first = self.client.post(
            "/api/chat",
            json={"message": "When should wages be paid?"},
        ).get_json()["session_id"]
        response = self.client.post(
            "/api/reset",
            json={"session_id": first},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.get_json()["session_id"], first)

    def test_rate_limit_uses_forwarded_ip(self) -> None:
        headers = {"X-Forwarded-For": "203.0.113.8"}
        for _ in range(web.RATE_LIMIT):
            response = self.client.post(
                "/api/chat",
                json={"message": "Should I sue?"},
                headers=headers,
            )
            self.assertEqual(response.status_code, 200)
        limited = self.client.post(
            "/api/chat",
            json={"message": "Should I sue?"},
            headers=headers,
        )
        self.assertEqual(limited.status_code, 429)

    def test_session_store_evicts_oldest_at_capacity(self) -> None:
        created_ids = []
        for index in range(web.MAX_SESSIONS + 1):
            session_id, _session = web._new_session()
            created_ids.append(session_id)
        self.assertEqual(len(web.sessions), web.MAX_SESSIONS)
        self.assertNotIn(created_ids[0], web.sessions)
        self.assertIn(created_ids[-1], web.sessions)

    def test_gemini_exception_type_is_returned(self) -> None:
        with patch("chatbot.get_api_key", return_value="test-key"):
            with patch(
                "google.genai.Client",
                side_effect=ValueError("test failure"),
            ):
                response = self.client.post(
                    "/api/chat",
                    json={"message": "When should wages be paid?"},
                )
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "ValueError",
            response.get_json()["answer"],
        )

    def test_unmatched_workplace_question_still_uses_gemini(self) -> None:
        with patch("chatbot.get_api_key", return_value="test-key"):
            with patch(
                "chatbot._gemini_answer",
                return_value="General points; verify applicable rules.",
            ) as generate:
                result = web.reply("What about workplace quantum gardening?")
        generate.assert_called_once()
        self.assertEqual(generate.call_args.args[1], [])
        self.assertEqual(result["mode"], "gemini")
        self.assertIn("not legal advice", result["answer"].casefold())


if __name__ == "__main__":
    unittest.main()
