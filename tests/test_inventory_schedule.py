import httpx
import pytest

from sync.inventory import run_schedule


def test_throttled_schedule_waits_before_fresh_check():
    calls = []
    response = httpx.Response(
        429, headers={"Retry-After": "90"}, request=httpx.Request("GET", "https://example.test")
    )

    def check():
        calls.append("check")
        if len(calls) == 1:
            response.raise_for_status()
        raise ValueError("review")

    with pytest.raises(ValueError, match="review"):
        run_schedule(check, 30, calls.append)
    assert calls == ["check", 90, "check"]


def test_default_checks_once():
    calls = []
    run_schedule(lambda: calls.append(1), None)
    assert calls == [1]
