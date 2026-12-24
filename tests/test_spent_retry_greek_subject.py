"""Actual e39f683 long Greek failure; marker responses are synthetic."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
import enhancements as ai
from test_translation_reference_recovery import install

# Actual QA 47757218488, translation artifact 16033950319. All seven
# initial inference replies are retained verbatim; only the last reply is
# varied in the controlled recovery tests. Not fresh inference evidence.
REPLIES = [
    'At the meeting of the small lending library, Anna opened the red box on November 6. Inside there were 12 books that had been returned. The additional 21 books were pledges for future donations and had not yet been delivered. Stauros requested that they be recorded separately, so that the catalog does not list books that the library had not received.',
    "Anna was recording the names of the borrowers, while Stavros was checking the outer covers. The blue book with the torn corner belonged to Eleni. She had lent it to the library for a presentation, not as a gift. It had to be returned by Friday, even if the presentation was postponed. No one had permission to sell it or change the owner's name in the catalog.",
    'In the next step, they examined a transfer proof with an amount of €8.40, not €84.00. The difference was due to a decimal point misreading. Maria had already corrected the note, but not the old copy. Volunteers needed to check which document they were holding before requesting a refund. The correct amount referred to the box transfer and not the book purchase.',
    "A volunteer read from the draft text that 'Anna canceled the action.' Anna corrected it: she had not canceled the entire action, but only the Wednesday afternoon meeting. The Friday meeting would proceed as usual. She requested that the correction remain in the final text so that a brief summary would not create the false impression that the library had closed.",
    "A volunteer read from the draft text that 'Anna canceled the action.' Anna corrected it: she had not canceled the entire action, but only the afternoon meeting of [[LSDAY_A]]. The meeting of [[LSDAY_B]] would proceed as usual. She requested that the correction remain in the final text so that a brief summary would not create the false impression that the library had closed.",
    'Staurus also noticed that two units had the same title but different content. The first referred to returns, and the second to gifts. None should be deleted as a duplicate. If the text were translated into smaller parts, it would again compare the beginning, middle, and end, along with the names and amounts. The correct order of the paragraphs was essential for the corrections to make sense.',
    'At the end, they agreed that the entry [[LSREF_A]] would remain provisional until Elena approved it. If she did not respond by 18:45 on Monday, they would wait; they would not consider her silence as acceptance. The red box would stay next to the window, and the blue book would return to its owner on Friday. Anna would update the catalog only after the final check.',
]
MARKED = REPLIES[-1].replace('Elena', '[[LSNAME_A]]')


@pytest.mark.parametrize('reply,error', [
    (MARKED, None),
    (REPLIES[-1], 'protected personal-name markers'),
    (MARKED.replace('[[LSNAME_A]]', 'Eleni'), 'protected personal-name markers'),
    (MARKED + ' [[LSNAME_A]]', 'protected personal-name markers'),
    (MARKED.replace('[[LSNAME_A]]', 'x[[LSNAME_A]]'), 'protected personal-name markers'),
    (MARKED + ' Elena.', 'substituted a different Greek personal name'),
    (MARKED.replace('[[LSNAME_A]]', 'the [[LSNAME_A]]'), "personal-name article"),
    (MARKED.replace('[[LSREF_A]]', 'B-19'), 'protected reference markers'),
    (MARKED.replace('18:45', '18:54'), 'numeric value'),
])
def test_spent_retry_preserves_subject_and_reference(monkeypatch, reply, error):
    for key in ('LINKSCRIBE_TRANSLATION_MODEL', 'LINKSCRIBE_TRANSLATION_BACKEND',
                'LINKSCRIBE_OLLAMA_MODEL', 'LINKSCRIBE_OLLAMA_RETAIN_MODELS'):
        monkeypatch.delenv(key, raising=False)
    corpus = json.loads((Path(__file__).parent / 'fixtures/translation_quality_cases.json').read_text(encoding='utf-8'))
    source = next(c['segments'] for c in corpus['cases'] if c['id'] == 'long-el-en-library-meeting')
    original = deepcopy(source)
    calls = install(monkeypatch, [[value] for value in REPLIES[:-1] + [reply]])
    if error:
        with pytest.raises(ai.EnhancementError, match=error):
            ai.translate_segments(source, 'en', 'el')
    else:
        translated = ai.translate_segments(source, 'en', 'el')
        expected = REPLIES[:3] + [REPLIES[4].replace('[[LSDAY_A]]', 'Wednesday').replace('[[LSDAY_B]]', 'Thursday'), REPLIES[5], MARKED.replace('[[LSNAME_A]]', 'Eleni').replace('[[LSREF_A]]', 'B-19')]
        assert translated == [{**original[0], 'text': '\n\n'.join(expected).replace('Stauros', 'Stavros').replace('Staurus', 'Stavros')}]
    assert source == original and len(calls) == 7
    assert all('[[LSNAME_A]]' not in call['messages'][-1]['content'] for call in calls[:-1])
    last = calls[-1]
    payload = json.loads(last['messages'][-1]['content'].split('JSON input: ', 1)[1])
    assert payload == [{'id': 0, 'text': source[0]['text'].split('\n\n')[-1].replace('B-19', '[[LSREF_A]]').replace('η Ελένη', '[[LSNAME_A]]')}]
    assert last['response_schema'] == calls[0]['response_schema']
    assert len(ai._translation_json([payload[0]['text']]).encode('utf-8')) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES


@pytest.mark.parametrize('text', [
    'Η Ελένη έστειλε το κείμενο.',  # edge, not the observed internal subject
    'Το βιβλίο ανήκε στην Ελένη.',
    'Έγραψε το όνομα η Ελένη',  # right edge
    'Το έστειλε η Ελένηabc.',  # mixed-script suffix
    'Το έστειλε η Ελένη και η Ελένη το έλεγξε.',
    'Το έστειλε η Ελένη και η φίλη της Ελένη.',
    'Το έστειλε η Ελένη και έγραψε LSNAME_A.',
])
def test_ineligible_source_is_not_masked(text):
    assert ai._protect_spent_retry_greek_subject(text, [('eleni', 'elena')]) is None


def test_explicit_peer_elsewhere_disables_protection():
    paragraph = 'Το κείμενο θα εγκρίνει η Ελένη αύριο.'
    pairs = ai._unambiguous_greek_name_pairs('Στο σημείωμα αναφερόταν: Έλενα.\n\n' + paragraph)
    assert not pairs
    assert ai._protect_spent_retry_greek_subject(paragraph, pairs) is None
