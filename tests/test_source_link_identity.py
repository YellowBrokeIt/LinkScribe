"""Canonical public link identity must not silently choose an ambiguous video."""
import pytest

from sources import parse_source


@pytest.mark.parametrize("query", [
    "v=dQw4w9WgXcQ&v=abcdefghijk",
    "v=&v=dQw4w9WgXcQ",
    "v=dQw4w9WgXcQ&v=",
    "v=dQw4w9WgXcQ&%76=abcdefghijk",
    "v=dQw4w9WgXcQ&v=dQw4w9WgXcQ",
])
def test_watch_rejects_multiple_video_parameters(query):
    with pytest.raises(ValueError):
        parse_source("https://www.youtube.com/watch?" + query)


@pytest.mark.parametrize("link", [
    "https://@youtube.com/watch?v=dQw4w9WgXcQ",
    "https://:@vimeo.com/19934655",
    "https://@dai.ly/xbvubxi",
])
def test_even_empty_userinfo_is_rejected(link):
    with pytest.raises(ValueError):
        parse_source(link)


@pytest.mark.parametrize("link", [
    "music.youtube.com/watch?v=dQw4w9WgXcQ",
    "www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
    "player.vimeo.com/video/19934655?autoplay=1",
    "YOUTU.BE/dQw4w9WgXcQ",
])
def test_scheme_less_existing_hosts_match_https_identity(link):
    source = parse_source(link)
    assert source == parse_source("https://" + link)
    assert parse_source(source.url) == source


@pytest.mark.parametrize("link, canonical", [
    ("https://youtube.com/watch?t=42&v=dQw4w9WgXcQ&list=abc", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
    ("https://youtu.be/dQw4w9WgXcQ?si=abc", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
    ("https://player.vimeo.com/video/19934655?h=not-forwarded", "https://player.vimeo.com/video/19934655"),
    ("https://vimeo.com/19934655", "https://vimeo.com/19934655"),
    ("https://dai.ly/xbvubxi", "https://www.dailymotion.com/video/xbvubxi"),
])
def test_unambiguous_links_keep_existing_route(link, canonical):
    assert parse_source(link).url == canonical


@pytest.mark.parametrize("link", [
    "player.vimeo.com.evil.example/video/19934655",
    "player.vimeo.com/video/19934655/privatehash",
    "https://user:password@youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtube.com:443/watch?v=dQw4w9WgXcQ",
    "https://youtube.com/playlist?list=abc",
    "https://youtube.com/watch?v=",
    "https://youtube.com/watch?x=dQw4w9WgXcQ",
])
def test_disallowed_links_stay_rejected(link):
    with pytest.raises(ValueError):
        parse_source(link)
