"""Read approved demo metrics without delivering a report."""

import argparse
from contextlib import contextmanager
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Literal

import psycopg
import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from shared.config import Settings
from shared.logging import get_logger, new_run_id

Department = Literal["finance", "sales", "operations"]
Metric = Literal[
    "gross_margin_pct",
    "overdue_usd",
    "revenue_usd",
    "invoices",
    "units_sold",
    "items_to_reorder",
    "out_of_stock",
]
DEPARTMENTS = ("finance", "sales", "operations")
MONTHLY = """
SELECT sum(revenue), count(distinct invoice_id), sum(qty),
       round(100.0 * sum(gross_margin) / nullif(sum(revenue),0),1)
FROM marts.sales_lines WHERE invoice_month = %s
"""
SNAPSHOT = """
SELECT as_of_date, overdue_receivables, items_below_reorder,
       (SELECT count(*) FROM marts.inventory_status WHERE stock_status='Out of stock')
FROM marts.kpi_summary
"""


class Definition(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    department: Department
    audience: str = Field(pattern=r"\S")
    schedule: Literal["monthly"]
    day_utc: int = Field(ge=1, le=28)
    hour_utc: int = Field(ge=0, le=23)
    comparison: Literal["previous_month"]
    channels: list[Literal["mailpit", "slack"]] = Field(min_length=1)
    approval_required: bool
    metrics: dict[Metric, dict[Literal["above", "below"], Decimal]] = Field(min_length=1)

    @model_validator(mode="after")
    def check_rules(self):
        if any(len(rule) != 1 for rule in self.metrics.values()):
            raise ValueError("Choose exactly one threshold per metric")
        if len(set(self.channels)) != len(self.channels):
            raise ValueError("Duplicate delivery channel")
        return self


class Reading(BaseModel):
    metric: Metric
    period: date
    basis: Literal["month", "snapshot"]
    value: Decimal | None
    previous_period: date | None = None
    previous: Decimal | None = None
    source: str


class Report(BaseModel):
    demo: Literal[True] = True
    definition: Definition
    readings: list[Reading]


def definition(department: str) -> Definition:
    if department not in DEPARTMENTS:
        raise ValueError("Unknown department")
    path = Path(__file__).parent / "definitions" / f"{department}.yaml"
    result = Definition.model_validate(yaml.safe_load(path.read_text()))
    if result.department != department:
        raise ValueError("Department does not match definition filename")
    return result


def monthly(conn, month):
    revenue, count, units, margin = conn.execute(MONTHLY, (month,)).fetchone()
    return {
        "revenue_usd": revenue,
        "invoices": count if count else None,
        "units_sold": units,
        "gross_margin_pct": margin,
    }


def report(conn, config: Definition, month: date) -> Report:
    if month.day != 1:
        raise ValueError("Use the first day of a month")
    prior = (month - timedelta(days=1)).replace(day=1)
    current = monthly(conn, month)
    previous = monthly(conn, prior)
    if current["invoices"] is None:
        raise ValueError(f"No sales data for {month:%Y-%m}")
    readings = []
    for metric in config.metrics:
        if metric in current:
            readings.append(
                Reading(
                    metric=metric,
                    basis="month",
                    period=month,
                    value=current[metric],
                    previous_period=prior,
                    previous=previous[metric],
                    source="marts.sales_lines",
                )
            )
    snapshots = config.metrics.keys() - current.keys()
    if snapshots:
        row = conn.execute(SNAPSHOT).fetchone()
        if row is None:
            raise ValueError("No current KPI snapshot")
        as_of, overdue, reorder, empty = row
        balances = {"overdue_usd": overdue, "items_to_reorder": reorder, "out_of_stock": empty}
        for metric in config.metrics:
            if metric in snapshots:
                readings.append(
                    Reading(
                        metric=metric,
                        basis="snapshot",
                        period=as_of,
                        value=balances[metric],
                        source="marts.inventory_status"
                        if metric == "out_of_stock"
                        else "marts.kpi_summary",
                    )
                )
    return Report(definition=config, readings=readings)


@contextmanager
def reader():
    settings = Settings()
    if not settings.reporting_reader_password:
        raise ValueError("Configure REPORTING_READER_PASSWORD")
    with psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.postgres_db,
        user="reporting_reader",
        password=settings.reporting_reader_password.get_secret_value(),
    ) as conn:
        conn.read_only = True
        conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        yield conn


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("department", choices=DEPARTMENTS)
    parser.add_argument("--month", type=date.fromisoformat, required=True, help="YYYY-MM-01")
    args = parser.parse_args()
    with reader() as conn:
        result = report(conn, definition(args.department), args.month)
        get_logger("reports.metrics", new_run_id()).info(
            "Demo report calculated", extra={"department": args.department, "month": args.month}
        )
        print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
