"""Sentence-first experimental MADLAD routing; no production backend change."""
from marian_translation import _sentence_units


def sentence_pieces(tokenizer, text, source, target, bounded_pieces):
    """Keep every source character, then apply the existing native token bound.

    Use the source language, not the target language, for punctuation. Retain
    the production-tested title/initial/decimal handling. The caller still
    validates EOS, full translation, metadata and financial amounts.
    """
    if source not in ('en', 'el') or target not in ('en', 'el'):
        raise ValueError('Sentence routing requires English or Greek.')
    for sentence in _sentence_units(text, source):
        yield from bounded_pieces(tokenizer, sentence, target)


def translate_sentence_fragments(tokenizer, text, source, target, bounded_pieces,
                                 translate, append_part):
    """Keep whitespace outside the native request and reuse the output cap."""
    translated = []
    length = 0
    for part in sentence_pieces(tokenizer, text, source, target, bounded_pieces):
        core = part.strip()
        if core:
            before = part[:len(part) - len(part.lstrip())]
            after = part[len(part.rstrip()):]
            part = before + translate(core, target) + after
        length = append_part(translated, length, part)
    return ''.join(translated)
