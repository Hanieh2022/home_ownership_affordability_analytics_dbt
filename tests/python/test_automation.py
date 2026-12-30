import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ingestion.__main__ import write_github_output
from ingestion.warehouse import LoadResult


def notify(message, webhook):
    env = {**os.environ, "SLACK_WEBHOOK_URL": webhook}
    command = [sys.executable, "scripts/notify_slack.py", message]
    return subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)


@pytest.fixture
def fake_slack():
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(500 if self.path == "/broken" else 200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", received
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize(
    "loaded, expected",
    [
        ({}, ["new_release=false", "rows_changed=false", "summary="]),
        # A republished table with identical content: rebuild, but do not send a message.
        ({"a": LoadResult(0, 0, 0)}, ["new_release=true", "rows_changed=false", "summary="]),
        (
            {"a": LoadResult(5, 2, 0), "b": LoadResult(0, 0, 0)},
            ["new_release=true", "rows_changed=true", "summary=a: 5 new, 2 revised, 0 removed"],
        ),
    ],
)
def test_github_output(tmp_path, monkeypatch, loaded, expected):
    path = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(path))
    write_github_output(loaded)
    assert path.read_text("utf-8").splitlines() == expected


def test_slack_message_is_sent(fake_slack):
    url, received = fake_slack
    assert notify("New data: 5 rows", url).returncode == 0
    assert received == [{"text": "New data: 5 rows"}]


def test_rejected_slack_message_fails_the_step(fake_slack):
    url, _ = fake_slack
    assert notify("hello", f"{url}/broken").returncode != 0


def test_missing_webhook_only_warns():
    result = notify("hello", "")
    assert result.returncode == 0
    assert "::warning::" in result.stdout
