
-- =====================================================
-- THE DAILY BRIEF
-- DASHBOARD QUERIES
-- =====================================================

-- 1 DASHBOARD KPIs previous 7 days
-- Total activities,GitHub commits,Slack messages

SELECT
    COUNT(*) AS total_activities,
    COUNT(*) FILTER (WHERE source_type = 'github') AS github_commits,
    COUNT(*) FILTER (WHERE source_type = 'slack') AS slack_messages
FROM activity_event
WHERE "timestamp" >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND "timestamp" < TIMESTAMPTZ '2026-11-11 00:00:00+00';

-- 2 DAILY ACTIVITY: Previous 7 days
-- Data for the main bar chart, separated by platform
-- Includes dates with zero activity

SELECT
    DATE("timestamp") AS activity_date,
    COUNT(*) FILTER (WHERE source_type = 'github') AS github_activities,
    COUNT(*) FILTER (WHERE source_type = 'slack') AS slack_activities,
    COUNT(*) AS total_activities
FROM activity_event
WHERE "timestamp" >= TIMESTAMPTZ '2026-11-01 00:00:00+05'
  AND "timestamp" < TIMESTAMPTZ '2026-11-11 00:00:00+05'
GROUP BY DATE("timestamp")
ORDER BY activity_date;

-- 3 PROJECTS CURRENTLY IN PROGRESS
-- Shows projects that are active or in progress

SELECT
    project_id,
    project_name,
    description,
    status,
    created_at
FROM project
WHERE LOWER(status) IN ('active', 'in progress', 'in_progress')
ORDER BY created_at DESC;


-- 4 PROJECT-WISE ACTIVITY Previous 7 days
-- Shows how much activity each project received

SELECT
    p.project_id,
    p.project_name,
    COUNT(ae.event_id) AS total_activities,
    COUNT(ae.event_id) FILTER(
        WHERE ae.source_type = 'github'
    ) AS github_activities,
    COUNT(ae.event_id) FILTER(
        WHERE ae.source_type = 'slack'
    ) AS slack_activities
FROM project p
LEFT JOIN event_project ep
    ON p.project_id = ep.project_id
LEFT JOIN activity_event ae
    ON ep.event_id = ae.event_id
    AND ae."timestamp" >= TIMESTAMPTZ '2026-11-01 00:00:00+05'
    AND ae."timestamp" < TIMESTAMPTZ '2026-11-11 00:00:00+05'
GROUP BY p.project_id, p.project_name
ORDER BY total_activities DESC, p.project_name;

-- 5 TODAY'S WORK BY PROJECT
-- Shows today's activity, including its title and details

SELECT
    p.project_id,
    p.project_name,
    ae.source_type,
    ae.event_type,
    ae.title AS activity_title,
    ae.details,
    ae."timestamp"
FROM project p
JOIN event_project ep
    ON p.project_id = ep.project_id
JOIN activity_event ae
    ON ep.event_id = ae.event_id
WHERE ae."timestamp" >= TIMESTAMPTZ '2026-11-10 00:00:00+05'
  AND ae."timestamp" < TIMESTAMPTZ '2026-11-11 00:00:00+05'
ORDER BY p.project_name, ae."timestamp";

-- 6 GITHUB COMMIT DETAILS
-- Shows commits, repository names, and code changes
-- from previous 7 days
SELECT
    r.repository_id,
    r.repository_name,
    COUNT(gcd.commit_sha) AS total_commits,
    COALESCE(SUM(gcd.additions), 0) AS total_additions,
    COALESCE(SUM(gcd.deletions), 0) AS total_deletions
FROM repository r
LEFT JOIN github_commit_detail gcd
    ON r.repository_id = gcd.repository_id
GROUP BY r.repository_id, r.repository_name
ORDER BY total_commits DESC;

-- 7. IMPORTANT SLACK DECISIONS
-- Shows decision-type insights linked to Slack messages.
-- These insights must be identified by the backend.

SELECT
    p.project_name,
    i.insight_type,
    i.description AS decision,
    i.confidence_score,
    ae.title AS related_message,
    ae."timestamp",
    ae.url
FROM insight i
JOIN project p
    ON i.project_id = p.project_id
JOIN insight_event ie
    ON i.insight_id = ie.insight_id
JOIN activity_event ae
    ON ie.event_id = ae.event_id
WHERE LOWER(i.insight_type) IN ('decision', 'key_decision')
    AND ae.source_type = 'slack'
    AND ae."timestamp" >= TIMESTAMPTZ '2026-11-01 00:00:00+05'
    AND ae."timestamp" < TIMESTAMPTZ '2026-11-11 00:00:00+05'
ORDER BY i.confidence_score DESC, ae."timestamp" DESC;

-- 8 BLOCKERS AND UNRESOLVED ISSUES
-- Shows open issues, blockers, risks for each project

SELECT
    p.project_name,
    i.insight_type,
    i.description,
    i.confidence_score,
    i.status,
    i.created_at
FROM insight i
JOIN project p
    ON i.project_id = p.project_id
WHERE LOWER(i.insight_type) IN ('blocker', 'issue', 'risk')
    AND LOWER(i.status) IN ('open', 'unresolved', 'active')
ORDER BY i.confidence_score DESC, i.created_at DESC;


-- 9 DAILY BRIEFING DETAILS
-- Shows weekly brief summaries and their related events
-- or insights

SELECT
    p.project_name,
    db.generated_for_date,
    db.summary,
    db.status AS briefing_status,
    bi.item_order,
    bi.narrative AS briefing_item,
    ae.title AS related_activity,
    i.insight_type AS related_insight_type
FROM daily_brief db
JOIN project p
    ON db.project_id = p.project_id
LEFT JOIN briefing_item bi
    ON db.brief_id = bi.brief_id
LEFT JOIN activity_event ae
    ON bi.event_id = ae.event_id
LEFT JOIN insight i
    ON bi.insight_id = i.insight_id
WHERE db.generated_for_date >= DATE '2026-11-01'
    AND db.generated_for_date <= DATE '2026-11-10'
ORDER BY db.generated_for_date DESC, bi.item_order;


-- 10 SIXTY DAY ACTIVITY TREND
-- Groups GitHub and Slack activity by week
-- for viewing longer term project activity

SELECT
    DATE_TRUNC('week', ae."timestamp")::date AS activity_week,
    p.project_name,
    ae.source_type,
    COUNT(ae.event_id) AS total_activities
FROM activity_event ae
JOIN event_project ep
    ON ae.event_id = ep.event_id
JOIN project p
    ON ep.project_id = p.project_id
WHERE ae."timestamp" >= TIMESTAMPTZ '2026-11-01 00:00:00+05'
    AND ae."timestamp" < TIMESTAMPTZ '2026-11-11 00:00:00+05'
GROUP BY
    DATE_TRUNC('week', ae."timestamp")::date,
    p.project_name,
    ae.source_type
ORDER BY activity_week, p.project_name, ae.source_type;
