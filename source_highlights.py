"""Deterministic, source-bound transcript excerpts with no generated claims.

The selector ranks source passages using repeated content words, English/Greek
decision and qualification cues, and chronological diversity. It preserves
whole source segments and groups nearby continuations/corrections. These are
navigation aids, not a complete summary or a guarantee of semantic coverage.
No model, network request, synthetic heading, or inferred timestamp is used.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
import re
import unicodedata
from typing import Any


MAX_SOURCE_SEGMENTS = 100_000
MAX_SOURCE_BYTES = 8 * 1024 * 1024
MAX_EXCERPTS = 6
MAX_EXCERPT_BYTES = 24 * 1024
MAX_SELECTED_SEGMENTS = 2048
SHORT_SOURCE_BYTES = 1800
MAX_FEATURE_TERMS = 192
MAX_VOCABULARY = 20_000

NOTICE = ("Selected transcript excerpts, not a complete summary. They may omit important "
          "information or distant context. Check the full transcript; recognition errors are retained.")
SHORT_NOTICE = "The short transcript is retained in full instead of ranking isolated sentences."
NEAR_FULL_NOTICE = "Most of this short transcript would be selected; it is retained in full to avoid isolated omissions."
EMPTY_NOTICE = "No spoken-word transcript text is available to select."
LIMIT_NOTICE = ("Some source passages are too large to include whole within the excerpt limits; "
                "they remain available in the full transcript.")
WHOLE_NOTICE = "A long source passage is retained whole to avoid cutting its context."
WARNINGS = {NOTICE, SHORT_NOTICE, NEAR_FULL_NOTICE, EMPTY_NOTICE, LIMIT_NOTICE, WHOLE_NOTICE}

_WORDS = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?|\d+(?:[.,]\d+)*", re.UNICODE)
_END = re.compile(r"[.!?;;··][\"'”’»\)\]]*\s*\Z")
_LEGACY_MARKER = re.compile(r"\s*[\[\(](?:music|silence|applause|laughter|noise|inaudible|"
                     r"μουσικη|σιωπη|χειροκροτημα|γελια|θορυβος|ακαταληπτο)[\]\)]\s*\Z")


def _normalize(text: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(char)).replace("’", "'")


# Case folding converts the Greek final sigma to sigma. Recognize the
# normalized spelling and adjacent known markers, without treating any
# intervening spoken or unknown text as a non-speech cue.
_MARKER_TOKEN = re.compile(r"[\[\(](?:music|silence|applause|laughter|noise|inaudible|"
                           r"μουσικη|σιωπη|χειροκροτημα|γελια|θορυβοσ|ακαταληπτο)[\]\)]\s*")


def _leading_marker_end(normalized: str) -> int:
    """Return the end of consecutive known cues at the start of normalized text."""
    position = 0
    # Iterate rather than building a repeated regex match or a token list:
    # even a long marker sequence needs only constant matcher state.
    while position < len(normalized):
        match = _MARKER_TOKEN.match(normalized, position)
        if match is None:
            break
        position = match.end()
        # Caption renderers may insert sentence punctuation or dashes between
        # known cues. Skip only these separators, never unknown bracketed
        # content, letters or numbers. The original source is not modified.
        while position < len(normalized) and (normalized[position].isspace()
                or normalized[position] in ".,;:!?·…–—-"):
            position += 1
    return position


def _marker_only(text: str) -> bool:
    normalized = _normalize(text).strip()
    position = _leading_marker_end(normalized)
    return position > 0 and position == len(normalized)


def _legacy_marker_speech(text: str) -> bool:
    # Existing version-1 excerpts may have been produced by the old marker
    # classifier. Keep their source-bound text readable/restorable, rather
    # than invalidating previously accepted library records and backups.
    return (any(char.isalnum() for char in text)
            and not bool(_LEGACY_MARKER.fullmatch(_normalize(text))))


_STOP = set(("a an the and or of to in on at for from with as by is are was were be been being "
             "i me my we our you your he she it its they them their this that these those "
             "there here have has had do does did very really just about into over also "
             "ο η το οι τα τον την τους τις του τη των ενας μια ενα σε με για απο και η "
             "ειναι ηταν ειμαι ειμαστε ειναι αυτο αυτη αυτος αυτα αυτες αυτοι εγω εμεις "
             "εσυ εσεις μου σου μας σας του της τους εχει εχουν ειχε ειχαν ως στον στην "
             "στο στους στις στα εδω εκει πολυ πιο επισης καποιο καποια καποιος που").split())
_NEGATION = set("not no never cannot can't don't mustn't neither without δεν μην μη οχι ποτε χωρις".split())
_CONDITION = set(("if unless only until except provided conditional contingent subject "
                  "αν εαν μονο εφοσον εκτος μεχρι προϋποθεση").split())
_ACTION = set(("decided agreed approve approved approval deliver deadline must required permission "
               "consent due schedule assigned planned plan refund reimburse budget cost amount "
               "decision cancel cancelled canceled revoke revoked withdrawn withdraw "
               "πρεπει αδεια συγκαταθεση προθεσμια κοστος ποσο προϋπολογισμος").split())
_CORRECTION = set(("correction corrected revise revised replaces replaced supersedes superseded "
                   "instead actually cancel cancelled canceled revoke revoked withdrawn withdraw "
                   "διορθωση διορθωθηκε αντιθετα τελικα "
                   "ακυρο ακυρωνεται ανακαλειται").split())
_DEPENDENT_STARTS = set(("and but however otherwise therefore instead actually yes no this that "
                         "these those it they unless except only if until provided correction "
                         "corrected revised και αλλα ομως αντιθετα επομενως αρα τελικα "
                         "ναι οχι αυτο αυτη αυτος αυτοι αυτες αυτα εκτος μονο αν εαν "
                         "εφοσον μεχρι διορθωση").split())
_FILLER = set("welcome hello goodbye subscribe subscription thanks thank καλησπερα καλημερα ευχαριστω εγγραφη".split())
_FINAL_CUES = set("final finally conclusion τελική τελικό τελικός τελικά τέλος".split())
# Accents are folded only for ranking; original text is never normalized.
_STOP = {_normalize(word) for word in _STOP}
_NEGATION = {_normalize(word) for word in _NEGATION}
_CONDITION = {_normalize(word) for word in _CONDITION}
_ACTION = {_normalize(word) for word in _ACTION}
_CORRECTION = {_normalize(word) for word in _CORRECTION}
_DEPENDENT_STARTS = {_normalize(word) for word in _DEPENDENT_STARTS}
_FILLER = {_normalize(word) for word in _FILLER}
# Explicit remaining-count references ("the other two", "τα άλλα δύο")
# are not standalone topics. Retain the adjacent antecedent just as for
# existing demonstratives and corrections, without changing source text.
_COUNT_WORDS = {_normalize(word) for word in (
    "one two three four five six seven eight nine ten "
    "ένας μία μια ένα δύο δυο τρεις τρία τέσσερις τέσσερα πέντε έξι επτά εφτά οκτώ οχτώ εννέα εννιά δέκα"
).split()}
_REMAINING_OPENINGS = {tuple(_normalize(word) for word in phrase.split()) for phrase in (
    "the other", "the remaining", "ο άλλος", "η άλλη", "το άλλο", "οι άλλοι", "οι άλλες", "τα άλλα",
    "ο υπόλοιπος", "η υπόλοιπη", "το υπόλοιπο", "οι υπόλοιποι", "οι υπόλοιπες", "τα υπόλοιπα",
)}
# Greek also commonly omits the article in additive count contrasts
# ("Άλλοι τρεις..."); English uses "another three". These openings
# depend on a preceding count, but an ordinary new topic does not.
_BARE_REMAINING_OPENINGS = {_normalize(word) for word in (
    "another άλλοι άλλες άλλα υπόλοιποι υπόλοιπες υπόλοιπα"
).split()}
_FINAL_CUES = {_normalize(word) for word in _FINAL_CUES}


class SourceHighlightsError(ValueError):
    """A source or saved excerpt does not meet the bounded source-binding contract."""


def _finite_time(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value) and 0 <= value <= 7 * 24 * 3600
    except OverflowError:
        return False


def _source_details(segments: Any) -> tuple[str, list[int], list[bool]]:
    if not isinstance(segments, list) or len(segments) > MAX_SOURCE_SEGMENTS:
        raise SourceHighlightsError("Highlights require a bounded list of transcript segments.")
    digest = hashlib.sha256(b"linkscribe-source-highlights-v1\n")
    sizes = [0]
    meaningful = []
    previous = -1.0
    for segment in segments:
        if not isinstance(segment, dict):
            raise SourceHighlightsError("Every source segment must be an object.")
        start, end, text = segment.get("start"), segment.get("end"), segment.get("text")
        if (not _finite_time(start) or not _finite_time(end) or start < previous
                or end < start or not isinstance(text, str)):
            raise SourceHighlightsError("Highlights require ordered finite source timestamps and text.")
        speaker = segment.get("speaker")
        if "speaker" in segment and (not isinstance(speaker, str) or len(speaker) > 120):
            raise SourceHighlightsError("A source speaker label must be bounded text.")
        if len(text) > MAX_SOURCE_BYTES:
            raise SourceHighlightsError("Transcript text exceeds the 8 MiB highlights limit.")
        try:
            encoded = text.encode("utf-8")
            if sizes[-1] + len(encoded) > MAX_SOURCE_BYTES:
                raise SourceHighlightsError("Transcript text exceeds the 8 MiB highlights limit.")
            canonical = json.dumps({"start": float(start) or 0.0, "end": float(end) or 0.0,
                                    "text": text, "speaker": speaker}, ensure_ascii=False,
                                   separators=(",", ":"), allow_nan=False).encode("utf-8")
        except UnicodeError as error:
            raise SourceHighlightsError("Highlights require valid Unicode source text.") from error
        sizes.append(sizes[-1] + len(encoded))
        if sizes[-1] > MAX_SOURCE_BYTES:
            raise SourceHighlightsError("Transcript text exceeds the 8 MiB highlights limit.")
        digest.update(canonical)
        digest.update(b"\n")
        meaningful.append(any(char.isalnum() for char in text)
                          and not _marker_only(text))
        previous = start
    return digest.hexdigest(), sizes, meaningful


def _bytes(sizes: list[int], first: int, last: int) -> int:
    return sizes[last + 1] - sizes[first] + last - first  # Exact newline joins.


def _excerpt(segments: list[dict[str, Any]], first: int, last: int) -> dict[str, Any]:
    return {"segment_indices": list(range(first, last + 1)),
            "start": segments[first]["start"],
            "end": max(segment["end"] for segment in segments[first:last + 1]),
            "text": "\n".join(segment["text"] for segment in segments[first:last + 1])}


def _words(text: str):
    return (match.group() for match in _WORDS.finditer(_normalize(text)))


def _depends_on_previous(segments, first: int, last: int) -> bool:
    # Known caption cues can share a segment with the spoken opening, or
    # precede it in separate segments. Skip only consecutive leading cues
    # for dependency detection; retain every original source character.
    beginning = []
    first_opening = None
    for index in range(first, last + 1):
        normalized = _normalize(segments[index]["text"]).lstrip()
        position = _leading_marker_end(normalized)
        if not any(char.isalnum() for char in normalized[position:]):
            continue
        if first_opening is None:
            first_opening = normalized[position:position + 256]
        for match in _WORDS.finditer(normalized, position):
            beginning.append(match.group())
            if len(beginning) == 8:
                break
        if len(beginning) == 8:
            break
    remaining_count = (len(beginning) >= 3
                       and tuple(beginning[:2]) in _REMAINING_OPENINGS
                       and (beginning[2] in _COUNT_WORDS or beginning[2].isdecimal()))
    remaining_count |= (len(beginning) >= 2
                        and beginning[0] in _BARE_REMAINING_OPENINGS
                        and (beginning[1] in _COUNT_WORDS or beginning[1].isdecimal()))
    # Multiword conditional openings qualify the preceding claim, including
    # when known caption cues or a source cue boundary precede the condition.
    conditional_phrases = (
        ("as", "long", "as"), ("so", "long", "as"),
        ("on", "condition", "that"), ("on", "the", "condition", "that"),
        ("subject", "to"), ("με", "την", "προυποθεση"),
        ("υπο", "την", "προυποθεση"), ("αρκει", "να"),
    )
    explicit_condition = any(tuple(beginning[:len(phrase)]) == phrase
                             for phrase in conditional_phrases)
    # Explicit self-corrections are dependencies too, even when the verb is
    # inflected or the opening is split across adjacent source cues. Keep
    # this narrow: ordinary document editing is not a discourse correction.
    correction_phrases = (
        ("let", "me", "correct", "that"), ("let", "us", "correct", "that"),
        ("i", "need", "to", "correct", "that"), ("i", "should", "correct", "that"),
        ("διορθωνω", "αυτο", "που", "ειπα"),
        ("διορθωνουμε", "αυτο", "που", "ειπαμε"),
        ("να", "διορθωσω", "αυτο", "που", "ειπα"),
        ("να", "διορθωσουμε", "αυτο", "που", "ειπαμε"),
    )
    explicit_correction = any(tuple(beginning[:len(phrase)]) == phrase
                              for phrase in correction_phrases)
    # A colon immediately after the Greek first-person correction is an
    # explicit discourse cue; do not treat all correction verbs this way.
    explicit_correction |= bool(re.match(
        r"\s*(?:διορθωνω|διορθωνουμε|(?:να|ας)\s+διορθωσ(?:ω|ουμε)(?:\s+κατι)?)\s*:",
        first_opening or ""))
    return bool(beginning and (beginning[0] in _DEPENDENT_STARTS
                               or remaining_count or explicit_correction or explicit_condition
                               or any(word in _CORRECTION for word in beginning[:3])))


def _passages(segments: list[dict[str, Any]]) -> list[tuple[int, int]]:
    """Whole sentence/turn blocks; dependent openings stay with their antecedent.

    This is a conservative local heuristic, not discourse understanding. A
    remote later correction may still need the full transcript for context.
    """
    raw = []
    first = 0
    for index, segment in enumerate(segments):
        following = segments[index + 1] if index + 1 < len(segments) else None
        boundary = bool(_END.search(segment["text"]))
        if following is not None:
            different_speakers = (segment.get("speaker") and following.get("speaker")
                                  and segment["speaker"] != following["speaker"])
            boundary |= bool(different_speakers or following["start"] - segment["end"] > 2.0)
        if boundary or following is None:
            raw.append((first, index))
            first = index + 1
    grouped = []
    bridge_groups = []
    for first, last in raw:
        only_bridge = all(not any(char.isalnum() for char in segments[i]["text"])
                          or _marker_only(segments[i]["text"])
                          for i in range(first, last + 1))
        dependent = bool(grouped) and _depends_on_previous(segments, first, last)
        if dependent:
            # A correction or dependent count after applause/music still
            # refers to speech, not intervening caption or punctuation-only cues. Keep
            # the entire contiguous group, including every original cue.
            anchor = len(grouped) - 1
            while anchor > 0 and bridge_groups[anchor]:
                anchor -= 1
            grouped[anchor:] = [(grouped[anchor][0], last)]
            bridge_groups[anchor:] = [False]
        elif grouped and segments[grouped[-1][1]]["text"].rstrip().endswith((":", "—", "-")):
            grouped[-1] = (grouped[-1][0], last)
            bridge_groups[-1] = bridge_groups[-1] and only_bridge
        else:
            grouped.append((first, last))
            bridge_groups.append(only_bridge)
    return grouped


def _features(segments, first: int, last: int) -> tuple[set[str], float]:
    terms: set[str] = set()
    cues: set[str] = set()
    filler: set[str] = set()
    numeric = False
    for index in range(first, last + 1):
        for word in _words(segments[index]["text"]):
            if word in _CORRECTION or word.startswith(("διορθ", "ανακαλ", "ακυρων", "αντικαθιστ", "αναθεωρ")):
                cues.add("correction")
            if word in _NEGATION:
                cues.add("negation")
            if word in _CONDITION:
                cues.add("condition")
            if word in _ACTION or word.startswith(("αποφασ", "συμφων", "εγκρι", "παραδο", "απαγορευ")):
                cues.add("action")
            if word in _FILLER:
                filler.add(word)
            numeric |= word[0].isdigit()
            if word not in _STOP and 1 < len(word) <= 64 and len(terms) < MAX_FEATURE_TERMS:
                terms.add(word)
    priority = sum({"correction": 4.0, "negation": 2.0, "condition": 2.5,
                    "action": 2.0}[cue] for cue in cues)
    return terms, priority + (0.4 if numeric else 0.0) - min(len(filler), 2) * 0.6


def _merged(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    result: list[tuple[int, int]] = []
    for first, last in sorted(ranges):
        if result and first <= result[-1][1] + 1:
            result[-1] = (result[-1][0], max(result[-1][1], last))
        else:
            result.append((first, last))
    return result


def select_highlights(segments: list[dict[str, Any]],
                      source_language: str | None = None) -> dict[str, Any]:
    """Return at most six chronological passages, copied exactly from the source.

    English and Greek cue words are both recognized, including mixed-language
    speech. source_language is accepted for consistency with other enhancement
    APIs; it never causes translation or text normalization in the result.
    """
    fingerprint, sizes, meaningful = _source_details(segments)
    result = {"kind": "source_highlights", "version": 1,
              "method": "deterministic_source_selection", "source_sha256": fingerprint,
              "source_segment_count": len(segments), "selected_segment_count": 0,
              "excerpts": [], "warnings": [NOTICE]}
    if not any(meaningful):
        result["warnings"].append(EMPTY_NOTICE)
        return result
    if sizes[-1] + max(0, len(segments) - 1) <= SHORT_SOURCE_BYTES and len(segments) <= MAX_SELECTED_SEGMENTS:
        result["excerpts"] = [_excerpt(segments, 0, len(segments) - 1)]
        result["selected_segment_count"] = len(segments)
        result["warnings"].append(SHORT_NOTICE)
        return result

    passages = _passages(segments)
    feature_rows = [_features(segments, first, last) for first, last in passages]
    frequency: Counter[str] = Counter()
    for terms, _priority in feature_rows:
        for term in sorted(terms):
            if term in frequency or len(frequency) < MAX_VOCABULARY:
                frequency[term] += 1
    budget = min(MAX_EXCERPT_BYTES, max(3000, math.ceil(sizes[-1] * 0.4)))
    candidates = []
    core_candidates = []
    closing = next(i for i in range(len(segments) - 1, -1, -1) if meaningful[i])
    closing_core = None
    omitted_oversized = False
    source_start = segments[0]["start"]
    # Passage counts can be highly skewed by dense dialogue early in a
    # recording. Diversity should follow source time, not cue density. Use
    # the last passage start so a long or overlapping end cannot skew buckets.
    # Equal start times retain the previous ordinal fallback.
    source_span = segments[passages[-1][0]]["start"] - source_start
    for index, ((first, last), (terms, priority)) in enumerate(zip(passages, feature_rows)):
        if not any(meaningful[first:last + 1]):
            continue
        # Include adjacent complete passages where they fit. Dependencies were
        # already grouped above, so reducing optional context never cuts a group.
        context_first = max(0, index - 1)
        context_last = min(len(passages) - 1, index + 1)
        left = passages[context_first][0]
        right = passages[context_last][1]
        if _bytes(sizes, left, right) > MAX_EXCERPT_BYTES or right - left + 1 > MAX_SELECTED_SEGMENTS:
            left, right = first, last
            context_first = context_last = index
        if _bytes(sizes, left, right) > MAX_EXCERPT_BYTES or right - left + 1 > MAX_SELECTED_SEGMENTS:
            omitted_oversized = True
            continue
        # Normalize frequency so a long repeated agenda cannot overwhelm a
        # single decision, correction or qualification through repetition alone.
        topicality = (2.5 * sum(math.log1p(frequency.get(term, 0)) for term in sorted(terms))
                      / (max(1, len(terms)) * math.log1p(max(1, len(passages)))))
        score = topicality + priority + 0.2 * index / max(1, len(passages) - 1)
        # Keep only the context range. Materializing a union for every
        # candidate duplicates many term sets on long transcripts.
        bucket = (min(2, int((segments[first]["start"] - source_start) * 3 / source_span))
                  if source_span > 0 else min(2, index * 3 // len(passages)))
        candidates.append((left, right, score, terms, bucket, context_first, context_last, index))
        if first <= closing <= last:
            closing_core = (first, last, score, terms, bucket, index, index, index)
        # Grouped passages already contain mandatory dependent context. Keep
        # a compact alternative without optional neighboring passages.
        if _bytes(sizes, left, right) > budget:
            core_candidates.append((first, last, score, terms, bucket, index, index, index))
    if candidates and not any(_bytes(sizes, left, right) <= budget for left, right, *_ in candidates):
        candidates = core_candidates
        if not any(_bytes(sizes, left, right) <= budget for left, right, *_ in candidates):
            budget = min(_bytes(sizes, left, right) for left, right, *_ in candidates)
            result["warnings"].append(WHOLE_NOTICE)
    else:
        # Even when ordinary passages fit, oversized optional neighbors can
        # hide a strong decision or qualification in the middle of the source.
        # Admit its complete dependency group to the same ranking, not a
        # forced selection or a larger budget. Leave low-priority context and
        # filler on the existing path.
        candidates.extend(c for c in core_candidates
                          if feature_rows[c[5]][1] >= 4
                          and _bytes(sizes, c[0], c[1]) <= budget)
    def choose(seed=None):
        selected: list[tuple[int, int]] = []
        selected_terms: set[str] = set()
        selected_buckets: set[int] = set()
        anchors: set[int] = set()
        if seed is not None:
            first, last, _score, _terms, bucket, context_first, context_last, anchor = seed
            anchors.add(anchor)
            selected = [(first, last)]
            for position in range(context_first, context_last + 1):
                selected_terms.update(feature_rows[position][0])
            selected_buckets.add(bucket)
        for _ in range(min(MAX_EXCERPTS, len(candidates)) - int(seed is not None)):
            best = None
            for order, (first, last, score, terms, bucket, context_first, context_last, anchor) in enumerate(candidates):
                merged = _merged(selected + [(first, last)])
                if merged == selected or len(merged) > MAX_EXCERPTS:
                    continue
                if (sum(_bytes(sizes, left, right) for left, right in merged) > budget
                        or sum(right - left + 1 for left, right in merged) > MAX_SELECTED_SEGMENTS):
                    continue
                novelty = len(terms - selected_terms) / max(1, len(terms))
                merit = score * (0.25 + 0.75 * novelty) * (1.35 if bucket not in selected_buckets else 1.0)
                choice = (merit, -order)
                if best is None or choice > best[0]:
                    best = (choice, merged, context_first, context_last, bucket, anchor)
            if best is None:
                break
            _choice, selected, context_first, context_last, bucket, anchor = best
            anchors.add(anchor)
            for position in range(context_first, context_last + 1):
                selected_terms.update(feature_rows[position][0])
            selected_buckets.add(bucket)
        return selected, anchors

    selected, anchors = choose()
    # A highly scored middle section can exhaust the budget even when an
    # explicit final decision is present. If the ordinary selection misses
    # that closing passage entirely, reserve bounded nearby context and rerank
    # the remaining budget. Do not privilege arbitrary closing filler.
    if not any(first <= closing <= last for first, last in selected):
        final_position = next(i for i, (first, last) in enumerate(passages)
                              if first <= closing <= last)
        first, last = passages[final_position]
        terms, priority = feature_rows[final_position]
        # The topical vocabulary is capped, but an explicit closing cue may
        # occur after that cap. Only rescan a group that could fit the existing
        # closing reservation, without concatenating or growing the term set.
        if (priority >= 4 and _bytes(sizes, first, last) <= budget // 2
                and last - first + 1 <= MAX_SELECTED_SEGMENTS
                and (terms.intersection(_FINAL_CUES)
                     or (len(terms) >= MAX_FEATURE_TERMS and any(
                         word in _FINAL_CUES
                         for segment in segments[first:last + 1]
                         for word in _words(segment["text"]))))):
            eligible = [c for c in candidates if c[0] <= first and c[1] >= last
                        and _bytes(sizes, c[0], c[1]) <= budget // 2
                        and c[1] - c[0] + 1 <= MAX_SELECTED_SEGMENTS]
            # Optional neighbors must not prevent a bounded final decision
            # from being considered. Keep its entire dependency group; never
            # trim that group or expand the closing reservation budget.
            if (not eligible and closing_core is not None
                    and _bytes(sizes, first, last) <= budget // 2
                    and last - first + 1 <= MAX_SELECTED_SEGMENTS):
                eligible = [closing_core]
            if eligible:
                # Prefer the highest-scored complete context containing
                # the ending, then more preceding context on equal scores.
                seed = max(eligible, key=lambda c: (c[2], -c[0], c[1]))
                selected, anchors = choose(seed)
    # A full optional neighborhood can crowd out a more strongly signaled
    # independent passage. Recover at most one such core by removing only
    # optional context, not any previously selected ranking anchor or the
    # selected closing interval. Dependency groups remain indivisible.
    if anchors and selected:
        best_anchor_priority = max(feature_rows[index][1] for index in anchors)
        missing = [index for index, (first, last) in enumerate(passages)
                   if feature_rows[index][1] >= 8.0
                   and feature_rows[index][1] > best_anchor_priority
                   and _bytes(sizes, first, last) <= budget
                   and last - first + 1 <= MAX_SELECTED_SEGMENTS
                   and any(meaningful[first:last + 1])
                   and not any(left <= first and last <= right for left, right in selected)]
        if missing:
            index = max(missing, key=lambda i: (feature_rows[i][1], -i))
            keep = _merged([passages[i] for i in anchors | {index}] +
                           [(left, right) for left, right in selected if left <= closing <= right])

            def fits(ranges):
                return (len(ranges) <= MAX_EXCERPTS
                        and sum(_bytes(sizes, left, right) for left, right in ranges) <= budget
                        and sum(right - left + 1 for left, right in ranges) <= MAX_SELECTED_SEGMENTS)

            if fits(keep):
                # Restore previously selected whole dependency groups when
                # possible, strongest cues first, without changing the cap.
                optional = [i for i, (first, last) in enumerate(passages)
                            if any(left <= first and last <= right for left, right in selected)
                            and not any(left <= first and last <= right for left, right in keep)]
                for i in sorted(optional, key=lambda i: (-feature_rows[i][1], i)):
                    expanded = _merged(keep + [passages[i]])
                    if fits(expanded):
                        keep = expanded
                lost_priority = sum(feature_rows[i][1] for i in optional
                                    if not any(left <= passages[i][0] and passages[i][1] <= right
                                               for left, right in keep))
                if feature_rows[index][1] > lost_priority:
                    selected = keep
    result["excerpts"] = [_excerpt(segments, first, last) for first, last in selected]
    result["selected_segment_count"] = sum(last - first + 1 for first, last in selected)
    whole_bytes = _bytes(sizes, 0, len(segments) - 1)
    selected_bytes = sum(_bytes(sizes, first, last) for first, last in selected)
    if (result["selected_segment_count"] < len(segments) <= MAX_SELECTED_SEGMENTS
            and whole_bytes <= 6000 and selected_bytes >= whole_bytes * 0.8):
        # Tiny reductions in a modest transcript can create isolated omissions
        # without making the result meaningfully easier to browse.
        result["excerpts"] = [_excerpt(segments, 0, len(segments) - 1)]
        result["selected_segment_count"] = len(segments)
        result["warnings"].append(NEAR_FULL_NOTICE)
    if omitted_oversized or not selected:
        result["warnings"].append(LIMIT_NOTICE)
    return result


def validate_highlights(value: Any, segments: list[dict[str, Any]]) -> None:
    """Reject stale, invented, reordered or oversized excerpts before persistence."""
    fingerprint, sizes, meaningful = _source_details(segments)
    keys = {"kind", "version", "method", "source_sha256", "source_segment_count",
            "selected_segment_count", "excerpts", "warnings"}
    if not isinstance(value, dict) or set(value) != keys:
        raise SourceHighlightsError("Saved highlights have an invalid format.")
    if (value["kind"] != "source_highlights" or type(value["version"]) is not int or value["version"] != 1
            or value["method"] != "deterministic_source_selection"
            or value["source_sha256"] != fingerprint
            or type(value["source_segment_count"]) is not int
            or value["source_segment_count"] != len(segments)):
        raise SourceHighlightsError("Saved highlights do not match this transcript source.")
    excerpts, warnings = value["excerpts"], value["warnings"]
    if (not isinstance(excerpts, list) or len(excerpts) > MAX_EXCERPTS
            or not isinstance(warnings, list) or not 1 <= len(warnings) <= len(WARNINGS)
            or any(not isinstance(warning, str) or warning not in WARNINGS for warning in warnings)
            or NOTICE not in warnings or len(set(warnings)) != len(warnings)):
        raise SourceHighlightsError("Saved highlights contain invalid excerpts or notices.")
    if (EMPTY_NOTICE in warnings and (any(meaningful) or excerpts)
            or not excerpts and any(meaningful) and LIMIT_NOTICE not in warnings):
        raise SourceHighlightsError("Saved highlights contradict the available source speech.")
    previous = -1
    count = 0
    byte_count = 0
    for excerpt in excerpts:
        if not isinstance(excerpt, dict) or set(excerpt) != {"segment_indices", "start", "end", "text"}:
            raise SourceHighlightsError("Saved highlights contain an invalid excerpt.")
        indices = excerpt["segment_indices"]
        if (not isinstance(indices, list) or not indices or len(indices) > MAX_SELECTED_SEGMENTS
                or any(type(index) is not int for index in indices)
                or indices[0] <= previous or indices[0] < 0 or indices[-1] >= len(segments)
                or indices != list(range(indices[0], indices[-1] + 1))):
            raise SourceHighlightsError("Saved highlights must reference ordered, contiguous source segments.")
        excerpt_bytes = _bytes(sizes, indices[0], indices[-1])
        if count + len(indices) > MAX_SELECTED_SEGMENTS or byte_count + excerpt_bytes > MAX_EXCERPT_BYTES:
            raise SourceHighlightsError("Saved highlights exceed their bounded source selection.")
        expected = _excerpt(segments, indices[0], indices[-1])
        if (not _finite_time(excerpt["start"]) or not _finite_time(excerpt["end"])
                or excerpt != expected
                or not (any(meaningful[indices[0]:indices[-1] + 1])
                        or any(_legacy_marker_speech(segments[index]["text"]) for index in indices))):
            raise SourceHighlightsError("Saved highlight text or timestamps differ from the source.")
        previous = indices[-1]
        count += len(indices)
        byte_count += excerpt_bytes
    if (count > MAX_SELECTED_SEGMENTS or byte_count > MAX_EXCERPT_BYTES
            or type(value["selected_segment_count"]) is not int or value["selected_segment_count"] != count):
        raise SourceHighlightsError("Saved highlights exceed their bounded source selection.")
    if (SHORT_NOTICE in warnings or NEAR_FULL_NOTICE in warnings) and count != len(segments):
        raise SourceHighlightsError("Saved highlights claim full coverage but omit source segments.")
