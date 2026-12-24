"""Historical direct watch URLs identify the same ordinary Dailymotion video."""
import pytest

from sources import parse_source


@pytest.mark.parametrize('link, video_id', [
    ('http://www.dailymotion.com/video/x5kesuj_office-christmas-party-review-jason-bateman-olivia-munn-t-j-miller_news', 'x5kesuj'),
    ('https://www.dailymotion.com/video/x2iuewm_steam-machine-models-pricing-listed-on-steam-store-ign-news_videogames', 'x2iuewm'),
    ('dailymotion.com/video/xbvubxi_example-title', 'xbvubxi'),
    ('https://dailymotion.com/video/xbvubxi_example_title/', 'xbvubxi'),
    ('https://www.dailymotion.com/video/xbvubxi_Example-123?start=20#t=20', 'xbvubxi'),
])
def test_legacy_direct_watch_identity(link, video_id):
    canonical = f'https://www.dailymotion.com/video/{video_id}'
    source = parse_source(link)
    assert (source.provider, source.video_id, source.url) == ('dailymotion', video_id, canonical)
    assert source == parse_source(canonical) == parse_source(f'https://dai.ly/{video_id}')


@pytest.mark.parametrize('link', [
    'https://dailymotion.com/video/xbvubxi_',
    'https://dailymotion.com/video/x1_title',
    'https://dailymotion.com/video/xbvubxi_%2Fprivate',
    'https://dailymotion.com/video/xbvubxi_title%3Fpassword',
    'https://dailymotion.com/video/xbvubxi_title/extra',
    'https://dailymotion.com/video/xbvubxi_title//',
    'https://dailymotion.com//video/xbvubxi_title',
    'https://dailymotion.com/video/xbvubxi_..',
    'https://dailymotion.com/video/xbvubxi_ title',
    'https://dailymotion.com/video/xbvubxi_title\\extra',
    'https://dailymotion.com/video/k123456_title',
    'https://dai.ly/xbvubxi_title',
    'https://dai.ly/video/xbvubxi_title',
    'https://dailymotion.com/embed/video/xbvubxi_title',
    'https://geo.dailymotion.com/player/x123.html?video=xbvubxi_title',
    'https://dailymotion.com/playlist/xbvubxi_title',
    'https://dailymotion.com.evil.example/video/xbvubxi_title',
    'https://user:password@dailymotion.com/video/xbvubxi_title',
    'https://dailymotion.com:443/video/xbvubxi_title',
])
def test_legacy_support_does_not_expand_other_routes(link):
    with pytest.raises(ValueError):
        parse_source(link)
