-- INDEXES
-- To be run after schema.sql
-- Only indexes that support a specific query are included.
-- Primary keys and UNIQUE constraints are already indexed by PostgreSQL, so they are not repeated here.

BEGIN;

-- 1. ACTIVITY DATE RANGE
-- Used by: queries 1, 2, 5, 6, 10
-- Why: the dashboard repeatedly filters activity by date range,
-- and activity_event grows with every commit and message.
CREATE INDEX IF NOT EXISTS idx_activity_event_timestamp
    ON activity_event ("timestamp");

-- 2. EVENTS OF A PROJECT
-- Used by: query 4 and get_project_activity_summary()
-- Why: the primary key is (event_id, project_id), which does not
-- efficiently support searching by project_id alone.
CREATE INDEX IF NOT EXISTS idx_event_project_project
    ON event_project (project_id, event_id);

-- 3. DAILY BRIEFS BY DATE
-- Used by: query 9 and the dashboard's latest-date lookup
-- Why: the UNIQUE (project_id, generated_for_date) index starts
-- with project_id, so it is not efficient for date-only searches.
CREATE INDEX IF NOT EXISTS idx_daily_brief_date
    ON daily_brief (generated_for_date);

-- 4. OPEN BLOCKERS, ISSUES AND RISKS
-- Used by: query 8
-- Why: this is a partial index. It stores only unresolved problems,
-- so it stays small, and its order matches the query's ORDER BY.
CREATE INDEX IF NOT EXISTS idx_insight_open_blockers
    ON insight (confidence_score DESC, created_at DESC)
    WHERE LOWER(insight_type) IN ('blocker', 'issue', 'risk')
      AND LOWER(status) IN ('open', 'unresolved', 'active');

COMMIT;

-- 5. DECISION INSIGHTS
-- Used by: query 7 (slack_decisions_view)
-- Why: partial index that stores only decision rows, so it stays small.
CREATE INDEX IF NOT EXISTS idx_insight_decisions
    ON insight (project_id)
    WHERE LOWER(insight_type) IN ('decision', 'key_decision');