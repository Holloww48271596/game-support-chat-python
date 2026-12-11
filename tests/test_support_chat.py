import unittest

from src.support_chat import ChatSession, InfraiClient, LiveEvent, ModerationQueueItem, PlayerAsset, finish_session


class FinishSessionTest(unittest.TestCase):
    def test_leaving_visitor_gets_the_same_session_transcript(self) -> None:
        calls = []

        def transport(method, path, body, headers):
            calls.append((method, path, body, headers))
            return 200, {"ok": True, "data": {"message_id": "msg-17"}, "error": None, "metadata": {}}

        session = ChatSession(
            "player-support-42", "player-42", PlayerAsset("asset-17", "player-42", "Sky Harbor skin"),
            LiveEvent("support-opened", "player-support-42", "Needs asset review"),
            ModerationQueueItem("moderation-17", "asset-17", "player requested review"),
        )
        result = finish_session(InfraiClient("test-key", transport=transport), session, "player@example.com", True)

        self.assertEqual(result["message_id"], "msg-17")
        self.assertEqual(calls[0][0:2], ("POST", "/email/send"))
        self.assertIn("moderation_queue=moderation-17", calls[0][2]["body"])
        self.assertEqual(calls[0][3]["Idempotency-Key"], "transcript:player@example.com:Game support chat: Sky Harbor skin")


if __name__ == "__main__":
    unittest.main()
