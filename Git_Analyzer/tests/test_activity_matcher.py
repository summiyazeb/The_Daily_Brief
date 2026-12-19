from activity_matcher import match_activities,tokenize


def make_git(title, timestamp, sha="abc1234567890"):
    return {
        "source": "git",
        "event_id": f"https://github.com/example/repo/commit/{sha}",
        "url": f"https://github.com/example/repo/commit/{sha}",
        "title": title,
        "details": title,
        "timestamp": timestamp,
    }


def make_slack(title, timestamp, details=None):
    return {
        "source": "slack",
        "title": title,
        "details": details or title,
        "timestamp": timestamp,
        "source_references": [],
    }


def test_explicit_commit_reference():
    git = make_git("Fix authentication bug", "2026-11-28T10:00:00Z")
    slack = make_slack(
        "Authentication fixed",
        "2026-11-28T10:05:00Z",
        "Fixed in commit abc1234567890",
    )

    matches = match_activities([git, slack])

    assert len(matches) == 1
    assert matches[0]["confidence_score"] == 1.0
    assert "explicit GitHub commit reference" in matches[0]["reasons"]


def test_similar_descriptions_produce_candidate():
    git = make_git(
        "Fixed authentication bug on login page",
        "2026-11-28T10:00:00Z",
    )
    slack = make_slack(
        "Authentication bug blocks login page testing",
        "2026-11-28T10:30:00Z",
    )

    matches = match_activities([git, slack])

    assert len(matches) == 1
    assert matches[0]["confidence_score"] > 0


def test_unrelated_descriptions_do_not_match():
    git = make_git(
        "Updated frontend dashboard styling",
        "2026-11-28T10:00:00Z",
    )
    slack = make_slack(
        "Decided to use PostgreSQL database",
        "2026-11-28T10:05:00Z",
    )

    matches = match_activities([git, slack])

    assert matches == []


def test_events_more_than_72_hours_apart_do_not_match():
    git = make_git(
        "Fixed authentication bug on login page",
        "2026-11-28T10:00:00Z",
    )
    slack = make_slack(
        "Authentication bug blocks login page testing",
        "2026-12-02T10:00:00Z",
    )

    matches = match_activities([git, slack])

    assert matches == []

def test_tokenize_normalizes_technical_terms():
    tokens = tokenize("API integration with FastAPI was integrated")

    assert "api" in tokens
    assert "fast" in tokens
    assert "integrate" in tokens
    assert "integration" not in tokens
    assert "integrated" not in tokens
    assert "ap" not in tokens
