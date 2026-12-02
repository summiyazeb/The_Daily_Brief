from unittest.mock import MagicMock, patch
import git_analyzer


def test_generate_ai_summary_empty_commits_skips_api(monkeypatch):
    monkeypatch.setattr(git_analyzer, "GROQ_API_KEY", "gsk_test_key")

    with patch.object(git_analyzer, "Groq") as mock_groq:
        result = git_analyzer._generate_ai_summary("owner/repo", [], [])

    assert result == "No AI summary available."
    mock_groq.assert_not_called()


def test_generate_ai_summary_calls_groq_with_configured_model(monkeypatch):
    monkeypatch.setattr(git_analyzer, "GROQ_API_KEY", "gsk_test_key")
    monkeypatch.setattr(git_analyzer, "GROQ_MODEL", "openai/gpt-oss-20b")

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices = [
        MagicMock(
            message=MagicMock(
                content="  • Built FastAPI backend.\n• Added noise filtering.\n• Integrated Groq summaries.  "
            )
        )
    ]

    commits = [
        {
            "timestamp": f"2026-11-{i + 1:02d}T12:00:00Z",
            "actor": "Areeba Saeed",
            "title": f"feat: implement step {i}",
        }
        for i in range(25)
    ]
    contributors = [{"username": f"user{i}", "contributions": 10 - i} for i in range(7)]

    with patch.object(git_analyzer, "Groq", return_value=mock_client) as mock_groq_cls:
        summary = git_analyzer._generate_ai_summary("summiyazeb/The_Daily_Brief", commits, contributors)

    mock_groq_cls.assert_called_once_with(api_key="gsk_test_key")
    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    prompt_sent = call_kwargs["messages"][0]["content"]

    assert call_kwargs["model"] == "openai/gpt-oss-20b"
    assert call_kwargs["temperature"] == 0.3
    assert "implement step 19" in prompt_sent
    assert "implement step 20" not in prompt_sent  # capped at 20 commits
    assert "user4" in prompt_sent
    assert "user5" not in prompt_sent  # capped at 5 contributors
    assert summary.startswith("• Built FastAPI backend.")