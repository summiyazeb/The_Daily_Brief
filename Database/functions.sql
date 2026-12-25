-- FUNCTION 1: 
-- GET PROJECT ACTIVITY SUMMARY
-- returns the total number of activities, GitHub commit and Slack messages for a selected project and date range

CREATE OR REPLACE FUNCTION get_project_activity_summary(
    p_project_id BIGINT,
    p_start_date DATE,
    p_end_date DATE
)
RETURNS TABLE(
    project_name VARCHAR(200),
    total_activities BIGINT,
    github_activities BIGINT,
    slack_activities BIGINT
)
AS $$
BEGIN

    -- validates that a selected project exists
    IF NOT EXISTS(
        SELECT 1
        FROM project
        WHERE project_id = p_project_id
    ) THEN
        RAISE EXCEPTION 'Project ID % does not exist.', p_project_id;
    END IF;

    -- ensures that both dates are provided
    IF p_start_date IS NULL OR p_end_date IS NULL THEN
        RAISE EXCEPTION 'Start date and end date are required.';
    END IF;

    -- ensure that start date is not later than the end date
    IF p_start_date > p_end_date THEN
        RAISE EXCEPTION 'Start date cannot be after end date.';
    END IF;

    -- retrieves activity counts for the selected project
    RETURN QUERY
    SELECT
        p.project_name::VARCHAR(200),

        -- Count all activities within selected date
        COUNT(ae.event_id),

        -- Count only GitHub commits
        COUNT(ae.event_id) FILTER(
            WHERE ae.event_type = 'commit'
        ),

        -- Count only Slack messages
        COUNT(ae.event_id) FILTER(
            WHERE ae.event_type = 'message'
        )

    FROM project p

    -- Connect the project to its associated activity events
    LEFT JOIN event_project ep
        ON p.project_id = ep.project_id

    -- Retrieves activities within the inclusive date range
    LEFT JOIN activity_event ae
        ON ep.event_id = ae.event_id
        AND ae."timestamp" >= p_start_date
        AND ae."timestamp" < p_end_date + INTERVAL '1 day'

    -- Return results only for the requested project
    WHERE p.project_id = p_project_id

    GROUP BY p.project_name;

END;
$$ LANGUAGE plpgsql;


-- GET DAILY BRIEF DETAILS
-- Retrieves a daily brief for a selected project and date together with its briefing items, related activities,and associated insights

CREATE OR REPLACE FUNCTION get_daily_brief_details(
    p_project_id BIGINT,
    p_report_date DATE
)
RETURNS TABLE(
    brief_id BIGINT,
    project_name VARCHAR(200),
    generated_for_date DATE,
    brief_summary TEXT,
    brief_status VARCHAR(50),
    item_id BIGINT,
    item_order INTEGER,
    narrative TEXT,
    event_id BIGINT,
    event_title TEXT,
    source_type VARCHAR(20),
    insight_id BIGINT,
    insight_type VARCHAR(100),
    insight_description TEXT
)
AS $$
BEGIN

    -- Validate that if the requested project exists
    IF NOT EXISTS(
        SELECT 1
        FROM project
        WHERE project_id = p_project_id
    ) THEN
        RAISE EXCEPTION 'Project ID % does not exist.', p_project_id;
    END IF;

    -- Ensures that if the reporting date is provided
    IF p_report_date IS NULL THEN
        RAISE EXCEPTION 'Report date is required.';
    END IF;

    -- Retrieve the daily brief and its associated information
    RETURN QUERY
    SELECT
        db.brief_id,
        p.project_name::VARCHAR(200),
        db.generated_for_date,
        db.summary::TEXT,
        db.status::VARCHAR(50),
        bi.item_id,
        bi.item_order,
        bi.narrative::TEXT,
        ae.event_id,
        ae.title::TEXT,

        -- Determines the platform using the activity event type
        CASE
            WHEN ae.event_type = 'commit' THEN 'github'
            WHEN ae.event_type = 'message' THEN 'slack'
            ELSE 'unknown'
        END::VARCHAR(20),

        i.insight_id,
        i.insight_type::VARCHAR(100),
        i.description::TEXT

    FROM daily_brief db

    -- Identify the project associated with the daily brief
    JOIN project p
        ON db.project_id = p.project_id

    -- Retrieves briefing items, if any exist
    LEFT JOIN briefing_item bi
        ON db.brief_id = bi.brief_id

    -- Retrieves the activity associated with each briefing item
    LEFT JOIN activity_event ae
        ON bi.event_id = ae.event_id

    -- Retrieves any insight associated with each briefing item
    LEFT JOIN insight i
        ON bi.insight_id = i.insight_id

    -- Selects brief for the requested project and date
    WHERE db.project_id = p_project_id
      AND db.generated_for_date = p_report_date

    -- Display briefing items in their intended order
    ORDER BY bi.item_order;

END;
$$ LANGUAGE plpgsql;
