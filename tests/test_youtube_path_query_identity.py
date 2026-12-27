"""Path-addressed YouTube links must not discard a conflicting video ID."""
import pytest
from sources import parse_source


VIDEO = "dQw4w9WgXcQ"
ROUTES = [
    "https://youtu.be/" + VIDEO,
    "https://www.youtube.com/shorts/" + VIDEO,
    "https://m.youtube.com/live/" + VIDEO,
    "https://youtube.com/embed/" + VIDEO,
    "https://www.youtube-nocookie.com/embed/" + VIDEO,
]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("query", [
    "v=abcdefghijk", "%76=abcdefghijk", "v=", "v",
    "v=" + VIDEO + "&v=abcdefghijk", "v=" + VIDEO + "&v=" + VIDEO,
])
def test_conflicting_or_repeated_query_video_rejected(route, query):
    with pytest.raises(ValueError):
        parse_source(route + "?" + query)


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("query", ["", "si=abc&t=42", "v=" + VIDEO, "%76=" + VIDEO + "&t=42"])
def test_unambiguous_path_routes_preserved(route, query):
    source = parse_source(route + ("?" + query if query else ""))
    assert source.provider == "youtube"
    assert source.video_id == VIDEO
    assert source == parse_source(source.url)


@pytest.mark.parametrize("route", ["https://vimeo.com/19934655", "https://dai.ly/xbvubxi"])
def test_other_provider_query_handling_unchanged(route):
    assert parse_source(route + "?v=abcdefghijk") == parse_source(route)
