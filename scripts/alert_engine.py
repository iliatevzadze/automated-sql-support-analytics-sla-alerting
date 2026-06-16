import argparse
import os
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ALERT_QUERY_PATH = PROJECT_ROOT / "sql" / "analytics" / "004_sla_breach_countdown.sql"


def load_required_env() -> dict[str, str]:
    load_dotenv(PROJECT_ROOT / ".env")

    required_values = {
        "POSTGRES_DB": os.getenv("POSTGRES_DB"),
        "POSTGRES_USER": os.getenv("POSTGRES_USER"),
        "POSTGRES_PASSWORD": os.getenv("POSTGRES_PASSWORD"),
        "POSTGRES_PORT": os.getenv("POSTGRES_PORT", "5433"),
        "ALERT_WEBHOOK_PROVIDER": os.getenv("ALERT_WEBHOOK_PROVIDER", "discord"),
        "ALERT_WEBHOOK_URL": os.getenv("ALERT_WEBHOOK_URL"),
        "ALERT_MAX_ROWS": os.getenv("ALERT_MAX_ROWS", "10"),
    }

    missing_keys = [key for key, value in required_values.items() if not value]

    if missing_keys:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing_keys)}")

    return {key: str(value) for key, value in required_values.items()}


def build_database_url(config: dict[str, str]) -> str:
    return (
        "postgresql+psycopg2://"
        f"{config['POSTGRES_USER']}:{config['POSTGRES_PASSWORD']}"
        f"@localhost:{config['POSTGRES_PORT']}/{config['POSTGRES_DB']}"
    )


def create_db_engine(config: dict[str, str]) -> Engine:
    return create_engine(build_database_url(config), pool_pre_ping=True)


def load_alert_query() -> str:
    if not ALERT_QUERY_PATH.exists():
        raise FileNotFoundError(f"Alert query file not found: {ALERT_QUERY_PATH}")

    return ALERT_QUERY_PATH.read_text()


def fetch_alert_rows(engine: Engine, max_rows: int) -> list[dict[str, Any]]:
    query = load_alert_query()

    with engine.connect() as connection:
        result = connection.execute(text(query))
        rows = [dict(row) for row in result.mappings().all()]

    return rows[:max_rows]


def format_alert_reasons(raw_reasons: Any) -> str:
    if raw_reasons is None:
        return "none"

    if isinstance(raw_reasons, list):
        return ", ".join(str(reason) for reason in raw_reasons)

    if isinstance(raw_reasons, tuple):
        return ", ".join(str(reason) for reason in raw_reasons)

    return str(raw_reasons)


def format_markdown_alert(rows: list[dict[str, Any]], provider: str = "slack") -> str:
    normalized_provider = provider.lower().strip()
    is_slack = normalized_provider == "slack"

    bold_open = "*" if is_slack else "**"
    bold_close = "*" if is_slack else "**"
    item_prefix = "•" if is_slack else "-"

    if not rows:
        return (
            f"✅ {bold_open}Support SLA Monitor{bold_close}\n\n"
            "No active SLA risks were detected in the current run."
        )

    lines = [
        f"🚨 {bold_open}Support SLA Monitor — Active Risk Alert{bold_close}",
        "",
        f"Detected {bold_open}{len(rows)}{bold_close} ticket(s) requiring operational attention.",
        "",
    ]

    for row in rows:
        minutes_until_breach = row.get("minutes_until_first_response_breach")
        ticket_age_minutes = row.get("ticket_age_minutes")

        lines.extend(
            [
                f"{bold_open}#{row.get('alert_rank')} — {row.get('external_ticket_id')}{bold_close}",
                f"{item_prefix} {bold_open}Score:{bold_close} {row.get('alert_score')}",
                f"{item_prefix} {bold_open}Priority:{bold_close} {row.get('priority')}",
                f"{item_prefix} {bold_open}Status:{bold_close} {row.get('status')}",
                f"{item_prefix} {bold_open}Channel:{bold_close} {row.get('channel')}",
                f"{item_prefix} {bold_open}Assigned:{bold_close} {row.get('assigned_agent_name')} / {row.get('assigned_team')}",
                f"{item_prefix} {bold_open}Ticket age:{bold_close} {ticket_age_minutes} minutes",
                f"{item_prefix} {bold_open}Minutes until first-response breach:{bold_close} {minutes_until_breach}",
                f"{item_prefix} {bold_open}Reasons:{bold_close} {format_alert_reasons(row.get('alert_reasons'))}",
                f"{item_prefix} {bold_open}Subject:{bold_close} {row.get('subject')}",
                "",
            ]
        )

    return "\n".join(lines).strip()


def build_webhook_payload(provider: str, message: str) -> dict[str, Any]:
    normalized_provider = provider.lower().strip()

    if normalized_provider == "discord":
        return {"content": message}

    if normalized_provider == "slack":
        return {"text": message}

    raise ValueError(
        "Unsupported ALERT_WEBHOOK_PROVIDER. Expected one of: discord, slack."
    )


def validate_webhook_url(webhook_url: str) -> None:
    invalid_values = {
        "https://replace-with-your-webhook-url",
        "replace-with-your-webhook-url",
        "",
    }

    if webhook_url.strip() in invalid_values:
        raise RuntimeError(
            "ALERT_WEBHOOK_URL is still using the placeholder value. "
            "Add a real Discord or Slack webhook URL before sending."
        )


def send_webhook(provider: str, webhook_url: str, message: str) -> None:
    validate_webhook_url(webhook_url)

    payload = build_webhook_payload(provider, message)

    response = requests.post(
        webhook_url,
        json=payload,
        timeout=15,
    )

    if response.status_code >= 400:
        raise RuntimeError(
            f"Webhook delivery failed with status {response.status_code}: {response.text}"
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run support SLA alert checks and optionally send webhook notification."
    )

    parser.add_argument(
        "--send",
        action="store_true",
        help="Send the alert to the configured webhook. Without this flag, dry-run mode is used.",
    )

    parser.add_argument(
        "--max-rows",
        type=int,
        default=None,
        help="Override ALERT_MAX_ROWS for this run.",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_required_env()

    max_rows = args.max_rows or int(config["ALERT_MAX_ROWS"])

    if max_rows < 1:
        raise ValueError("ALERT_MAX_ROWS or --max-rows must be greater than zero.")

    engine = create_db_engine(config)
    rows = fetch_alert_rows(engine, max_rows=max_rows)
    message = format_markdown_alert(rows, provider=config["ALERT_WEBHOOK_PROVIDER"])

    if args.send:
        send_webhook(
            provider=config["ALERT_WEBHOOK_PROVIDER"],
            webhook_url=config["ALERT_WEBHOOK_URL"],
            message=message,
        )
        print(f"Alert sent successfully. Rows included: {len(rows)}")
        return

    print("DRY RUN MODE — no webhook was sent.")
    print("=" * 80)
    print(message)
    print("=" * 80)
    print(f"Rows included: {len(rows)}")


if __name__ == "__main__":
    main()