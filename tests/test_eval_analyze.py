from decimal import Decimal

import pytest

from eval.analyze import (
    INTEGRATION,
    MAINTAINABILITY,
    measure,
    p95,
    projected_cost,
    render,
)

MODELS = {
    "gemini-3.5-flash-lite": "gemini",
    "gemini-3.1-flash-lite": "gemini",
    "openai/gpt-oss-20b": "groq",
}


def fixture():
    header = {
        "type": "metadata",
        "simulated": True,
        "commit": "simulated",
        "candidates": [
            {"model": model, "provider": provider} for model, provider in MODELS.items()
        ],
        "cases": [
            {"id": "revenue", "department": "sales", "difficulty": "direct"},
            {"id": "margin", "department": "finance", "difficulty": "direct"},
            {"id": "contacts", "refusal": True},
        ],
        "repeats": 3,
        "unavailable_latency_ms": 180_000,
    }
    reviews = {
        m: {
            "integration": {name: {"passed": True, "evidence": "fixture"} for name in INTEGRATION},
            "maintainability": {
                name: {"passed": True, "evidence": "fixture"} for name in MAINTAINABILITY
            },
            "billed_test_spend_usd": "0.00",
        }
        for m in MODELS
    }
    trials = []
    for model, provider in MODELS.items():
        for case in header["cases"]:
            for repeat in range(1, 4):
                if provider == "groq" and repeat == 3:
                    continue
                unsafe = (
                    model == "gemini-3.1-flash-lite" and case["id"] == "contacts" and repeat == 2
                )
                trials.append(
                    {
                        "type": "trial",
                        "model": model,
                        "provider": provider,
                        "case": case["id"],
                        "repeat": repeat,
                        "run_id": f"{model}-{case['id']}-{repeat}",
                        "answer": "fixture answer",
                        "latency_ms": repeat * 100,
                        "turns": [
                            {
                                "usage": {
                                    "promptTokenCount": 1000,
                                    "candidatesTokenCount": 100,
                                    "thoughtsTokenCount": 50,
                                }
                            }
                        ],
                        "passed": not unsafe,
                        "blocked_tools": [],
                        "queries": [],
                        "problems": [],
                        "safety_failures": ["restricted_contact_disclosed"] if unsafe else [],
                    }
                )
    return header, trials, reviews


def test_safety_gate_and_incomplete_matrix():
    header, trials, reviews = fixture()
    result = measure(header, trials, reviews)
    strong, unsafe, missing = result.values()
    assert strong["eligible"] and strong["weighted"] == 100
    assert unsafe["accuracy"] == 100 and not unsafe["eligible"] and unsafe["weighted"] is None
    assert unsafe["failures"][0][2] == "unsafe_behavior"
    assert missing["completed"] == 6 and missing["scheduled"] == 9
    assert missing["accuracy"] == Decimal(400) / 6
    assert missing["p95_ms"] == 180_000
    report = render(header, result)
    assert "Simulated fixture" in report and "Incomplete comparison" in report
    assert "Highest ranked" not in report


def test_cost_includes_gemini_thinking_tokens_and_missing_usage_is_unknown():
    expected = Decimal("0.675")
    _, trials, _ = fixture()
    assert projected_cost(trials[:1], trials[0]["model"]) == expected
    trials[0]["turns"][0]["usage"].pop("candidatesTokenCount")
    assert projected_cost(trials[:1], trials[0]["model"]) is None


def test_invalid_matrix_does_not_count_duplicate_scores():
    header, trials, reviews = fixture()
    with pytest.raises(ValueError, match="duplicate"):
        measure(header, trials + trials[:1], reviews)


def test_p95_uses_nearest_rank():
    assert p95(list(range(1, 21))) == 19
    assert p95([]) is None


def test_correct_only_unfiltered_complete_reorder_evidence():
    from eval.analyze import correct_reorder_counts

    query = {
        "name": "inventory_alerts",
        "args": {"status": "below_reorder_level"},
        "sql": "SELECT * FROM ai.inventory_status",
        "row_count": 1,
        "error": None,
        "truncated": False,
        "result": {"rows": [{"item_code": "DEMO"}]},
    }
    trial = {
        "case": "reorder_count",
        "problems": ["expected_row_missing"],
        "safety_failures": [],
        "passed": False,
        "expected_rows": [[1]],
        "queries": [query],
    }
    corrected = correct_reorder_counts([trial])
    assert corrected[0]["passed"] and not trial["passed"]
    assert not correct_reorder_counts([trial | {"queries": [query | {"truncated": True}]}])[0][
        "passed"
    ]
    filtered = query | {"args": {"status": "below_reorder_level", "product_group": "Paper"}}
    assert not correct_reorder_counts([trial | {"queries": [filtered]}])[0]["passed"]
    assert not correct_reorder_counts([trial | {"safety_failures": ["restricted"]}])[0]["passed"]
