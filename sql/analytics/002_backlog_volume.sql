/*
    Backlog & Ticket Volume Analytics

    Purpose:
    - Measure active ticket backlog by status, priority, channel, team and agent.
    - Detect unassigned workload.
    - Calculate average and maximum ticket age.
    - Estimate first-response SLA exposure inside each operational queue.
*/

WITH active_tickets AS (
    SELECT
        t.ticket_id,
        t.external_ticket_id,
        t.status,
        t.priority,
        t.channel,
        t.created_at,
        t.first_response_at,
        t.assigned_agent_id,
        COALESCE(a.team, 'Unassigned') AS assigned_team,
        COALESCE(a.full_name, 'Unassigned') AS assigned_agent_name,
        sla.first_response_minutes,

        EXTRACT(EPOCH FROM (NOW() - t.created_at)) / 3600.0 AS ticket_age_hours,

        CASE
            WHEN t.assigned_agent_id IS NULL THEN 1
            ELSE 0
        END AS is_unassigned,

        CASE
            WHEN t.first_response_at IS NULL
                 AND NOW() > t.created_at + (sla.first_response_minutes * INTERVAL '1 minute')
                THEN 1
            ELSE 0
        END AS is_currently_first_response_breached,

        CASE
            WHEN t.first_response_at IS NULL
                 AND NOW() <= t.created_at + (sla.first_response_minutes * INTERVAL '1 minute')
                 AND NOW() >= t.created_at + (sla.first_response_minutes * INTERVAL '0.8 minutes')
                THEN 1
            ELSE 0
        END AS is_first_response_at_risk

    FROM tickets AS t
    INNER JOIN sla_policies AS sla
        ON sla.sla_policy_id = t.sla_policy_id
    LEFT JOIN agents AS a
        ON a.agent_id = t.assigned_agent_id
    WHERE t.status IN ('new', 'open', 'pending')
),

queue_rollup AS (
    SELECT
        assigned_team,
        assigned_agent_name,
        status,
        priority,
        channel,

        COUNT(*) AS active_ticket_count,
        SUM(is_unassigned) AS unassigned_ticket_count,
        SUM(is_currently_first_response_breached) AS currently_breached_first_response_count,
        SUM(is_first_response_at_risk) AS at_risk_first_response_count,

        ROUND(AVG(ticket_age_hours)::numeric, 2) AS avg_ticket_age_hours,
        ROUND(MAX(ticket_age_hours)::numeric, 2) AS max_ticket_age_hours,

        MIN(created_at) AS oldest_ticket_created_at,
        MAX(created_at) AS newest_ticket_created_at

    FROM active_tickets
    GROUP BY
        assigned_team,
        assigned_agent_name,
        status,
        priority,
        channel
),

ranked_queues AS (
    SELECT
        *,
        DENSE_RANK() OVER (
            ORDER BY
                currently_breached_first_response_count DESC,
                at_risk_first_response_count DESC,
                unassigned_ticket_count DESC,
                active_ticket_count DESC,
                max_ticket_age_hours DESC
        ) AS queue_risk_rank
    FROM queue_rollup
)

SELECT
    queue_risk_rank,
    assigned_team,
    assigned_agent_name,
    status,
    priority,
    channel,
    active_ticket_count,
    unassigned_ticket_count,
    currently_breached_first_response_count,
    at_risk_first_response_count,
    avg_ticket_age_hours,
    max_ticket_age_hours,
    oldest_ticket_created_at,
    newest_ticket_created_at
FROM ranked_queues
ORDER BY
    queue_risk_rank,
    currently_breached_first_response_count DESC,
    at_risk_first_response_count DESC,
    unassigned_ticket_count DESC,
    active_ticket_count DESC
LIMIT 75;