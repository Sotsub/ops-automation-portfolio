import sqlite3
from datetime import date

import pytest
from pydantic import ValidationError

from reports.metrics import Definition, definition, report


@pytest.fixture
def data():
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
        attach database ':memory:' as marts;
        create table marts.sales_lines(invoice_month, invoice_id, revenue, qty, gross_margin);
        insert into marts.sales_lines values
         ('2025-12-01', 'a', 100, 4, 25),
         ('2026-01-01', 'b', 60, 2, 30),
         ('2026-01-01', 'b', 140, 1, 10);
        create table marts.kpi_summary(as_of_date,overdue_receivables,items_below_reorder);
        insert into marts.kpi_summary values ('2026-02-05', 150, 2);
        create table marts.inventory_status(stock_status);
        insert into marts.inventory_status values ('Out of stock'),('Below reorder level');
        """)

        class Fixture:
            def execute(self, query, params=()):
                return db.execute(query.replace("%s", "?"), tuple(str(p) for p in params))

        yield Fixture()


def test_reports(data):
    def values(department):
        result = report(data, definition(department), date(2026, 1, 1))
        return {r.metric: r for r in result.readings}

    sales = values("sales")
    assert sales["invoices"].value == 1
    assert sales["revenue_usd"].previous == 100
    assert sales["revenue_usd"].value == 200
    finance = values("finance")
    assert finance["gross_margin_pct"].value == 20
    assert finance["gross_margin_pct"].previous == 25
    assert finance["overdue_usd"].period == date(2026, 2, 5)
    assert finance["overdue_usd"].previous is None
    ops = values("operations")
    assert ops["items_to_reorder"].value == 2
    assert ops["out_of_stock"].value == 1
    assert ops["units_sold"].value == 3


def test_invalid_month_and_missing_data(data):
    config = definition("sales")
    for day in (date(2026, 1, 2), date(2026, 3, 1)):
        with pytest.raises(ValueError):
            report(data, config, day)
    assert report(data, config, date(2025, 12, 1)).readings[0].previous is None


def test_bad_definition():
    fields = definition("finance").model_dump()
    for change in (
        {"metrics": {"unknown": {"above": 1}}},
        {"hour_utc": 24},
        {"metrics": {"overdue_usd": {"below": 1, "above": 2}}},
        {"channels": []},
    ):
        with pytest.raises(ValidationError):
            Definition.model_validate(fields | change)
