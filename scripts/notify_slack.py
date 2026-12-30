"""Post a message to Slack.

    python scripts/notify_slack.py "message"

Uses only the standard library, so it still works when installing packages failed.
Reads the webhook address from SLACK_WEBHOOK_URL.
"""

import json
import os
import sys
import urllib.request


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    webhook = os.environ.get("SLACK_WEBHOOK_URL")
    if not webhook:
        # "::warning::" makes this visible on the GitHub run page.
        print("::warning::SLACK_WEBHOOK_URL is not set, so no Slack message was sent.")
        return 0

    request = urllib.request.Request(
        webhook,
        data=json.dumps({"text": sys.argv[1]}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30):
        print("Slack message sent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
