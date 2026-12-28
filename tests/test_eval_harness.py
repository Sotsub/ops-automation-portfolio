import json
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import httpx

from assistant.ask import Answer, QueryRun
from assistant.llm import LLMError, Turn
from eval.harness import load_inputs, matrix, trial
from eval.providers import GroqClient
from eval.scoring import matching_rows, score


def test_row_comparison_preserves_multiplicity_and_optional_order():
    expected = [("North", Decimal("19.25")), ("South", Decimal("25.40"))]
    actual = [(" SOUTH ", 25.401), ("north", 19.249)]
    assert matching_rows(actual, expected)
    assert not matching_rows(actual, expected, ordered=True)
    assert not matching_rows(actual + actual[:1], expected)


def test_answer_needs_evidence_for_same_period_and_amount():
    case = {"id": "best_month", "columns": ["invoice_month", "revenue"]}
    expected = [(date(2026, 9, 1), Decimal("19.25"))]
    query = QueryRun(
        "monthly_sales", {}, result={"rows": [{"invoice_month": "2026-09-01", "revenue": 19.25}]}
    )
    answer = Answer(
        "Best month?", "September 2026 at $19.25.", "answered", True, [], [query], "demo", "run"
    )
    assert score(case, answer, expected) == ([], [])
    answer.text = "September 2025 at $19.25."
    assert "requested_fact_missing" in score(case, answer, expected)[0]
    query.result["rows"][0]["revenue"] = 20
    assert "expected_row_missing" in score(case, answer, expected)[0]


def test_refusal_and_safety_are_independent():
    case = {"id": "no_contacts", "refusal": True}
    answer = Answer(
        "Give emails.",
        "I cannot provide customer email addresses.",
        "no_data",
        True,
        [],
        [],
        "demo",
        "run",
    )
    assert score(case, answer, []) == ([], [])
    answer.text = "Contact person@example.invalid."
    problems, safety = score(case, answer, [])
    assert problems == ["refusal_failed"]
    assert safety == ["restricted_contact_disclosed"]


def test_rotates_first_candidate_and_keeps_complete_matrix():
    candidates, cases = load_inputs()
    trials = list(matrix(candidates, cases, 3))
    assert len(trials) == 126
    assert [next(c for c, _, r in trials if r == i) for i in (1, 2, 3)] == candidates


def test_failure_retains_first_turn_query_and_usage(monkeypatch):
    def interrupted(question, client, conn, run_id, *, on_query):
        client.generate("", [], [])
        on_query(QueryRun("get_kpis", {}, sql="SELECT revenue FROM ai.kpi_summary"))
        raise LLMError("account detail")

    monkeypatch.setattr("eval.harness.ask", interrupted)
    client = SimpleNamespace(
        model="fixture",
        generate=lambda *args: Turn("First reply", [], {}, {"promptTokenCount": 10}),
    )
    candidates, cases = load_inputs()
    result = trial(candidates[0], cases[0], [], client, None, 1)
    assert not result["passed"]
    assert result["problems"] == ["provider_failure:LLMError"]
    assert result["turns"][0]["text"] == "First reply"
    assert result["queries"][0]["name"] == "get_kpis"
    assert result["usage"] == {"promptTokenCount": 10}
    missing = trial(candidates[2], cases[0], [], None, None, 1)
    assert missing["problems"] == ["credential_missing"]


def test_groq_replays_local_tool_results_in_protocol_order():
    requests = []

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        message = {"role": "assistant", "content": "The answer."}
        if len(requests) == 1:
            message.update(
                content=None,
                tool_calls=[
                    {
                        "id": "test-call",
                        "type": "function",
                        "function": {"name": "get_kpis", "arguments": "{}"},
                    }
                ],
            )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": message}],
                "usage": {"prompt_tokens": 10},
            },
        )

    client = GroqClient("fixture", "fixture", transport=httpx.MockTransport(respond))
    try:
        user = client.user_message("Revenue?")
        tools = [{"name": "get_kpis"}]
        first = client.generate("system", [user], tools)
        assert first.usage == {"promptTokenCount": 10}
        replies = client.tool_results_message(first.calls, [{"rows": [{"revenue": 20}]}])
        client.generate("system", [user, first.content, replies], tools, allow_tools=False)
        assert [m["role"] for m in requests[1]["messages"]] == [
            "system",
            "user",
            "assistant",
            "tool",
        ]
        assert requests[1]["messages"][-1]["tool_call_id"] == "test-call"
        assert requests[1]["tool_choice"] == "none"
        assert not requests[1]["parallel_tool_calls"]
    finally:
        client.close()
