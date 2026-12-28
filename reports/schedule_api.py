"""Authenticated entry point for the private n8n report workflow."""

import secrets
from datetime import UTC, date, datetime, timedelta

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict

from pipeline.db import connect
from reports.deliver import StaleData
from reports.metrics import Department
from reports.schedule import scheduled_report
from shared.config import Settings
from shared.logging import get_logger, new_run_id

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Request(BaseModel):
    # This endpoint cannot accept finance approval from n8n.
    model_config = ConfigDict(extra="forbid")
    department: Department
    month: date | None = None


@app.post("/reports/run")
def run(request: Request, authorization: str = Header(default="")):
    settings = Settings()
    token = settings.department_reports_token
    if (
        not token
        or not token.get_secret_value().strip()
        or not secrets.compare_digest(
            authorization.encode(), ("Bearer " + token.get_secret_value()).encode()
        )
    ):
        raise HTTPException(401)
    latest_month = (datetime.now(UTC).date().replace(day=1) - timedelta(days=1)).replace(day=1)
    month = request.month or latest_month
    if month.day != 1 or month > latest_month:
        raise HTTPException(422, "Choose the first day of a completed month.")
    run_id = new_run_id()
    log = get_logger("reports.schedule", run_id)
    context = {"department": request.department, "month": month.isoformat(), "run_id": run_id}
    try:
        with connect(settings) as conn:
            outcome = scheduled_report(conn, request.department, month, settings, log)
    except StaleData:
        log.warning("Report blocked by stale data", extra=context)
        return {**context, "status": "stale"}
    except (Exception, SystemExit) as exc:
        log.error("Scheduled report failed", extra={**context, "error_type": type(exc).__name__})
        return {**context, "status": "failed"}
    log.info("Scheduled report processed", extra={**context, "status": outcome["status"]})
    return {**context, **outcome}
