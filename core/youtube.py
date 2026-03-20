"""YouTube transcript extraction module.

Uses youtube-transcript-api to fetch video transcripts without requiring
an API key. Provides utilities for extracting video metadata via oembed
and formatting transcript text with optional time grouping.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

import httpx
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import NoTranscriptFound, TranscriptsDisabled


def extract_video_id(url: str) -> str | None:
    """Extract a YouTube video ID from various URL formats.

    Supported formats:
        - https://www.youtube.com/watch?v=VIDEO_ID
        - https://youtu.be/VIDEO_ID
        - https://www.youtube.com/shorts/VIDEO_ID
        - https://www.youtube.com/embed/VIDEO_ID

    Args:
        url: A YouTube video URL.

    Returns:
        The video ID string, or None if the URL format is not recognised.
    """
    if not url:
        return None

    parsed = urlparse(url)

    # youtu.be/VIDEO_ID
    if parsed.hostname in ("youtu.be",):
        video_id = parsed.path.lstrip("/")
        return video_id if video_id else None

    # youtube.com variants
    if parsed.hostname in ("www.youtube.com", "youtube.com", "m.youtube.com"):
        # /watch?v=VIDEO_ID
        if parsed.path == "/watch":
            qs = parse_qs(parsed.query)
            ids = qs.get("v")
            return ids[0] if ids else None

        # /shorts/VIDEO_ID or /embed/VIDEO_ID
        match = re.match(r"^/(shorts|embed)/([A-Za-z0-9_-]+)", parsed.path)
        if match:
            return match.group(2)

    return None


def get_transcript(
    video_id: str,
    languages: list[str] | None = None,
) -> dict:
    """Fetch the transcript for a YouTube video.

    Args:
        video_id: The YouTube video ID.
        languages: Ordered list of language codes to try.
                   Defaults to ``["ko", "en"]`` when *None*.

    Returns:
        A dict with the following keys:
            - ``segments``: list of ``{text, start, duration}`` dicts
            - ``language``: the language code of the returned transcript
            - ``is_generated``: whether the transcript was auto-generated

    Raises:
        RuntimeError: If transcripts are disabled or no matching transcript
                      is found for the requested languages.
    """
    if languages is None:
        languages = ["ko", "en"]

    try:
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
    except TranscriptsDisabled:
        raise RuntimeError(
            f"Transcripts are disabled for video '{video_id}'. "
            "The uploader may have turned off captions."
        )
    except Exception as exc:
        raise RuntimeError(
            f"Failed to retrieve transcript list for video '{video_id}': {exc}"
        )

    # Try to find a manual transcript first, then generated.
    transcript = None
    for lang in languages:
        try:
            transcript = transcript_list.find_transcript([lang])
            break
        except NoTranscriptFound:
            continue

    # If nothing matched, try any generated transcript and translate.
    if transcript is None:
        try:
            generated = transcript_list.find_generated_transcript(languages)
            transcript = generated
        except NoTranscriptFound:
            pass

    if transcript is None:
        raise RuntimeError(
            f"No transcript found for video '{video_id}' "
            f"in languages {languages}. "
            "Try specifying different language codes."
        )

    raw_segments = transcript.fetch()
    segments = [
        {
            "text": seg["text"],
            "start": seg["start"],
            "duration": seg["duration"],
        }
        for seg in raw_segments
    ]

    return {
        "segments": segments,
        "language": transcript.language_code,
        "is_generated": transcript.is_generated,
    }


def get_video_info(video_id: str) -> dict:
    """Fetch basic video metadata via the YouTube oEmbed endpoint.

    Args:
        video_id: The YouTube video ID.

    Returns:
        A dict with keys ``title``, ``channel``, ``video_id``, and ``url``.

    Raises:
        RuntimeError: If the metadata request fails.
    """
    video_url = f"https://www.youtube.com/watch?v={video_id}"
    oembed_url = (
        f"https://www.youtube.com/oembed?url={video_url}&format=json"
    )

    try:
        with httpx.Client(timeout=10) as client:
            response = client.get(oembed_url)
            response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"Failed to fetch video info for '{video_id}': "
            f"HTTP {exc.response.status_code}"
        )
    except httpx.RequestError as exc:
        raise RuntimeError(
            f"Network error while fetching video info for '{video_id}': {exc}"
        )

    data = response.json()
    return {
        "title": data.get("title", ""),
        "channel": data.get("author_name", ""),
        "video_id": video_id,
        "url": video_url,
    }


def format_transcript_text(segments: list[dict]) -> str:
    """Join all segment texts into a single plain-text string.

    Args:
        segments: List of segment dicts, each containing a ``text`` key.

    Returns:
        A single string with all segment texts joined by spaces.
    """
    return " ".join(seg["text"] for seg in segments)


def format_transcript_timed(
    segments: list[dict],
    interval: int = 300,
) -> list[dict]:
    """Group transcript segments into fixed time intervals.

    Args:
        segments: List of segment dicts with ``text`` and ``start`` keys.
        interval: Length of each time group in seconds (default 300 = 5 min).

    Returns:
        A list of dicts, each with:
            - ``time_label``: formatted as ``"MM:SS"``
            - ``text``: concatenated text of all segments in that interval
    """
    if not segments:
        return []

    last_start = segments[-1]["start"]
    max_group_index = int(last_start // interval)

    groups: dict[int, list[str]] = {}
    for seg in segments:
        group_index = int(seg["start"] // interval)
        groups.setdefault(group_index, []).append(seg["text"])

    result = []
    for i in range(max_group_index + 1):
        if i not in groups:
            continue
        total_seconds = i * interval
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        result.append(
            {
                "time_label": f"{minutes:02d}:{seconds:02d}",
                "text": " ".join(groups[i]),
            }
        )

    return result
