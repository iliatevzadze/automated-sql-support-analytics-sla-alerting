/*
    SLA Breach Countdown Query

    Purpose:
    - Identify tickets that need immediate operational attention.
    - Calculate time remaining until first response SLA breach.
    - Detect tickets already breached.
    - Detect unassigned tickets older than 30 minutes.
    - Produce alert-ready rows for the Python alerting engine.

    This query is intentionally alert-oriented, not dashboard-oriented.
*/

WITH open_ticket_sla AS (
    SELECT
        t.ticket_id,
        t.external_ticket_id,
        t.subject,
        t.customer_email,
        t.channel,
        t.priority,
        t.status,
        t.created_at,
        t.first_assigned_at,
        t.first_response_at,
        t.assigned_agent_id,

        COALESCE(a.full_name, 'Unassigned') AS assigned_agent_name,
        COALESCE(a.team, 'Unassigned') AS assigned_team,

        sla.policy_name,
        sla.first_response_minutes,
        sla.resolution_minutes,

        ROUND(
            EXTRACT(EPOCH FROM (NOW() - t.created_at)) / 60.0,
            2
        ) AS ticket_age_minutes,

        ROUND(
            EXTRACT(
                EPOCH FROM (
                    t.created_at + (sla.first_response_minutes * INTERVAL '1 minute') - NOW()
                )
            ) / 60.0,
            2
        ) AS minutes_until_first_response_breach

    FROM tickets AS t
    INNER JOIN sla_policies AS sla
        ON sla.sla_policy_id = t.sla_policy_id
    LEFT JOIN agents AS a
        ON a.agent_id = t.assigned_agent_id
    WHERE t.status IN ('new', 'open', 'pending')
),

classified_alerts AS (
    SELECT
        *,

        CASE
            WHEN assigned_agent_id IS NULL
                 AND ticket_age_minutes >= 30
                THEN TRUE
            ELSE FALSE
        END AS is_unassigned_over_30_minutes,

        CASE
            WHEN first_response_at IS NULL
                 AND minutes_until_first_response_breach < 0
                THEN TRUE
            ELSE FALSE
        END AS is_first_response_breached,

        CASE
            WHEN first_response_at IS NULL
                 AND minutes_until_first_response_breach BETWEEN 0 AND 30
                THEN TRUE
            ELSE FALSE
        END AS is_first_response_breach_within_30_minutes,

        CASE
            WHEN priority IN ('urgent', 'high')
                 AND status IN ('new', 'open', 'pending')
                THEN TRUE
            ELSE FALSE
        END AS is_high_priority_active

    FROM open_ticket_sla
),

alert_scoring AS (
    SELECT
        *,

        (
            CASE priority
                WHEN 'urgent' THEN 50
                WHEN 'high' THEN 35
                WHEN 'normal' THEN 20
                WHEN 'low' THEN 10
            END
            +
            CASE WHEN is_first_response_breached THEN 40 ELSE 0 END
            +
            CASE WHEN is_first_response_breach_within_30_minutes THEN 25 ELSE 0 END
            +
            CASE WHEN is_unassigned_over_30_minutes THEN 25 ELSE 0 END
            +
            CASE WHEN status = 'new' THEN 10 ELSE 0 END
        ) AS alert_score,

        ARRAY_REMOVE(
            ARRAY[
                CASE
                    WHEN is_unassigned_over_30_minutes
                        THEN 'unassigned_over_30_minutes'
                END,
                CASE
                    WHEN is_first_response_breached
                        THEN 'first_response_sla_breached'
                END,
                CASE
                    WHEN is_first_response_breach_within_30_minutes
                        THEN 'first_response_breach_within_30_minutes'
                END,
                CASE
                    WHEN is_high_priority_active
                        THEN 'high_priority_active_ticket'
                END
            ],
            NULL
        ) AS alert_reasons

    FROM classified_alerts
),

ranked_alerts AS (
    SELECT
        *,

        ROW_NUMBER() OVER (
            ORDER BY
                alert_score DESC,
                minutes_until_first_response_breach ASC,
                ticket_age_minutes DESC,
                created_at ASC
        ) AS alert_rank

    FROM alert_scoring
    WHERE is_unassigned_over_30_minutes
       OR is_first_response_breached
       OR is_first_response_breach_within_30_minutes
       OR is_high_priority_active
)

SELECT
    alert_rank,
    alert_score,
    external_ticket_id,
    priority,
    channel,
    status,
    assigned_team,
    assigned_agent_name,
    ticket_age_minutes,
    first_response_minutes AS first_response_sla_minutes,
    minutes_until_first_response_breach,
    alert_reasons,
    subject,
    customer_email,
    created_at
FROM ranked_alerts
ORDER BY alert_rank
LIMIT 50;