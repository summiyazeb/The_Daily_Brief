-- THE DAILY BRIEF
-- Database schema: Creating 20 tables
-- PostgreSQL / Neon

BEGIN;

-- 1. USER
CREATE TABLE "user" (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone VARCHAR(30)
);

-- 2. PROJECT
CREATE TABLE project (
    project_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_name VARCHAR(200) NOT NULL,
    description TEXT,
    status VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. WORKSPACE
CREATE TABLE workspace (
    workspace_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_workspace_id VARCHAR(255) NOT NULL UNIQUE,
    workspace_name VARCHAR(200) NOT NULL
);

-- 4. REPOSITORY
CREATE TABLE repository (
    repository_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_repo_id VARCHAR(255) NOT NULL UNIQUE,
    repository_name VARCHAR(200) NOT NULL,
    owner VARCHAR(200) NOT NULL,
    repository_url TEXT NOT NULL
);

-- 5. EXTERNAL_ACCOUNT
CREATE TABLE external_account (
    account_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES "user"(user_id),
    platform VARCHAR(20) NOT NULL
        CHECK (platform IN ('github', 'slack')),
    username VARCHAR(200) NOT NULL,
    external_user_id VARCHAR(255) NOT NULL
);

-- 6. CHANNEL
CREATE TABLE channel (
    channel_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    workspace_id BIGINT NOT NULL REFERENCES workspace(workspace_id),
    external_channel_id VARCHAR(255) NOT NULL,
    channel_name VARCHAR(200) NOT NULL,
    channel_type VARCHAR(50),
    UNIQUE (workspace_id, external_channel_id)
);

-- 7. ACTIVITY_EVENT
CREATE TABLE activity_event (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL REFERENCES external_account(account_id),
    source_type VARCHAR(20) NOT NULL
        CHECK (source_type IN ('github', 'slack')),
    external_event_id VARCHAR(255) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    title TEXT NOT NULL,
    details TEXT,
    timestamp TIMESTAMPTZ NOT NULL,
    url TEXT
);

-- 8. PROJECT_MEMBER
CREATE TABLE project_member (
    project_id BIGINT NOT NULL REFERENCES project(project_id),
    user_id BIGINT NOT NULL REFERENCES "user"(user_id),
    role VARCHAR(100) NOT NULL,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (project_id, user_id)
);

-- 9. WORKSPACE_MEMBER
CREATE TABLE workspace_member (
    workspace_id BIGINT NOT NULL REFERENCES workspace(workspace_id),
    account_id BIGINT NOT NULL REFERENCES external_account(account_id),
    joined_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    external_user_id VARCHAR(255) NOT NULL,
    PRIMARY KEY (workspace_id, account_id),
    UNIQUE (workspace_id, external_user_id)
);

-- 10. PROJECT_REPOSITORY
CREATE TABLE project_repository (
    project_id BIGINT NOT NULL REFERENCES project(project_id),
    repository_id BIGINT NOT NULL REFERENCES repository(repository_id),
    PRIMARY KEY (project_id, repository_id)
);

-- 11. PROJECT_CHANNEL
CREATE TABLE project_channel (
    project_id BIGINT NOT NULL REFERENCES project(project_id),
    channel_id BIGINT NOT NULL REFERENCES channel(channel_id),
    PRIMARY KEY (project_id, channel_id)
);

-- 12. EVENT_PROJECT
CREATE TABLE event_project (
    event_id BIGINT NOT NULL REFERENCES activity_event(event_id),
    project_id BIGINT NOT NULL REFERENCES project(project_id),
    PRIMARY KEY (event_id, project_id)
);

-- 13. GITHUB_COMMIT_DETAIL
CREATE TABLE github_commit_detail (
    event_id BIGINT PRIMARY KEY REFERENCES activity_event(event_id),
    repository_id BIGINT NOT NULL REFERENCES repository(repository_id),
    commit_sha VARCHAR(255) NOT NULL,
    branch_name VARCHAR(255),
    additions INTEGER NOT NULL DEFAULT 0 CHECK (additions >= 0),
    deletions INTEGER NOT NULL DEFAULT 0 CHECK (deletions >= 0),
    UNIQUE (repository_id, commit_sha)
);

-- 14. SLACK_THREAD
CREATE TABLE slack_thread (
    thread_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    channel_id BIGINT NOT NULL REFERENCES channel(channel_id),
    root_event_id BIGINT NOT NULL UNIQUE REFERENCES activity_event(event_id),
    thread_timestamp TIMESTAMPTZ NOT NULL
);

-- 15. SLACK_MESSAGE_DETAIL
CREATE TABLE slack_message_detail (
    event_id BIGINT PRIMARY KEY REFERENCES activity_event(event_id),
    thread_id BIGINT NOT NULL REFERENCES slack_thread(thread_id),
    reply_to_event_id BIGINT REFERENCES activity_event(event_id),
    message_timestamp TIMESTAMPTZ NOT NULL
);

-- 16. ACTIVITY_RELATIONSHIP
CREATE TABLE activity_relationship (
    relationship_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_event_id BIGINT NOT NULL REFERENCES activity_event(event_id),
    target_event_id BIGINT NOT NULL REFERENCES activity_event(event_id),
    relationship_type VARCHAR(100) NOT NULL,
    confidence_score NUMERIC(4,3)
        CHECK (confidence_score BETWEEN 0 AND 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (source_event_id <> target_event_id),
    UNIQUE (source_event_id, target_event_id, relationship_type)
);

-- 17. INSIGHT
CREATE TABLE insight (
    insight_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_id BIGINT NOT NULL REFERENCES project(project_id),
    insight_type VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    confidence_score NUMERIC(4,3)
        CHECK (confidence_score BETWEEN 0 AND 1),
    status VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMPTZ
);

-- 18. INSIGHT_EVENT
CREATE TABLE insight_event (
    insight_id BIGINT NOT NULL REFERENCES insight(insight_id),
    event_id BIGINT NOT NULL REFERENCES activity_event(event_id),
    PRIMARY KEY (insight_id, event_id)
);

-- 19. DAILY_BRIEF
CREATE TABLE daily_brief (
    brief_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_id BIGINT NOT NULL REFERENCES project(project_id),
    generated_for_date DATE NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    summary TEXT,
    status VARCHAR(50) NOT NULL,
    UNIQUE (project_id, generated_for_date)
);

-- 20. BRIEFING_ITEM
CREATE TABLE briefing_item (
    item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    brief_id BIGINT NOT NULL REFERENCES daily_brief(brief_id),
    event_id BIGINT REFERENCES activity_event(event_id),
    insight_id BIGINT REFERENCES insight(insight_id),
    item_order INTEGER NOT NULL,
    narrative TEXT,
    CHECK (
        (event_id IS NOT NULL AND insight_id IS NULL)
        OR
        (event_id IS NULL AND insight_id IS NOT NULL)
    ),
    UNIQUE (brief_id, item_order)
);

COMMIT;
