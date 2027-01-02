"""Canonical, strictly allowlisted link providers for LinkScribe.

Never feed arbitrary user-provided addresses to yt-dlp. We reconstruct recognized
public video URLs and pass only those to the extractor. This does not authorize
retrieving otherwise restricted content or bypassing a site's terms.
"""
from __future__ import annotations
from dataclasses import dataclass
import re
import unicodedata
from urllib.parse import parse_qs, urlsplit

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
VIMEO_ID_RE = re.compile(r"^[0-9]{1,18}$")
DAILYMOTION_ID_RE = re.compile(r"^[a-zA-Z0-9]{4,30}$")


@dataclass(frozen=True)
class Source:
    provider: str
    video_id: str
    url: str


def parse_source(raw: str) -> Source:
    if not isinstance(raw, str):
        raise ValueError("Enter one valid video link (2048 characters or fewer).")
    raw = raw.strip()
    # A query or fragment may be discarded during canonicalization. Reject
    # embedded whitespace and invisible control/format characters before
    # parsing so pasted content cannot be silently ignored. Percent-encoded
    # characters in discarded metadata remain valid.
    if not raw or len(raw) > 2048 or any(
            c.isspace() or unicodedata.category(c) in {"Cc", "Cf", "Cs"} for c in raw):
        raise ValueError("Enter one valid video link (2048 characters or fewer).")
    # Apply the same single DNS root-dot rule to explicitly allowed
    # scheme-less hosts as to links that already include a scheme.
    authority = raw.partition("/")[0]
    if authority.isascii() and authority.lower().removesuffix(".") in {
        "youtu.be", "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
        "www.youtube-nocookie.com", "vimeo.com", "www.vimeo.com", "player.vimeo.com",
        "dailymotion.com", "www.dailymotion.com", "dai.ly",
    }:
        raw = "https://" + raw
    try:
        url = urlsplit(raw)
        # url.hostname already lowercases Unicode (e.g. Kelvin sign to k).
        # Check the original authority before accepting an ASCII allowlist entry.
        if (url.scheme not in {"https", "http"} or not url.netloc.isascii()
                or not url.hostname
                or url.username is not None or url.password is not None
                or url.port is not None or url.netloc.endswith(":")
                or url.fragment and len(url.fragment) > 1024):
            raise ValueError
        host = url.hostname.lower().removesuffix(".")
    except (ValueError, TypeError):
        raise ValueError("Use a valid YouTube, Vimeo, or Dailymotion video link.") from None
    # Remove only the URL path delimiter and one optional trailing slash.
    # strip("/") would collapse malformed repeated slashes into a valid ID.
    path = url.path[1:] if url.path.startswith("/") else url.path
    if path.endswith("/"):
        path = path[:-1]
    parts = path.split("/") if path else []
    if host == "youtu.be":
        video_id = path if len(parts) == 1 else ""
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
        if path == "watch":
            # Never silently select one video from an ambiguous watch URL.
            values = parse_qs(url.query, keep_blank_values=True).get("v", [])
            if len(values) > 1:
                raise ValueError("Use a YouTube watch link with exactly one video ID.")
            video_id = values[0] if values else ""
        elif len(parts) == 2 and parts[0] in {"shorts", "live", "embed"}:
            video_id = parts[1]
        else:
            video_id = ""
    elif host == "www.youtube-nocookie.com" and len(parts) == 2 and parts[0] == "embed":
        video_id = parts[1]
    else:
        video_id = ""
    if VIDEO_ID_RE.fullmatch(video_id):
        # Path-based links may also carry an explicit v parameter. Do not
        # discard a conflicting, blank or repeated ID during canonicalization.
        values = parse_qs(url.query, keep_blank_values=True).get("v", [])
        if values and values != [video_id]:
            raise ValueError("Use a YouTube link with one unambiguous video ID.")
        return Source("youtube", video_id, f"https://www.youtube.com/watch?v={video_id}")
    if host in {"vimeo.com", "www.vimeo.com", "player.vimeo.com"}:
        if host == "player.vimeo.com":
            video_id = parts[1] if len(parts) == 2 and parts[0] == "video" else ""
        else:
            video_id = parts[0] if len(parts) == 1 else ""
        if VIMEO_ID_RE.fullmatch(video_id):
            # An explicitly supplied public player link has its own extractor
            # route. Rewriting it to the regular page can introduce a login
            # requirement even when that public player is accessible. Preserve
            # only the allowlisted host/path; queries and privacy hashes are
            # never forwarded, and regular pages do not gain a player fallback.
            canonical_url = (f"https://player.vimeo.com/video/{video_id}"
                             if host == "player.vimeo.com"
                             else f"https://vimeo.com/{video_id}")
            return Source("vimeo", video_id, canonical_url)
    if host in {"dailymotion.com", "www.dailymotion.com", "dai.ly"}:
        if host == "dai.ly":
            video_id = parts[0] if len(parts) == 1 else ""
        else:
            video_id = parts[1] if len(parts) == 2 and parts[0] == "video" else ""
        # Historical direct watch URLs append a descriptive ASCII title slug
        # after an x-prefixed video ID. Only that existing watch route gains
        # the alias; never reinterpret an embed, private ID or arbitrary path.
        if host in {"dailymotion.com", "www.dailymotion.com"}:
            legacy = re.fullmatch(r"(x[A-Za-z0-9]{3,29})_[A-Za-z0-9][A-Za-z0-9_-]*", video_id)
            if legacy:
                video_id = legacy.group(1)
        if DAILYMOTION_ID_RE.fullmatch(video_id):
            return Source("dailymotion", video_id, f"https://www.dailymotion.com/video/{video_id}")
    raise ValueError("Only individual YouTube, Vimeo and Dailymotion video links are supported. Playlists, private links and arbitrary URLs are not accepted.")
