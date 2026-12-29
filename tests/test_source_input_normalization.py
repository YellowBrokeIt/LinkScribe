"""Scheme-less public links and malformed persisted link values."""
import pytest
from sources import parse_source


@pytest.mark.parametrize('host,path', [
    ('youtube.com', '/watch?v=dQw4w9WgXcQ'),
    ('www.youtube.com', '/watch?v=dQw4w9WgXcQ'),
    ('m.youtube.com', '/shorts/dQw4w9WgXcQ'),
    ('music.youtube.com', '/watch?v=dQw4w9WgXcQ'),
    ('www.youtube-nocookie.com', '/embed/dQw4w9WgXcQ'),
    ('youtu.be', '/dQw4w9WgXcQ'),
    ('vimeo.com', '/19934655'),
    ('www.vimeo.com', '/19934655'),
    ('player.vimeo.com', '/video/19934655'),
    ('dailymotion.com', '/video/xbvubxi'),
    ('www.dailymotion.com', '/video/xbvubxi_title'),
    ('dai.ly', '/xbvubxi'),
])
def test_scheme_less_dns_root_dot_keeps_public_identity(host, path):
    expected = parse_source('https://' + host + path)
    assert parse_source(host.upper() + '.' + path) == expected
    assert parse_source(expected.url) == expected


@pytest.mark.parametrize('raw', [None, False, 42, 3.14, [], {}, b'https://youtu.be/dQw4w9WgXcQ'])
def test_non_text_source_is_a_readable_validation_error(raw):
    with pytest.raises(ValueError, match='valid video link'):
        parse_source(raw)


@pytest.mark.parametrize('raw', [
    'youtube.com../watch?v=dQw4w9WgXcQ',
    'youtube.com.:443/watch?v=dQw4w9WgXcQ',
    'youtube.com.@evil.example/watch?v=dQw4w9WgXcQ',
    'youtube.com.evil.example./watch?v=dQw4w9WgXcQ',
    'youtube.com./playlist?list=abc',
    'youtu.be./dQw4w9WgXcQ?v=abcdefghijk',
    'player.vimeo.com./video/19934655/privatehash',
    'dai.ly./video/xbvubxi',
    'dailymotion.com./embed/video/xbvubxi',
    'dailymotion.com./video/xbvubxi_%2Fprivate',
])
def test_scheme_less_root_dot_does_not_expand_restricted_routes(raw):
    with pytest.raises(ValueError):
        parse_source(raw)
