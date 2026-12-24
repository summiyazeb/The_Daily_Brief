
-- =====================================================
-- THE DAILY BRIEF
-- DASHBOARD QUERIES
-- =====================================================

-- 1 DASHBOARD KPIs previous 7 days
-- Total activities,GitHub commits,Slack messages

SELECT
    COUNT(*) AS total_activities,
    COUNT(*) FILTER(
        WHERE event_type = 'commit'
    ) AS github_commits,
    COUNT(*) FILTER(
        WHERE event_type = 'message'
    ) AS slack_messages
FROM activity_event
-- %s are parameters for the start and end date of 7-day period and they will be taken from the backend
WHERE "timestamp" >= %s 
  AND "timestamp" < %s;

-- 2 DAILY ACTIVITY
-- GitHub and Slack activities grouped by date
-- dates with 0 activity will not be returned 
SELECT
    DATE("timestamp") AS activity_date,
    COUNT(*) FILTER(        -- counts only github commits for each day
        WHERE event_type = 'commit'
    ) AS github_activities,
    COUNT(*) FILTER(        -- counts only slack messages for each day 
        WHERE event_type = 'message'
    ) AS slack_activities,
    COUNT(*) AS total_activities -- counts all activities for each day
FROM activity_event
WHERE "timestamp" >= %s
  AND "timestamp" < %s
-- grouping activities by day 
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
-- retrives projects that are active and in progress
WHERE LOWER(status) IN ('active', 'in progress', 'in_progress')
ORDER BY created_at DESC;


-- 4 PROJECT-WISE ACTIVITY Previous 7 days
-- Shows how much activity each project received
SELECT
    p.project_id,
    p.project_name,
    COUNT(ae.event_id) AS total_activities,
    COUNT(ae.event_id) FILTER(
        WHERE ae.event_type = 'commit'
    ) AS github_activities,
    COUNT(ae.event_id) FILTER(
        WHERE ae.event_type = 'message'
    ) AS slack_activities
FROM project p
LEFT JOIN event_project ep
    ON p.project_id = ep.project_id
-- Left join makes sure projects with no linked activities are also shown
LEFT JOIN activity_event ae
    ON ep.event_id = ae.event_id
    AND ae."timestamp" >= %s
    AND ae."timestamp" < %s
GROUP BY p.project_id, p.project_name
ORDER BY total_activities DESC, p.project_name;


-- 5 TODAY'S WORK BY PROJECT
-- Shows today's activity, including its title and details
SELECT
    p.project_id,
    p.project_name,
    CASE
    -- determining the source type based on the event type
        WHEN ae.event_type = 'commit' THEN 'github'
        WHEN ae.event_type = 'message' THEN 'slack'
        ELSE 'unknown'
    END AS source_type,
    ae.event_type,
    ae.title AS activity_title,
    ae.details,
    ae."timestamp"
FROM project p
-- connecting each project to its linked activities
JOIN event_project ep
    ON p.project_id = ep.project_id
JOIN activity_event ae
    ON ep.event_id = ae.event_id
WHERE ae."timestamp" >= %s
  AND ae."timestamp" < %s
ORDER BY p.project_name, ae."timestamp";


-- 6 GITHUB COMMIT DETAILS
-- Shows commits, repository names, and code changes
-- from previous 7 days
SELECT
    r.repository_id,
    r.repository_name,
    COUNT(ae.event_id) AS total_commits,
    COALESCE(-- it will return 0 if sum is null
        -- gcd.additions = number of lines in a commit
        -- sum adds the line from all matching commits
        -- filter ensures that only commits linked to a activity event are counted
        SUM(gcd.additions) FILTER(
            WHERE ae.event_id IS NOT NULL
        ), 0
    ) AS total_additions,
    COALESCE(
        SUM(gcd.deletions) FILTER(
            WHERE ae.event_id IS NOT NULL
        ), 0
    ) AS total_deletions
FROM repository r
-- repos with no commits are also shown
LEFT JOIN github_commit_detail gcd
    ON r.repository_id = gcd.repository_id
LEFT JOIN activity_event ae
    ON gcd.event_id = ae.event_id
    AND ae.event_type = 'commit'
    AND ae."timestamp" >= %s
    AND ae."timestamp" < %s
GROUP BY r.repository_id, r.repository_name
ORDER BY total_commits DESC, r.repository_name;

-- 7 IMPORTANT SLACK DECISIONS
-- Shows decision type insights linked to Slack messages
SELECT
    p.project_name,
    i.insight_type,
    i.description AS decision,
    i.confidence_score,
    ae.title AS related_message,
    ae."timestamp",
    ae.url
FROM insight i
-- connects each insight to its porject and related activity event
JOIN project p
    ON i.project_id = p.project_id
JOIN insight_event ie
    ON i.insight_id = ie.insight_id
JOIN activity_event ae
    ON ie.event_id = ae.event_id
-- lower is used to make the comparison case insensitive
WHERE LOWER(i.insight_type) IN ('decision', 'key_decision')
    AND ae.event_type = 'message' -- represents slack messages
    AND ae."timestamp" >= %s
    AND ae."timestamp" < %s
ORDER BY i.confidence_score DESC, ae."timestamp" DESC;

-- 8 BLOCKERS AND UNRESOLVED ISSUES
-- Shows open issues, blockers, risks for each project
-- Only insights that are open or unresolved are shown
-- insights will be indentified by backend
-- it selects all insights instead of the ones in a given range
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
SELECT
    p.project_name,
    db.generated_for_date,
    db.summary,
    db.status AS briefing_status,
    bi.item_order,
    bi.narrative AS briefing_item,
    ae.title AS related_activity,
    i.insight_type AS related_insight_type
FROM daily_brief db -- it has briefing for each project
-- to find out that which project each briefing belongs to
JOIN project p
    ON db.project_id = p.project_id
-- Left joins will ensure that briefings are still displayed even when they have no associated items, activities or insights
LEFT JOIN briefing_item bi
    ON db.brief_id = bi.brief_id
LEFT JOIN activity_event ae
    ON bi.event_id = ae.event_id
LEFT JOIN insight i
    ON bi.insight_id = i.insight_id
WHERE db.generated_for_date >= %s
    AND db.generated_for_date < %s
ORDER BY db.generated_for_date DESC, bi.item_order;


-- 10 SIXTY DAY ACTIVITY TREND
-- Groups GitHub and Slack activity by week
-- for viewing longer term project activity

SELECT
    -- truncates timestamp to start of the week and converts it to a date
    -- ::date removes the time 
    DATE_TRUNC('week', ae."timestamp")::date AS activity_week,
    p.project_name,
    CASE
        WHEN ae.event_type = 'commit' THEN 'github'
        WHEN ae.event_type = 'message' THEN 'slack'
        ELSE 'unknown'
    END AS platform,
    -- counting total activities
    COUNT(ae.event_id) AS total_activities
FROM activity_event ae
JOIN event_project ep
    ON ae.event_id = ep.event_id
JOIN project p
    ON ep.project_id = p.project_id
WHERE ae."timestamp" >= %s
    AND ae."timestamp" < %s
GROUP BY
    DATE_TRUNC('week', ae."timestamp")::date,
    p.project_name,
    CASE
        WHEN ae.event_type = 'commit' THEN 'github'
        WHEN ae.event_type = 'message' THEN 'slack'
        ELSE 'unknown'
    END
ORDER BY activity_week, p.project_name, platform;