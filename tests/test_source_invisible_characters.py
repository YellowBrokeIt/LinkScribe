"""Reject invisible literal content before dropping URL queries/fragments."""
import pytest
from sources import parse_source


@pytest.mark.parametrize('url', [
    'https://www.youtube.com/watch?v=dQw4w9WgXcQ&si=',
    'https://youtu.be/dQw4w9WgXcQ#',
    'https://player.vimeo.com/video/19934655?share=',
    'https://www.dailymotion.com/video/xbvubxi#',
])
@pytest.mark.parametrize('hidden', ['\x7f', '\x80', '\u200b', '\u202e', '\u2066', '\ufeff', '\ud800'])
def test_literal_invisible_content_is_not_silently_discarded(url, hidden):
    with pytest.raises(ValueError, match='valid video link'):
        parse_source(url + hidden + 'x')


@pytest.mark.parametrize('url', [
    'https://www.youtube.com/watch?v=dQw4w9WgXcQ&si=',
    'https://youtu.be/dQw4w9WgXcQ#',
    'https://player.vimeo.com/video/19934655?share=',
    'https://www.dailymotion.com/video/xbvubxi#',
])
@pytest.mark.parametrize('suffix', ['%E2%80%8B', '%7F', '%20', 'Ελληνικά', 'normal'])
def test_encoded_or_visible_query_fragment_and_outer_space_still_work(url, suffix):
    assert parse_source(' \n' + url + suffix + '\t ') == parse_source(url)
    assert parse_source(parse_source(url).url) == parse_source(url)
