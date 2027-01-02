"""Conservative named-weekday substitution checks for English/Greek.

This is not a date parser or semantic validator. Only an explicit temporal
weekday replaced by a different explicit weekday, a reversed single explicit
directed range, or swapped explicit endpoint clocks is actionable. Ambiguous
Greek ordinals and personal names are deliberately not inferred from spelling.
"""
from __future__ import annotations

import re
import unicodedata

_EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_EL = ("Δευτέρα", "Τρίτη", "Τετάρτη", "Πέμπτη", "Παρασκευή", "Σάββατο", "Κυριακή")


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text).casefold()
                   if not unicodedata.combining(c))


_FORMS = {
    "en": {word: i for i, day in enumerate(_EN) for word in (day.lower(), day.lower() + "s")},
    "el": {word: i for i, forms in enumerate((
        "δευτερα δευτερας δευτερες δευτερων",
        "τριτη τριτης τριτες τριτων",
        "τεταρτη τεταρτης τεταρτες τεταρτων",
        "πεμπτη πεμπτης πεμπτες πεμπτων",
        "παρασκευη παρασκευης παρασκευες παρασκευων",
        "σαββατο σαββατου σαββατα σαββατων",
        "κυριακη κυριακης κυριακες κυριακων",
    )) for word in map(_fold, forms.split())},
}
_WORD = re.compile(r"[^\W\d_]+")
_EN_BEFORE = re.compile(r"\b(?:on|by|until|till|before|after|from|through|since|next|last|this|every|each)\s+(?:the\s+)?$")
# Require an adjacent explicit range, not a bare "to" before a possible name.
_EN_RANGE_END = re.compile(r"\bfrom\s+(?:the\s+)?(?:" + "|".join(day.lower() for day in _EN)
                           + r")\s+to\s+(?:the\s+)?$")
# Admit both endpoints only when the complete adjacent between/and pair exists.
_EN_BETWEEN_RANGE = re.compile(
    r"\bbetween\s+(?:the\s+)?(" + "|".join(_EN)
    + r")\s+and\s+(?:the\s+)?(" + "|".join(_EN)
    + r")\b(?!['’]\w)", re.IGNORECASE,
)
_EN_AFTER = re.compile(r"^\s+(?:morning|afternoon|evening|night|meeting|appointment|session|deadline|schedule)\b")
_EL_STRONG_BEFORE = re.compile(r"\b(?:μεχρι|εωσ|ωσ|πριν|μετα|απο|για|καθε)\s+(?:(?:την?|το|τισ|τα)\s+)?$|\b(?:την?|το)\s+(?:επομενη|προηγουμενη|περασμενη|επομενο|περασμενο)\s+$")
_EL_CALENDAR_BEFORE = re.compile(r"\bκαθε\s+$|\b(?:την?|το)\s+(?:επομενη|προηγουμενη|περασμενη|επομενο|περασμενο)\s+$")
_EL_GENITIVE_BEFORE = re.compile(r"(?:\b(?:συναντηση|συναντησησ|συνεδρια|ραντεβου|ημερομηνια|προθεσμια|πρωι|απογευμα|βραδυ|ωρα)\s+|\d{1,2}:\d{2}\s+)(?:τησ|του)\s+$")
# A first weekday in an explicit from/until pair is temporal even when
# the following preposition is not an ordinary weekday ending.
_EL_RANGE_START = re.compile(r"\bαπο\s+(?:(?:την?|το)\s+)?$")
_EL_RANGE_NEXT = re.compile(
    r"^\s+(?:μεχρι|εωσ|ωσ)\s+(?:(?:τη|την|το)\s+)?"
    r"(?:δευτερα|τριτη|τεταρτη|πεμπτη|σαββατο)\b"
    r"(?=\s*[,.;!?·…:]|\s*$|\s+(?:και|η|αλλα|ενω|στισ|στη|στην)\b)"
)
_EL_ARTICLE = re.compile(r"\b(?:την?|το|τισ|τα)\s+$")
_EL_AFTER = re.compile(r"^(?:\s*[,.;!?·…:]|\s*$|\s+(?:και|η|αλλα|ενω|πριν|μετα|στισ|στη|στην|το\s+πρωι|το\s+απογευμα|το\s+βραδυ)\b)")
# A lowercase ordinal followed by a noun (e.g. "την τρίτη εβδομάδα")
# is not a weekday. Require a date-like ending even after a preposition.
_EL_ORDINAL_NOUN = re.compile(r"^\s+[^\W\d_]+")


def _inventory(text: str, language: str) -> tuple[set[int], set[int]]:
    """Return (high-confidence temporal names, all lexical possibilities)."""
    explicit, possible = set(), set()
    text = unicodedata.normalize("NFC", text)
    forms = _FORMS[language]
    if language == "en":
        for pair in _EN_BETWEEN_RANGE.finditer(text):
            first, second = (forms.get(_fold(word)) for word in pair.groups())
            if first is not None and second is not None:
                explicit.update((first, second))
    for match in _WORD.finditer(text):
        word = match.group()
        day = forms.get(_fold(word))
        if day is None:
            continue
        possible.add(day)
        before = _fold(text[max(0, match.start() - 96):match.start()])
        after = _fold(text[match.end():match.end() + 96])
        if language == "en":
            if (_EN_BEFORE.search(before) or _EN_AFTER.match(after)
                    or _EN_RANGE_END.search(before)):
                explicit.add(day)
            continue
        if _EL_GENITIVE_BEFORE.search(before):
            # "meeting of Thursday" is strong temporal context; require
            # genitive weekday spelling, not a bare personal name.
            if day not in (4, 6) and _fold(word).endswith(("σ", "ου")):
                explicit.add(day)
            continue
        ending = (bool(_EL_AFTER.match(after)) or not _EL_ORDINAL_NOUN.match(after)
                  or bool(_EL_RANGE_START.search(before) and _EL_RANGE_NEXT.match(after)))
        if _EL_CALENDAR_BEFORE.search(before) and ending and word[0].isupper():
            explicit.add(day)
        elif _EL_STRONG_BEFORE.search(before) and ending:
            # Skip possible personal names and ordinals in weaker contexts.
            if day not in (4, 6) and word[0].isupper():
                explicit.add(day)
        elif day not in (4, 6) and word[0].isupper() and _EL_ARTICLE.search(before) and ending:
            explicit.add(day)
    # A fully recognized directed range establishes both temporal endpoints,
    # even when an intervening clock prevents the adjacent connector match.
    directed = _directed_range(text, language)
    if directed is not None:
        explicit.update(directed)
    return explicit, possible


def _directed_range(text: str, language: str) -> tuple[int, int] | None:
    """Recognize one complete directed from/to range, never an unordered between pair.

    Decline multiple weekday mentions, ambiguous Greek names/ordinals and
    possessive or otherwise qualified endpoints rather than guessing which
    range corresponds to which in the translation.
    """
    text = unicodedata.normalize("NFC", text)
    forms = _FORMS[language]
    mentions = []
    for match in _WORD.finditer(text):
        day = forms.get(_fold(match.group()))
        if day is not None:
            mentions.append((match, day))
            if len(mentions) > 2:
                return None
    if len(mentions) != 2:
        return None
    (first, start), (second, end) = mentions
    suffix = text[second.end():]
    # A narrowly admitted endpoint clock time does not obscure range direction.
    # Do not infer a clock from arbitrary numbers followed by nouns.
    clock = (r"\s+at\s+(?:(?:0?[1-9]|1[0-2])(?::[0-5]\d)?\s*[ap]\.?m\.?"
             r"|(?:[01]?\d|2[0-3])(?::[0-5]\d)?)" if language == "en" else
             r"\s+στισ\s+(?:[01]?\d|2[0-3])(?::[0-5]\d)?")
    # The same clock can terminate a sentence or a punctuated clause inside
    # a longer segment. Require whitespace and a following word after the
    # separator so a decimal, malformed minute or numeric list is not a clock.
    clock_end = (r"(?:\s*[.!?;…]?\s*$|\s*[,.;!?·…]+\s+(?=[^\W\d_]))")
    if start == end or not (re.match(r"^\s*(?:[,.;!?·…:]|$)", suffix)
                            or re.match(clock + clock_end, _fold(suffix))):
        return None
    before = _fold(text[max(0, first.start() - 96):first.start()])
    between = _fold(text[first.end():second.start()])
    if language == "en":
        if (not re.search(r"\bfrom\s+(?:the\s+)?$", before)
                or not re.fullmatch(r"(?:" + clock + r")?\s+(?:to|through|until|till)\s+(?:the\s+)?", between)
                or any(_fold(m.group()) != _fold(_EN[d]) for m, d in mentions)):
            return None
    else:
        if (not _EL_RANGE_START.search(before)
                or not re.fullmatch(r"(?:" + clock + r")?\s+(?:μεχρι|εωσ|ωσ)\s+(?:(?:τη|την|το)\s+)?", between)
                or any(d in (4, 6) or not m.group()[0].isupper()
                       or _fold(m.group()) != _fold(_EL[d]) for m, d in mentions)):
            return None
    return start, end


def _range_reversed(original: str, translated: str, source: str, target: str) -> bool:
    original_range = _directed_range(original, source)
    return original_range is not None and _directed_range(translated, target) == original_range[::-1]


def _directed_clock_pair(text: str, language: str):
    """Admit distinct explicit H:MM or HH:MM clocks in an already valid range.

    This is a lexical binding check, not a time-zone or meridiem converter.
    Ambiguous, qualified, missing or different-format times are left to the
    existing numeric and weekday checks.
    """
    days = _directed_range(text, language)
    if days is None:
        return None
    text = unicodedata.normalize("NFC", text)
    first, second = [m for m in _WORD.finditer(text) if _fold(m.group()) in _FORMS[language]]
    prefix = r"\s+at\s+" if language == "en" else r"\s+στισ\s+"
    clock = prefix + r"([01]?[0-9]|2[0-3]):([0-5][0-9])"
    start = re.match(clock + r"\s+(?=" + (r"to|through|until|till" if language == "en" else
                     r"μεχρι|εωσ|ωσ") + r"\b)", _fold(text[first.end():second.start()]))
    end = re.match(clock + r"(?:\s*[.!?;…]?\s*$|\s*[,.;!?·…]+\s+(?=[^\W\d_]))",
                   _fold(text[second.end():]))
    if start is None or end is None:
        return None
    # Leading zeroes are presentation, not a change of endpoint time.
    clocks = tuple(tuple(map(int, match.groups())) for match in (start, end))
    if clocks[0] == clocks[1]:
        return None
    return days, clocks


def _range_clocks_swapped(original: str, translated: str, source: str, target: str) -> bool:
    pair = _directed_clock_pair(original, source)
    return pair is not None and _directed_clock_pair(translated, target) == (pair[0], pair[1][::-1])


def weekday_guidance(texts: list[str], source: str | None, target: str) -> str:
    if {source, target} != {"en", "el"}:
        return ""
    days = set().union(*(_inventory(text, source)[0] for text in texts))
    if not days:
        return ""
    mapping = ", ".join(f"{_EN[i]} = {_EL[i]}" for i in sorted(days))
    hint = (f"Preserve explicitly named weekdays ({mapping}), including in corrected or "
            "tentative schedules. Never substitute a different weekday. ")
    if any(_directed_clock_pair(text, source) is not None for text in texts):
        hint += "Keep each explicit endpoint clock time with its original weekday. "
    return hint


def weekday_substituted(original: str, translated: str, source: str | None, target: str) -> bool:
    if {source, target} != {"en", "el"}:
        return False
    source_explicit, source_possible = _inventory(original, source)
    target_explicit, target_possible = _inventory(translated, target)
    # Require evidence of both a missing explicit source day and a genuinely
    # new explicit target day. Relative paraphrases, ambiguous names, and
    # repeated same-day mentions are not rejected by this narrow guard.
    return (bool(source_explicit - target_possible and target_explicit - source_possible)
            or _range_reversed(original, translated, source, target)
            or _range_clocks_swapped(original, translated, source, target))


def weekday_recovery_preserved(original: str, translated: str, source: str, target: str) -> bool:
    """After an observed substitution, require the original named days back."""
    return (not (_inventory(original, source)[0] - _inventory(translated, target)[1])
            and not _range_reversed(original, translated, source, target)
            and not _range_clocks_swapped(original, translated, source, target))


_DAY_MARKER = re.compile(r"\[\[LSDAY_[A-Z]\]\]")
_EL_GENITIVE_END = re.compile(r"^(?:\s*[,.;!?·…:]|\s*$|\s+(?:θα|ηταν|εγινε|γινεται|και|αλλα)\b)")


def protect_genitive_weekdays(cores, whole_segments, source, target):
    """Protect unambiguous Greek genitive weekday occurrences on one retry.

    Decline mixed or uncertain lexical forms, fragment boundaries and marker
    collisions. English restoration needs no Greek grammatical inflection.
    Caller enforces the existing serialized input budget.
    """
    if (source, target) != ("el", "en") or len(cores) != len(whole_segments):
        return None
    if any("lsday" in text.casefold() or "[[" in text or "]]" in text
           or unicodedata.normalize("NFC", text) != text for text in cores):
        return None
    protected, ledger = [], []
    count = 0
    for text, whole in zip(cores, whole_segments):
        parts, entries, end = [], [], 0
        for match in _WORD.finditer(text):
            word = _fold(match.group())
            day = _FORMS["el"].get(word)
            if day is None:
                continue
            before = _fold(text[max(0, match.start() - 96):match.start()])
            after = _fold(text[match.end():match.end() + 96])
            near_fragment_edge = not whole and (match.start() < 16 or len(text) - match.end() < 8)
            if (near_fragment_edge or count >= 26 or day in (4, 6) or not match.group()[0].isupper()
                    or not word.endswith(("σ", "ου")) or not _EL_GENITIVE_BEFORE.search(before)
                    or not _EL_GENITIVE_END.match(after)):
                return None
            marker = "[[LSDAY_" + chr(ord("A") + count) + "]]"
            count += 1
            parts.extend((text[end:match.start()], marker))
            entries.append((marker, _EN[day]))
            end = match.end()
        parts.append(text[end:])
        protected.append("".join(parts))
        ledger.append(entries)
    return (protected, ledger) if count else None


def restore_genitive_weekdays(translated, ledger):
    """Restore only exact ordered marker occurrences; reject extraneous days."""
    error = "The translation did not preserve protected named weekday markers. The original transcript remains available."
    if len(translated) != len(ledger):
        raise ValueError(error)
    restored = []
    for text, entries in zip(translated, ledger):
        matches = list(_DAY_MARKER.finditer(text))
        if [match.group() for match in matches] != [marker for marker, _ in entries]:
            raise ValueError(error)
        for match in matches:
            # Adjacent markers or extra brackets are not standalone tokens.
            # Unicode combining marks also attach to the restored weekday,
            # although Python's regex word class does not include them.
            neighbors = (text[max(0, match.start() - 1):match.start()]
                         + text[match.end():match.end() + 1])
            if any(c.isalnum() or c in "_[]" or unicodedata.category(c).startswith("M")
                   for c in neighbors):
                raise ValueError(error)
        prose = _DAY_MARKER.sub("", text)
        if ("lsday" in prose.casefold() or "[[" in prose or "]]" in prose
                or _inventory(prose, "en")[1]
                or (entries and not any(c.isalpha() for c in prose))):
            raise ValueError(error)
        for marker, day in entries:
            text = text.replace(marker, day)
        restored.append(text)
    return restored
