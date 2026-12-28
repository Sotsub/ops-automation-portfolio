"""Record a local operator's approval of a posted finance report and deliver it."""

import argparse
import getpass
import json
from datetime import date

from pipeline.db import connect
from reports.schedule import approve_finance
from shared.config import Settings
from shared.logging import get_logger, new_run_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--month", type=date.fromisoformat, required=True)
    parser.add_argument("--report-id", required=True)
    args = parser.parse_args()
    settings = Settings()
    log = get_logger("reports.approve", new_run_id())
    try:
        with connect(settings) as conn:
            outcome = approve_finance(conn, args.month, args.report_id, getpass.getuser(), settings)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
    log.info("Approved finance report processed", extra={"report_id": args.report_id})
    print(json.dumps(outcome))


if __name__ == "__main__":
    main()
