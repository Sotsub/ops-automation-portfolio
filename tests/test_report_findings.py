import sqlite3
from datetime import date
from decimal import Decimal

import pytest

from reports.findings import detect, findings, scenarios
from reports.metrics import Reading, definition, report


@pytest.fixture
def database():
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
        attach database ':memory:' as marts;
        create table marts.sales_lines(invoice_month, invoice_id, revenue, qty,
                                       gross_margin, territory, item_group);
        insert into marts.sales_lines values
         ('2026-09-01','a',10000,4,3000,'East','Tools'),
         ('2026-09-01','b',10000,3,2000,'West','Tools'),
         ('2026-09-01','c',20000,2,5000,'North','Paper'),
         ('2026-10-01','d',5000,2,1000,'South','Paper'),
         ('2026-10-01','d',5000,1,1000,'South','Tools');
        """)

        class Adapter:
            def execute(self, query, params=()):
                return db.execute(query.replace("%s", "?"), tuple(map(str, params)))

        yield Adapter()


def test_march_stockout(database):
    stock = {f.metric: f for f in scenarios(database)}["out_of_stock"]
    assert stock.period == date(2026, 3, 1)
    assert stock.value == 4 and stock.comparison == 0
    assert stock.direction == "up" and stock.percentage_change is None
    assert stock.severity == "warning"
    assert stock.contributors[0].dimension == "South / Paper"


def test_june_margin_drop_as_sales_rise(database):
    results = {f.metric: f for f in scenarios(database)}
    margin = results["gross_margin_pct"]
    assert margin.period == date(2026, 6, 1)
    assert margin.direction == "down" and margin.threshold_breached
    assert margin.percentage_change == -50
    assert margin.contributors[0].change == -20
    assert results["revenue_usd"].percentage_change == 50


def test_september_overdue_rise(database):
    overdue = {f.metric: f for f in scenarios(database)}["overdue_usd"]
    assert overdue.period == date(2026, 9, 1)
    assert overdue.percentage_change == Decimal("333.33")
    assert overdue.source == "illustrative_samples"
    assert overdue.contributors[0].dimension == "Education"
    assert overdue.contributors[0].change == 9500


def test_department_contributors(database):
    sales = report(database, definition("sales"), date(2026, 10, 1))
    revenue, invoices = findings(database, sales)
    assert revenue.percentage_change == -75
    assert revenue.comparison_period == date(2026, 9, 1)
    assert revenue.dimension == "territory"
    assert [(c.dimension, c.change) for c in revenue.contributors] == [
        ("North", -20000),
        ("East", -10000),
        ("West", -10000),
    ]
    assert invoices.value == 1
    assert invoices.source_query == "reports.metrics.MONTHLY"
    assert invoices.source == "marts.sales_lines"
    assert detect(database, sales.readings[0], {"below": 10000}).severity == "info"


def test_snapshots_and_boundaries(database):
    reading = Reading(
        metric="overdue_usd",
        period=date(2026, 12, 28),
        basis="snapshot",
        value=100,
        source="marts.kpi_summary",
    )
    assert detect(database, reading, {"above": 100}) is None
    alert = detect(database, reading, {"above": 99})
    assert alert.severity == "warning"
    assert alert.percentage_change is alert.direction is alert.comparison is None
    assert not alert.contributors
    assert detect(database, reading.model_copy(update={"value": None}), {"below": 200}) is None
    flat = reading.model_copy(update={"previous": Decimal(100)})
    assert detect(database, flat, {"below": 100}) is None
    assert detect(database, flat, {"below": 101}).direction == "flat"
