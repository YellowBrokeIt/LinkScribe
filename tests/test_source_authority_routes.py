"""Only a recognized authority and its own public video route may canonicalize."""
import pytest
from sources import parse_source


@pytest.mark.parametrize('host,path', [
    ('youtube.com', '/watch?v=dQw4w9WgXcQ'),
    ('youtu.be', '/dQw4w9WgXcQ'),
    ('vimeo.com', '/19934655'),
    ('player.vimeo.com', '/video/19934655'),
    ('dailymotion.com', '/video/xbvubxi'),
    ('dai.ly', '/xbvubxi'),
])
@pytest.mark.parametrize('suffix', [':', '.:', '..', '...'])
def test_malformed_authority_not_rewritten(host, path, suffix):
    with pytest.raises(ValueError):
        parse_source('https://' + host + suffix + path)


@pytest.mark.parametrize('link', [
    'https://dai.ly/video/xbvubxi',
    'http://dai.ly/video/xbvubxi/',
    'dai.ly/video/xbvubxi?start=20',
])
def test_short_host_does_not_accept_direct_watch_route(link):
    with pytest.raises(ValueError):
        parse_source(link)


@pytest.mark.parametrize('host,path', [
    ('youtube.com', '/watch?v=dQw4w9WgXcQ'),
    ('youtu.be', '/dQw4w9WgXcQ'),
    ('vimeo.com', '/19934655'),
    ('player.vimeo.com', '/video/19934655'),
    ('dailymotion.com', '/video/xbvubxi'),
    ('dai.ly', '/xbvubxi'),
    ('www.dailymotion.com', '/video/xbvubxi_title'),
])
def test_single_dns_root_dot_preserves_existing_identity(host, path):
    original = parse_source('https://' + host + path)
    assert parse_source('https://' + host.upper() + '.' + path) == original
    assert parse_source(original.url) == original
