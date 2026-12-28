import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from reports.deliver import StaleData, check_freshness
from reports.metrics import DEPARTMENTS, definition
from reports.schedule import approve_finance, scheduled_report
from reports.schedule_api import app
from shared.config import Settings

MONTH = date(2026, 10, 1)


def test_freshness_checks_data_and_build():
    now = datetime.now(UTC)
    check_freshness((now, now), 48)
    with pytest.raises(StaleData):
        check_freshness((now, now - timedelta(days=3)), 48)
    with pytest.raises(StaleData):
        check_freshness(None, 48)


def test_finance_posts_preview_only():
    settings = Settings(
        department_reports_finance_preview_channel="CPREVIEW",
        bluefield_slack_bot_token="test-token",
    )
    with (
        patch("reports.schedule.require_fresh"),
        patch("reports.schedule.ensure_tables"),
        patch("reports.schedule.saved_report", return_value=("report-one", "html", b"pdf")),
        patch("reports.schedule.send_once", return_value="sent") as send,
        patch("reports.schedule.send_report") as deliver,
    ):
        result = scheduled_report(Mock(), "finance", MONTH, settings, Mock())
    assert result == {"status": "awaiting_approval", "report_id": "report-one", "preview": "sent"}
    assert send.call_args.args[2] == "finance_preview"
    deliver.assert_not_called()


def test_finance_approval_requires_matching_posted_preview():
    with (
        patch("reports.schedule.require_fresh"),
        patch("reports.schedule.ensure_tables"),
        patch("reports.schedule.send_report") as deliver,
    ):
        conn = Mock()
        conn.execute.return_value.fetchone.return_value = None
        with pytest.raises(ValueError, match="No posted finance preview"):
            approve_finance(conn, MONTH, "wrong-id", "reviewer", Mock())
        deliver.assert_not_called()
        query, parameters = conn.execute.call_args.args
        assert "finance_preview='sent'" in query
        assert parameters == ("reviewer", MONTH, "wrong-id")

        artifact = ("right-id", "html", b"pdf")
        conn.execute.return_value.fetchone.return_value = artifact
        approve_finance(conn, MONTH, "right-id", "reviewer", Mock())
        conn.commit.assert_called_once()
        assert deliver.call_args.args[3] == artifact


@pytest.mark.parametrize(
    ("error", "status"), [(StaleData("old"), "stale"), (ValueError("private"), "failed")]
)
def test_api_auth_and_alert_status(error, status):
    payload = {"department": "sales", "month": MONTH.isoformat()}
    with (
        TestClient(app) as client,
        patch("reports.schedule_api.Settings", return_value=Settings(department_reports_token="x")),
        patch("reports.schedule_api.connect"),
        patch("reports.schedule_api.scheduled_report", side_effect=error) as schedule,
    ):
        assert client.post("/reports/run", json=payload).status_code == 401
        headers = {"Authorization": "Bearer x"}
        assert (
            client.post(
                "/reports/run", json=payload | {"approved": True}, headers=headers
            ).status_code
            == 422
        )
        schedule.assert_not_called()
        response = client.post("/reports/run", json=payload, headers=headers)
        assert response.json()["status"] == status
        assert str(error) not in response.json().values()


def test_workflow_matches_report_schedule():
    path = Path(__file__).parents[1] / "infra/n8n/department-reports.json"
    workflow = json.loads(path.read_text())
    assert not workflow["active"]
    assert workflow["settings"]["timezone"] == "UTC"
    nodes = {node["name"]: node for node in workflow["nodes"]}
    interval = nodes["Monthly UTC"]["parameters"]["rule"]["interval"][0]
    for department in DEPARTMENTS:
        config = definition(department)
        assert interval["expression"] == f"0 0 {config.hour_utc} {config.day_utc} * *"
        assert f"'{department}'" in nodes["Departments"]["parameters"]["jsCode"]
    assert nodes["Run report"]["onError"] == "continueRegularOutput"
