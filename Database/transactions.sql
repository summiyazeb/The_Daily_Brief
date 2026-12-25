-- Transaction 1
-- Inserting A Slack Message
-- Transaction 1: Inserts a new Slack message and creates its associated thread, message details, and project link.
BEGIN;

WITH new_event AS (
    INSERT INTO activity_event (
        account_id,
        external_event_id,
        event_type,
        title,
        details,
        timestamp,
        url
    )
    SELECT
        account_id,
        'SLACK-DEMO-20261225-001',
        'message',
        'Completed dashboard improvements',
        'The team discussed the latest dashboard improvements.',
        CURRENT_TIMESTAMP,
        NULL
    FROM external_account
    WHERE username = 'ali_slack'
      AND platform = 'slack'
    RETURNING event_id, timestamp
),

new_thread AS (
    INSERT INTO slack_thread (
        channel_id,
        root_event_id,
        thread_timestamp
    )
    SELECT
        c.channel_id,
        e.event_id,
        e.timestamp
    FROM new_event e
    CROSS JOIN channel c
    WHERE c.channel_name = 'daily-brief-updates'
    RETURNING thread_id, root_event_id
),

new_detail AS (
    INSERT INTO slack_message_detail (
        event_id,
        thread_id,
        reply_to_event_id,
        message_timestamp
    )
    SELECT
        e.event_id,
        t.thread_id,
        NULL,
        e.timestamp
    FROM new_event e
    CROSS JOIN new_thread t
    RETURNING event_id
),

new_project_link AS (
    INSERT INTO event_project (event_id, project_id)
    SELECT e.event_id, p.project_id
    FROM new_event e
    CROSS JOIN project p
    WHERE p.project_name = 'Daily Brief'
    RETURNING event_id
)

SELECT
    e.event_id,
    t.thread_id,
    d.event_id AS message_detail_event_id,
    l.event_id AS linked_event_id
FROM new_event e
CROSS JOIN new_thread t
CROSS JOIN new_detail d
CROSS JOIN new_project_link l;

COMMIT;

-- Transaction 2
-- Inserting a Github commit
-- Records a new GitHub commit along with its commit details and associated project link.
BEGIN;

WITH new_event AS (
    INSERT INTO activity_event (
        account_id,
        external_event_id,
        event_type,
        title,
        details,
        timestamp,
        url
    )
    SELECT
        ea.account_id,
        'GITHUB-DEMO-20261225-001',
        'commit',
        'Improved dashboard performance',
        'Optimized database queries and improved dashboard loading.',
        CURRENT_TIMESTAMP,
        r.repository_url || '/commit/demo-20261225-001'
    FROM external_account ea
    CROSS JOIN repository r
    WHERE ea.username = 'ali_github'
      AND ea.platform = 'github'
      AND r.repository_name = 'daily-brief'
    RETURNING event_id
),

new_commit_detail AS (
    INSERT INTO github_commit_detail (
        event_id,
        repository_id,
        commit_sha,
        branch_name,
        additions,
        deletions
    )
    SELECT
        e.event_id,
        r.repository_id,
        'demo-commit-20261225-001',
        'main',
        25,
        8
    FROM new_event e
    CROSS JOIN repository r
    WHERE r.repository_name = 'daily-brief'
    RETURNING event_id
),

new_project_link AS (
    INSERT INTO event_project (event_id, project_id)
    SELECT e.event_id, p.project_id
    FROM new_event e
    CROSS JOIN project p
    WHERE p.project_name = 'Daily Brief'
    RETURNING event_id
)

SELECT
    e.event_id,
    d.event_id AS commit_detail_event_id,
    l.event_id AS linked_event_id
FROM new_event e
CROSS JOIN new_commit_detail d
CROSS JOIN new_project_link l;

COMMIT;

-- Transaction 3
-- Generating a daily brief
-- Generates a daily brief for a project and adds its related events and insights as briefing items.
BEGIN;

WITH new_brief AS (
    INSERT INTO daily_brief (
        project_id,
        generated_for_date,
        summary,
        status
    )
    SELECT
        project_id,
        CURRENT_DATE,
        'Daily progress summary: dashboard improvements and project activity.',
        'generated'
    FROM project
    WHERE project_name = 'Daily Brief'

    ON CONFLICT (project_id, generated_for_date)
    DO UPDATE SET
        summary = EXCLUDED.summary,
        status = EXCLUDED.status

    RETURNING brief_id
),

new_items AS (
    INSERT INTO briefing_item (
        brief_id,
        event_id,
        insight_id,
        item_order,
        narrative
    )
    SELECT
        b.brief_id,
        1,
        NULL,
        1,
        'A new login feature was committed to the repository.'
    FROM new_brief b

    UNION ALL

    SELECT
        b.brief_id,
        NULL,
        1,
        2,
        'Login feature implementation was identified as project progress.'
    FROM new_brief b

    ON CONFLICT (brief_id, item_order)
    DO UPDATE SET
        event_id = EXCLUDED.event_id,
        insight_id = EXCLUDED.insight_id,
        narrative = EXCLUDED.narrative

    RETURNING item_id, brief_id, item_order
)

SELECT *
FROM new_items
ORDER BY item_order;

COMMIT;

-- Transaction 4
-- Creating an insight and associating supporting events
-- Creates a new project insight and links it to the relevant activity events.
BEGIN;

WITH new_insight AS (
    INSERT INTO insight (
        project_id,
        insight_type,
        description,
        confidence_score,
        status
    )
    SELECT
        project_id,
        'progress',
        'Transaction demo: dashboard development progress identified [TX4-20261225]',
        0.950,
        'open'
    FROM project
    WHERE project_name = 'Daily Brief'
    RETURNING insight_id
),

linked_events AS (
    INSERT INTO insight_event (
        insight_id,
        event_id
    )
    SELECT
        i.insight_id,
        e.event_id
    FROM new_insight i
    CROSS JOIN (
        VALUES (1::BIGINT), (2::BIGINT)
    ) AS e(event_id)
    RETURNING insight_id, event_id
)

SELECT *
FROM linked_events;

COMMIT;

-- Transaction 5
-- Resolving an insight
-- Resolves an existing insight by updating its status and recording the resolution timestamp.
BEGIN;

UPDATE insight
SET
    status = 'resolved',
    resolved_at = CURRENT_TIMESTAMP
WHERE description =
    'Transaction demo: dashboard development progress identified [TX4-20261225]'
AND status <> 'resolved'
RETURNING
    insight_id,
    insight_type,
    description,
    status,
    resolved_at;

COMMIT;