/*
    CSAT & Agent Performance Analytics

    Purpose:
    - Measure support agent workload and customer satisfaction.
    - Calculate first response performance by agent.
    - Calculate resolution speed by agent.
    - Track CSAT averages and low-CSAT risk.
    - Rank agents using operational quality indicators.

    Notes:
    - Unassigned tickets are excluded because this is agent-level performance.
    - Active workload is still included to show current pressure per agent.
*/

WITH ticket_metrics AS (
    SELECT
        t.ticket_id,
        t.external_ticket_id,
        t.status,
        t.priority,
        t.channel,
        t.created_at,
        t.first_response_at,
        t.resolved_at,
        t.closed_at,
        t.csat_score,
        t.assigned_agent_id,

        a.full_name AS agent_name,
        a.team AS agent_team,

        sla.first_response_minutes,
        sla.resolution_minutes,

        CASE
            WHEN t.priority = 'urgent' THEN 4
            WHEN t.priority = 'high' THEN 3
            WHEN t.priority = 'normal' THEN 2
            WHEN t.priority = 'low' THEN 1
        END AS priority_weight,

        CASE
            WHEN t.first_response_at IS NOT NULL
                THEN EXTRACT(EPOCH FROM (t.first_response_at - t.created_at)) / 60.0
            ELSE NULL
        END AS actual_first_response_minutes,

        CASE
            WHEN t.resolved_at IS NOT NULL
                THEN EXTRACT(EPOCH FROM (t.resolved_at - t.created_at)) / 3600.0
            ELSE NULL
        END AS actual_resolution_hours,

        CASE
            WHEN t.first_response_at IS NOT NULL
                 AND t.first_response_at > t.created_at + (sla.first_response_minutes * INTERVAL '1 minute')
                THEN 1
            ELSE 0
        END AS first_response_sla_breached,

        CASE
            WHEN t.resolved_at IS NOT NULL
                 AND t.resolved_at > t.created_at + (sla.resolution_minutes * INTERVAL '1 minute')
                THEN 1
            ELSE 0
        END AS resolution_sla_breached

    FROM tickets AS t
    INNER JOIN agents AS a
        ON a.agent_id = t.assigned_agent_id
    INNER JOIN sla_policies AS sla
        ON sla.sla_policy_id = t.sla_policy_id
),

agent_rollup AS (
    SELECT
        assigned_agent_id,
        agent_name,
        agent_team,

        COUNT(*) AS assigned_ticket_count,

        COUNT(*) FILTER (
            WHERE status IN ('new', 'open', 'pending')
        ) AS active_ticket_count,

        COUNT(*) FILTER (
            WHERE status IN ('resolved', 'closed')
        ) AS resolved_or_closed_ticket_count,

        COUNT(*) FILTER (
            WHERE first_response_at IS NOT NULL
        ) AS tickets_with_first_response_count,

        COUNT(*) FILTER (
            WHERE first_response_sla_breached = 1
        ) AS first_response_sla_breach_count,

        COUNT(*) FILTER (
            WHERE resolution_sla_breached = 1
        ) AS resolution_sla_breach_count,

        COUNT(*) FILTER (
            WHERE csat_score IS NOT NULL
        ) AS csat_response_count,

        COUNT(*) FILTER (
            WHERE csat_score <= 2
        ) AS low_csat_count,

        ROUND(AVG(actual_first_response_minutes)::numeric, 2) AS avg_first_response_minutes,
        ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY actual_first_response_minutes)::numeric, 2) AS median_first_response_minutes,

        ROUND(AVG(actual_resolution_hours)::numeric, 2) AS avg_resolution_hours,
        ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY actual_resolution_hours)::numeric, 2) AS median_resolution_hours,

        ROUND(AVG(csat_score)::numeric, 2) AS avg_csat_score,

        ROUND(AVG(priority_weight)::numeric, 2) AS avg_priority_weight,

        MAX(created_at) AS newest_assigned_ticket_created_at,
        MIN(created_at) AS oldest_assigned_ticket_created_at

    FROM ticket_metrics
    GROUP BY
        assigned_agent_id,
        agent_name,
        agent_team
),

agent_scored AS (
    SELECT
        *,

        ROUND(
            (
                first_response_sla_breach_count::numeric
                / NULLIF(tickets_with_first_response_count, 0)
            ) * 100,
            2
        ) AS first_response_breach_rate_pct,

        ROUND(
            (
                resolution_sla_breach_count::numeric
                / NULLIF(resolved_or_closed_ticket_count, 0)
            ) * 100,
            2
        ) AS resolution_breach_rate_pct,

        ROUND(
            (
                low_csat_count::numeric
                / NULLIF(csat_response_count, 0)
            ) * 100,
            2
        ) AS low_csat_rate_pct

    FROM agent_rollup
),

ranked_agents AS (
    SELECT
        *,

        DENSE_RANK() OVER (
            ORDER BY
                COALESCE(avg_csat_score, 0) DESC,
                COALESCE(first_response_breach_rate_pct, 100) ASC,
                COALESCE(resolution_breach_rate_pct, 100) ASC,
                resolved_or_closed_ticket_count DESC
        ) AS quality_rank,

        DENSE_RANK() OVER (
            ORDER BY
                active_ticket_count DESC,
                avg_priority_weight DESC,
                assigned_ticket_count DESC
        ) AS workload_rank

    FROM agent_scored
)

SELECT
    quality_rank,
    workload_rank,
    agent_team,
    agent_name,
    assigned_ticket_count,
    active_ticket_count,
    resolved_or_closed_ticket_count,
    tickets_with_first_response_count,
    avg_first_response_minutes,
    median_first_response_minutes,
    first_response_sla_breach_count,
    first_response_breach_rate_pct,
    avg_resolution_hours,
    median_resolution_hours,
    resolution_sla_breach_count,
    resolution_breach_rate_pct,
    csat_response_count,
    avg_csat_score,
    low_csat_count,
    low_csat_rate_pct,
    avg_priority_weight,
    oldest_assigned_ticket_created_at,
    newest_assigned_ticket_created_at
FROM ranked_agents
ORDER BY
    quality_rank,
    workload_rank,
    agent_team,
    agent_name;