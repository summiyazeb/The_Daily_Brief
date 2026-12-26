-- TRANSACTION 1: Insert a Slack message with its thread,
-- message details and project link
BEGIN;
DO $$
DECLARE
    v_account BIGINT;
    v_channel BIGINT;
    v_project BIGINT;
    v_event   BIGINT;
    v_thread  BIGINT;
BEGIN
    IF EXISTS (SELECT 1 FROM activity_event
               WHERE external_event_id = 'SLACK-DEMO-20261225-001') THEN
        RAISE NOTICE 'Demo Slack message already exists. Skipping.';
        RETURN;
    END IF;

    SELECT account_id INTO STRICT v_account FROM external_account
    WHERE username = 'ali_slack' AND platform = 'slack';
    SELECT channel_id INTO STRICT v_channel FROM channel
    WHERE channel_name = 'daily-brief-updates';
    SELECT project_id INTO STRICT v_project FROM project
    WHERE project_name = 'Daily Brief';

    INSERT INTO activity_event
        (account_id, external_event_id, event_type, title, details, "timestamp")
    VALUES
        (v_account, 'SLACK-DEMO-20261225-001', 'message',
         'Completed dashboard improvements',
         'The team discussed the latest dashboard improvements.',
         CURRENT_TIMESTAMP)
    RETURNING event_id INTO v_event;

    INSERT INTO slack_thread (channel_id, root_event_id, thread_timestamp)
    VALUES (v_channel, v_event, CURRENT_TIMESTAMP)
    RETURNING thread_id INTO v_thread;

    INSERT INTO slack_message_detail (event_id, thread_id, message_timestamp)
    VALUES (v_event, v_thread, CURRENT_TIMESTAMP);

    INSERT INTO event_project (event_id, project_id)
    VALUES (v_event, v_project);
END $$;
COMMIT;


-- TRANSACTION 2: Record a GitHub commit with its details
-- and project link
BEGIN;
DO $$
DECLARE
    v_account BIGINT;
    v_repo    BIGINT;
    v_url     TEXT;
    v_project BIGINT;
    v_event   BIGINT;
BEGIN
    SELECT repository_id, repository_url INTO STRICT v_repo, v_url
    FROM repository WHERE repository_name = 'daily-brief';

    IF EXISTS (SELECT 1 FROM github_commit_detail
               WHERE repository_id = v_repo
                 AND commit_sha = 'demo-commit-20261225-001') THEN
        RAISE NOTICE 'Demo commit already exists. Skipping.';
        RETURN;
    END IF;

    SELECT account_id INTO STRICT v_account FROM external_account
    WHERE username = 'ali_github' AND platform = 'github';
    SELECT project_id INTO STRICT v_project FROM project
    WHERE project_name = 'Daily Brief';

    INSERT INTO activity_event
        (account_id, external_event_id, event_type, title, details, "timestamp", url)
    VALUES
        (v_account, 'GITHUB-DEMO-20261225-001', 'commit',
         'Improved dashboard performance',
         'Optimized database queries and improved dashboard loading.',
         CURRENT_TIMESTAMP, v_url || '/commit/demo-20261225-001')
    RETURNING event_id INTO v_event;

    INSERT INTO github_commit_detail
        (event_id, repository_id, commit_sha, branch_name, additions, deletions)
    VALUES
        (v_event, v_repo, 'demo-commit-20261225-001', 'main', 25, 8);

    INSERT INTO event_project (event_id, project_id)
    VALUES (v_event, v_project);
END $$;
COMMIT;


-- TRANSACTION 3: Generate today's daily brief with its items
BEGIN;
DO $$
DECLARE
    v_project BIGINT;
    v_brief   BIGINT;
    v_event   BIGINT;
    v_insight BIGINT;
BEGIN
    SELECT project_id INTO STRICT v_project FROM project
    WHERE project_name = 'Daily Brief';
    SELECT event_id INTO STRICT v_event FROM activity_event
    WHERE external_event_id = 'abc001';
    SELECT insight_id INTO STRICT v_insight FROM insight
    WHERE project_id = v_project
      AND description = 'Login feature has been implemented';

    INSERT INTO daily_brief (project_id, generated_for_date, summary, status)
    VALUES (v_project, CURRENT_DATE,
            'Daily progress summary: dashboard improvements and project activity.',
            'generated')
    ON CONFLICT (project_id, generated_for_date)
    DO UPDATE SET summary = EXCLUDED.summary, status = EXCLUDED.status
    RETURNING brief_id INTO v_brief;

    INSERT INTO briefing_item (brief_id, event_id, insight_id, item_order, narrative)
    VALUES
        (v_brief, v_event, NULL, 1,
         'A new login feature was committed to the repository.'),
        (v_brief, NULL, v_insight, 2,
         'Login feature implementation was identified as project progress.')
    ON CONFLICT (brief_id, item_order)
    DO UPDATE SET event_id = EXCLUDED.event_id,
                  insight_id = EXCLUDED.insight_id,
                  narrative = EXCLUDED.narrative;
END $$;
COMMIT;


-- TRANSACTION 4: Create an insight and link its supporting events
BEGIN;
DO $$
DECLARE
    v_project BIGINT;
    v_insight BIGINT;
    v_commit  BIGINT;
    v_message BIGINT;
    v_text    TEXT := 'Transaction demo: dashboard development progress identified [TX4-20261225]';
BEGIN
    IF EXISTS (SELECT 1 FROM insight WHERE description = v_text) THEN
        RAISE NOTICE 'Demo insight already exists. Skipping.';
        RETURN;
    END IF;

    SELECT project_id INTO STRICT v_project FROM project
    WHERE project_name = 'Daily Brief';
    -- both events belong to the Daily Brief project
    SELECT event_id INTO STRICT v_commit FROM activity_event
    WHERE external_event_id = 'abc001';
    SELECT event_id INTO STRICT v_message FROM activity_event
    WHERE external_event_id = '2026-11-01 10:00:00';

    INSERT INTO insight
        (project_id, insight_type, description, confidence_score, status)
    VALUES
        (v_project, 'progress', v_text, 0.950, 'open')
    RETURNING insight_id INTO v_insight;

    INSERT INTO insight_event (insight_id, event_id)
    VALUES (v_insight, v_commit), (v_insight, v_message);
END $$;
COMMIT;


-- TRANSACTION 5: Resolve an insight
BEGIN;
UPDATE insight
SET status = 'resolved',
    resolved_at = CURRENT_TIMESTAMP
WHERE description =
      'Transaction demo: dashboard development progress identified [TX4-20261225]'
  AND status <> 'resolved'
RETURNING insight_id, status, resolved_at;
COMMIT;


-- TRANSACTION 6: Partial and full rollback
BEGIN;
UPDATE project SET description = 'Temporary description'
WHERE project_name = 'Daily Brief';

SAVEPOINT before_archive;

UPDATE project SET status = 'archived'
WHERE project_name = 'Daily Brief';

-- undoes only the status change
ROLLBACK TO SAVEPOINT before_archive;

SELECT status, description FROM project
WHERE project_name = 'Daily Brief';

-- undoes everything else
ROLLBACK;