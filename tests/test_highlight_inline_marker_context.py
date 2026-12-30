"""Leading caption cues must not hide a dependent spoken opening."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest
import source_highlights as h


@pytest.mark.parametrize('text', [
    '[Applause] But only with permission.',
    '(Θόρυβος) Άλλοι τρεις περιμένουν.',
    '[Music] [Noise] Let me correct that: the approval was withdrawn.',
    '[Music] Διορθώνω: δεν εγκρίθηκε.',
    '[Music] The other two need repair.',
    '  [Laughter] (Silence) However, that was not approved.',
])
def test_known_inline_marker_does_not_hide_dependency(text):
    assert h._depends_on_previous([{'text': text}], 0, 0)


@pytest.mark.parametrize('text', [
    '[Music] Ordinary independent topic.',
    '[unknown] But this is a literal label.',
    'Music was played but the decision was independent.',
    '[Music] [Unknown] But the decision was independent.',
    '[Music] The other issue is scheduling.',
    '[Music] (Noise)',
])
def test_independent_or_unknown_text_does_not_gain_dependency(text):
    assert not h._depends_on_previous([{'text': text}], 0, 0)


def test_split_opening_with_inline_marker_stays_dependent():
    source = [{'text': '[Music] Let me'}, {'text': '[Applause] correct that: the approval was withdrawn.'}]
    assert h._depends_on_previous(source, 0, 1)


@pytest.mark.parametrize('language,antecedent,dependent', [
    ('en', 'The draft budget was 900 euros.',
     '[Applause] But the approved budget is only 90 euros, not 900 euros, and must be withdrawn unless approved.'),
    ('el', 'Τρεις εθελοντές έχουν παραδώσει τα ποδήλατα.',
     '[Θόρυβος] Άλλοι τρεις δεν έχουν παραδώσει και πρέπει να πάρουν άδεια.'),
])
def test_bounded_selection_keeps_antecedent_and_literal_caption(language, antecedent, dependent):
    texts = ['Routine archive details. ' * 180, antecedent, dependent,
             'Routine office paperwork. ' * 180, 'Archive inventories. ' * 100]
    source = [dict(start=i * 5, end=i * 5 + 4, text=t) for i, t in enumerate(texts)]
    original = deepcopy(source)
    result = h.select_highlights(source, language)
    h.validate_highlights(result, source)
    assert any(e['segment_indices'] == [1, 2] and e['text'] == antecedent + '\n' + dependent
               and e['start'] == 5 and e['end'] == 14 for e in result['excerpts'])
    assert result == h.select_highlights(source, language)
    assert source == original


def test_retained_actual_dailymotion_record_source_fidelity():
    # Previously acquired recognition evidence, not a new provider/ASR run.
    root = Path(__file__).resolve().parents[1]
    path = root / 'docs/hosted-d62df26-complete-2026-11-28/live-sources/records/d125178dd4714f80b70aaf9962067928.json'
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == '389f77cdb7d9e6fce16a0866854f49c5dbd2acec4a76e369c53b2ec2b8b8acbc'
    source = json.loads(raw)['segments']
    original = deepcopy(source)
    result = h.select_highlights(source, 'en')
    h.validate_highlights(result, source)
    assert result['excerpts'] and source == original
    assert result == h.select_highlights(source, 'en')
