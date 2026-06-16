/*
    First Response SLA Analytics

    Purpose:
    - Calculate first response time in minutes.
    - Compare actual response time against SLA policy.
    - Detect breached, at-risk, pending and compliant tickets.
    - Rank tickets by operational urgency.
*/

WITH ticket_sla_base AS (
    SELECT
        t.ticket_id,
        t.external_ticket_id,
        t.subject,
        t.customer_email,
        t.channel,
        t.priority,
        t.status,
        t.created_at,
        t.first_response_at,
        t.assigned_agent_id,
        a.full_name AS assigned_agent_name,
        sla.first_response_minutes,

        ROUND(
            EXTRACT(
                EPOCH FROM (
                    COALESCE(t.first_response_at, NOW()) - t.created_at
                )
            ) / 60.0,
            2
        ) AS elapsed_first_response_minutes

    FROM tickets AS t
    INNER JOIN sla_policies AS sla
        ON sla.sla_policy_id = t.sla_policy_id
    LEFT JOIN agents AS a
        ON a.agent_id = t.assigned_agent_id
    WHERE t.status IN ('new', 'open', 'pending', 'resolved', 'closed')
),

classified_tickets AS (
    SELECT
        *,
        ROUND(
            first_response_minutes - elapsed_first_response_minutes,
            2
        ) AS minutes_until_first_response_sla_breach,

        CASE
            WHEN first_response_at IS NOT NULL
                 AND elapsed_first_response_minutes <= first_response_minutes
                THEN 'met'

            WHEN first_response_at IS NOT NULL
                 AND elapsed_first_response_minutes > first_response_minutes
                THEN 'breached'

            WHEN first_response_at IS NULL
                 AND elapsed_first_response_minutes > first_response_minutes
                THEN 'currently_breached'

            WHEN first_response_at IS NULL
                 AND elapsed_first_response_minutes >= first_response_minutes * 0.8
                THEN 'at_risk'

            ELSE 'pending_with_time_remaining'
        END AS first_response_sla_status

    FROM ticket_sla_base
),

ranked_tickets AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY first_response_sla_status
            ORDER BY
                CASE priority
                    WHEN 'urgent' THEN 1
                    WHEN 'high' THEN 2
                    WHEN 'normal' THEN 3
                    WHEN 'low' THEN 4
                END,
                minutes_until_first_response_sla_breach ASC,
                created_at ASC
        ) AS status_priority_rank
    FROM classified_tickets
)

SELECT
    external_ticket_id,
    priority,
    channel,
    status,
    COALESCE(assigned_agent_name, 'Unassigned') AS assigned_agent_name,
    created_at,
    first_response_at,
    first_response_minutes AS sla_target_minutes,
    elapsed_first_response_minutes,
    minutes_until_first_response_sla_breach,
    first_response_sla_status,
    status_priority_rank
FROM ranked_tickets
WHERE first_response_sla_status IN (
    'currently_breached',
    'breached',
    'at_risk',
    'pending_with_time_remaining'
)
ORDER BY
    CASE first_response_sla_status
        WHEN 'currently_breached' THEN 1
        WHEN 'breached' THEN 2
        WHEN 'at_risk' THEN 3
        WHEN 'pending_with_time_remaining' THEN 4
        WHEN 'met' THEN 5
    END,
    CASE priority
        WHEN 'urgent' THEN 1
        WHEN 'high' THEN 2
        WHEN 'normal' THEN 3
        WHEN 'low' THEN 4
    END,
    minutes_until_first_response_sla_breach ASC
LIMIT 50;