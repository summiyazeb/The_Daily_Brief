import git_analyzer


def test_github_headers_with_token(monkeypatch):
    monkeypatch.setattr(git_analyzer, "GITHUB_TOKEN", "ghp_test_token_123")

    headers = git_analyzer._github_headers()

    assert headers["Accept"] == "application/vnd.github+json"
    assert headers["Authorization"] == "Bearer ghp_test_token_123"


def test_github_headers_without_token(monkeypatch):
    monkeypatch.setattr(git_analyzer, "GITHUB_TOKEN", "")

    headers = git_analyzer._github_headers()

    assert headers == {"Accept": "application/vnd.github+json"}
    assert "Authorization" not in headers


def test_generate_ai_summary_without_groq_key(monkeypatch):
    monkeypatch.setattr(git_analyzer, "GROQ_API_KEY", "")
    sample_commits = [
        {
            "timestamp": "2026-11-25T18:42:10Z",
            "actor": "Areeba Saeed",
            "title": "feat: add commit filter",
        }
    ]

    result = git_analyzer._generate_ai_summary("owner/repo", sample_commits, [])

    assert result == "No AI summary available."