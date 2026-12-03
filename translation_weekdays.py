"""Conservative named-weekday substitution checks for English/Greek.

This is not a date parser or semantic validator. Only an explicit temporal
weekday replaced by a different explicit weekday is actionable. Ambiguous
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
_EN_AFTER = re.compile(r"^\s+(?:morning|afternoon|evening|night|meeting|appointment|session|deadline|schedule)\b")
_EL_STRONG_BEFORE = re.compile(r"\b(?:μεχρι|εωσ|ωσ|πριν|μετα|απο|για|καθε)\s+(?:(?:την?|το|τισ|τα)\s+)?$|\b(?:την?|το)\s+(?:επομενη|προηγουμενη|περασμενη|επομενο|περασμενο)\s+$")
_EL_CALENDAR_BEFORE = re.compile(r"\bκαθε\s+$|\b(?:την?|το)\s+(?:επομενη|προηγουμενη|περασμενη|επομενο|περασμενο)\s+$")
_EL_GENITIVE_BEFORE = re.compile(r"(?:\b(?:συναντηση|συναντησησ|συνεδρια|ραντεβου|ημερομηνια|προθεσμια|πρωι|απογευμα|βραδυ|ωρα)\s+|\d{1,2}:\d{2}\s+)(?:τησ|του)\s+$")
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
    for match in _WORD.finditer(text):
        word = match.group()
        day = forms.get(_fold(word))
        if day is None:
            continue
        possible.add(day)
        before = _fold(text[max(0, match.start() - 96):match.start()])
        after = _fold(text[match.end():match.end() + 96])
        if language == "en":
            if _EN_BEFORE.search(before) or _EN_AFTER.match(after):
                explicit.add(day)
            continue
        if _EL_GENITIVE_BEFORE.search(before):
            # "meeting of Thursday" is strong temporal context; require
            # genitive weekday spelling, not a bare personal name.
            if day not in (4, 6) and _fold(word).endswith(("σ", "ου")):
                explicit.add(day)
            continue
        ending = bool(_EL_AFTER.match(after)) or not _EL_ORDINAL_NOUN.match(after)
        if _EL_CALENDAR_BEFORE.search(before) and ending and word[0].isupper():
            explicit.add(day)
        elif _EL_STRONG_BEFORE.search(before) and ending:
            # Skip possible personal names and ordinals in weaker contexts.
            if day not in (4, 6) and word[0].isupper():
                explicit.add(day)
        elif day not in (4, 6) and word[0].isupper() and _EL_ARTICLE.search(before) and ending:
            explicit.add(day)
    return explicit, possible


def weekday_guidance(texts: list[str], source: str | None, target: str) -> str:
    if {source, target} != {"en", "el"}:
        return ""
    days = set().union(*(_inventory(text, source)[0] for text in texts))
    if not days:
        return ""
    mapping = ", ".join(f"{_EN[i]} = {_EL[i]}" for i in sorted(days))
    return (f"Preserve explicitly named weekdays ({mapping}), including in corrected or "
            "tentative schedules. Never substitute a different weekday. ")


def weekday_substituted(original: str, translated: str, source: str | None, target: str) -> bool:
    if {source, target} != {"en", "el"}:
        return False
    source_explicit, source_possible = _inventory(original, source)
    target_explicit, target_possible = _inventory(translated, target)
    # Require evidence of both a missing explicit source day and a genuinely
    # new explicit target day. Relative paraphrases, ambiguous names, and
    # repeated same-day mentions are not rejected by this narrow guard.
    return bool(source_explicit - target_possible and target_explicit - source_possible)


def weekday_recovery_preserved(original: str, translated: str, source: str, target: str) -> bool:
    """After an observed substitution, require the original named days back."""
    return not (_inventory(original, source)[0] - _inventory(translated, target)[1])
