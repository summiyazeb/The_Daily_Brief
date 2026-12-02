import pytest
import git_analyzer


def _make_commit(
    message: str,
    login: str = "AreebaSaeed17",
    author_name: str = "Areeba Saeed",
    parents: list | None = None,
) -> dict:
    return {
        "parents": parents if parents is not None else [{"sha": "abc123"}],
        "author": {"login": login} if login is not None else None,
        "commit": {
            "message": message,
            "author": {"name": author_name, "date": "2026-11-25T18:42:10Z"},
        },
    }


@pytest.mark.parametrize(
    "message",
    [
        "feat: add meaningful commit filter and Groq pipeline",
        "fix: handle null author login in GitHub webhook payload",
        "refactor authentication middleware for unified feed",
    ],
)
def test_accepts_meaningful_commits(message):
    assert git_analyzer.is_meaningful_commit(_make_commit(message)) is True


def test_rejects_multi_parent_merge_commit():
    commit = _make_commit(
        "feat: merge feature branch",
        parents=[{"sha": "111"}, {"sha": "222"}],
    )
    assert git_analyzer.is_meaningful_commit(commit) is False


@pytest.mark.parametrize(
    "message",
    [
        "Merge pull request #42 from summiyazeb/feature-git",
        "Merge branch 'main' into dev",
    ],
)
def test_rejects_merge_message_headers(message):
    assert git_analyzer.is_meaningful_commit(_make_commit(message)) is False


@pytest.mark.parametrize(
    "login,author_name",
    [
        ("dependabot[bot]", "dependabot[bot]"),
        ("renovate", "Renovate Bot"),
        ("github-actions[bot]", "GitHub Actions"),
        (None, "dependabot[bot]"),
    ],
)
def test_rejects_bot_commits(login, author_name):
    commit = _make_commit("chore(deps): bump pytest from 8.0 to 8.3", login=login, author_name=author_name)
    assert git_analyzer.is_meaningful_commit(commit) is False


@pytest.mark.parametrize(
    "message",
    [
        "chore: update dependencies",
        "style: run black formatter",
        "docs: fix api endpoint table",
        "ci: add github workflow",
        "build: update dockerfile",
        "lint: resolve flake8 warnings",
        "format: indent json output",
        "wip",
        "fix typo",
        "typo",
        "update readme.md",
        "cleanup",
        "initial commit",
        ".",
        "refactor",  # single word < 10 chars
        "   ",
    ],
)
def test_rejects_noise_and_trivial_commits(message):
    assert git_analyzer.is_meaningful_commit(_make_commit(message)) is False