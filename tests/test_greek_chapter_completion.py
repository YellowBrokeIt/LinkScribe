"""Source-bound chapter ending repair; not a new inference result."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import pytest

TITLE = 'Προσδιορισμός ψηφιακού φωτογραφικού αρχείου αθλητικού συλλόγ'
COMPLETE = TITLE + 'ου'


def test_observed_cap_cut_is_completed_only_from_its_source_chunk():
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    source = next(c['segments'] for c in corpus['cases'] if c['id'] == 'summary-long-el-photo-archive')
    before = deepcopy(source)
    chunk = e._summary_source_chunks(source, source_language='el')[0]
    assert len(TITLE) == e.MAX_COMPACT_SUMMARY_TITLE_CHARS == 60
    assert 'αθλητικού συλλόγου' in chunk[0]['text']
    assert e._complete_compact_chapter_title(TITLE, chunk) == COMPLETE
    assert source == before
    assert len(COMPLETE) <= 120


@pytest.mark.parametrize('texts', [
    ['αθλητικού συλλόγ'],  # already a whole token
    ['αθλητικού συλλόγου και αθλητικού συλλόγων'],  # ambiguous
    ['αθλητικού συλλόγου και αθλητικού συλλόγ'],  # exact token also exists
    ['συλλόγου'],  # no adjacent anchor
    ['αθλητικού', 'συλλόγου'],  # never cross turns
    ['αθλητικού\nσυλλόγου'],  # never cross lines
    ['αναθλητικού συλλόγου'],  # anchor not a whole word
    ['αθλητικού συλλόγου2'],  # not a whole Greek token
    ['αθλητικού συλλόγου' + 'α' * 100],  # saved-title limit
    ['αθλητικού συλλόγου\u0301'],  # decomposed suffix not silently discarded
])
def test_unbound_or_ambiguous_endings_do_not_change(texts):
    assert e._complete_compact_chapter_title(TITLE, [{'text': t} for t in texts]) == TITLE


def test_only_cap_saturation_is_eligible():
    for title in [TITLE[1:], TITLE + 'ο', 'Προσωπικές άδειες και στοιχεία επικοινωας']:
        assert e._complete_compact_chapter_title(title, [{'text': 'αθλητικού συλλόγου'}]) == title


def test_repeated_same_literal_completion_is_not_ambiguous():
    assert e._complete_compact_chapter_title(TITLE, [{'text': 'αθλητικού συλλόγου.'}] * 2) == COMPLETE
