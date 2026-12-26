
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
-- added parameters for the start and end date of 7-day period and they will be taken from the backend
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

-- 5 ACTIVITY DETAILS BY PROJECT
-- Uses activity_details_view to retrieve activity information
SELECT
    project_id,
    project_name,
    source_type,
    event_type,
    activity_title,
    details,
    "timestamp"
FROM activity_details_view
WHERE "timestamp" >= %s
  AND "timestamp" < %s
ORDER BY project_name, "timestamp";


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
-- using view
SELECT
    project_name,
    insight_type,
    decision,
    confidence_score,
    related_message,
    "timestamp",
    url
FROM slack_decisions_view
WHERE "timestamp" >= %s
  AND "timestamp" < %s
ORDER BY confidence_score DESC, "timestamp" DESC;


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



-- =====================================================
-- 11. PROJECTS PERFORMING ABOVE COMPANY AVERAGE
-- =====================================================

-- Get the total activities for each project on the selected date
SELECT
    p.project_id,
    p.project_name,
    COUNT(ae.event_id) AS total_activities

FROM project p

-- Connect projects with their events
LEFT JOIN event_project ep
    ON p.project_id = ep.project_id

-- Get activities recorded on the selected date
LEFT JOIN activity_event ae
    ON ep.event_id = ae.event_id
    AND ae."timestamp" >= %s
    AND ae."timestamp" < (%s + INTERVAL '1 day')

-- Group activities by project
GROUP BY p.project_id, p.project_name

-- Show projects with activities above the average
HAVING COUNT(ae.event_id) > (
    SELECT AVG(total_activities)
    FROM (
        -- Calculate the total activities for every project
        SELECT
            p2.project_id,
            COUNT(ae2.event_id) AS total_activities

        FROM project p2

        LEFT JOIN event_project ep2
            ON p2.project_id = ep2.project_id

        LEFT JOIN activity_event ae2
            ON ep2.event_id = ae2.event_id
            AND ae2."timestamp" >= %s
            AND ae2."timestamp" < (%s + INTERVAL '1 day')

        GROUP BY p2.project_id

    ) AS project_activity
)

-- Display projects with the highest activity first
ORDER BY total_activities DESC;



-- =====================================================
-- 12. PROJECTS THAT HAVE RECENTLY BECOME INACTIVE
-- =====================================================

-- Find projects that were active last week
-- but have had no activity in the current week.
SELECT
    p.project_id,
    p.project_name,
    COUNT(ae.event_id) AS previous_week_activities,
    MAX(ae."timestamp") AS last_activity_date

FROM project p

-- Connect projects with their events
JOIN event_project ep
    ON p.project_id = ep.project_id

-- Get the activity details of those events
JOIN activity_event ae
    ON ep.event_id = ae.event_id

-- Find projects that had activity between 7 and 14 days ago
WHERE p.project_id IN (
    SELECT ep2.project_id
    FROM event_project ep2

    -- Find events recorded during the previous week
    WHERE ep2.event_id IN (
        SELECT ae2.event_id
        FROM activity_event ae2
        WHERE ae2."timestamp" >= CURRENT_DATE - INTERVAL '14 days'
          AND ae2."timestamp" < CURRENT_DATE - INTERVAL '7 days'
    )
)

-- Exclude projects that had activity in the latest 7 days
AND NOT EXISTS (
    SELECT 1
    FROM event_project ep3
    JOIN activity_event ae3
        ON ep3.event_id = ae3.event_id

    WHERE ep3.project_id = p.project_id
      AND ae3."timestamp" >= CURRENT_DATE - INTERVAL '7 days'
      AND ae3."timestamp" < CURRENT_DATE + INTERVAL '1 day'
)

-- Count activities only from the previous week
AND ae."timestamp" >= CURRENT_DATE - INTERVAL '14 days'
AND ae."timestamp" < CURRENT_DATE - INTERVAL '7 days'

-- Group results by project
GROUP BY
    p.project_id,
    p.project_name

-- Show projects with the oldest last activity first
ORDER BY last_activity_date ASC;
