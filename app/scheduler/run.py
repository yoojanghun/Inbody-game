import argparse
from datetime import UTC, date, datetime

from app.services.weekly_judgement_service import run_weekly_judgements


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Manual scheduler job runner")
    sub = parser.add_subparsers(dest="command", required=True)

    weekly = sub.add_parser("weekly", help="Run weekly seal judgements")
    weekly.add_argument(
        "--week",
        type=date.fromisoformat,
        default=None,
        help="Target week_start (Monday YYYY-MM-DD)",
    )

    args = parser.parse_args(argv)
    if args.command == "weekly":
        summary = run_weekly_judgements(
            now=datetime.now(UTC),
            target_week_start=args.week,
        )
        print(f"weekly_judgement ok={summary.ok} failed={summary.failed}")


if __name__ == "__main__":
    main()
