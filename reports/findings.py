"""Find changes and threshold breaches in read-only Bluefield demo reports."""

import argparse
import json
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from reports.metrics import DEPARTMENTS, Metric, Reading, Report, definition, reader, report
from shared.logging import get_logger, new_run_id


class Contributor(BaseModel):
    dimension: str
    change: Decimal


class Finding(BaseModel):
    metric: Metric
    period: date
    basis: Literal["month", "snapshot"]
    value: Decimal
    comparison_period: date | None
    comparison: Decimal | None
    percentage_change: Decimal | None
    direction: Literal["up", "down", "flat"] | None
    threshold: dict[Literal["below", "above"], Decimal]
    threshold_breached: bool
    severity: Literal["warning", "info"]
    dimension: str | None
    contributors: list[Contributor]
    source: str
    source_query: str


# An invoice has one territory even when it contains several product groups.
GROUPS = {
    "invoices": ("territory", "count(distinct invoice_id)"),
    "units_sold": ("item_group", "sum(qty)"),
    "revenue_usd": ("territory", "sum(revenue)"),
    "gross_margin_pct": ("item_group", "sum(gross_margin)"),
}

# Group contributions to margin use total company revenue for each period.
# This makes the changes additive in percentage points, including mix changes.
RANK = """
WITH grouped AS ({query}),
parts AS (
 SELECT label, period,
        CASE WHEN %s = 'gross_margin_pct'
             THEN 100.0 * amount / nullif(sum(base) OVER (PARTITION BY period), 0)
             ELSE amount END AS part
 FROM grouped
), changes AS (
 SELECT label, sum(CASE WHEN period = %s THEN part ELSE -part END) AS delta
 FROM parts GROUP BY label
)
SELECT label, round(delta, 2) FROM changes
WHERE delta * %s > 0 AND round(delta, 2) <> 0
ORDER BY abs(delta) DESC, label LIMIT 3
"""
CHANGE = """
SELECT round(100.0 * (v - p) / nullif(abs(p), 0), 2)
FROM (SELECT cast(%s AS numeric) AS v, cast(%s AS numeric) AS p) AS inputs
"""


def detect(conn, reading: Reading, rule, *, scenario=False) -> Finding | None:
    value, prior = reading.value, reading.previous
    if value is None:
        return None
    breached = ("below" in rule and value < rule["below"]) or (
        "above" in rule and value > rule["above"]
    )
    direction = None
    if prior is not None:
        direction = "up" if value > prior else "down" if value < prior else "flat"
    if not breached and direction in (None, "flat"):
        return None
    pct = conn.execute(CHANGE, (value, prior)).fetchone()[0] if prior else None
    metric = reading.metric
    contributions = []
    dimension = None
    if direction in ("up", "down"):
        if scenario:
            dimension = SCENARIOS[metric][0]
            query = SCENARIO_SQL
            params = (metric,)
        else:
            dimension, expression = GROUPS[metric]
            query = f"""
            SELECT coalesce({dimension}, 'Unassigned') AS label, invoice_month AS period,
                   {expression} AS amount, sum(revenue) AS base
            FROM marts.sales_lines WHERE invoice_month IN (%s, %s)
            GROUP BY 1, 2
            """
            params = (reading.period, reading.previous_period)
        rows = conn.execute(
            RANK.format(query=query),
            (
                *params,
                metric,
                str(reading.period) if scenario else reading.period,
                1 if direction == "up" else -1,
            ),
        )
        contributions = [Contributor(dimension=label, change=delta) for label, delta in rows]
    return Finding(
        metric=metric,
        period=reading.period,
        basis=reading.basis,
        value=value,
        comparison_period=reading.previous_period,
        comparison=prior,
        percentage_change=pct,
        direction=direction,
        threshold=rule,
        threshold_breached=breached,
        severity="warning" if breached else "info",
        dimension=dimension,
        contributors=contributions,
        source=reading.source,
        source_query=(
            "reports.findings.SCENARIO_SQL"
            if scenario
            else "reports.metrics.MONTHLY"
            if reading.basis == "month"
            else "reports.metrics.SNAPSHOT"
        ),
    )


def findings(conn, result: Report) -> list[Finding]:
    return [
        finding
        for reading in result.readings
        if (finding := detect(conn, reading, result.definition.metrics[reading.metric]))
    ]


# Isolated illustrative history. Never included in a connected report.
SCENARIOS = {
    "out_of_stock": ("region / category", "operations"),
    "gross_margin_pct": ("item_group", "finance"),
    "revenue_usd": ("territory", "sales"),
    "overdue_usd": ("customer_group", "finance"),
}
SCENARIO_SQL = """
WITH samples(metric, period, label, amount, base) AS (VALUES
 ('out_of_stock','2026-02-01','South / Paper',0,0),
 ('out_of_stock','2026-03-01','South / Paper',4,0),
 ('gross_margin_pct','2026-05-01','Paper',4000,10000),
 ('gross_margin_pct','2026-06-01','Paper',3000,15000),
 ('revenue_usd','2026-05-01','South',10000,0),
 ('revenue_usd','2026-06-01','South',15000,0),
 ('overdue_usd','2026-08-01','Education',2000,0),
 ('overdue_usd','2026-09-01','Education',11500,0),
 ('overdue_usd','2026-08-01','Retail',1000,0),
 ('overdue_usd','2026-09-01','Retail',1500,0)
)
SELECT label, period, amount, base FROM samples WHERE metric = %s
"""


def scenarios(conn):
    for metric, (_, department) in SCENARIOS.items():
        query = f"""
        SELECT period, CASE WHEN sum(base) = 0 THEN sum(amount)
                            ELSE round(100.0 * sum(amount) / sum(base), 1) END
        FROM ({SCENARIO_SQL}) AS sample GROUP BY period ORDER BY period
        """
        (previous_period, previous), (period, value) = conn.execute(query, (metric,)).fetchall()
        reading = Reading(
            metric=metric,
            period=period,
            previous_period=previous_period,
            value=value,
            previous=previous,
            basis="month",
            source="illustrative_samples",
        )
        if finding := detect(conn, reading, definition(department).metrics[metric], scenario=True):
            yield finding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("department", choices=(*DEPARTMENTS, "examples"))
    parser.add_argument("--month", type=date.fromisoformat)
    args = parser.parse_args()
    examples = args.department == "examples"
    if examples == bool(args.month):
        parser.error("Supply --month YYYY-MM-01 for a department only.")
    with reader() as conn:
        if examples:
            results = list(scenarios(conn))
        else:
            results = findings(conn, report(conn, definition(args.department), args.month))
    get_logger("reports.findings", new_run_id()).info(
        "Demo findings calculated", extra={"department": args.department, "month": args.month}
    )
    print(
        json.dumps(
            {
                "demo": True,
                "illustrative_examples": examples,
                "findings": [item.model_dump(mode="json") for item in results],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
