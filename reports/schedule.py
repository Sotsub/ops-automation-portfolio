"""Orchestrate one scheduled department report and its approval state."""

from reports.deliver import (
    SCHEMA,
    build_report,
    check_freshness,
    email,
    save_report,
    saved_report,
    send_once,
    slack,
)
from reports.metrics import definition, reader

APPROVAL_SCHEMA = """
ALTER TABLE ops.report_runs ADD COLUMN IF NOT EXISTS finance_preview text
    NOT NULL DEFAULT 'pending';
ALTER TABLE ops.report_runs ADD COLUMN IF NOT EXISTS approved_at timestamptz;
ALTER TABLE ops.report_runs ADD COLUMN IF NOT EXISTS approved_by text;
"""


def ensure_tables(conn):
    # Serialize schema initialization even if the first requests arrive together.
    conn.execute("SELECT pg_advisory_xact_lock(417042, 5)")
    conn.execute(SCHEMA)
    conn.execute(APPROVAL_SCHEMA)
    conn.commit()


def require_fresh(settings):
    with reader() as conn:
        freshness = conn.execute(
            "SELECT built_at, data_loaded_at FROM marts.kpi_summary"
        ).fetchone()
        check_freshness(freshness, settings.department_reports_max_age_hours)


def send_report(conn, config, key, artifact, settings):
    _, html, pdf = artifact
    name = f"{key[0]}-{key[1]:%Y-%m}"
    destination = settings.department_reports_slack_channel
    token = settings.bluefield_slack_bot_token
    if destination and "slack" in config.channels and not token:
        raise ValueError("Slack report destination needs a bot token.")
    outcomes = {}
    if "mailpit" in config.channels:
        outcomes["mailpit"] = send_once(conn, key, "mailpit", lambda: email(html, pdf, name))
    if "slack" in config.channels and destination:
        outcomes["slack"] = send_once(
            conn, key, "slack", lambda: slack(pdf, name, destination, token.get_secret_value())
        )
    return outcomes


def scheduled_report(conn, department, month, settings, log):
    config = definition(department)
    key = department, month
    require_fresh(settings)
    ensure_tables(conn)
    artifact = saved_report(conn, key)
    if artifact is None:
        dashboard = (
            settings.department_reports_sales_dashboard
            if department == "sales"
            else settings.department_reports_cash_dashboard
        )
        if not dashboard:
            raise ValueError("Configure the department's Metabase dashboard URL.")
        html, pdf = build_report(
            config, month, dashboard, log, max_age_hours=settings.department_reports_max_age_hours
        )
        artifact = save_report(conn, key, log.extra["run_id"], html, pdf)
    require_fresh(settings)
    run_id, _, pdf = artifact
    if config.approval_required:
        preview_channel = settings.department_reports_finance_preview_channel
        token = settings.bluefield_slack_bot_token
        if not preview_channel or not token:
            raise ValueError("Configure the finance preview Slack destination and bot token.")
        preview = send_once(
            conn,
            key,
            "finance_preview",
            lambda: slack(
                pdf,
                f"PREVIEW-finance-{month:%Y-%m}-{run_id}",
                preview_channel,
                token.get_secret_value(),
                comment=(
                    f"Bluefield demo finance preview for {month:%B %Y}. Review the attached PDF. "
                    "An authorized local operator can release this exact report using "
                    f"`uv run python -m reports.approve --month {month} --report-id {run_id}`."
                ),
            ),
        )
        return {"status": "awaiting_approval", "report_id": run_id, "preview": preview}
    outcomes = send_report(conn, config, key, artifact, settings)
    return {"status": "completed", "report_id": run_id, "delivery": outcomes}


def approve_finance(conn, month, report_id, approved_by, settings):
    config = definition("finance")
    key = "finance", month
    require_fresh(settings)
    ensure_tables(conn)
    approved = conn.execute(
        """UPDATE ops.report_runs
           SET approved_at=coalesce(approved_at,now()), approved_by=coalesce(approved_by,%s)
           WHERE department='finance' AND period=%s AND run_id=%s AND finance_preview='sent'
           RETURNING run_id,html,pdf""",
        (approved_by, month, report_id),
    ).fetchone()
    if not approved:
        raise ValueError("No posted finance preview matches this month and report ID.")
    conn.commit()
    return send_report(conn, config, key, approved, settings)
