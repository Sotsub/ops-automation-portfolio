from datetime import date
from unittest.mock import Mock

import pytest

from assistant.llm import LLMError, Turn
from reports.findings import Finding
from reports.metrics import Report, definition
from reports.narrative import summarize


@pytest.fixture
def inputs():
    result = Report(definition=definition("sales"), readings=[])
    change = Finding(
        metric="invoices",
        period=date(2026, 10, 1),
        basis="month",
        value=42,
        comparison_period=date(2026, 9, 1),
        comparison=67,
        percentage_change="-37.31",
        direction="down",
        threshold={"below": 40},
        threshold_breached=False,
        severity="info",
        dimension=None,
        contributors=[],
        source="marts.sales_lines",
        source_query="reports.metrics.MONTHLY",
    )
    return result, [change]


GOOD = Turn('{"findings":[0],"questions":["drivers"]}', [], {})


@pytest.mark.parametrize(
    "bad",
    [
        '{"findings":[42],"questions":["drivers"]}',
        '{"findings":[0],"questions":["Why did Fake Customer cancel?"]}',
        '{"findings":[0],"questions":["drivers"],"cause":"Pricing"}',
        '{"findings":[0],"questions":["drivers"],"summary":"7 invoices"}',
    ],
)
def test_retry_rejects_unsupported_model_output(inputs, bad):
    llm = Mock()
    llm.generate.side_effect = [Turn(bad, [], {}), GOOD]
    summary = summarize(llm, *inputs, Mock())
    assert summary["highlights"] == [
        "Invoice count fell from 67 in September 2026 to 42 in October 2026."
    ]
    assert llm.generate.call_count == 2


def test_second_invalid_response_falls_back(inputs):
    llm = Mock()
    llm.generate.return_value = Turn("Unsupported prose", [], {})
    assert summarize(llm, *inputs, Mock()) is None
    assert llm.generate.call_count == 2


def test_provider_failure_falls_back(inputs):
    llm = Mock()
    llm.generate.side_effect = LLMError("quota")
    assert summarize(llm, *inputs, Mock()) is None


def test_no_changes_skips_model(inputs):
    llm = Mock()
    assert summarize(llm, inputs[0], [], Mock()) is None
    llm.generate.assert_not_called()
