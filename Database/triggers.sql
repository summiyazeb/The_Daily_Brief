
-- TRIGGER 1
-- ACTIVITY SOURCE VALIDATION
-- Ensures every activity has correct platform specific detail record

BEGIN;

-- Removes the three old triggers before recreating them if they already exist
DROP TRIGGER IF EXISTS check_activity_source
ON activity_event;

DROP TRIGGER IF EXISTS check_github_activity_source
ON github_commit_detail;

DROP TRIGGER IF EXISTS check_slack_activity_source
ON slack_message_detail;


-- FUNCTION validate_activity_source

CREATE OR REPLACE FUNCTION validate_activity_source()
RETURNS TRIGGER AS $$
DECLARE
    v_event_id BIGINT;
    v_event_ids BIGINT[];
    v_platform VARCHAR(20);
    v_has_github BOOLEAN;
    v_has_slack BOOLEAN;
BEGIN

    -- Identifies affected event IDs
    -- using TG_OP ( a postgre trigger variable)
    -- using arrays to store event IDs that we need to check
    IF TG_OP = 'DELETE' THEN
        v_event_ids := ARRAY[OLD.event_id];

    ELSIF TG_OP = 'UPDATE' THEN
        v_event_ids := ARRAY[OLD.event_id, NEW.event_id];

    ELSE
        v_event_ids := ARRAY[NEW.event_id];
    END IF;


    -- Validate every affected activity.
    FOREACH v_event_id IN ARRAY v_event_ids
    LOOP

        -- Get platform from external account
        SELECT ea.platform
        INTO v_platform
        FROM activity_event ae
        JOIN external_account ea
            ON ae.account_id = ea.account_id
        WHERE ae.event_id = v_event_id;

        -- Skip if the activity was deleted
        IF NOT FOUND THEN
            CONTINUE;
        END IF;


        -- Check for GitHub specific details
        SELECT EXISTS(
            SELECT 1 -- tells postgre to check only 1 matching row
            FROM github_commit_detail
            WHERE event_id = v_event_id
        )
        INTO v_has_github;


        -- Check for Slack specific details
        SELECT EXISTS(
            SELECT 1 
            FROM slack_message_detail
            WHERE event_id = v_event_id
        )
        INTO v_has_slack;


        -- GitHub activities must have GitHub details only
        IF v_platform = 'github'
           AND (NOT v_has_github OR v_has_slack) THEN

            RAISE EXCEPTION
            'Invalid GitHub activity %. It must have GitHub details only.',
            v_event_id;


        -- Slack activities must have Slack details only
        ELSIF v_platform = 'slack'
           AND (NOT v_has_slack OR v_has_github) THEN

            RAISE EXCEPTION
            'Invalid Slack activity %. It must have Slack details only.',
            v_event_id;

        END IF;

    END LOOP;

    -- AFTER constraint trigger functions return NULL
    RETURN NULL;

END;
$$ LANGUAGE plpgsql;



-- TRIGGER A 
-- ACTIVITY EVENT

CREATE CONSTRAINT TRIGGER check_activity_source
AFTER INSERT OR UPDATE OR DELETE
ON activity_event
DEFERRABLE INITIALLY DEFERRED -- waits till transaction commit
FOR EACH ROW
EXECUTE FUNCTION validate_activity_source();


-- TRIGGER B 
-- GITHUB DETAILS

CREATE CONSTRAINT TRIGGER check_github_activity_source
AFTER INSERT OR UPDATE OR DELETE
ON github_commit_detail
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION validate_activity_source();


-- TRIGGER C
-- SLACK DETAILS

CREATE CONSTRAINT TRIGGER check_slack_activity_source
AFTER INSERT OR UPDATE OR DELETE
ON slack_message_detail
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION validate_activity_source();

COMMIT;

-- END OF TRIGGER 1


-- =====================================================
-- TRIGGER 2 VALIDATE BRIEFING ITEM PROJECT
-- =====================================================
CREATE OR REPLACE FUNCTION validate_briefing_item_project()
RETURNS TRIGGER AS $$
DECLARE
    v_brief_project_id BIGINT;
BEGIN

    -- Finds project associated with daily brief
    SELECT project_id
    INTO v_brief_project_id
    FROM daily_brief
    WHERE brief_id = NEW.brief_id;

    -- Ensures at least one reference is provided
    IF NEW.event_id IS NULL AND NEW.insight_id IS NULL THEN
        RAISE EXCEPTION
        'Invalid briefing item: an event or insight reference is required.';
    END IF;

    -- Checks whether event belongs to brief project
    IF NEW.event_id IS NOT NULL
       AND NOT EXISTS(
           SELECT 1
           FROM event_project
           WHERE event_id = NEW.event_id
             AND project_id = v_brief_project_id
       ) THEN
        RAISE EXCEPTION
        'Invalid briefing item: the event must belong to the same project as the daily brief.';
    END IF;

    -- Checks whether the insight belongs to the brief's project
    IF NEW.insight_id IS NOT NULL
       AND NOT EXISTS(
           SELECT 1
           FROM insight
           WHERE insight_id = NEW.insight_id
             AND project_id = v_brief_project_id
       ) THEN
        RAISE EXCEPTION
        'Invalid briefing item: the insight must belong to the same project as the daily brief.';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- Removes old trigger if it exists
DROP TRIGGER IF EXISTS check_briefing_item_project
ON briefing_item;


-- Creates validation trigger
CREATE TRIGGER check_briefing_item_project
BEFORE INSERT OR UPDATE
ON briefing_item
FOR EACH ROW
EXECUTE FUNCTION validate_briefing_item_project();
