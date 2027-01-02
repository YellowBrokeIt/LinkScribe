"""Canonicalization accepts only explicit ASCII provider authorities."""
import pytest
from sources import parse_source

VIDEO = 'dQw4w9WgXcQ'


@pytest.mark.parametrize('prefix', ['https://', 'http://', ''])
@pytest.mark.parametrize('suffix', ['', '.'])
def test_unicode_case_alias_is_not_an_explicit_provider(prefix, suffix):
    with pytest.raises(ValueError):
        parse_source(prefix + 'www.youtube-nocooKie.com' + suffix + '/embed/' + VIDEO)


@pytest.mark.parametrize('prefix', ['https://', 'http://', ''])
@pytest.mark.parametrize('suffix', ['', '.'])
def test_ascii_case_and_root_dot_remain_supported(prefix, suffix):
    source = parse_source(prefix + 'WWW.YOUTUBE-NOCOOKIE.COM' + suffix + '/embed/' + VIDEO)
    assert (source.provider, source.video_id, source.url) == (
        'youtube', VIDEO, 'https://www.youtube.com/watch?v=' + VIDEO)


@pytest.mark.parametrize('raw', [
    'https://youtu.be/' + VIDEO + '?label=Ελληνικά',
    'https://youtube.com/watch?v=' + VIDEO + '&label=K',
    'https://www.youtube-nocookie.com/embed/' + VIDEO + '#Ελληνικά',
])
def test_non_ascii_discarded_metadata_does_not_change_source(raw):
    assert parse_source(raw).video_id == VIDEO
