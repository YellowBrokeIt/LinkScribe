"""Saved source highlights must not silently erase speech or misstate coverage."""
import pytest
import source_highlights as h


def record(source, ranges, notices):
    return {"kind": "source_highlights", "version": 1,
            "method": "deterministic_source_selection",
            "source_sha256": h._source_details(source)[0],
            "source_segment_count": len(source),
            "selected_segment_count": sum(b - a + 1 for a, b in ranges),
            "excerpts": [h._excerpt(source, a, b) for a, b in ranges],
            "warnings": [h.NOTICE, *notices]}


def segments(*texts):
    return [{"start": i * 2, "end": i * 2 + 1, "text": text}
            for i, text in enumerate(texts)]


@pytest.mark.parametrize("texts", [("The decision is final.", "Do not publish."),
                                   ("Η απόφαση είναι τελική.", "Δεν επιτρέπεται η δημοσίευση.")])
@pytest.mark.parametrize("ranges,notices", [([], []), ([], [h.EMPTY_NOTICE]),
    ([(0, 0)], [h.EMPTY_NOTICE]), ([(0, 0)], [h.SHORT_NOTICE]),
    ([(0, 0)], [h.NEAR_FULL_NOTICE])])
def test_contradictory_saved_notice(texts, ranges, notices):
    source = segments(*texts)
    with pytest.raises(h.SourceHighlightsError):
        h.validate_highlights(record(source, ranges, notices), source)


@pytest.mark.parametrize("texts,ranges,notices", [
    (("[Music]", "[Σιωπή]"), [], [h.EMPTY_NOTICE]),
    ((), [], [h.EMPTY_NOTICE]),
    (("[Music]", "[Σιωπή]"), [], []),  # legacy empty marker-only payload
    (("λόγος " * 10000,), [], [h.LIMIT_NOTICE]),
    (("Decision.", "Only with consent."), [(0, 1)], [h.SHORT_NOTICE]),
    (("Decision.", "Only with consent."), [(0, 1)], []),  # legacy full source
    (("Decision.", "Only with consent."), [(0, 0)], []),
    (("Decision.", "Only with consent."), [(0, 1)], [h.NEAR_FULL_NOTICE]),
    (("Decision. " * 1000,), [(0, 0)], [h.WHOLE_NOTICE]),
])
def test_compatible_saved_notices(texts, ranges, notices):
    source = segments(*texts)
    h.validate_highlights(record(source, ranges, notices), source)


@pytest.mark.parametrize("texts,ranges", [
    (("α" * 12289,), [(0, 0)]),
    (("a" * 12288, "β" * 6144), [(0, 1)]),  # newline exceeds limit
    (("a" * 15000, "b" * 10000), [(0, 0), (1, 1)]),
])
def test_oversized_saved_source_rejected_before_join(monkeypatch, texts, ranges):
    source = segments(*texts)
    value = record(source, ranges, [])
    original = h._excerpt
    calls = []
    def observed(source, first, last):
        calls.append((first, last))
        return original(source, first, last)
    monkeypatch.setattr(h, "_excerpt", observed)
    with pytest.raises(h.SourceHighlightsError):
        h.validate_highlights(value, source)
    assert calls == ([(0, 0)] if len(ranges) == 2 else [])


def test_exact_utf8_budget_with_newline():
    source = segments("α" * 6000, "b" * (h.MAX_EXCERPT_BYTES - 12001))
    value = record(source, [(0, 1)], [])
    assert len(value["excerpts"][0]["text"].encode("utf-8")) == h.MAX_EXCERPT_BYTES
    h.validate_highlights(value, source)
