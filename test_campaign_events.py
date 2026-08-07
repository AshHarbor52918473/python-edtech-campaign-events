import unittest
from unittest.mock import patch

from campaign_events import InfraiEmailClient, summarize_events


class CampaignEmailClientTest(unittest.TestCase):
    def test_sends_idempotency_key_as_a_request_field(self) -> None:
        client = InfraiEmailClient("test-key")

        with patch.object(
            client, "_request", return_value={"message_id": "msg_course_42"}
        ) as request:
            message_id = client.send_campaign_email(
                to="chenhua@changba.com",
                subject="Course update",
                html="<p>Ready</p>",
                idempotency_key="campaign-key",
            )

        self.assertEqual(message_id, "msg_course_42")
        request.assert_called_once_with(
            method="POST",
            path="/v1/email/send",
            body={
                "to": "chenhua@changba.com",
                "subject": "Course update",
                "html": "<p>Ready</p>",
                "idempotency_key": "campaign-key",
            },
        )


class CampaignEventSummaryTest(unittest.TestCase):
    def test_counts_opens_and_bounces_without_discarding_events(self) -> None:
        events = [
            {"type": "open", "learner": "ada@example.edu"},
            {"type": "bounce", "learner": "lin@example.edu"},
            {"type": "open", "learner": "ada@example.edu"},
            {"type": "delivered", "learner": "sam@example.edu"},
        ]

        summary = summarize_events("msg_course_42", events)

        self.assertEqual(summary.opens, 2)
        self.assertEqual(summary.bounces, 1)
        self.assertEqual(summary.events, events)


if __name__ == "__main__":
    unittest.main()
