import os
import requests
import psycopg2
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)

DATABASE_URL = os.getenv("DATABASE_URL")
TOKEN = os.getenv("GITHUB_TOKEN", "").strip()

if not DATABASE_URL or not TOKEN:
    raise RuntimeError("DATABASE_URL and GITHUB_TOKEN must be configured.")

# Only the five user-provided repositories are synchronized.
REPOSITORIES = [
    (1, 1, "summiyazeb", "The_Daily_Brief", "1407343860"),
    (2, 2, "AreebaSaeed17", "CineSearch", "1457592320"),
    (3, 3, "hashamtanveer-41", "Khaak-Zar", "1483935790"),
    (4, 4, "Abdullahkhan2809", "TravelCloud", "1477554387"),
    (5, 5, "Abdullahjan1020", "Exploring-Few-Shot-Learning", "1501822990"),
]

session = requests.Session()
session.headers.update({
    "Accept": "application/vnd.github+json",
    "Authorization": f"Bearer {TOKEN}",
    "X-GitHub-Api-Version": "2022-11-28",
})

def github_get(url, params=None):
    response = session.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.json()

def fetch_repository(owner, name, expected_id):
    data = github_get(f"https://api.github.com/repos/{owner}/{name}")

    if str(data.get("id")) != expected_id:
        raise RuntimeError(f"Repository ID mismatch: {owner}/{name}")

    if data.get("full_name", "").lower() != f"{owner}/{name}".lower():
        raise RuntimeError(f"Repository identity mismatch: {owner}/{name}")

    return data["default_branch"]

def fetch_all_commits(owner, name, branch):
    url = f"https://api.github.com/repos/{owner}/{name}/commits"
    commits = []
    seen = set()
    page = 1

    while True:
        batch = github_get(url, {
            "per_page": 100,
            "page": page,
            "sha": branch,
        })

        if not isinstance(batch, list):
            raise RuntimeError(f"Unexpected response for {owner}/{name}")

        if not batch:
            break

        for commit in batch:
            sha = commit.get("sha")
            if not sha or sha in seen:
                raise RuntimeError(
                    f"Missing or duplicate commit SHA in {owner}/{name}"
                )
            seen.add(sha)
            commits.append(commit)

        if len(batch) < 100:
            break

        page += 1

    return commits

def main():
    print("===== FETCHING FIVE PERSONAL REPOSITORIES =====")

    fetched = {}
    branches = {}

    for repo_id, project_id, owner, name, external_id in REPOSITORIES:
        branch = fetch_repository(owner, name, external_id)
        commits = fetch_all_commits(owner, name, branch)

        if not commits:
            raise RuntimeError(f"No commits returned for {owner}/{name}")

        fetched[repo_id] = commits
        branches[repo_id] = branch

        print(f"{owner}/{name}: {len(commits)} commits | branch: {branch}")

    conn = psycopg2.connect(DATABASE_URL)

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT account_id, username
                FROM external_account
                WHERE platform = 'github'
            """)
            accounts = {
                username.lower(): account_id
                for account_id, username in cur.fetchall()
            }

            cur.execute("""
                SELECT repository_id, owner, repository_name,
                       external_repo_id
                FROM repository
                WHERE repository_id BETWEEN 1 AND 5
                ORDER BY repository_id
            """)
            db_repositories = cur.fetchall()

            if len(db_repositories) != 5:
                raise RuntimeError("Expected exactly five personal repositories.")

            for row, config in zip(db_repositories, REPOSITORIES):
                repo_id, project_id, owner, name, external_id = config
                if (
                    row[0] != repo_id
                    or row[1].lower() != owner.lower()
                    or row[2] != name
                    or row[3] != external_id
                ):
                    raise RuntimeError(
                        f"Database repository mapping mismatch: {row}"
                    )

            # Validate all authors before making any database changes.
            missing_authors = set()

            for commits in fetched.values():
                for commit in commits:
                    author = commit.get("author") or {}
                    login = author.get("login")
                    if not login or login.lower() not in accounts:
                        missing_authors.add(login or "(unlinked GitHub author)")

            if missing_authors:
                raise RuntimeError(
                    "Sync stopped. These commit authors have no linked "
                    "GitHub account: " + ", ".join(sorted(missing_authors))
                )

            # Find genuinely new commits before retrieving their detailed stats.
            new_commits = []

            for repo_id, project_id, owner, name, external_id in REPOSITORIES:
                cur.execute("""
                    SELECT commit_sha
                    FROM github_commit_detail
                    WHERE repository_id = %s
                """, (repo_id,))
                existing_shas = {row[0] for row in cur.fetchall()}

                for commit in fetched[repo_id]:
                    if commit["sha"] not in existing_shas:
                        new_commits.append((repo_id, owner, name, commit))

        conn.rollback()

        # Fetch actual line-change statistics for new commits.
        new_stats = {}
        for repo_id, owner, name, commit in new_commits:
            detail = github_get(
                f"https://api.github.com/repos/{owner}/{name}/commits/{commit['sha']}"
            )
            stats = detail.get("stats") or {}
            new_stats[(repo_id, commit["sha"])] = (
                int(stats.get("additions", 0)),
                int(stats.get("deletions", 0)),
            )

        print("\n===== APPLYING SAFE DATABASE UPSERTS =====")

        inserted = 0
        refreshed = 0

        with conn:
            with conn.cursor() as cur:
                for repo_id, project_id, owner, name, external_id in REPOSITORIES:
                    branch = branches[repo_id]
                    account_cache = accounts

                    for commit in fetched[repo_id]:
                        sha = commit["sha"]
                        commit_data = commit.get("commit") or {}
                        message = commit_data.get("message") or "(no commit message)"
                        title = message.splitlines()[0][:1000]

                        author_data = commit_data.get("author") or {}
                        github_author = commit.get("author") or {}
                        login = github_author["login"]
                        account_id = account_cache[login.lower()]
                        author_name = author_data.get("name")
                        author_id = github_author.get("id")

                        date_text = (
                            author_data.get("date")
                            or (commit_data.get("committer") or {}).get("date")
                        )
                        if not date_text:
                            raise RuntimeError(f"Missing timestamp for {sha}")

                        timestamp = datetime.fromisoformat(
                            date_text.replace("Z", "+00:00")
                        )
                        commit_url = commit.get("html_url")

                        cur.execute("""
                            SELECT event_id
                            FROM github_commit_detail
                            WHERE repository_id = %s AND commit_sha = %s
                        """, (repo_id, sha))
                        existing = cur.fetchone()

                        if existing:
                            event_id = existing[0]

                            cur.execute("""
                                UPDATE activity_event
                                SET account_id = %s,
                                    external_event_id = %s,
                                    event_type = 'commit',
                                    title = %s,
                                    details = %s,
                                    timestamp = %s,
                                    url = %s
                                WHERE event_id = %s
                            """, (
                                account_id, sha, title, message,
                                timestamp, commit_url, event_id
                            ))

                            if cur.rowcount != 1:
                                raise RuntimeError(
                                    f"Could not refresh event {event_id}"
                                )

                            cur.execute("""
                                UPDATE github_commit_detail
                                SET author_login = %s,
                                    author_github_id = %s,
                                    author_name = %s,
                                    branch_name = %s
                                WHERE event_id = %s
                            """, (
                                login, author_id, author_name,
                                branch, event_id
                            ))

                            refreshed += 1

                        else:
                            additions, deletions = new_stats[(repo_id, sha)]

                            cur.execute("""
                                INSERT INTO activity_event
                                    (account_id, external_event_id, event_type,
                                     title, details, timestamp, url)
                                VALUES (%s, %s, 'commit', %s, %s, %s, %s)
                                RETURNING event_id
                            """, (
                                account_id, sha, title, message,
                                timestamp, commit_url
                            ))
                            event_id = cur.fetchone()[0]

                            cur.execute("""
                                INSERT INTO github_commit_detail
                                    (event_id, repository_id, commit_sha,
                                     branch_name, additions, deletions,
                                     author_login, author_github_id, author_name)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                            """, (
                                event_id, repo_id, sha, branch,
                                additions, deletions,
                                login, author_id, author_name
                            ))

                            inserted += 1

                        cur.execute("""
                            INSERT INTO event_project (event_id, project_id)
                            VALUES (%s, %s)
                            ON CONFLICT (event_id, project_id) DO NOTHING
                        """, (event_id, project_id))

        print("\n===== GITHUB SYNC COMMITTED =====")
        print("Repositories synchronized:", len(REPOSITORIES))
        print("New commits inserted:", inserted)
        print("Existing commits refreshed:", refreshed)
        print("Total commits fetched:", sum(map(len, fetched.values())))
        print("Schema changes: NONE")
        print("Other repositories and Slack records: untouched")

    finally:
        conn.close()

if __name__ == "__main__":
    main()
