"""Isolated Greek window experiment: generate facts once, not twice."""
import unicodedata

import enhancements as ai


def schema():
    result = ai._summary_result_schema(include_chapter=True)
    del result['properties']['summary']
    result['required'].remove('summary')
    result['properties']['key_points']['maxItems'] = 3
    return result


def prompt(language):
    if language != 'el':
        raise ValueError('This screen is limited to the failed Greek case.')
    return ('Σύνοψη μόνο του αποσπάσματος. Στο key_points γράψε έως τρεις σύντομες '
            'πλήρεις προτάσεις, μία ανά ουσιώδες γεγονός, το σημαντικότερο πρώτο. '
            'Διατήρησε πρόσωπα, ποσότητες, αρνήσεις, διορθώσεις, όρους και εκκρεμότητες. '
            'Μην παρουσιάζεις προτάσεις ως αποφάσεις ούτε παραθέματα ως πραγματικά γεγονότα. '
            'Οι ετικέτες ομιλητών δεν είναι ταυτότητες. Μην επινοείς γεγονότα. '
            'Στο chapter_title γράψε σύντομο τίτλο. Μόνο JSON στα ελληνικά.')


def greek(text):
    return any(c.isalpha() and 'GREEK' in unicodedata.name(c, '') for c in text)


def validate(response, window, language):
    if language != 'el' or not isinstance(response, dict) or set(response) != {'key_points', 'chapter_title'}:
        raise ValueError('Invalid compact Greek window fields.')
    facts = response['key_points']
    title = response['chapter_title']
    if not isinstance(facts, list) or not 1 <= len(facts) <= 3:
        raise ValueError('Expected one to three complete facts.')
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120 or not greek(title):
        raise ValueError('Invalid Greek chapter title.')
    for fact in facts:
        if (not isinstance(fact, str) or not greek(fact)
                or not fact.strip().rstrip('»”\"’)]').endswith(('.', '!', '?', ';', ';'))):
            raise ValueError('Incomplete or non-Greek fact.')
        if fact.strip().casefold().rstrip('.') == title.strip().casefold().rstrip('.'):
            raise ValueError('Heading repeated as fact.')
    chapters = [{'start': window['start'], 'title': ai._summary_title(response, language)}]
    # Validate all facts, including those not chosen as the main key point.
    checked = ai._summary_result({'summary': ' '.join(facts), 'key_points': facts}, chapters)
    return ai._summary_result({'summary': checked['summary'], 'key_points': checked['key_points'][:1]}, chapters)


def main():
    import qa_window_summary as window
    window.schema = schema
    window.prompt = prompt
    window.validate = validate
    return window.main()


if __name__ == '__main__':
    raise SystemExit(main())
