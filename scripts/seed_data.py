import argparse
import os
import random
from datetime import datetime, timedelta, timezone
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


TEAMS = ["Tier 1", "Tier 2", "Billing", "Technical Support", "Customer Success"]

AGENTS = [
    ("Mariam Kapanadze", "mariam.kapanadze@example.com", "Tier 1", "support_agent"),
    ("Giorgi Maisuradze", "giorgi.maisuradze@example.com", "Tier 1", "support_agent"),
    ("Nino Beridze", "nino.beridze@example.com", "Tier 2", "senior_support_agent"),
    ("Luka Gelashvili", "luka.gelashvili@example.com", "Tier 2", "senior_support_agent"),
    ("Ana Lomidze", "ana.lomidze@example.com", "Billing", "billing_specialist"),
    ("Sandro Chikovani", "sandro.chikovani@example.com", "Billing", "billing_specialist"),
    ("Tamar Abashidze", "tamar.abashidze@example.com", "Technical Support", "technical_support_engineer"),
    ("Irakli Nozadze", "irakli.nozadze@example.com", "Technical Support", "technical_support_engineer"),
    ("Elene Japaridze", "elene.japaridze@example.com", "Customer Success", "customer_success_manager"),
    ("Dato Kvaratskhelia", "dato.kvaratskhelia@example.com", "Customer Success", "customer_success_manager"),
    ("Salome Tsiklauri", "salome.tsiklauri@example.com", "Tier 1", "support_agent"),
    ("Nikoloz Dolidze", "nikoloz.dolidze@example.com", "Tier 2", "senior_support_agent"),
]

CHANNELS = ["email", "chat", "phone", "web"]
PRIORITIES = ["low", "normal", "high", "urgent"]
STATUSES = ["new", "open", "pending", "resolved", "closed"]

SUBJECTS = [
    "Cannot access account",
    "Password reset not working",
    "Billing invoice question",
    "Subscription renewal failed",
    "Email delivery delay",
    "Unable to verify domain",
    "Integration webhook failing",
    "Dashboard data looks incorrect",
    "User permissions issue",
    "Two-factor authentication problem",
    "Report export failed",
    "Customer cannot receive notification",
    "Unexpected login alert",
    "Payment method declined",
    "API rate limit question",
    "SLA escalation request",
]

CUSTOMER_NAMES = [
    "alex", "mariam", "giorgi", "nino", "sandro", "ana", "luka", "tamar",
    "david", "elene", "irakli", "salome", "nika", "dato", "tekla", "levan",
]

CUSTOMER_DOMAINS = [
    "example.com",
    "clientco.io",
    "acme.support",
    "northwind.test",
    "demo-customer.net",
]


def build_database_url() -> str:
    load_dotenv()

    db_name = os.getenv("POSTGRES_DB")
    db_user = os.getenv("POSTGRES_USER")
    db_password = os.getenv("POSTGRES_PASSWORD")
    db_port = os.getenv("POSTGRES_PORT", "5433")

    missing_vars = [
        name
        for name, value in {
            "POSTGRES_DB": db_name,
            "POSTGRES_USER": db_user,
            "POSTGRES_PASSWORD": db_password,
            "POSTGRES_PORT": db_port,
        }.items()
        if not value
    ]

    if missing_vars:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing_vars)}")

    return f"postgresql+psycopg2://{db_user}:{db_password}@localhost:{db_port}/{db_name}"


def create_db_engine() -> Engine:
    return create_engine(build_database_url(), pool_pre_ping=True)


def weighted_choice(options: list[tuple[Any, float]]) -> Any:
    values = [option[0] for option in options]
    weights = [option[1] for option in options]
    return random.choices(values, weights=weights, k=1)[0]


def reset_tables(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                TRUNCATE TABLE
                    interactions,
                    tickets,
                    agents,
                    sla_policies
                RESTART IDENTITY CASCADE;
                """
            )
        )


def seed_agents(engine: Engine) -> list[dict[str, Any]]:
    inserted_agents: list[dict[str, Any]] = []

    insert_sql = text(
        """
        INSERT INTO agents (full_name, email, team, role)
        VALUES (:full_name, :email, :team, :role)
        RETURNING agent_id, full_name, email, team, role;
        """
    )

    with engine.begin() as connection:
        for full_name, email, team, role in AGENTS:
            row = connection.execute(
                insert_sql,
                {
                    "full_name": full_name,
                    "email": email,
                    "team": team,
                    "role": role,
                },
            ).mappings().one()

            inserted_agents.append(dict(row))

    return inserted_agents


def build_sla_policy_definitions() -> list[dict[str, Any]]:
    response_targets = {
        "low": {"email": 480, "web": 360, "chat": 60, "phone": 30},
        "normal": {"email": 240, "web": 180, "chat": 30, "phone": 15},
        "high": {"email": 120, "web": 90, "chat": 15, "phone": 10},
        "urgent": {"email": 60, "web": 45, "chat": 10, "phone": 5},
    }

    resolution_targets = {
        "low": {"email": 4320, "web": 2880, "chat": 1440, "phone": 720},
        "normal": {"email": 2880, "web": 1440, "chat": 720, "phone": 480},
        "high": {"email": 1440, "web": 720, "chat": 480, "phone": 240},
        "urgent": {"email": 720, "web": 480, "chat": 240, "phone": 120},
    }

    policies: list[dict[str, Any]] = []

    for priority in PRIORITIES:
        for channel in CHANNELS:
            policies.append(
                {
                    "policy_name": f"{priority}_{channel}_sla",
                    "priority": priority,
                    "channel": channel,
                    "first_response_minutes": response_targets[priority][channel],
                    "resolution_minutes": resolution_targets[priority][channel],
                    "business_hours_only": channel in {"email", "web"},
                }
            )

    return policies


def seed_sla_policies(engine: Engine) -> dict[tuple[str, str], dict[str, Any]]:
    policy_lookup: dict[tuple[str, str], dict[str, Any]] = {}

    insert_sql = text(
        """
        INSERT INTO sla_policies (
            policy_name,
            priority,
            channel,
            first_response_minutes,
            resolution_minutes,
            business_hours_only
        )
        VALUES (
            :policy_name,
            :priority,
            :channel,
            :first_response_minutes,
            :resolution_minutes,
            :business_hours_only
        )
        RETURNING
            sla_policy_id,
            policy_name,
            priority,
            channel,
            first_response_minutes,
            resolution_minutes,
            business_hours_only;
        """
    )

    with engine.begin() as connection:
        for policy in build_sla_policy_definitions():
            row = connection.execute(insert_sql, policy).mappings().one()
            policy_lookup[(row["priority"], row["channel"])] = dict(row)

    return policy_lookup


def random_customer_email(index: int) -> str:
    name = random.choice(CUSTOMER_NAMES)
    domain = random.choice(CUSTOMER_DOMAINS)
    return f"{name}.{index}@{domain}"


def choose_status(created_at: datetime) -> str:
    age_hours = (datetime.now(timezone.utc) - created_at).total_seconds() / 3600

    if age_hours < 4:
        return weighted_choice(
            [
                ("new", 0.35),
                ("open", 0.45),
                ("pending", 0.10),
                ("resolved", 0.08),
                ("closed", 0.02),
            ]
        )

    if age_hours < 24:
        return weighted_choice(
            [
                ("new", 0.08),
                ("open", 0.35),
                ("pending", 0.25),
                ("resolved", 0.22),
                ("closed", 0.10),
            ]
        )

    return weighted_choice(
        [
            ("new", 0.02),
            ("open", 0.16),
            ("pending", 0.22),
            ("resolved", 0.30),
            ("closed", 0.30),
        ]
    )


def generate_ticket_record(
    ticket_number: int,
    agents: list[dict[str, Any]],
    policy_lookup: dict[tuple[str, str], dict[str, Any]],
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)

    created_at = now - timedelta(
        days=random.randint(0, 45),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59),
    )

    channel = weighted_choice(
        [
            ("email", 0.45),
            ("web", 0.25),
            ("chat", 0.20),
            ("phone", 0.10),
        ]
    )

    priority = weighted_choice(
        [
            ("low", 0.18),
            ("normal", 0.52),
            ("high", 0.22),
            ("urgent", 0.08),
        ]
    )

    status = choose_status(created_at)
    policy = policy_lookup[(priority, channel)]

    should_be_unassigned = status in {"new", "open"} and random.random() < 0.18
    assigned_agent = None if should_be_unassigned else random.choice(agents)

    first_assigned_at = None
    if assigned_agent:
        first_assigned_at = created_at + timedelta(minutes=random.randint(2, 90))

    first_response_at = None
    if status != "new":
        has_first_response = status in {"pending", "resolved", "closed"} or random.random() < 0.72

        if has_first_response:
            response_target = policy["first_response_minutes"]

            if random.random() < 0.22:
                response_minutes = random.randint(response_target + 1, response_target * 3)
            else:
                response_minutes = random.randint(1, max(2, response_target))

            first_response_at = created_at + timedelta(minutes=response_minutes)

    resolved_at = None
    closed_at = None
    csat_score = None
    csat_submitted_at = None

    if status in {"resolved", "closed"}:
        resolution_target = policy["resolution_minutes"]
        resolution_minutes = random.randint(
            max(20, int(resolution_target * 0.25)),
            max(30, int(resolution_target * 1.4)),
        )

        resolved_at = created_at + timedelta(minutes=resolution_minutes)

        if first_response_at and resolved_at < first_response_at:
            resolved_at = first_response_at + timedelta(minutes=random.randint(15, 240))

        if status == "closed":
            closed_at = resolved_at + timedelta(hours=random.randint(1, 72))

        if random.random() < 0.68:
            csat_score = weighted_choice(
                [
                    (1, 0.04),
                    (2, 0.08),
                    (3, 0.14),
                    (4, 0.34),
                    (5, 0.40),
                ]
            )
            csat_submitted_at = resolved_at + timedelta(hours=random.randint(1, 96))

    latest_timestamp = max(
        timestamp
        for timestamp in [
            created_at,
            first_assigned_at,
            first_response_at,
            resolved_at,
            closed_at,
            csat_submitted_at,
        ]
        if timestamp is not None
    )

    return {
        "external_ticket_id": f"SUP-{ticket_number:06d}",
        "subject": random.choice(SUBJECTS),
        "customer_email": random_customer_email(ticket_number),
        "channel": channel,
        "priority": priority,
        "status": status,
        "assigned_agent_id": assigned_agent["agent_id"] if assigned_agent else None,
        "sla_policy_id": policy["sla_policy_id"],
        "created_at": created_at,
        "first_assigned_at": first_assigned_at,
        "first_response_at": first_response_at,
        "resolved_at": resolved_at,
        "closed_at": closed_at,
        "csat_score": csat_score,
        "csat_submitted_at": csat_submitted_at,
        "updated_at": latest_timestamp,
    }


def build_interactions_for_ticket(ticket: dict[str, Any]) -> list[dict[str, Any]]:
    interactions = [
        {
            "ticket_id": ticket["ticket_id"],
            "agent_id": None,
            "interaction_type": "message",
            "direction": "inbound",
            "body": "Customer created the ticket and described the issue.",
            "created_at": ticket["created_at"] + timedelta(minutes=random.randint(0, 3)),
        }
    ]

    if ticket["assigned_agent_id"] and ticket["first_assigned_at"]:
        interactions.append(
            {
                "ticket_id": ticket["ticket_id"],
                "agent_id": ticket["assigned_agent_id"],
                "interaction_type": "assignment",
                "direction": "internal",
                "body": "Ticket assigned to support agent.",
                "created_at": ticket["first_assigned_at"],
            }
        )

    if ticket["first_response_at"]:
        interactions.append(
            {
                "ticket_id": ticket["ticket_id"],
                "agent_id": ticket["assigned_agent_id"],
                "interaction_type": "message",
                "direction": "outbound",
                "body": "Agent sent the first response to the customer.",
                "created_at": ticket["first_response_at"],
            }
        )

    if ticket["status"] == "pending":
        interactions.append(
            {
                "ticket_id": ticket["ticket_id"],
                "agent_id": ticket["assigned_agent_id"],
                "interaction_type": "internal_note",
                "direction": "internal",
                "body": "Waiting for customer reply or external dependency.",
                "created_at": ticket["updated_at"],
            }
        )

    if ticket["resolved_at"]:
        interactions.append(
            {
                "ticket_id": ticket["ticket_id"],
                "agent_id": ticket["assigned_agent_id"],
                "interaction_type": "status_change",
                "direction": "internal",
                "body": "Ticket marked as resolved.",
                "created_at": ticket["resolved_at"],
            }
        )

    if ticket["closed_at"]:
        interactions.append(
            {
                "ticket_id": ticket["ticket_id"],
                "agent_id": ticket["assigned_agent_id"],
                "interaction_type": "status_change",
                "direction": "internal",
                "body": "Ticket closed after resolution.",
                "created_at": ticket["closed_at"],
            }
        )

    return interactions


def seed_tickets_and_interactions(
    engine: Engine,
    agents: list[dict[str, Any]],
    policy_lookup: dict[tuple[str, str], dict[str, Any]],
    ticket_count: int,
) -> None:
    insert_ticket_sql = text(
        """
        INSERT INTO tickets (
            external_ticket_id,
            subject,
            customer_email,
            channel,
            priority,
            status,
            assigned_agent_id,
            sla_policy_id,
            created_at,
            first_assigned_at,
            first_response_at,
            resolved_at,
            closed_at,
            csat_score,
            csat_submitted_at,
            updated_at
        )
        VALUES (
            :external_ticket_id,
            :subject,
            :customer_email,
            :channel,
            :priority,
            :status,
            :assigned_agent_id,
            :sla_policy_id,
            :created_at,
            :first_assigned_at,
            :first_response_at,
            :resolved_at,
            :closed_at,
            :csat_score,
            :csat_submitted_at,
            :updated_at
        )
        RETURNING *;
        """
    )

    insert_interaction_sql = text(
        """
        INSERT INTO interactions (
            ticket_id,
            agent_id,
            interaction_type,
            direction,
            body,
            created_at
        )
        VALUES (
            :ticket_id,
            :agent_id,
            :interaction_type,
            :direction,
            :body,
            :created_at
        );
        """
    )

    all_interactions: list[dict[str, Any]] = []

    with engine.begin() as connection:
        for ticket_number in range(1, ticket_count + 1):
            ticket_payload = generate_ticket_record(ticket_number, agents, policy_lookup)
            inserted_ticket = connection.execute(insert_ticket_sql, ticket_payload).mappings().one()
            all_interactions.extend(build_interactions_for_ticket(dict(inserted_ticket)))

        connection.execute(insert_interaction_sql, all_interactions)


def print_seed_summary(engine: Engine) -> None:
    summary_sql = text(
        """
        SELECT 'agents' AS entity, COUNT(*) AS total FROM agents
        UNION ALL
        SELECT 'sla_policies' AS entity, COUNT(*) AS total FROM sla_policies
        UNION ALL
        SELECT 'tickets' AS entity, COUNT(*) AS total FROM tickets
        UNION ALL
        SELECT 'interactions' AS entity, COUNT(*) AS total FROM interactions
        ORDER BY entity;
        """
    )

    risk_sql = text(
        """
        SELECT
            COUNT(*) FILTER (
                WHERE t.status IN ('new', 'open')
                  AND t.assigned_agent_id IS NULL
                  AND t.created_at < NOW() - INTERVAL '30 minutes'
            ) AS unassigned_over_30_minutes,

            COUNT(*) FILTER (
                WHERE t.first_response_at IS NOT NULL
                  AND t.first_response_at > t.created_at + (sla.first_response_minutes * INTERVAL '1 minute')
            ) AS breached_first_response_sla,

            ROUND(AVG(t.csat_score)::numeric, 2) AS average_csat
        FROM tickets AS t
        JOIN sla_policies AS sla
            ON sla.sla_policy_id = t.sla_policy_id;
        """
    )

    with engine.connect() as connection:
        print("\nSeed summary:")
        for row in connection.execute(summary_sql).mappings():
            print(f"- {row['entity']}: {row['total']}")

        risk_row = connection.execute(risk_sql).mappings().one()

        print("\nOperational risk sample:")
        print(f"- Unassigned tickets over 30 minutes: {risk_row['unassigned_over_30_minutes']}")
        print(f"- First response SLA breaches: {risk_row['breached_first_response_sla']}")
        print(f"- Average CSAT: {risk_row['average_csat']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed realistic support analytics demo data.")
    parser.add_argument(
        "--tickets",
        type=int,
        default=750,
        help="Number of tickets to generate. Default: 750",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible demo data. Default: 42",
    )

    args = parser.parse_args()

    if args.tickets < 1:
        raise ValueError("--tickets must be greater than zero.")

    random.seed(args.seed)

    engine = create_db_engine()

    print("Resetting existing demo data...")
    reset_tables(engine)

    print("Seeding agents...")
    agents = seed_agents(engine)

    print("Seeding SLA policies...")
    policy_lookup = seed_sla_policies(engine)

    print(f"Generating {args.tickets} tickets and interactions...")
    seed_tickets_and_interactions(engine, agents, policy_lookup, args.tickets)

    print_seed_summary(engine)


if __name__ == "__main__":
    main()