from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
import pytest
import requests
import git_analyzer


def _mock_response(payload, status_code: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.ok = status_code < 400
    resp.json.return_value = payload
    if status_code >= 400:
        resp.raise_for_status.side_effect = requests.HTTPError(f"HTTP {status_code}")
    return resp


def _build_raw_commit(sha: str, author_name: str, login: str, message: str, date: str) -> dict:
    return {
        "sha": sha,
        "html_url": f"https://github.com/summiyazeb/The_Daily_Brief/commit/{sha}",
        "parents": [{"sha": "parent0"}],
        "author": {"login": login},
        "commit": {
            "message": message,
            "author": {"name": author_name, "date": date},
        },
    }


def test_analyze_repository_full_schema_and_filtering(monkeypatch):
    monkeypatch.setattr(git_analyzer, "GROQ_API_KEY", "gsk_test_key")
    recent_push = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

    repo_payload = {
        "stargazers_count": 4,
        "forks_count": 1,
        "pushed_at": recent_push,
    }
    commits_payload = [
        _build_raw_commit(
            "a1b2c3d4e5f6",
            "Areeba Saeed",
            "AreebaSaeed17",
            "feat: add meaningful commit filter\n\nDrops lockfiles and trivial commits.",
            "2026-11-25T18:42:10Z",
        ),
        _build_raw_commit(
            "111222333444",
            "Summiya Zeb",
            "summiyazeb",
            "fix: normalize timestamp format for activity feed",
            "2026-11-24T14:10:00Z",
        ),
        _build_raw_commit(
            "999888777666",
            "Areeba Saeed",
            "AreebaSaeed17",
            "chore: update formatting",
            "2026-11-23T10:00:00Z",
        ),
    ]
    contributors_payload = [
        {"login": "AreebaSaeed17", "contributions": 19},
        {"login": "summiyazeb", "contributions": 9},
    ]

    with (
        patch.object(
            git_analyzer.requests,
            "get",
            side_effect=[
                _mock_response(repo_payload),
                _mock_response(commits_payload),
                _mock_response(contributors_payload),
            ],
        ),
        patch.object(
            git_analyzer,
            "_generate_ai_summary",
            return_value="• Built commit filter.\n• Normalized feed schema.\n• Added Groq summaries.",
        ),
    ):
        result = git_analyzer.analyze_repository("summiyazeb", "The_Daily_Brief")

    assert set(result.keys()) == {"git_insights", "feed"}

    insights = result["git_insights"]
    assert insights["repo"] == "summiyazeb/The_Daily_Brief"
    assert insights["stars"] == 4
    assert insights["forks"] == 1
    assert insights["health"] == "ACTIVE"
    assert insights["dominant_contributor"] == "Areeba Saeed"
    assert insights["bus_driver_risk"] is False  # 1/2 = 50% <= 70%
    assert insights["total_raw_commits_checked"] == 3
    assert insights["meaningful_commits_count"] == 2
    assert insights["contributors"] == contributors_payload
    assert insights["ai_summary"].startswith("• Built commit filter.")
    assert insights["last_synced_at"].endswith("Z")

    feed = result["feed"]
    assert len(feed) == 2
    assert feed[0] == {
        "event_id": "https://github.com/summiyazeb/The_Daily_Brief/commit/a1b2c3d4e5f6",
        "source": "git",
        "repo": "summiyazeb/The_Daily_Brief",
        "actor": "Areeba Saeed",
        "timestamp": "2026-11-25T18:42:10Z",
        "title": "feat: add meaningful commit filter",
        "details": "feat: add meaningful commit filter\n\nDrops lockfiles and trivial commits.",
        "url": "https://github.com/summiyazeb/The_Daily_Brief/commit/a1b2c3d4e5f6",
    }


@pytest.mark.parametrize(
    "days_ago,expected_health",
    [
        (5, "ACTIVE"),
        (30, "MODERATE"),
        (90, "INACTIVE"),
    ],
)
def test_health_status_thresholds(days_ago, expected_health):
    pushed_at = (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")

    with patch.object(
        git_analyzer.requests,
        "get",
        side_effect=[
            _mock_response({"stargazers_count": 0, "forks_count": 0, "pushed_at": pushed_at}),
            _mock_response([]),
            _mock_response([]),
        ],
    ):
        result = git_analyzer.analyze_repository("owner", "repo", include_ai=False)

    assert result["git_insights"]["health"] == expected_health
    assert result["git_insights"]["ai_summary"] == ""


def test_bus_driver_risk_triggered_above_70_percent():
    pushed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    commits = [
        _build_raw_commit(f"sha{i}", "Areeba Saeed", "AreebaSaeed17", f"feat: feature {i}", pushed_at)
        for i in range(4)
    ] + [
        _build_raw_commit("sha4", "Summiya Zeb", "summiyazeb", "feat: feature 4", pushed_at)
    ]

    with patch.object(
        git_analyzer.requests,
        "get",
        side_effect=[
            _mock_response({"stargazers_count": 1, "forks_count": 0, "pushed_at": pushed_at}),
            _mock_response(commits),
            _mock_response([]),
        ],
    ):
        result = git_analyzer.analyze_repository("owner", "repo", include_ai=False)

    assert result["git_insights"]["dominant_contributor"] == "Areeba Saeed"
    assert result["git_insights"]["bus_driver_risk"] is True  # 4/5 = 80% > 70%


def test_analyze_repository_raises_on_github_error():
    with patch.object(git_analyzer.requests, "get", return_value=_mock_response({}, status_code=404)):
        with pytest.raises(requests.HTTPError):
            git_analyzer.analyze_repository("owner", "nonexistent-repo")