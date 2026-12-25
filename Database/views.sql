-- VIEW 1:
-- called in query 5 ACTIVITY DETAILS BY PROJECT
-- combines project and activity information into a single view 
CREATE OR REPLACE VIEW activity_details_view AS
SELECT
    p.project_id,
    p.project_name,
    CASE
        -- identifies the source type based on event type
        WHEN ae.event_type = 'commit' THEN 'github'
        WHEN ae.event_type = 'message' THEN 'slack'
        ELSE 'unknown'
    END AS source_type,
    ae.event_type,
    ae.title AS activity_title,
    ae.details,
    ae."timestamp"
FROM project p
-- connects each project to its related activities
JOIN event_project ep
    ON p.project_id = ep.project_id

-- retrieves actual activity information
JOIN activity_event ae
    ON ep.event_id = ae.event_id;

-- VIEW 2:
-- called in query 7 IMPORTANT SLACK DECISIONS
-- retrieves project decisions linked to slack messages
CREATE OR REPLACE VIEW slack_decisions_view AS
SELECT
    p.project_name,
    i.insight_type,
    i.description AS decision,
    i.confidence_score,
    ae.title AS related_message,
    ae."timestamp",
    ae.url
FROM insight i
-- finds projects associated with each insight
JOIN project p
    ON i.project_id = p.project_id
-- connects insights to related activity events
JOIN insight_event ie
    ON i.insight_id = ie.insight_id
-- retrieves details of related activity
JOIN activity_event ae
    ON ie.event_id = ae.event_id
WHERE LOWER(i.insight_type) IN ('decision', 'key_decision')
  AND ae.event_type = 'message';