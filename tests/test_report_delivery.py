from unittest.mock import Mock

import pytest

from reports.deliver import send_once
from reports.metrics import Report, definition
from reports.render import html_report


def test_render_labels_and_escapes_summary():
    report = Report(definition=definition("finance"), readings=[])
    html = html_report(
        report,
        [],
        {"highlights": ["<Draft>"], "questions": []},
        "2026-12-28",
        "https://example.invalid/dashboard/1",
    )
    assert "DEMO DATA" in html
    assert "&lt;Draft&gt;" in html
    assert "Open the Metabase dashboard" in html
    with pytest.raises(ValueError):
        html_report(report, [], None, None, "javascript:alert(1)")


def test_claim_is_committed_before_delivery_and_duplicate_skips():
    conn = Mock()
    sender = Mock(side_effect=lambda: conn.commit.assert_called_once())
    conn.execute.return_value.fetchone.side_effect = [(1,), None, ("sent",)]
    key = ("sales", "2026-10-01")
    assert send_once(conn, key, "mailpit", sender) == "sent"
    assert send_once(conn, key, "mailpit", sender) == "already_sent"
    sender.assert_called_once()


def test_uncertain_delivery_requires_review():
    conn = Mock()
    sender = Mock(side_effect=TimeoutError)
    with pytest.raises(TimeoutError):
        send_once(conn, ("sales", "2026-10-01"), "slack", sender)
    assert conn.execute.call_args.args[1][0] == "review"
    assert conn.commit.call_count == 2


def test_slack_upload_uses_three_requests(monkeypatch):
    import httpx

    from reports.deliver import slack

    requests = []

    def respond(request):
        requests.append(request)
        if request.url.path.endswith("getUploadURLExternal"):
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "upload_url": "https://files.slack.com/upload/demo",
                    "file_id": "F123",
                },
            )
        if request.url.host == "files.slack.com":
            return httpx.Response(200)
        return httpx.Response(200, json={"ok": True})

    client = httpx.Client(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: client)
    slack(b"demo", "sales-2026-10", "C123", "test-token")
    assert len(requests) == 3
    assert requests[1].content == b"demo"
    assert "authorization" not in requests[1].headers
    assert b"channel_id=C123" in requests[2].content
