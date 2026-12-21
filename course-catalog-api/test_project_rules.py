"""Regression checks for rules that must not depend on an external AI provider."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import main
import services
import video_processing
from certificate_codes import normalize_code
from fastapi import HTTPException
from pydantic import ValidationError


class ProjectRulesTest(unittest.TestCase):
    def test_similar_courses_reads_only_stored_vectors(self):
        first = SimpleNamespace(id="first", title="First")
        second = SimpleNamespace(id="second", title="Second")
        entries = [
            (first, SimpleNamespace(content_hash="ok", embedding=[1.0, 0.0])),
            (second, SimpleNamespace(content_hash="ok", embedding=[1.0, 0.0])),
        ]
        db = MagicMock()
        db.get.return_value = first
        db.execute.return_value.all.return_value = entries
        with patch.object(main, "_embed_text", side_effect=AssertionError("network call")), \
             patch.object(main, "content_hash", return_value="ok"):
            result = main.similar_courses("first", db, 4)
        self.assertEqual([item["courseId"] for item in result], ["second"])

    def test_live_without_key_returns_503(self):
        with patch.object(main.settings, "ai_mode", "live"), patch.object(main.settings, "openai_api_key", None):
            for call in (lambda: main._embed_text("test"), lambda: main._complete("system", "question")):
                with self.assertRaises(HTTPException) as error:
                    call()
                self.assertEqual(error.exception.status_code, 503)

    def test_invalid_recommendations_are_rejected(self):
        with self.assertRaises(ValidationError):
            main.ModelRecommendations.model_validate({"recommendations": [{"courseId": "x", "reason": "a" * 301}]})

    def test_live_chat_separates_instructions_and_user_data(self):
        with patch.object(main.settings, "ai_mode", "live"), patch.object(main.settings, "openai_api_key", "unit-test"), \
             patch("openai.OpenAI") as factory:
            chat = factory.return_value.chat.completions.create
            chat.return_value = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="answer"))], usage=None)
            self.assertEqual(main._complete("system instructions", "user data"), "answer")
            self.assertEqual(factory.call_args.kwargs["timeout"], 20)
            self.assertEqual(factory.call_args.kwargs["max_retries"], 1)
            self.assertEqual(chat.call_args.kwargs["messages"], [
                {"role": "system", "content": "system instructions"},
                {"role": "user", "content": "user data"},
            ])
            self.assertLessEqual(chat.call_args.kwargs["max_completion_tokens"], 600)

    def test_live_provider_failure_is_unavailable(self):
        with patch.object(main.settings, "ai_mode", "live"), patch.object(main.settings, "openai_api_key", "unit-test"), \
             patch("openai.OpenAI", side_effect=RuntimeError("provider failure")):
            for call in (lambda: main._embed_text("test"), lambda: main._complete("system", "question")):
                with self.assertRaises(HTTPException) as error:
                    call()
                self.assertEqual(error.exception.status_code, 503)

    def test_failed_video_is_removed(self):
        lesson = SimpleNamespace(video_key="bad.mp4", video_status="processing", video_codec=None, poster_key=None)
        db = MagicMock()
        db.get.return_value = lesson
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "bad.mp4"
            source.write_bytes(b"invalid")
            with patch.object(video_processing, "VIDEO_DIR", Path(directory)), \
                 patch.object(video_processing, "SessionLocal") as session, \
                 patch.object(video_processing.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "ffprobe")):
                session.return_value.__enter__.return_value = db
                video_processing.process_video_file(1, "bad.mp4")
            self.assertFalse(source.exists())
            self.assertEqual(lesson.video_status, "failed")
            self.assertIsNone(lesson.video_key)

    def test_rate_limit_is_per_user(self):
        with patch.dict(services._ai_requests, {}, clear=True):
            self.assertTrue(all(services.consume_ai_request(123456) for _ in range(10)))
            self.assertFalse(services.consume_ai_request(123456))
            self.assertTrue(services.consume_ai_request(123457))

    def test_certificate_codes_preserve_case(self):
        self.assertEqual(normalize_code("AbCdEf0123456789_-abcd"), "AbCdEf0123456789_-abcd")
        self.assertEqual(normalize_code("web-" + "a" * 32), "WEB-" + "A" * 32)
        self.assertIsNone(normalize_code("../invalid"))


if __name__ == "__main__":
    unittest.main()
