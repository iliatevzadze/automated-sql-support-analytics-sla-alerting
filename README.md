# Automated SQL Support Analytics & SLA Alerting Pipeline

A portfolio-grade support operations analytics project that simulates a real SaaS support environment, stores support data in PostgreSQL, calculates SLA and performance metrics with advanced SQL, and sends automated Slack alerts when operational risks are detected.

The project demonstrates practical Data Engineering, SQL Analytics and Support Operations Architecture skills using Docker, PostgreSQL, Python, Slack webhooks and Systemd automation on Ubuntu Linux.

---

## 1. Project Overview

Modern support teams need reliable visibility into:

- Tickets waiting too long for a first response
- Unassigned tickets stuck in the queue
- SLA breaches by priority and channel
- Agent workload and ticket backlog
- CSAT trends and low-satisfaction risk
- Automated operational alerts before issues become escalations

This project builds a local but realistic analytics and alerting pipeline for those problems.

It includes:

- PostgreSQL database running in Docker
- Relational schema for agents, tickets, interactions and SLA policies
- Python data generator for realistic support ticket data
- Advanced SQL analytics using CTEs, filtered aggregates and window functions
- Python alerting engine that queries PostgreSQL and sends Slack alerts
- Systemd user timer for automated scheduled execution
- Secure `.env` configuration pattern for local secrets

---

## 2. Tech Stack


| Layer            | Technology                                           |
| ---------------- | ---------------------------------------------------- |
| Operating System | Ubuntu Linux                                         |
| IDE              | Cursor                                               |
| Database         | PostgreSQL 16 via Docker Compose                     |
| Analytics        | SQL                                                  |
| Backend Scripts  | Python 3                                             |
| Python Libraries | SQLAlchemy, psycopg2-binary, python-dotenv, requests |
| Alerting         | Slack Incoming Webhook                               |
| Automation       | Systemd user service and timer                       |
| Version Control  | Git                                                  |


---

## 3. Repository Structure

```text
.
├── alerts
├── data
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
├── scripts
│   ├── alert_engine.py
│   ├── db_check.py
│   ├── install_systemd_user_timer.sh
│   ├── run_alert_engine.sh
│   └── seed_data.py
├── sql
│   ├── 001_schema.sql
│   └── analytics
│       ├── 001_first_response_sla.sql
│       ├── 002_backlog_volume.sql
│       ├── 003_agent_csat_performance.sql
│       └── 004_sla_breach_countdown.sql
└── systemd
    └── user
        ├── support-sla-alert.service.template
        └── support-sla-alert.timer

```

---

## 4. Database Model

The PostgreSQL schema contains four core tables.

### `agents`

Stores support team members.

Key fields:

- `agent_id`
- `full_name`
- `email`
- `team`
- `role`
- `is_active`
- `created_at`

### `sla_policies`

Stores SLA targets by priority and channel.

Key fields:

- `sla_policy_id`
- `policy_name`
- `priority`
- `channel`
- `first_response_minutes`
- `resolution_minutes`
- `business_hours_only`
- `is_active`

### `tickets`

Stores support ticket lifecycle data.

Key fields:

- `ticket_id`
- `external_ticket_id`
- `subject`
- `customer_email`
- `channel`
- `priority`
- `status`
- `assigned_agent_id`
- `sla_policy_id`
- `created_at`
- `first_assigned_at`
- `first_response_at`
- `resolved_at`
- `closed_at`
- `csat_score`
- `csat_submitted_at`

### `interactions`

Stores ticket-level activity history.

Key fields:

- `interaction_id`
- `ticket_id`
- `agent_id`
- `interaction_type`
- `direction`
- `body`
- `created_at`

---

## 5. Analytics Queries

The project includes four analytics queries.

### 5.1 First Response SLA Analytics

File:

```text
sql/analytics/001_first_response_sla.sql

```

Purpose:

- Calculates first response elapsed time
- Compares actual response time against SLA target
- Classifies tickets as met, breached, currently breached, at risk or pending
- Uses CTEs and window ranking to prioritize operational risk

Run:

```bash
docker exec -i support_analytics_postgres psql -U support_admin -d support_analytics < sql/analytics/001_first_response_sla.sql

```

---

### 5.2 Backlog & Ticket Volume Analytics

File:

```text
sql/analytics/002_backlog_volume.sql

```

Purpose:

- Measures active backlog by status, priority, channel, team and agent
- Calculates unassigned ticket volume
- Calculates breached and at-risk first response counts
- Calculates average and maximum ticket age
- Ranks support queues by operational risk

Run:

```bash
docker exec -i support_analytics_postgres psql -U support_admin -d support_analytics < sql/analytics/002_backlog_volume.sql

```

---

### 5.3 CSAT & Agent Performance Analytics

File:

```text
sql/analytics/003_agent_csat_performance.sql

```

Purpose:

- Calculates assigned ticket volume
- Calculates active and resolved workload
- Calculates average and median first response time
- Calculates first response SLA breach rate
- Calculates average and median resolution time
- Calculates average CSAT and low-CSAT rate
- Ranks agents by quality and workload

Run:

```bash
docker exec -i support_analytics_postgres psql -U support_admin -d support_analytics < sql/analytics/003_agent_csat_performance.sql

```

---

### 5.4 SLA Breach Countdown Query

File:

```text
sql/analytics/004_sla_breach_countdown.sql

```

Purpose:

- Produces alert-ready ticket rows
- Detects unassigned tickets older than 30 minutes
- Detects tickets already breached for first response SLA
- Detects tickets close to breach
- Calculates alert score and alert reasons
- Feeds the Python Slack alerting engine

Run:

```bash
docker exec -i support_analytics_postgres psql -U support_admin -d support_analytics < sql/analytics/004_sla_breach_countdown.sql

```

---

## 6. Setup Instructions

### 6.1 Clone the repository

```bash
git clone <your-repository-url>
cd automated-sql-support-analytics-sla-alerting

```

If working locally without GitHub yet:

```bash
cd ~/projects/automated-sql-support-analytics-sla-alerting

```

---

### 6.2 Create local environment file

Copy the example environment file:

```bash
cp .env.example .env

```

Edit `.env`:

```bash
nano .env

```

Example:

```env
POSTGRES_DB=support_analytics
POSTGRES_USER=support_admin
POSTGRES_PASSWORD=change_me_strong_password
POSTGRES_PORT=5433

ALERT_WEBHOOK_PROVIDER=slack
ALERT_WEBHOOK_URL=https://replace-with-your-real-slack-webhook-url
ALERT_MAX_ROWS=10

```

Lock down local secret permissions:

```bash
chmod 600 .env

```

Security note: `.env` must never be committed to Git. Only `.env.example` belongs in the repository.

---

### 6.3 Start PostgreSQL

```bash
docker compose up -d

```

Check the container:

```bash
docker compose ps

```

Expected status:

```text
support_analytics_postgres   Up   healthy   0.0.0.0:5433->5432/tcp

```

Check logs:

```bash
docker compose logs postgres --tail=50

```

---

### 6.4 Test PostgreSQL connection

```bash
docker exec -it support_analytics_postgres psql -U support_admin -d support_analytics

```

Inside PostgreSQL:

```sql
SELECT version();
\q

```

---

### 6.5 Create Python virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate

```

Install dependencies:

```bash
pip install -r requirements.txt

```

Verify Python database connectivity:

```bash
python scripts/db_check.py

```

Expected output:

```text
Database connection successful.
Database: support_analytics
User: support_admin
Version: PostgreSQL 16...

```

---

## 7. Initialize Database Schema

Apply the schema migration:

```bash
docker exec -i support_analytics_postgres psql -U support_admin -d support_analytics < sql/001_schema.sql

```

Verify tables:

```bash
docker exec -it support_analytics_postgres psql -U support_admin -d support_analytics

```

Inside PostgreSQL:

```sql
\dt
\di
\q

```

Expected tables:

```text
agents
interactions
sla_policies
tickets

```

---

## 8. Seed Realistic Support Data

Run:

```bash
python scripts/seed_data.py

```

Default seed output creates:

```text
12 agents
16 SLA policies
750 tickets
3000+ interactions

```

Example output:

```text
Seed summary:
- agents: 12
- interactions: 3005
- sla_policies: 16
- tickets: 750

Operational risk sample:
- Unassigned tickets over 30 minutes: 26
- First response SLA breaches: 149
- Average CSAT: 3.97

```

To generate a custom number of tickets:

```bash
python scripts/seed_data.py --tickets 1000

```

To use a different random seed:

```bash
python scripts/seed_data.py --tickets 1000 --seed 123

```

---

## 9. Slack Alerting Engine

The alerting engine reads:

```text
sql/analytics/004_sla_breach_countdown.sql

```

It then formats the highest-risk tickets and sends them to Slack.

### 9.1 Dry run

Dry run does not send anything to Slack:

```bash
python scripts/alert_engine.py

```

Limit rows:

```bash
python scripts/alert_engine.py --max-rows 3

```

### 9.2 Send live Slack alert

```bash
python scripts/alert_engine.py --send --max-rows 3

```

Expected output:

```text
Alert sent successfully. Rows included: 3

```

---

## 10. Runner Script

The runner script is designed for automation.

File:

```text
scripts/run_alert_engine.sh

```

Run manually:

```bash
./scripts/run_alert_engine.sh --max-rows 3

```

It writes logs to:

```text
logs/alert_engine.log

```

Check logs:

```bash
tail -n 30 logs/alert_engine.log

```

---

## 11. Systemd Automation

This project uses a portable installer script that generates user-level Systemd files based on the current project path.

### 11.1 Install Systemd user service and timer

```bash
./scripts/install_systemd_user_timer.sh 3

```

The argument `3` means the automated alert includes 3 rows.

To install with 10 rows:

```bash
./scripts/install_systemd_user_timer.sh 10

```

### 11.2 Test the service once

```bash
systemctl --user start support-sla-alert.service

```

Check status:

```bash
systemctl --user status support-sla-alert.service --no-pager

```

For a `Type=oneshot` service, this is normal after success:

```text
Active: inactive (dead)
status=0/SUCCESS

```

### 11.3 Enable timer

```bash
systemctl --user enable --now support-sla-alert.timer

```

Check next run:

```bash
systemctl --user list-timers --all | grep support-sla-alert

```

### 11.4 Disable timer

```bash
systemctl --user disable --now support-sla-alert.timer

```

Verify stopped:

```bash
systemctl --user list-timers --all | grep support-sla-alert || echo "Timer is stopped"

```

### 11.5 View Systemd logs

```bash
journalctl --user -u support-sla-alert.service -n 50 --no-pager

```

---

## 12. Portfolio Skills Demonstrated

This project demonstrates:

- PostgreSQL schema design
- Docker Compose database setup
- SQL constraints and indexes
- Data generation for realistic analytics testing
- Advanced SQL analytics
- CTE-based query design
- Filtered aggregates
- Window functions
- SLA breach detection
- Support operations analytics
- CSAT and agent performance analysis
- Python database access with SQLAlchemy
- Webhook-based Slack alerting
- Environment-based configuration
- Secret-safe Git practices
- Linux automation with Systemd timers
- Operational logging
- Modular Git commit history

---

## 13. Example Git History

```text
Make systemd timer setup portable
Add systemd timer templates
Add alert engine runner script
Polish Slack alert formatting
Add SLA alert engine dry-run mode
Add alerting webhook configuration
Add SLA breach countdown analytics query
Add agent CSAT performance analytics query
Add backlog volume analytics query
Add first response SLA analytics query
Add realistic support analytics seed data generator
Add Python database connection smoke test
Add initial support analytics database schema
Initialize PostgreSQL Docker environment

```

---

## 14. Security Notes

- Never commit `.env`.
- Never expose Slack webhook URLs.
- Treat webhook URLs like passwords.
- Use `.env.example` for public configuration documentation.
- Rotate the Slack webhook if it is accidentally shared.
- Keep generated logs out of Git.
- Do not use demo credentials in production.

---

## 15. Future Improvements

Potential next improvements:

- Add pytest-based test suite
- Add SQL query result exports to CSV
- Add dbt models for analytics transformation
- Add Slack Block Kit formatting
- Add alert deduplication table
- Add severity thresholds in `.env`
- Add Dockerized Python runner
- Add GitHub Actions SQL linting
- Add dashboard layer with Metabase or Apache Superset
- Add business-hours-aware SLA calculations
- Add escalation policy routing by team

---

## 16. Current Status

The project currently supports:

- Local PostgreSQL database
- Realistic support data generation
- SLA and CSAT analytics
- Slack alert delivery
- Systemd timer automation
- Clean Git-tracked setup templates

This makes it suitable as a GitHub portfolio project for Data Engineering, SQL Analytics, Support Operations and Technical Operations roles.