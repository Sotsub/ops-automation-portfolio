"""Prepare and deliver a fictional period report with duplicate protection."""

import argparse
import json
import os
import smtplib
from datetime import UTC, date, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

import httpx

from pipeline.db import connect
from reports.findings import findings
from reports.metrics import DEPARTMENTS, definition, reader, report
from reports.narrative import optional_summary
from reports.render import html_report, render_pdf
from shared.config import Settings
from shared.logging import get_logger, new_run_id

SCHEMA = """
CREATE TABLE IF NOT EXISTS ops.report_runs (
 department text NOT NULL, period date NOT NULL, run_id text NOT NULL,
 html text NOT NULL, pdf bytea NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 mailpit text NOT NULL DEFAULT 'pending', slack text NOT NULL DEFAULT 'pending',
 PRIMARY KEY (department, period)
)
"""
# Only these fixed identifiers may be interpolated into delivery SQL.
CHANNELS = ("mailpit", "slack", "finance_preview")
STATUS = {
    channel: f"SELECT {channel} FROM ops.report_runs WHERE department=%s AND period=%s"
    for channel in CHANNELS
}
CLAIMS = {
    channel: f"""UPDATE ops.report_runs SET {channel}='sending'
                 WHERE department=%s AND period=%s AND {channel}='pending' RETURNING 1"""
    for channel in CHANNELS
}
FINISH = {
    channel: f"UPDATE ops.report_runs SET {channel}=%s WHERE department=%s AND period=%s"
    for channel in CHANNELS
}


def send_once(conn, key, channel, sender):
    if not conn.execute(CLAIMS[channel], key).fetchone():
        state = conn.execute(STATUS[channel], key).fetchone()[0]
        if state != "sent":
            raise RuntimeError(
                f"{channel} delivery is {state}. Review its outcome before retrying."
            )
        return "already_sent"
    # The claim commits before sending. An interrupted or uncertain send needs review.
    conn.commit()
    try:
        sender()
    except Exception:
        conn.execute(FINISH[channel], ("review", *key))
        conn.commit()
        raise
    conn.execute(FINISH[channel], ("sent", *key))
    conn.commit()
    return "sent"


def email(html, pdf, name):
    message = EmailMessage()
    message["Subject"] = f"Bluefield demo report — {name}"
    message["From"] = "reports@bluefield.example"
    message["To"] = "department@bluefield.example"
    message.set_content("The fictional Bluefield report is attached.")
    message.add_alternative(html, subtype="html")
    message.add_attachment(pdf, maintype="application", subtype="pdf", filename=f"{name}.pdf")
    with smtplib.SMTP("127.0.0.1", int(os.getenv("MAILPIT_SMTP_PORT", "1025")), timeout=15) as smtp:
        smtp.send_message(message)


def slack(pdf, name, channel, token, *, comment=None):
    def call(client, method, data):
        response = client.post(
            f"https://slack.com/api/{method}",
            data=data,
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        payload = response.json()
        if not payload.get("ok"):
            raise ValueError("Slack rejected the file upload.")
        return payload

    with httpx.Client(timeout=20) as client:
        upload = call(
            client, "files.getUploadURLExternal", {"filename": f"{name}.pdf", "length": len(pdf)}
        )
        target = httpx.URL(upload["upload_url"])
        if target.scheme != "https" or target.host != "files.slack.com":
            raise ValueError("Unexpected Slack upload URL.")
        client.post(target, content=pdf).raise_for_status()
        call(
            client,
            "files.completeUploadExternal",
            {
                "files": json.dumps(
                    [{"id": upload["file_id"], "title": f"Bluefield demo · {name}"}]
                ),
                "channel_id": channel,
                **({"initial_comment": comment} if comment else {}),
            },
        )


class StaleData(ValueError):
    pass


def check_freshness(freshness, max_age_hours):
    if max_age_hours <= 0:
        raise ValueError("Freshness limit must be positive.")
    now = datetime.now(UTC)
    if any(
        value is None or value > now or now - value > timedelta(hours=max_age_hours)
        for value in (freshness or (None,))
    ):
        raise StaleData("Refresh the reporting pipeline before delivery.")


def build_report(config, month, dashboard, log, *, plain=False, max_age_hours=None):
    with reader() as conn:
        freshness = conn.execute(
            "SELECT built_at, data_loaded_at FROM marts.kpi_summary"
        ).fetchone()
        if max_age_hours is not None:
            check_freshness(freshness, max_age_hours)
        latest = freshness[0].astimezone(UTC) if freshness else None
        result = report(conn, config, month)
        changes = findings(conn, result)
    summary = optional_summary(result, changes, log, plain=plain)
    html = html_report(result, changes, summary, latest, dashboard)
    return html, render_pdf(html)


def save_report(conn, key, run_id, html, pdf):
    conn.execute(
        """INSERT INTO ops.report_runs (department,period,run_id,html,pdf)
           VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (*key, run_id, html, pdf),
    )
    conn.commit()
    return saved_report(conn, key)


def saved_report(conn, key):
    return conn.execute(
        "SELECT run_id,html,pdf FROM ops.report_runs WHERE department=%s AND period=%s", key
    ).fetchone()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("department", choices=DEPARTMENTS)
    parser.add_argument("--month", type=date.fromisoformat, required=True)
    parser.add_argument("--dashboard", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plain", action="store_true")
    parser.add_argument("--mailpit", action="store_true")
    parser.add_argument("--slack-channel")
    parser.add_argument("--max-age-hours", type=int, default=48)
    args = parser.parse_args()
    config = definition(args.department)
    sending = args.mailpit or args.slack_channel
    if config.approval_required and sending:
        parser.error("Use python -m reports.approve for finance delivery after review.")
    if args.max_age_hours <= 0:
        parser.error("Freshness limit must be positive.")
    token = os.environ.get("BLUEFIELD_SLACK_BOT_TOKEN")
    if args.slack_channel and not token:
        parser.error("Set BLUEFIELD_SLACK_BOT_TOKEN in the process environment.")

    run_id = new_run_id()
    log = get_logger("reports.deliver", run_id)
    key = (args.department, args.month)
    name = f"{args.department}-{args.month:%Y-%m}"
    try:
        html, pdf = build_report(
            config,
            args.month,
            args.dashboard,
            log,
            plain=args.plain,
            max_age_hours=args.max_age_hours if sending else None,
        )
    except StaleData as exc:
        log.error("Report delivery blocked by stale data")
        parser.exit(1, f"{exc}\n")
    with connect(Settings()) as conn:
        conn.execute(SCHEMA)
        _, html, pdf = save_report(conn, key, run_id, html, pdf)
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / f"{name}.html").write_text(html, encoding="utf-8")
        (args.output / f"{name}.pdf").write_bytes(pdf)
        if args.mailpit:
            status = send_once(conn, key, "mailpit", lambda: email(html, pdf, name))
            log.info("Mailpit outcome", extra={"status": status})
        if args.slack_channel:
            status = send_once(
                conn, key, "slack", lambda: slack(pdf, name, args.slack_channel, token)
            )
            log.info("Slack outcome", extra={"status": status})
    log.info("Report prepared", extra={"department": args.department, "period": args.month})


if __name__ == "__main__":
    main()
