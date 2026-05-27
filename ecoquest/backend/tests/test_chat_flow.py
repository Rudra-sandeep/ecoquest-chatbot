import os
import uuid
import unittest
from fastapi.testclient import TestClient

# Force deterministic local fallback for tests.
os.environ["CHAT_AI_API_KEY"] = "your_api_key_here"

from main import app  # noqa: E402
from utils.db import SessionLocal, get_or_create_progress  # noqa: E402


class ChatFlowTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.user_id = f"test-{uuid.uuid4().hex[:8]}"
        self.session_id = f"session-{uuid.uuid4().hex[:8]}"

    def _chat(self, message, topic=None, mode="guided"):
        payload = {
            "user_id": self.user_id,
            "session_id": self.session_id,
            "topic": topic,
            "mode": mode,
            "message": message,
        }
        response = self.client.post("/api/v1/chat/message", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_wrong_answer_does_not_advance(self):
        start = self._chat("start solar")
        self.assertEqual(start["topic"], "solar")
        before_module = start["current_module_index"]
        before_lesson = start["current_lesson_index"]

        wrong = self._chat("definitely wrong", topic="solar")
        self.assertFalse(wrong["is_correct"])
        self.assertFalse(wrong["advanced"])
        self.assertEqual(before_module, wrong["current_module_index"])
        self.assertEqual(before_lesson, wrong["current_lesson_index"])

    def test_correct_answer_advances(self):
        self._chat("start wind")
        db = SessionLocal()
        progress = get_or_create_progress(db, self.user_id, "wind")
        answer = progress.last_correct_answer
        db.close()

        result = self._chat(answer, topic="wind")
        self.assertTrue(result["is_correct"])
        self.assertTrue(result["advanced"])

    def test_recap_and_hint_commands(self):
        self._chat("start hydro")
        recap = self._chat("recap", topic="hydro")
        hint = self._chat("hint", topic="hydro")
        self.assertEqual(recap["next_prompt_type"], "recap")
        self.assertEqual(hint["next_prompt_type"], "hint")

    def test_small_talk_does_not_count_as_wrong_answer(self):
        start = self._chat("start solar")
        before_module = start["current_module_index"]
        before_lesson = start["current_lesson_index"]

        chat = self._chat("how are you", topic="solar")
        self.assertIsNone(chat["is_correct"])
        self.assertFalse(chat["advanced"])
        self.assertEqual(chat["next_prompt_type"], "chat")
        self.assertEqual(before_module, chat["current_module_index"])
        self.assertEqual(before_lesson, chat["current_lesson_index"])
        self.assertTrue(len(chat["reply"]) > 20)

    def test_explain_request_stays_in_guided_flow(self):
        start = self._chat("start solar")
        before_module = start["current_module_index"]
        before_lesson = start["current_lesson_index"]

        explain = self._chat("i want to know more about solar", topic="solar")
        self.assertIsNone(explain["is_correct"])
        self.assertFalse(explain["advanced"])
        self.assertEqual(explain["next_prompt_type"], "chat")
        self.assertEqual(before_module, explain["current_module_index"])
        self.assertEqual(before_lesson, explain["current_lesson_index"])

    def test_chat_mode_returns_chat_without_quiz_scoring(self):
        response = self._chat("what is solar energy in simple terms", topic="solar", mode="chat")
        self.assertEqual(response["next_prompt_type"], "chat")
        self.assertEqual(response["mode"], "chat")
        self.assertIsNone(response["is_correct"])
        self.assertFalse(response["advanced"])

    def test_reset_track_command(self):
        self._chat("start solar")
        reset = self._chat("reset track", topic="solar")
        self.assertEqual(reset["current_module_index"], 0)
        self.assertEqual(reset["current_lesson_index"], 0)

    def test_geothermal_topic_progress(self):
        response = self.client.get("/api/v1/progress/geothermal", params={"user_id": self.user_id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["topic"], "geothermal")


if __name__ == "__main__":
    unittest.main()
