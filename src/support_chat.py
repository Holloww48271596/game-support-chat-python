from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable
from urllib import error, request


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code} (HTTP {status})")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class PlayerAsset:
    asset_id: str
    owner_id: str
    title: str


@dataclass(frozen=True)
class LiveEvent:
    event_id: str
    channel: str
    message: str


@dataclass(frozen=True)
class ModerationQueueItem:
    queue_id: str
    asset_id: str
    reason: str


@dataclass(frozen=True)
class ChatSession:
    channel: str
    player_id: str
    asset: PlayerAsset
    live_event: LiveEvent
    moderation_item: ModerationQueueItem


class InfraiClient:
    def __init__(
        self,
        api_key: str,
        base_url="https://api.infrai.cc/v1",
        transport: Callable[[str, str, dict[str, Any], dict[str, str]], tuple[Any, ...]] | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.transport = transport or self._request

    @classmethod
    def from_environment(cls) -> "InfraiClient":
        key = os.environ.get("INFRAI_API_KEY")
        if not key:
            raise ValueError("INFRAI_API_KEY is required")
        return cls(key, os.environ.get("INFRAI_BASE_URL", "https://api.infrai.cc/v1"))

    def _request(self, method: str, path: str, body: dict[str, Any], headers: dict[str, str]) -> tuple[int, dict[str, Any]]:
        payload = json.dumps(body).encode("utf-8")
        req = request.Request(self.base_url + path, data=payload, headers=headers, method=method)
        try:
            with request.urlopen(req, timeout=20) as response:
                return response.status, json.loads(response.read()), dict(response.headers.items())
        except error.HTTPError as exc:
            return exc.code, json.loads(exc.read()), dict(exc.headers.items())

    def call(self, method: str, path: str, body: dict[str, Any], operation_id: str) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Idempotency-Key": operation_id,
        }
        for attempt in range(4):
            result = self.transport(method, path, body, headers)
            status, envelope = result[:2]
            response_headers = result[2] if len(result) > 2 else {}
            if status == 429 and attempt < 3:
                time.sleep(float(response_headers.get("Retry-After", 2**attempt)))
                continue
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                raise InfraiError(str(detail.get("code", "REQUEST_REJECTED")), detail, status)
            if status >= 500:
                raise InfraiError("SERVER_RESPONSE", envelope.get("error", {}), status)
            return envelope.get("data", {})
        raise InfraiError("RETRY_EXHAUSTED", {}, 429)

    def create_channel(self, channel: str) -> dict[str, Any]:
        return self.call("POST", "/realtime/channel/create", {"channel": channel, "type": "public", "vendor": "game-backend"}, f"channel:{channel}")

    def issue_browser_token(self, client_id: str, channel: str) -> dict[str, Any]:
        return self.call("POST", "/realtime/token/issue", {"client_id": client_id, "channels": [channel], "capabilities": ["publish", "presence"], "ttl_seconds": 900}, f"token:{client_id}:{channel}")

    def publish_event(self, event: LiveEvent, account_id: str) -> dict[str, Any]:
        return self.call("POST", "/realtime/publish", {"channel": event.channel, "event": event.event_id, "data": {"message": event.message}, "account_id": account_id}, f"event:{event.event_id}")

    def email_transcript(self, to: str, subject: str, body: str) -> dict[str, Any]:
        return self.call("POST", "/email/send", {"to": to, "subject": subject, "body": body}, f"transcript:{to}:{subject}")


def build_transcript(session: ChatSession) -> str:
    return "\n".join((
        f"player={session.player_id}",
        f"asset={session.asset.asset_id} title={session.asset.title}",
        f"event={session.live_event.event_id} message={session.live_event.message}",
        f"moderation_queue={session.moderation_item.queue_id} reason={session.moderation_item.reason}",
    ))


def finish_session(client: InfraiClient, session: ChatSession, visitor_email: str, left: bool) -> dict[str, Any] | None:
    if not left:
        return None
    return client.email_transcript(visitor_email, f"Game support chat: {session.asset.title}", build_transcript(session))


def main() -> None:
    client = InfraiClient.from_environment()
    recipient = os.environ.get("INFRAI_RECIPIENT_EMAIL")
    if not recipient:
        raise ValueError("INFRAI_RECIPIENT_EMAIL is required")
    session = ChatSession(
        channel="player-support-42",
        player_id="player-42",
        asset=PlayerAsset("asset-17", "player-42", "Sky Harbor skin"),
        live_event=LiveEvent("support-opened", "player-support-42", "Player needs help with an asset review"),
        moderation_item=ModerationQueueItem("moderation-17", "asset-17", "player requested review"),
    )
    client.create_channel(session.channel)
    token = client.issue_browser_token("web-player-42", session.channel)
    client.publish_event(session.live_event, session.player_id)
    transcript = finish_session(client, session, recipient, left=True)
    print(json.dumps({"channel": session.channel, "browser_token": token, "transcript": transcript}, indent=2))


if __name__ == "__main__":
    main()
