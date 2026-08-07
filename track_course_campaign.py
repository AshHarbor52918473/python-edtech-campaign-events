"""Send one course announcement, then retrieve its delivery events."""

from __future__ import annotations

import argparse
import hashlib
import json

from campaign_events import InfraiEmailClient, summarize_events


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--to", required=True, help="Learner email address")
    parser.add_argument("--campaign", default="python-foundations-spring")
    args = parser.parse_args()

    client = InfraiEmailClient.from_environment()
    idempotency_key = hashlib.sha256(
        f"{args.campaign}:{args.to}".encode("utf-8")
    ).hexdigest()
    message_id = client.send_campaign_email(
        to=args.to,
        subject="Your Python foundations course opens Monday",
        html=(
            "<h1>Your next lesson is ready</h1>"
            "<p>Open the classroom on Monday to begin Python foundations.</p>"
        ),
        idempotency_key=idempotency_key,
    )
    events = client.list_campaign_events(message_id)
    summary = summarize_events(message_id, events)
    print(json.dumps(summary.__dict__, indent=2))


if __name__ == "__main__":
    main()
