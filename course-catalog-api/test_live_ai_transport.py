"""Exercise the real OpenAI SDK against an in-process HTTP transport."""
import json
import unittest
from unittest.mock import patch

import httpx
import main
from config import settings
from fastapi import HTTPException
from openai import OpenAI


class LiveAITransportTests(unittest.TestCase):
    def sdk(self, handler):
        def create(**options):
            self.assertEqual(options["timeout"], 20)
            self.assertEqual(options["max_retries"], 1)
            return OpenAI(**options, base_url="https://sdk-test.invalid/v1",
                          http_client=httpx.Client(transport=httpx.MockTransport(handler)))
        return create

    def test_chat_payload_and_embedding_use_real_sdk(self):
        requests = []
        def handler(request):
            payload = json.loads(request.content)
            requests.append((request.url.path, payload))
            if request.url.path.endswith("/embeddings"):
                return httpx.Response(200, json={"object": "list", "model": "test",
                    "data": [{"object": "embedding", "index": 0, "embedding": [0.1, 0.2]}],
                    "usage": {"prompt_tokens": 1, "total_tokens": 1}})
            return httpx.Response(200, json={"id": "test", "object": "chat.completion", "created": 1,
                "model": "test", "choices": [{"index": 0, "message": {"role": "assistant", "content": "answer"},
                "finish_reason": "stop"}], "usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3}})
        with patch.object(settings, "ai_mode", "live"), patch.object(settings, "openai_api_key", "local-test"), \
             patch("openai.OpenAI", side_effect=self.sdk(handler)):
            self.assertEqual(main._complete("system rules", "untrusted question"), "answer")
            self.assertEqual(main._embed_text("public course"), [0.1, 0.2])
        self.assertEqual(requests[0][1]["messages"], [
            {"role": "system", "content": "system rules"},
            {"role": "user", "content": "untrusted question"}])
        self.assertEqual(requests[0][1]["max_completion_tokens"], 600)
        self.assertEqual(requests[1][1]["dimensions"], settings.embedding_dimensions)

    def test_provider_failures_retry_once_and_return_503(self):
        for status in (429, 500, "timeout"):
            with self.subTest(status=status):
                calls = []
                def handler(request, calls=calls, status=status):
                    calls.append(request)
                    if status == "timeout":
                        raise httpx.ReadTimeout("test timeout", request=request)
                    return httpx.Response(status, headers={"retry-after-ms": "1"},
                                          json={"error": {"message": "test error", "type": "test"}})
                with (
                    patch.object(settings, "ai_mode", "live"),
                    patch.object(settings, "openai_api_key", "local-test"),
                    patch("openai.OpenAI", side_effect=self.sdk(handler)),
                    self.assertRaises(HTTPException) as raised,
                ):
                    main._complete("system", "private question")
                self.assertEqual(raised.exception.status_code, 503)
                self.assertEqual(len(calls), 2)

    def test_live_without_key_is_unavailable(self):
        with patch.object(settings, "ai_mode", "live"), patch.object(settings, "openai_api_key", None):
            with self.assertRaises(HTTPException) as raised:
                main._embed_text("course")
            self.assertEqual(raised.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
