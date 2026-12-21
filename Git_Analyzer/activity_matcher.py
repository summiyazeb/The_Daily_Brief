import re
from datetime import datetime, timezone

STOPWORDS = {
    "the", "a", "an", "and", "or", "to", "of", "in", "on",
    "for", "with", "is", "was", "were", "be", "been", "being",
    "has", "have", "had", "it", "this", "that", "they", "we",
    "he", "she", "will", "would", "could", "should", "from",
    "by", "as", "at", "after", "before", "some", "added"
}

MAX_TIME_DIFFERENCE_HOURS = 72
MIN_TEXT_SIMILARITY = 0.15


def get_event_text(event):
    fields = [
        event.get("title", ""),
        event.get("details", ""),
        event.get("reason", "") or "",
    ]

    return " ".join(str(field) for field in fields if field)

def tokenize(text):
    # Split camelCase and PascalCase correctly.
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)

    words = re.findall(r"[a-z0-9]+", text.lower())

    word_forms = {
        "integration": "integrate",
        "integrated": "integrate",
        "integrating": "integrate",
        "integrations": "integrate",
    }

    normalized = set()

    for word in words:
        word = word_forms.get(word, word)

        if len(word) > 1 and word not in STOPWORDS:
            normalized.add(word)

    return normalized


def calculate_text_similarity(event_a, event_b):
    words_a = tokenize(get_event_text(event_a))
    words_b = tokenize(get_event_text(event_b))

    if not words_a or not words_b:
        return 0.0

    intersection = words_a & words_b
    union = words_a | words_b

    return len(intersection) / len(union)


def parse_timestamp(event):
    timestamp = event.get("timestamp")
    if not timestamp:
        return None

    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except (ValueError, TypeError):
        return None


def calculate_time_score(event_a, event_b):
    time_a = parse_timestamp(event_a)
    time_b = parse_timestamp(event_b)

    if time_a is None or time_b is None:
        return 0.0, None

    difference = abs((time_a - time_b).total_seconds()) / 3600

    if difference > MAX_TIME_DIFFERENCE_HOURS:
        return 0.0, difference

    score = 1 - (difference / MAX_TIME_DIFFERENCE_HOURS)
    return score, difference


def find_explicit_reference(slack_event, git_event):
    slack_text = get_event_text(slack_event).lower()

    git_urls = {
        str(git_event.get("url", "")).lower(),
        str(git_event.get("event_id", "")).lower(),
    }
    git_urls.discard("")

    if any(url in slack_text for url in git_urls):
        return True

    commit_match = re.search(
        r"/commit/([a-f0-9]{7,40})",
        str(git_event.get("url", "")),
        re.IGNORECASE,
    )

    if commit_match:
        commit_sha = commit_match.group(1).lower()
        if commit_sha in slack_text:
            return True

    return False


def match_activities(events):
    git_events = [event for event in events if event.get("source") == "git"]
    slack_events = [event for event in events if event.get("source") == "slack"]

    candidates = []

    for slack_event in slack_events:
        for git_event in git_events:
            explicit_match = find_explicit_reference(slack_event, git_event)
            text_similarity = calculate_text_similarity(
                slack_event, git_event
            )
            time_score, difference_hours = calculate_time_score(
                slack_event, git_event
            )

            if explicit_match:
                confidence = 1.0
                reasons = ["explicit GitHub commit reference"]
            else:
                if difference_hours is None:
                    continue

                if difference_hours > MAX_TIME_DIFFERENCE_HOURS:
                    continue

                if text_similarity < MIN_TEXT_SIMILARITY:
                    continue

                confidence = (
                    0.8 * text_similarity
                    + 0.2 * time_score
                )

                reasons = ["similar activity text", "time proximity"]

            candidates.append({
                "slack_source_references": slack_event.get("source_references", []),
                "github_event_reference": git_event.get("event_id"),
                "relationship_type": "candidate_match",
                "confidence_score": round(confidence, 3),
                "text_similarity": round(text_similarity, 3),
                "time_difference_hours": (
                    round(difference_hours, 2)
                    if difference_hours is not None else None
                ),
                "reasons": reasons,
                "slack_title": slack_event.get("title"),
                "github_title": git_event.get("title"),
            })

    return sorted(
        candidates,
        key=lambda candidate: candidate["confidence_score"],
        reverse=True,
    )
