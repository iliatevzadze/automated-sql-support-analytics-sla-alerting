BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS agents (
    agent_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    team TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'support_agent',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT agents_email_format_chk
        CHECK (email ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$')
);

CREATE TABLE IF NOT EXISTS sla_policies (
    sla_policy_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    policy_name TEXT NOT NULL UNIQUE,
    priority TEXT NOT NULL,
    channel TEXT NOT NULL,
    first_response_minutes INTEGER NOT NULL,
    resolution_minutes INTEGER NOT NULL,
    business_hours_only BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT sla_priority_chk
        CHECK (priority IN ('low', 'normal', 'high', 'urgent')),

    CONSTRAINT sla_channel_chk
        CHECK (channel IN ('email', 'chat', 'phone', 'web')),

    CONSTRAINT sla_first_response_positive_chk
        CHECK (first_response_minutes > 0),

    CONSTRAINT sla_resolution_positive_chk
        CHECK (resolution_minutes > 0),

    CONSTRAINT sla_resolution_after_first_response_chk
        CHECK (resolution_minutes >= first_response_minutes)
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    external_ticket_id TEXT NOT NULL UNIQUE,

    subject TEXT NOT NULL,
    customer_email TEXT NOT NULL,
    channel TEXT NOT NULL,
    priority TEXT NOT NULL,
    status TEXT NOT NULL,

    assigned_agent_id UUID REFERENCES agents(agent_id),
    sla_policy_id UUID NOT NULL REFERENCES sla_policies(sla_policy_id),

    created_at TIMESTAMPTZ NOT NULL,
    first_assigned_at TIMESTAMPTZ,
    first_response_at TIMESTAMPTZ,
    resolved_at TIMESTAMPTZ,
    closed_at TIMESTAMPTZ,

    csat_score INTEGER,
    csat_submitted_at TIMESTAMPTZ,

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT tickets_channel_chk
        CHECK (channel IN ('email', 'chat', 'phone', 'web')),

    CONSTRAINT tickets_priority_chk
        CHECK (priority IN ('low', 'normal', 'high', 'urgent')),

    CONSTRAINT tickets_status_chk
        CHECK (status IN ('new', 'open', 'pending', 'resolved', 'closed')),

    CONSTRAINT tickets_customer_email_format_chk
        CHECK (customer_email ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'),

    CONSTRAINT tickets_csat_score_chk
        CHECK (csat_score IS NULL OR csat_score BETWEEN 1 AND 5),

    CONSTRAINT tickets_first_response_after_created_chk
        CHECK (first_response_at IS NULL OR first_response_at >= created_at),

    CONSTRAINT tickets_resolved_after_created_chk
        CHECK (resolved_at IS NULL OR resolved_at >= created_at),

    CONSTRAINT tickets_closed_after_created_chk
        CHECK (closed_at IS NULL OR closed_at >= created_at)
);

CREATE TABLE IF NOT EXISTS interactions (
    interaction_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ticket_id UUID NOT NULL REFERENCES tickets(ticket_id) ON DELETE CASCADE,
    agent_id UUID REFERENCES agents(agent_id),

    interaction_type TEXT NOT NULL,
    direction TEXT NOT NULL,
    body TEXT NOT NULL,

    created_at TIMESTAMPTZ NOT NULL,

    CONSTRAINT interactions_type_chk
        CHECK (interaction_type IN ('message', 'internal_note', 'status_change', 'assignment')),

    CONSTRAINT interactions_direction_chk
        CHECK (direction IN ('inbound', 'outbound', 'internal'))
);

CREATE INDEX IF NOT EXISTS idx_tickets_status_created_at
    ON tickets (status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_tickets_priority_status_created_at
    ON tickets (priority, status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_tickets_assigned_agent_id
    ON tickets (assigned_agent_id);

CREATE INDEX IF NOT EXISTS idx_tickets_sla_policy_id
    ON tickets (sla_policy_id);

CREATE INDEX IF NOT EXISTS idx_tickets_first_response_at
    ON tickets (first_response_at)
    WHERE first_response_at IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_tickets_unassigned_open
    ON tickets (created_at DESC)
    WHERE assigned_agent_id IS NULL
      AND status IN ('new', 'open');

CREATE INDEX IF NOT EXISTS idx_tickets_open_sla_monitoring
    ON tickets (priority, created_at DESC)
    WHERE status IN ('new', 'open', 'pending');

CREATE INDEX IF NOT EXISTS idx_interactions_ticket_created_at
    ON interactions (ticket_id, created_at);

CREATE INDEX IF NOT EXISTS idx_interactions_agent_created_at
    ON interactions (agent_id, created_at DESC)
    WHERE agent_id IS NOT NULL;

COMMIT;