
-- 10 records in each table was inserted to provide sample data for testing and development before connecting to actual data
BEGIN;

-- 1. USER (10 records)
INSERT INTO "user" (user_id, name, email, phone) OVERRIDING SYSTEM VALUE VALUES
(1, 'Ali Khan', 'ali@example.com', '03001111111'),
(2, 'Sara Ahmed', 'sara@example.com', '03002222222'),
(3, 'Usman Malik', 'usman@example.com', '03003333333'),
(4, 'Ayesha Noor', 'ayesha@example.com', '03004444444'),
(5, 'Hamza Shah', 'hamza@example.com', '03005555555'),
(6, 'Fatima Ali', 'fatima@example.com', '03006666666'),
(7, 'Bilal Hussain', 'bilal@example.com', '03007777777'),
(8, 'Zara Iqbal', 'zara@example.com', '03008888888'),
(9, 'Ahmed Raza', 'ahmed@example.com', '03009999999'),
(10, 'Hina Tariq', 'hina@example.com', '03001010101');

-- 2. PROJECT (10 records)
INSERT INTO project (project_id, project_name, description, status, created_at)
OVERRIDING SYSTEM VALUE VALUES
(1, 'Daily Brief', 'Automated project progress reporting', 'active', '2026-11-01'),
(2, 'Task Tracker', 'Task management and tracking system', 'active', '2026-11-02'),
(3, 'Code Review', 'Repository code review platform', 'active', '2026-11-03'),
(4, 'Student Portal', 'University student management portal', 'active', '2026-11-04'),
(5, 'Chat System', 'Team communication application', 'active', '2026-11-05'),
(6, 'Inventory App', 'Inventory management application', 'active', '2026-11-06'),
(7, 'Library System', 'Library management system', 'active', '2026-11-07'),
(8, 'E-Commerce', 'Online shopping platform', 'active', '2026-11-08'),
(9, 'Learning App', 'Online learning platform', 'active', '2026-11-09'),
(10, 'Health Tracker', 'Personal health tracking application', 'active', '2026-11-10');

-- 3. EXTERNAL_ACCOUNT (10 Slack + 10 GitHub accounts)
INSERT INTO external_account
(account_id, user_id, platform, username, external_user_id)
OVERRIDING SYSTEM VALUE VALUES
(1, 1, 'slack', 'ali_slack', 'SLACK001'),
(2, 2, 'slack', 'sara_slack', 'SLACK002'),
(3, 3, 'slack', 'usman_slack', 'SLACK003'),
(4, 4, 'slack', 'ayesha_slack', 'SLACK004'),
(5, 5, 'slack', 'hamza_slack', 'SLACK005'),
(6, 6, 'slack', 'fatima_slack', 'SLACK006'),
(7, 7, 'slack', 'bilal_slack', 'SLACK007'),
(8, 8, 'slack', 'zara_slack', 'SLACK008'),
(9, 9, 'slack', 'ahmed_slack', 'SLACK009'),
(10, 10, 'slack', 'hina_slack', 'SLACK010'),
(11, 1, 'github', 'ali_github', 'GITHUB001'),
(12, 2, 'github', 'sara_github', 'GITHUB002'),
(13, 3, 'github', 'usman_github', 'GITHUB003'),
(14, 4, 'github', 'ayesha_github', 'GITHUB004'),
(15, 5, 'github', 'hamza_github', 'GITHUB005'),
(16, 6, 'github', 'fatima_github', 'GITHUB006'),
(17, 7, 'github', 'bilal_github', 'GITHUB007'),
(18, 8, 'github', 'zara_github', 'GITHUB008'),
(19, 9, 'github', 'ahmed_github', 'GITHUB009'),
(20, 10, 'github', 'hina_github', 'GITHUB010');

-- 4. WORKSPACE (10 records)
INSERT INTO workspace (workspace_id, external_workspace_id, workspace_name)
OVERRIDING SYSTEM VALUE VALUES
(1, 'WS001', 'Daily Brief Team'),
(2, 'WS002', 'Task Tracker Team'),
(3, 'WS003', 'Code Review Team'),
(4, 'WS004', 'Student Portal Team'),
(5, 'WS005', 'Chat System Team'),
(6, 'WS006', 'Inventory Team'),
(7, 'WS007', 'Library Team'),
(8, 'WS008', 'E-Commerce Team'),
(9, 'WS009', 'Learning App Team'),
(10, 'WS010', 'Health Tracker Team');

-- 5. REPOSITORY (10 records)
INSERT INTO repository
(repository_id, external_repo_id, repository_name, owner, repository_url)
OVERRIDING SYSTEM VALUE VALUES
(1, 'REPO001', 'daily-brief', 'ali', 'https://github.com/ali/daily-brief'),
(2, 'REPO002', 'task-tracker', 'sara', 'https://github.com/sara/task-tracker'),
(3, 'REPO003', 'code-review', 'usman', 'https://github.com/usman/code-review'),
(4, 'REPO004', 'student-portal', 'ayesha', 'https://github.com/ayesha/student-portal'),
(5, 'REPO005', 'chat-system', 'hamza', 'https://github.com/hamza/chat-system'),
(6, 'REPO006', 'inventory-app', 'fatima', 'https://github.com/fatima/inventory-app'),
(7, 'REPO007', 'library-system', 'bilal', 'https://github.com/bilal/library-system'),
(8, 'REPO008', 'ecommerce-app', 'zara', 'https://github.com/zara/ecommerce-app'),
(9, 'REPO009', 'learning-app', 'ahmed', 'https://github.com/ahmed/learning-app'),
(10, 'REPO010', 'health-tracker', 'hina', 'https://github.com/hina/health-tracker');

-- 6. CHANNEL (10 records)
INSERT INTO channel
(channel_id, workspace_id, external_channel_id, channel_name, channel_type)
OVERRIDING SYSTEM VALUE VALUES
(1, 1, 'CH001', 'daily-brief-updates', 'public'),
(2, 2, 'CH002', 'task-updates', 'public'),
(3, 3, 'CH003', 'code-reviews', 'public'),
(4, 4, 'CH004', 'portal-updates', 'public'),
(5, 5, 'CH005', 'chat-development', 'public'),
(6, 6, 'CH006', 'inventory-updates', 'public'),
(7, 7, 'CH007', 'library-development', 'public'),
(8, 8, 'CH008', 'ecommerce-updates', 'public'),
(9, 9, 'CH009', 'learning-updates', 'public'),
(10, 10, 'CH010', 'health-app-updates', 'public');

-- 7. PROJECT_MEMBER (10 records)
INSERT INTO project_member (project_id, user_id, role, joined_at) VALUES
(1, 1, 'admin', '2026-11-01'),
(2, 2, 'admin', '2026-11-02'),
(3, 3, 'admin', '2026-11-03'),
(4, 4, 'admin', '2026-11-04'),
(5, 5, 'admin', '2026-11-05'),
(6, 6, 'admin', '2026-11-06'),
(7, 7, 'admin', '2026-11-07'),
(8, 8, 'admin', '2026-11-08'),
(9, 9, 'admin', '2026-11-09'),
(10, 10, 'admin', '2026-11-10');

-- 8. WORKSPACE_MEMBER (10 records; Slack accounts only)
INSERT INTO workspace_member
(workspace_id, account_id, joined_at, external_user_id) VALUES
(1, 1, '2026-11-01', 'SLACK001'),
(2, 2, '2026-11-02', 'SLACK002'),
(3, 3, '2026-11-03', 'SLACK003'),
(4, 4, '2026-11-04', 'SLACK004'),
(5, 5, '2026-11-05', 'SLACK005'),
(6, 6, '2026-11-06', 'SLACK006'),
(7, 7, '2026-11-07', 'SLACK007'),
(8, 8, '2026-11-08', 'SLACK008'),
(9, 9, '2026-11-09', 'SLACK009'),
(10, 10, '2026-11-10', 'SLACK010');

-- 9. PROJECT_REPOSITORY (10 records)
INSERT INTO project_repository (project_id, repository_id) VALUES
(1, 1), (2, 2), (3, 3), (4, 4), (5, 5),
(6, 6), (7, 7), (8, 8), (9, 9), (10, 10);

-- 10. PROJECT_CHANNEL (10 records)
INSERT INTO project_channel (project_id, channel_id) VALUES
(1, 1), (2, 2), (3, 3), (4, 4), (5, 5),
(6, 6), (7, 7), (8, 8), (9, 9), (10, 10);

-- 11. ACTIVITY_EVENT (10 GitHub + 10 Slack events)
INSERT INTO activity_event
(event_id, account_id, external_event_id, event_type, title, details, timestamp, url)
OVERRIDING SYSTEM VALUE VALUES
(1, 11, 'abc001', 'commit', 'Added login feature', 'Implemented user login', '2026-11-01 09:00:00', 'https://github.com/ali/daily-brief/commit/abc001'),
(2, 12, 'abc002', 'commit', 'Fixed task bug', 'Fixed task status update', '2026-11-02 09:00:00', 'https://github.com/sara/task-tracker/commit/abc002'),
(3, 13, 'abc003', 'commit', 'Updated review page', 'Improved review interface', '2026-11-03 09:00:00', 'https://github.com/usman/code-review/commit/abc003'),
(4, 14, 'abc004', 'commit', 'Added student profile', 'Created student profile page', '2026-11-04 09:00:00', 'https://github.com/ayesha/student-portal/commit/abc004'),
(5, 15, 'abc005', 'commit', 'Improved messaging', 'Updated message handling', '2026-11-05 09:00:00', 'https://github.com/hamza/chat-system/commit/abc005'),
(6, 16, 'abc006', 'commit', 'Added stock alerts', 'Implemented low stock alerts', '2026-11-06 09:00:00', 'https://github.com/fatima/inventory-app/commit/abc006'),
(7, 17, 'abc007', 'commit', 'Updated book search', 'Improved library search', '2026-11-07 09:00:00', 'https://github.com/bilal/library-system/commit/abc007'),
(8, 18, 'abc008', 'commit', 'Added checkout page', 'Implemented checkout process', '2026-11-08 09:00:00', 'https://github.com/zara/ecommerce-app/commit/abc008'),
(9, 19, 'abc009', 'commit', 'Added course page', 'Created course listing', '2026-11-09 09:00:00', 'https://github.com/ahmed/learning-app/commit/abc009'),
(10, 20, 'abc010', 'commit', 'Added activity chart', 'Implemented activity tracking chart', '2026-11-10 09:00:00', 'https://github.com/hina/health-tracker/commit/abc010'),
(11, 1, '2026-11-01 10:00:00', 'message', 'Login feature discussed', 'The team discussed the login feature', '2026-11-01 10:00:00', 'https://slack.com/archives/CH001'),
(12, 2, '2026-11-02 10:00:00', 'message', 'Task bug reported', 'A bug in task status was reported', '2026-11-02 10:00:00', 'https://slack.com/archives/CH002'),
(13, 3, '2026-11-03 10:00:00', 'message', 'Review page feedback', 'The team shared review page feedback', '2026-11-03 10:00:00', 'https://slack.com/archives/CH003'),
(14, 4, '2026-11-04 10:00:00', 'message', 'Profile requirements', 'Student profile requirements discussed', '2026-11-04 10:00:00', 'https://slack.com/archives/CH004'),
(15, 5, '2026-11-05 10:00:00', 'message', 'Messaging update', 'The team discussed message handling', '2026-11-05 10:00:00', 'https://slack.com/archives/CH005'),
(16, 6, '2026-11-06 10:00:00', 'message', 'Stock alert discussion', 'The team discussed stock notifications', '2026-11-06 10:00:00', 'https://slack.com/archives/CH006'),
(17, 7, '2026-11-07 10:00:00', 'message', 'Search improvements', 'The team discussed library search', '2026-11-07 10:00:00', 'https://slack.com/archives/CH007'),
(18, 8, '2026-11-08 10:00:00', 'message', 'Checkout feedback', 'Checkout page feedback was shared', '2026-11-08 10:00:00', 'https://slack.com/archives/CH008'),
(19, 9, '2026-11-09 10:00:00', 'message', 'Course page discussion', 'The team discussed course listings', '2026-11-09 10:00:00', 'https://slack.com/archives/CH009'),
(20, 10, '2026-11-10 10:00:00', 'message', 'Activity chart feedback', 'The team discussed activity tracking', '2026-11-10 10:00:00', 'https://slack.com/archives/CH010');

-- 12. GITHUB_COMMIT_DETAIL (10 records)
INSERT INTO github_commit_detail
(event_id, repository_id, commit_sha, branch_name, additions, deletions) VALUES
(1, 1, 'abc001', 'main', 25, 5),
(2, 2, 'abc002', 'main', 12, 3),
(3, 3, 'abc003', 'feature/review', 40, 8),
(4, 4, 'abc004', 'main', 30, 2),
(5, 5, 'abc005', 'feature/messages', 18, 4),
(6, 6, 'abc006', 'main', 35, 6),
(7, 7, 'abc007', 'feature/search', 22, 7),
(8, 8, 'abc008', 'main', 50, 10),
(9, 9, 'abc009', 'feature/courses', 28, 3),
(10, 10, 'abc010', 'main', 32, 5);

-- 13. SLACK_THREAD (10 records; each message is a one-message thread)
INSERT INTO slack_thread
(thread_id, channel_id, root_event_id, thread_timestamp)
OVERRIDING SYSTEM VALUE VALUES
(1, 1, 11, '2026-11-01 10:00:00'),
(2, 2, 12, '2026-11-02 10:00:00'),
(3, 3, 13, '2026-11-03 10:00:00'),
(4, 4, 14, '2026-11-04 10:00:00'),
(5, 5, 15, '2026-11-05 10:00:00'),
(6, 6, 16, '2026-11-06 10:00:00'),
(7, 7, 17, '2026-11-07 10:00:00'),
(8, 8, 18, '2026-11-08 10:00:00'),
(9, 9, 19, '2026-11-09 10:00:00'),
(10, 10, 20, '2026-11-10 10:00:00');

-- 14. SLACK_MESSAGE_DETAIL (10 records)
INSERT INTO slack_message_detail
(event_id, thread_id, reply_to_event_id, message_timestamp) VALUES
(11, 1, NULL, '2026-11-01 10:00:00'),
(12, 2, NULL, '2026-11-02 10:00:00'),
(13, 3, NULL, '2026-11-03 10:00:00'),
(14, 4, NULL, '2026-11-04 10:00:00'),
(15, 5, NULL, '2026-11-05 10:00:00'),
(16, 6, NULL, '2026-11-06 10:00:00'),
(17, 7, NULL, '2026-11-07 10:00:00'),
(18, 8, NULL, '2026-11-08 10:00:00'),
(19, 9, NULL, '2026-11-09 10:00:00'),
(20, 10, NULL, '2026-11-10 10:00:00');

-- 15. EVENT_PROJECT (20 records: both sources linked to each project)
INSERT INTO event_project (event_id, project_id) VALUES
(1, 1), (11, 1),
(2, 2), (12, 2),
(3, 3), (13, 3),
(4, 4), (14, 4),
(5, 5), (15, 5),
(6, 6), (16, 6),
(7, 7), (17, 7),
(8, 8), (18, 8),
(9, 9), (19, 9),
(10, 10), (20, 10);

-- 16. ACTIVITY_RELATIONSHIP (10 records)
INSERT INTO activity_relationship
(relationship_id, source_event_id, target_event_id, relationship_type, confidence_score, created_at)
OVERRIDING SYSTEM VALUE VALUES
(1, 1, 11, 'related_to', 0.95, '2026-11-01'),
(2, 2, 12, 'related_to', 0.90, '2026-11-02'),
(3, 3, 13, 'related_to', 0.92, '2026-11-03'),
(4, 4, 14, 'related_to', 0.88, '2026-11-04'),
(5, 5, 15, 'related_to', 0.91, '2026-11-05'),
(6, 6, 16, 'related_to', 0.93, '2026-11-06'),
(7, 7, 17, 'related_to', 0.89, '2026-11-07'),
(8, 8, 18, 'related_to', 0.94, '2026-11-08'),
(9, 9, 19, 'related_to', 0.90, '2026-11-09'),
(10, 10, 20, 'related_to', 0.96, '2026-11-10');

-- 17. INSIGHT (10 records)
INSERT INTO insight
(insight_id, project_id, insight_type, description, confidence_score, status, created_at, resolved_at)
OVERRIDING SYSTEM VALUE VALUES
(1, 1, 'decision','The team decided to prioritize the login feature improvements.',0.95, 'open', '2026-11-01', NULL),
(2, 2, 'issue','The task status synchronization issue is still unresolved and needs attention.',0.90, 'open', '2026-11-02', NULL),
(3, 3, 'progress', 'Review page improvements are underway', 0.92, 'open', '2026-11-03', NULL),
(4, 4, 'progress', 'Student profile page was added', 0.88, 'open', '2026-11-04', NULL),
(5, 5, 'progress', 'Messaging functionality was improved', 0.91, 'open', '2026-11-05', NULL),
(6, 6, 'progress', 'Stock alerts were implemented', 0.93, 'open', '2026-11-06', NULL),
(7, 7, 'progress', 'Library search was improved', 0.89, 'open', '2026-11-07', NULL),
(8, 8, 'progress', 'Checkout process was added', 0.94, 'open', '2026-11-08', NULL),
(9, 9, 'progress', 'Course listing page was created', 0.90, 'open', '2026-11-09', NULL),
(10, 10, 'progress', 'Activity tracking chart was added', 0.96, 'open', '2026-11-10', NULL);

-- 18. INSIGHT_EVENT (10 records)
INSERT INTO insight_event (insight_id, event_id) VALUES
(1, 11), (2, 2), (3, 3), (4, 4), (5, 5),
(6, 6), (7, 7), (8, 8), (9, 9), (10, 10);

-- 19. DAILY_BRIEF (10 records)
INSERT INTO daily_brief
(brief_id, project_id, generated_for_date, generated_at, summary, status)
OVERRIDING SYSTEM VALUE VALUES
(1, 1, '2026-11-01', '2026-11-01 18:00:00', 'Login feature progress was reported.', 'generated'),
(2, 2, '2026-11-02', '2026-11-02 18:00:00', 'A task status issue was identified.', 'generated'),
(3, 3, '2026-11-03', '2026-11-03 18:00:00', 'Review page improvements were discussed.', 'generated'),
(4, 4, '2026-11-04', '2026-11-04 18:00:00', 'Student profile development progressed.', 'generated'),
(5, 5, '2026-11-05', '2026-11-05 18:00:00', 'Messaging functionality was updated.', 'generated'),
(6, 6, '2026-11-06', '2026-11-06 18:00:00', 'Stock alert development progressed.', 'generated'),
(7, 7, '2026-11-07', '2026-11-07 18:00:00', 'Library search improvements were made.', 'generated'),
(8, 8, '2026-11-08', '2026-11-08 18:00:00', 'Checkout functionality was developed.', 'generated'),
(9, 9, '2026-11-09', '2026-11-09 18:00:00', 'Course listing development progressed.', 'generated'),
(10, 10, '2026-11-10', '2026-11-10 18:00:00', 'Activity tracking was improved.', 'generated');

-- 20. BRIEFING_ITEM (10 records: 5 event items + 5 insight items)
INSERT INTO briefing_item
(item_id, brief_id, event_id, insight_id, item_order, narrative)
OVERRIDING SYSTEM VALUE VALUES
(1, 1, 1, NULL, 1, 'A new login feature was committed to the repository.'),
(2, 2, 2, NULL, 1, 'A task status bug was fixed by the development team.'),
(3, 3, 3, NULL, 1, 'The review page received interface improvements.'),
(4, 4, 4, NULL, 1, 'A student profile page was added.'),
(5, 5, 5, NULL, 1, 'The messaging functionality was improved.'),
(6, 6, NULL, 6, 1, 'Stock alert functionality is now available.'),
(7, 7, NULL, 7, 1, 'Library search improvements were identified.'),
(8, 8, NULL, 8, 1, 'The checkout process was added to the application.'),
(9, 9, NULL, 9, 1, 'A course listing page was created.'),
(10, 10, NULL, 10, 1, 'Activity tracking chart development progressed.');

COMMIT;
