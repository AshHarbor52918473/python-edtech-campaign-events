"""Small Infrai client and event summary for an education email campaign."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any, Mapping
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


BASE_URL = "https://api.infrai.cc"


class InfraiError(RuntimeError):
    """Raised when Infrai returns an unsuccessful envelope."""


@dataclass(frozen=True)
class CampaignEventSummary:
    message_id: str
    opens: int
    bounces: int
    events: list[dict[str, Any]]


class InfraiEmailClient:
    def __init__(self, api_key: str, *, max_attempts: int = 4) -> None:
        if not api_key:
            raise ValueError("INFRAI_API_KEY is required")
        self.api_key = api_key
        self.max_attempts = max_attempts

    @classmethod
    def from_environment(cls) -> "InfraiEmailClient":
        return cls(os.environ.get("INFRAI_API_KEY", ""))

    def send_campaign_email(
        self, *, to: str, subject: str, html: str, idempotency_key: str
    ) -> str:
        # REST equivalent: infrai.email.send
        data = self._request(
            method="POST",
            path="/v1/email/send",
            body={
                "to": to,
                "subject": subject,
                "html": html,
                "idempotency_key": idempotency_key,
            },
        )
        message_id = data.get("message_id")
        if not isinstance(message_id, str) or not message_id:
            raise InfraiError("email.send response did not include message_id")
        return message_id

    def list_campaign_events(self, message_id: str) -> list[dict[str, Any]]:
        # REST equivalent: infrai.email.event.list
        data = self._request(
            method="GET",
            path=f"/v1/email/event/list?{urlencode({'message_id': message_id})}",
        )
        if isinstance(data, list):
            return [event for event in data if isinstance(event, dict)]
        if isinstance(data, dict):
            events = data.get("events", [])
            if isinstance(events, list):
                return [event for event in events if isinstance(event, dict)]
        raise InfraiError("email.event.list response did not contain an event list")

    def _request(
        self,
        *,
        method: str,
        path: str,
        body: Mapping[str, Any] | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> Any:
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"}
        headers.update(extra_headers or {})
        encoded_body = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            encoded_body = json.dumps(body).encode("utf-8")

        for attempt in range(self.max_attempts):
            request = Request(
                f"{BASE_URL}{path}", data=encoded_body, headers=headers, method=method
            )
            try:
                with urlopen(request) as response:
                    envelope = json.load(response)
            except HTTPError as exc:
                if exc.code == 429 and attempt + 1 < self.max_attempts:
                    time.sleep(self._retry_delay(exc.headers.get("Retry-After"), attempt))
                    continue
                try:
                    envelope = json.load(exc)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    raise InfraiError(f"HTTP {exc.code}") from exc

            if not isinstance(envelope, dict):
                raise InfraiError("Infrai returned an invalid response envelope")
            if not envelope.get("ok"):
                raise InfraiError(self._format_error(envelope.get("error")))
            return envelope.get("data")

        raise InfraiError("Request attempts exhausted")

    @staticmethod
    def _retry_delay(retry_after: str | None, attempt: int) -> float:
        if retry_after:
            try:
                return max(0.0, float(retry_after))
            except ValueError:
                try:
                    return max(
                        0.0,
                        (parsedate_to_datetime(retry_after) - parsedate_to_datetime(
                            time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime())
                        )).total_seconds(),
                    )
                except (TypeError, ValueError):
                    pass
        return float(2**attempt)

    @staticmethod
    def _format_error(error: Any) -> str:
        if isinstance(error, dict):
            return json.dumps(error, sort_keys=True)
        return str(error or "Infrai request was unsuccessful")


def summarize_events(message_id: str, events: list[dict[str, Any]]) -> CampaignEventSummary:
    """Count opens and bounces while retaining the event records for inspection."""
    event_types = [str(event.get("type", "")).lower() for event in events]
    return CampaignEventSummary(
        message_id=message_id,
        opens=event_types.count("open"),
        bounces=event_types.count("bounce"),
        events=events,
    )
