"""Repeated path delimiters must not be normalized into public video IDs."""
import pytest

from sources import parse_source


@pytest.mark.parametrize("link", [
    "https://youtu.be//dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ//",
    "https://youtube.com//watch?v=dQw4w9WgXcQ",
    "https://youtube.com/watch//?v=dQw4w9WgXcQ",
    "https://vimeo.com///19934655",
    "https://vimeo.com/19934655//",
    "https://player.vimeo.com//video/19934655",
    "https://www.dailymotion.com//video/xbvubxi",
    "https://dai.ly//xbvubxi",
])
def test_repeated_path_slashes_are_rejected(link):
    with pytest.raises(ValueError):
        parse_source(link)


@pytest.mark.parametrize("link", [
    "https://youtu.be/dQw4w9WgXcQ/",
    "https://youtube.com/watch/?v=dQw4w9WgXcQ",
    "https://vimeo.com/19934655/",
    "https://player.vimeo.com/video/19934655/",
    "https://www.dailymotion.com/video/xbvubxi/",
])
def test_single_trailing_slash_remains_supported(link):
    assert parse_source(link).video_id
