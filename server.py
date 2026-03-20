"""
lecture-assistant-mcp — MCP server for lecture & learning assistance
Extract YouTube transcripts, look up Wikipedia concepts, find related papers.
All features work without any API key.
"""

import argparse
import sys
import datetime

from mcp.server.fastmcp import FastMCP

import core.youtube as youtube
import core.wikipedia as wikipedia
import core.arxiv as arxiv

mcp = FastMCP("lecture-assistant")


# ──────────────────────────────────────────────
# API Status
# ──────────────────────────────────────────────

@mcp.tool()
def api_status() -> str:
    """Check which APIs are available."""
    lines = ["## API Status\n"]
    lines.append("  YouTube Transcript: [OK] Ready (no key needed)")
    lines.append("  Wikipedia:          [OK] Ready (no key needed)")
    lines.append("  arXiv:              [OK] Ready (no key needed)")
    lines.append("")
    lines.append("All features available. No API keys required.")
    return "\n".join(lines)


# ──────────────────────────────────────────────
# YouTube Transcript
# ──────────────────────────────────────────────

@mcp.tool()
def get_transcript(url: str, language: str = "") -> str:
    """Extract transcript (subtitles) from a YouTube video.

    - url: YouTube video URL or video ID
    - language: Language code (e.g. 'ko', 'en'). Empty = auto-detect (tries ko, en)
    """
    video_id = youtube.extract_video_id(url)
    if not video_id:
        video_id = url.strip()

    # Get video info
    try:
        info = youtube.get_video_info(video_id)
        title = info["title"]
        channel = info["channel"]
    except Exception:
        title = "Unknown"
        channel = "Unknown"

    # Get transcript
    languages = [language] if language else None
    try:
        result = youtube.get_transcript(video_id, languages=languages)
    except Exception as e:
        return f"[Error] Could not get transcript: {e}"

    segments = result["segments"]
    lang = result["language"]
    is_gen = result["is_generated"]

    sections = [f"## Transcript: {title}\n"]
    sections.append(f"  Channel: {channel}")
    sections.append(f"  Language: {lang} ({'auto-generated' if is_gen else 'manual'})")
    sections.append(f"  Segments: {len(segments)}")
    sections.append("")

    # Timed summary
    timed = youtube.format_transcript_timed(segments, interval=300)
    for group in timed:
        sections.append(f"  [{group['time_label']}] {group['text'][:300]}")
        sections.append("")

    return "\n".join(sections)


# ──────────────────────────────────────────────
# Wikipedia Search
# ──────────────────────────────────────────────

@mcp.tool()
def search_wikipedia(query: str, lang: str = "en", count: int = 5) -> str:
    """Search Wikipedia articles by keyword.

    - query: Search keywords
    - lang: Language code ('en', 'ko', 'ja', etc.) Default: en
    - count: Number of results (default: 5)
    """
    try:
        results = wikipedia.search(query, lang=lang, limit=count)
    except Exception as e:
        return f"[Error] Wikipedia search failed: {e}"

    if not results:
        return f"No Wikipedia articles found for '{query}'."

    lines = [f"## Wikipedia Search: '{query}' ({lang})\n"]
    for i, r in enumerate(results, 1):
        lines.append(f"  {i}. **{r['title']}**")
        lines.append(f"     {r['snippet'][:200]}")
        lines.append(f"     Link: {r['url']}")
        lines.append("")

    return "\n".join(lines)


# ──────────────────────────────────────────────
# Wikipedia Summary
# ──────────────────────────────────────────────

@mcp.tool()
def get_wiki_summary(title: str, lang: str = "en") -> str:
    """Get a summary of a specific Wikipedia article.

    - title: Wikipedia article title (e.g. 'Neural network')
    - lang: Language code ('en', 'ko', etc.) Default: en
    """
    try:
        result = wikipedia.get_summary(title, lang=lang, sentences=5)
    except Exception as e:
        return f"[Error] Could not get summary: {e}"

    lines = [f"## {result['title']}\n"]
    if result.get("description"):
        lines.append(f"*{result['description']}*\n")
    lines.append(result["summary"])
    lines.append("")
    if result.get("url"):
        lines.append(f"Link: {result['url']}")

    # Try to find Korean version
    try:
        ko_title = wikipedia.get_links_for_lang(title, from_lang="en", to_lang="ko")
        if ko_title:
            lines.append(f"Korean: https://ko.wikipedia.org/wiki/{ko_title}")
    except Exception:
        pass

    return "\n".join(lines)


# ──────────────────────────────────────────────
# arXiv Search
# ──────────────────────────────────────────────

@mcp.tool()
def search_lectures(query: str, count: int = 5) -> str:
    """Search arXiv for academic papers related to a topic.

    - query: Search keywords (e.g. 'neural network backpropagation')
    - count: Number of results (default: 5)
    """
    try:
        papers = arxiv.search_papers(query, max_results=count)
    except Exception as e:
        return f"[Error] arXiv search failed: {e}"

    if not papers:
        return f"No papers found for '{query}'."

    lines = [f"## arXiv Papers: '{query}'\n"]
    for i, p in enumerate(papers, 1):
        authors = ", ".join(p["authors"][:3])
        if len(p["authors"]) > 3:
            authors += " et al."
        lines.append(f"  {i}. **{p['title']}**")
        lines.append(f"     Authors: {authors}")
        lines.append(f"     Date: {p['published'][:10]}")
        lines.append(f"     PDF: {p['pdf_url']}")
        abstract = (p.get("abstract") or "")[:150]
        if abstract:
            lines.append(f"     {abstract}...")
        lines.append("")

    return "\n".join(lines)


# ──────────────────────────────────────────────
# Translate (Wikipedia cross-language)
# ──────────────────────────────────────────────

@mcp.tool()
def translate_text(term: str, from_lang: str = "en", to_lang: str = "ko") -> str:
    """Find the equivalent Wikipedia article in another language.
    Useful for translating academic/technical terms between languages.

    - term: Term or article title to look up (e.g. 'Machine learning')
    - from_lang: Source language code (default: en)
    - to_lang: Target language code (default: ko)
    """
    # First get the source summary
    try:
        source = wikipedia.get_summary(term, lang=from_lang, sentences=2)
    except Exception:
        source = None

    # Find cross-language link
    try:
        translated_title = wikipedia.get_links_for_lang(term, from_lang=from_lang, to_lang=to_lang)
    except Exception as e:
        return f"[Error] Could not find translation: {e}"

    lines = [f"## Translation: {term} ({from_lang} -> {to_lang})\n"]

    if source:
        lines.append(f"**{from_lang}:** {source['title']}")
        lines.append(f"  {source['summary'][:200]}")
        lines.append(f"  Link: {source.get('url', '')}")
        lines.append("")

    if translated_title:
        lines.append(f"**{to_lang}:** {translated_title}")
        try:
            target = wikipedia.get_summary(translated_title, lang=to_lang, sentences=2)
            lines.append(f"  {target['summary'][:200]}")
            lines.append(f"  Link: {target.get('url', '')}")
        except Exception:
            lines.append(f"  Link: https://{to_lang}.wikipedia.org/wiki/{translated_title}")
        lines.append("")
    else:
        lines.append(f"No {to_lang} Wikipedia article found for '{term}'.")

    return "\n".join(lines)


# ──────────────────────────────────────────────
# Combined Study Note (killer feature)
# ──────────────────────────────────────────────

@mcp.tool()
def study_video(url: str, language: str = "") -> str:
    """All-in-one lecture study note: transcript + key concepts + related papers.
    This is the main tool -- generates a comprehensive study note from a YouTube video.

    - url: YouTube video URL or video ID
    - language: Language code for transcript (empty = auto-detect)
    """
    video_id = youtube.extract_video_id(url)
    if not video_id:
        video_id = url.strip()

    sections = []
    sections.append(f"# Lecture Study Note\n")
    sections.append(f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
    sections.append("---\n")

    # 1. Video Info
    sections.append("## 1. Video Info\n")
    try:
        info = youtube.get_video_info(video_id)
        sections.append(f"  Title: {info['title']}")
        sections.append(f"  Channel: {info['channel']}")
        sections.append(f"  URL: {info['url']}")
        video_title = info["title"]
    except Exception as e:
        sections.append(f"  [Error] Could not fetch video info: {e}")
        video_title = ""
    sections.append("")
    sections.append("---\n")

    # 2. Transcript
    sections.append("## 2. Transcript Summary\n")
    languages = [language] if language else None
    transcript_text = ""
    try:
        result = youtube.get_transcript(video_id, languages=languages)
        segments = result["segments"]
        lang = result["language"]
        is_gen = result["is_generated"]
        sections.append(f"  Language: {lang} ({'auto-generated' if is_gen else 'manual'})")
        sections.append(f"  Total segments: {len(segments)}")
        sections.append("")

        timed = youtube.format_transcript_timed(segments, interval=300)
        for group in timed:
            sections.append(f"  [{group['time_label']}] {group['text'][:500]}")
            sections.append("")

        transcript_text = youtube.format_transcript_text(segments)
    except Exception as e:
        sections.append(f"  [Error] Could not get transcript: {e}")
    sections.append("---\n")

    # 3. Key Concepts (Wikipedia)
    sections.append("## 3. Key Concepts (Wikipedia)\n")
    search_query = video_title if video_title else url
    try:
        wiki_results = wikipedia.search(search_query, lang="en", limit=5)
        if wiki_results:
            for i, r in enumerate(wiki_results[:5], 1):
                sections.append(f"  {i}. **{r['title']}**")
                # Try to get a summary
                try:
                    summary = wikipedia.get_summary(r["title"], lang="en", sentences=2)
                    sections.append(f"     {summary['summary'][:200]}")
                except Exception:
                    sections.append(f"     {r['snippet'][:200]}")
                sections.append(f"     Link: {r['url']}")
                sections.append("")
        else:
            sections.append("  No relevant Wikipedia articles found.\n")
    except Exception as e:
        sections.append(f"  [Skipped] Wikipedia error: {e}\n")
    sections.append("---\n")

    # 4. Related Papers (arXiv)
    sections.append("## 4. Related Papers (arXiv)\n")
    paper_query = video_title if video_title else url
    try:
        papers = arxiv.search_papers(paper_query, max_results=3)
        if papers:
            for i, p in enumerate(papers, 1):
                authors = ", ".join(p["authors"][:3])
                if len(p["authors"]) > 3:
                    authors += " et al."
                sections.append(f"  {i}. **{p['title']}**")
                sections.append(f"     {authors} ({p['published'][:10]})")
                sections.append(f"     PDF: {p['pdf_url']}")
                sections.append("")
        else:
            sections.append("  No related papers found.\n")
    except Exception as e:
        sections.append(f"  [Skipped] arXiv error: {e}\n")

    sections.append("---\n")
    sections.append("*Study note generated by lecture-assistant-mcp*")

    return "\n".join(sections)


# ──────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Lecture Assistant MCP Server")
    args = parser.parse_args()

    print("lecture-assistant-mcp: server starting", file=sys.stderr)
    mcp.run()


if __name__ == "__main__":
    main()
