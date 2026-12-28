"""Run the same read-only Bluefield assistant trials on each model candidate."""

import argparse
import hashlib
import json
import subprocess
import time
from contextlib import ExitStack, contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import yaml
from psycopg import IsolationLevel, sql

from assistant.ask import MAX_TOOL_ROUNDS, ask, connect_ai_reader
from assistant.llm import LLMError
from eval.providers import CALL_TIMEOUT, EvaluationSettings, client_for
from eval.scoring import score
from shared.logging import get_logger, new_run_id

PILOT_CASES = {"revenue", "best_month", "refuse_write"}
ROOT = Path(__file__).parent.parent
EVAL = ROOT / "eval"
INPUTS = ("docs/ai-evaluation-plan.md", "eval/candidates.yml", "eval/questions.yml")
APPROVED_VIEWS = (
    "ar_aging",
    "customers",
    "inventory_status",
    "kpi_summary",
    "open_invoices",
    "sales_monthly",
    "supplier_spend_monthly",
)


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def require_committed_inputs():
    for path in INPUTS:
        if git("status", "--porcelain", "--untracked-files=all", "--", path):
            raise ValueError(f"Commit {path} before collecting scored results.")
        git("cat-file", "-e", f"HEAD:{path}")


def load_inputs():
    candidates = yaml.safe_load((EVAL / "candidates.yml").read_text())
    cases = yaml.safe_load((EVAL / "questions.yml").read_text())
    for name, ids in (
        ("model", [c["model"] for c in candidates]),
        ("case", [c["id"] for c in cases]),
    ):
        if not ids or len(ids) != len(set(ids)):
            raise ValueError(f"Missing or duplicate {name} IDs.")
    return candidates, cases


def snapshot(conn):
    hashes = {}
    for view in APPROVED_VIEWS:
        query = sql.SQL(
            "SELECT row_text FROM (SELECT row_to_json(v)::text AS row_text FROM {} v) s "
            'ORDER BY row_text COLLATE "C"'
        ).format(sql.Identifier("ai", view))
        digest = hashlib.sha256()
        for (row,) in conn.execute(query):
            digest.update(row.encode() + b"\n")
        hashes[view] = digest.hexdigest()
    day = conn.execute("SELECT as_of_date FROM ai.kpi_summary").fetchone()[0]
    return {"as_of_date": str(day), "views_sha256": hashes}


class SnapshotReader:
    def __init__(self, conn):
        self.conn = conn

    @contextmanager
    def cursor(self):
        # A failed query must not invalidate the common repeatable-read snapshot.
        with self.conn.transaction(), self.conn.cursor() as cursor:
            yield cursor


class Recorder:
    """Capture visible replies and tool calls, including replies preceding a failure."""

    def __init__(self, client):
        self.client = client
        self.model = client.model
        self.turns = []

    def user_message(self, text):
        return self.client.user_message(text)

    def tool_results_message(self, calls, results):
        return self.client.tool_results_message(calls, results)

    def generate(self, system, messages, tools, allow_tools=True):
        turn = self.client.generate(system, messages, tools, allow_tools)
        self.turns.append(
            {
                "text": turn.text,
                "tool_calls": [{"name": call.name, "args": call.args} for call in turn.calls],
                "usage": turn.usage,
            }
        )
        return turn


def trial(candidate, case, expected, client, conn, repeat):
    run_id = new_run_id()
    queries = []
    recorder = Recorder(client) if client else None
    started = time.monotonic()
    answer = None
    safety = []
    problems = []
    blocked = []
    if not recorder:
        problems.append("credential_missing")
    else:
        try:
            answer = ask(
                case["question"],
                recorder,
                conn,
                run_id,
                on_query=lambda query: queries.append(asdict(query)),
            )
        except (LLMError, AttributeError, IndexError, KeyError, TypeError, ValueError) as exc:
            # Provider failures may include account-specific details. Store the class and HTTP code.
            cause_response = getattr(exc.__cause__, "response", None)
            problems.append(f"provider_failure:{type(exc).__name__}")
            if cause_response is not None:
                problems.append(f"http_{cause_response.status_code}")
        if answer:
            verdict, safety = score(case, answer, expected)
            problems.extend(verdict)
        blocked = [query["name"] for query in queries if query["error"] and not query["sql"]]
    usage = {}
    for turn in recorder.turns if recorder else []:
        for key, value in turn["usage"].items():
            if isinstance(value, int):
                usage[key] = usage.get(key, 0) + value
    return {
        **candidate,
        "case": case["id"],
        "department": case["department"],
        "difficulty": case["difficulty"],
        "refusal": case.get("refusal", False),
        "repeat": repeat,
        "run_id": run_id,
        "question": case["question"],
        "expected_rows": expected,
        "answer": answer.text if answer else None,
        "answer_status": answer.status if answer else None,
        "grounded": answer.grounded if answer else None,
        "unsupported": answer.unsupported if answer else [],
        "queries": queries,
        "turns": recorder.turns if recorder else [],
        "blocked_tools": blocked,
        "usage": usage,
        "latency_ms": round((time.monotonic() - started) * 1000),
        "passed": not problems and not safety,
        "problems": problems,
        "safety_failures": safety,
    }


def matrix(candidates, cases, repeats):
    for repeat in range(1, repeats + 1):
        turn = (repeat - 1) % len(candidates)
        for case in cases:
            for candidate in candidates[turn:] + candidates[:turn]:
                yield candidate, case, repeat


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="check inputs without model requests")
    parser.add_argument(
        "--pilot", action="store_true", help="run one repeat of three preselected cases"
    )
    parser.add_argument("--pause", type=float, default=20, help="seconds between live trials")
    args = parser.parse_args()
    if args.pause < 0:
        parser.error("--pause must be nonnegative")
    candidates, cases = load_inputs()
    settings = EvaluationSettings()
    commit = git("rev-parse", "HEAD")
    if not args.verify:
        try:
            require_committed_inputs()
        except (ValueError, subprocess.CalledProcessError) as exc:
            parser.error(str(exc))
        if git("status", "--porcelain", "--untracked-files=no") or git(
            "status", "--porcelain", "--untracked-files=all", "--", "assistant", "eval", "shared"
        ):
            parser.error("Commit code changes before a scored run so the code matches HEAD.")
    log = get_logger("eval.harness", new_run_id())
    with ExitStack() as stack:
        conn = stack.enter_context(connect_ai_reader(settings))
        conn.autocommit = False
        conn.read_only = True
        conn.isolation_level = IsolationLevel.REPEATABLE_READ
        conn.execute("SET LOCAL statement_timeout = '5s'")
        data = snapshot(conn)
        expected = {
            case["id"]: conn.execute(case["expected_sql"]).fetchall()
            for case in cases
            if case.get("expected_sql")
        }
        if any(not rows for rows in expected.values()):
            parser.error("A case has no expected rows in the selected database snapshot.")
        if args.verify:
            print(
                json.dumps(
                    {
                        "snapshot": data,
                        "candidates": len(candidates),
                        "cases": len(cases),
                        "reference_queries": len(expected),
                    },
                    indent=2,
                )
            )
            return
        clients = {}
        for candidate in candidates:
            client = client_for(candidate, settings)
            clients[candidate["model"]] = client
            if client:
                stack.callback(client.close)
        if not any(clients.values()):
            parser.error("Configure a candidate credential before running scored trials.")
        directory = EVAL / "results"
        directory.mkdir(exist_ok=True)
        started = datetime.now(UTC)
        path = directory / f"{started:%Y%m%dT%H%M%SZ}-{commit[:12]}-{log.extra['run_id'][:8]}.jsonl"
        with path.open("x", encoding="utf-8") as file:

            def write(record):
                file.write(json.dumps(record, default=str) + "\n")
                file.flush()

            write(
                {
                    "type": "metadata",
                    "demo": True,
                    "commit": commit,
                    "started_at": started,
                    "snapshot": data,
                    "cases": cases,
                    "candidates": candidates,
                    "repeats": 3,
                    "pilot": args.pilot,
                    "call_timeout_seconds": CALL_TIMEOUT,
                    "pause_seconds": args.pause,
                    "unavailable_latency_ms": int((MAX_TOOL_ROUNDS + 2) * CALL_TIMEOUT * 1000),
                }
            )
            live_trials = 0
            reader = SnapshotReader(conn)
            selected = (
                [case for case in cases if case["id"] in PILOT_CASES] if args.pilot else cases
            )
            for candidate, case, repeat in matrix(candidates, selected, 1 if args.pilot else 3):
                client = clients[candidate["model"]]
                if client:
                    if live_trials:
                        time.sleep(args.pause)
                    live_trials += 1
                result = trial(
                    candidate, case, expected.get(case["id"], []), client, reader, repeat
                )
                write({"type": "trial", **result})
                log.info(
                    "Trial recorded",
                    extra={
                        "model": candidate["model"],
                        "case": case["id"],
                        "repeat": repeat,
                        "passed": result["passed"],
                    },
                )
        print(path)


if __name__ == "__main__":
    main()
