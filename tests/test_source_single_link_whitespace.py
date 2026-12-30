"""A pasted single-link field must not silently discard a second link or prose."""
import pytest
from sources import parse_source


@pytest.mark.parametrize('link', [
    'https://youtu.be/dQw4w9WgXcQ?si=shared https://youtu.be/abcdefghijk',
    'https://youtube.com/watch?v=dQw4w9WgXcQ&si=shared https://vimeo.com/19934655',
    'https://youtube.com/shorts/dQw4w9WgXcQ#t=20 https://youtu.be/abcdefghijk',
    'https://vimeo.com/19934655?autoplay=1 https://vimeo.com/12345678',
    'https://player.vimeo.com/video/19934655#t=30 Check this too',
    'https://www.dailymotion.com/video/xbvubxi?start=20 another link',
    'dai.ly/xbvubxi?start=20\u00a0https://dai.ly/xabcdef',
    'https://youtu.be/dQw4w9WgXcQ?si=shared\u202fhttps://youtu.be/abcdefghijk',
    'https://youtu.be/dQw4w9WgXcQ?si=shared\nhttps://youtu.be/abcdefghijk',
    'https://vimeo.com/19934655?autoplay=1\tother',
])
def test_rejects_embedded_whitespace_in_discarded_components(link):
    with pytest.raises(ValueError, match='one valid video link'):
        parse_source(link)


@pytest.mark.parametrize('link, canonical', [
    ('  https://youtu.be/dQw4w9WgXcQ?si=abc  \n', 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'),
    ('https://youtube.com/watch?v=dQw4w9WgXcQ&label=a%20b', 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'),
    ('https://youtu.be/dQw4w9WgXcQ?label=a+b', 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'),
    ('https://player.vimeo.com/video/19934655#label=a%20b', 'https://player.vimeo.com/video/19934655'),
    ('dai.ly/xbvubxi?label=a%20b', 'https://www.dailymotion.com/video/xbvubxi'),
])
def test_retains_single_link_identity(link, canonical):
    assert parse_source(link).url == canonical
