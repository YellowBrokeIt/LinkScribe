"""Bounded synthesis trial controls, not actual-model or semantic approval."""
from copy import deepcopy
import json
from dataclasses import replace

import pytest
import enhancements as e
import probe_greek_window_synthesis as p

# Constructed replies; never passed off as native model outputs.
FACTS = {
    "n01": ["Η Κλειώ άνοιξε τη συνάντηση· παραλήφθηκαν 96 αρχεία και σχεδιαζόταν παρουσίαση."],
    "n02": ["Η Δανάη συγκέντρωνε άδειες χρήσης και στοιχεία επικοινωνίας."],
    "n03": ["Η στολή και το χρώμα πινακίδας βοηθούσαν, αλλά δεν αποδείκνυαν χρονολογία."],
    "n04": ["Εγκρίθηκε όριο €215· η εκτίμηση €128.40 δεν είχε γίνει δεκτή."],
    "n05": ["Οι λεζάντες θα στηρίζονταν στην εικόνα και στα συνοδευτικά στοιχεία."],
    "n06": ["Η Δανάη διάβασε ανακριβές παράδειγμα περί ελεύθερης χρήσης· δεν ήταν απόφαση ή οδηγία.",
            "Οι λεζάντες θα ήταν ελληνικές· ο Μιχάλης θα κρατούσε αντίγραφο και η Κλειώ θα σημείωνε εκκρεμείς ελέγχους."],
    "n07": ["Προτάθηκαν μεγαλύτερα γράμματα και έντυπα για ευανάγνωστο υλικό."],
    "n08": ["Δύο εθελοντές επιβεβαίωσαν βοήθεια· άλλοι τρεις δεν είχαν οριστικοποιήσει ώρα."],
    "n09": ["Η Κλειώ ξεχώρισε εκκρεμότητες από αποφάσεις."],
    "n10": ["Από 72 φωτογραφίες, 54 είχαν άδεια, 6 άρνηση και 12 εκκρεμή απάντηση."],
    "n11": ["Ορίστηκε η αίθουσα ανάγνωσης για τις 3 Νοεμβρίου, 17:30, αντί της 26ης Οκτωβρίου."],
    "n12": ["Η δημόσια επιλογή θα περιείχε 54 εικόνες, όχι τις 72 του ιδιωτικού αρχείου."],
}
FINAL = {"summary_ids": ["n01.1", "n04.1", "n06.1", "n06.2", "n08.1", "n10.1", "n11.1", "n12.1"],
         "key_points": ["n10.1", "n11.1", "n08.1", "n04.1"]}


def fact_for(key):
    note, index = key.split(".")
    return FACTS[note][int(index) - 1]


def test_exact_capture_and_two_windows():
    notes = p.captured_notes()
    assert p.sha("\n\n".join(n.text for n in notes).encode()) == p.LEDGER_SHA
    assert p.size("\n\n".join(n.text for n in notes)) == 4899
    windows = p.plan(notes)
    assert windows[0] + windows[1] == notes
    assert [p.size(p.render_source(w)) for w in windows] == [3129, 1840]
    assert [len(w) for w in windows] == [6, 6]
    assert notes[5].text.count('[speaker="Speaker 1"]') == 2
    assert "«" in notes[5].speech and "Δεν ήταν οδηγία" in notes[5].speech
    assert p.explicit_counts(notes[7].speech) == {"2", "3"}
    assert p.explicit_counts(notes[9].speech) == {"72", "54", "6", "12"}
    assert p.explicit_counts(notes[10].speech) == {"3", "26", "17:30"}


def test_bad_window_plans_rejected():
    notes = p.captured_notes()
    for invalid in (notes[:1], notes[:2], notes + (notes[0],),
                    (replace(notes[0], text="α" * 1700),) + notes[1:]):
        with pytest.raises(ValueError):
            p.plan(invalid)


def test_actual_dropped_volunteer_counts_are_not_admitted():
    # Actual parent artifact 16360637849 request 19 lost both volunteer counts.
    note = p.captured_notes()[7]
    observed = ["Ομάδα ζητάει διαβάσιμο υλικό από απόσταση.",
                "Επιλογή μεγάλων γραμμάτων και εντύπων για χρήση από τον ομαδικό έργο."]
    with pytest.raises(e.EnhancementError, match="explicit counts"):
        p.validate_window((note,), {note.id: observed}, 1599)
    assert "Δύο εθελοντές" in p.validate_window((note,), {note.id: FACTS[note.id]}, 1599)
    assert "2 εθελοντές" in p.validate_window((note,), {note.id: [
        "2 εθελοντές επιβεβαίωσαν βοήθεια· άλλοι 3 δεν είχαν οριστικοποιήσει ώρα."]}, 1599)


@pytest.mark.parametrize("mode", ["missing", "extra", "empty", "too_many", "incomplete", "duplicate",
                                   "omission", "addition", "changed", "speaker", "index", "byte_limit"])
def test_reject_invalid_window(mode):
    window = p.plan(p.captured_notes())[1]
    fields = {n.id: deepcopy(FACTS[n.id]) for n in window}
    budget = 1599
    if mode == "missing":
        del fields["n08"]
    elif mode == "extra":
        fields["n99"] = ["Άλλο γεγονός."]
    elif mode == "empty":
        fields["n08"] = []
    elif mode == "too_many":
        fields["n08"] *= 3
    elif mode == "incomplete":
        fields["n08"] = ["Δύο εθελοντές και τρεις άλλοι"]
    elif mode == "duplicate":
        fields["n08"] *= 2
    elif mode == "omission":
        fields["n08"] = ["Δύο εθελοντές επιβεβαιώθηκαν."]
    elif mode == "addition":
        fields["n08"] = ["Δύο εθελοντές, τρεις άλλοι και 7 προσκλήσεις."]
    elif mode == "changed":
        fields["n08"] = ["Δύο εθελοντές επιβεβαιώθηκαν, τέσσερις άλλοι εκκρεμούν."]
    elif mode == "speaker":
        fields["n08"] = ["[speaker=\"Speaker 2\"] Τρεις εθελοντές επιβεβαιώθηκαν."]
    elif mode == "index":
        fields["n08"] = ["[N2] Τρεις εθελοντές επιβεβαιώθηκαν."]
    elif mode == "byte_limit":
        budget = 100
    with pytest.raises(e.EnhancementError):
        p.validate_window(window, fields, budget)


@pytest.mark.parametrize("mode", ["success", "window_failure", "final_counts", "final_index", "final_extra", "final_quote", "final_order", "final_unselected"])
def test_three_bounded_calls_and_fail_closed(monkeypatch, mode):
    notes = p.captured_notes()
    windows = p.plan(notes)
    before = deepcopy(notes)
    calls = []
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_MODEL", "unit-model")
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_THREADS", "4")
    monkeypatch.delenv("LINKSCRIBE_OLLAMA_RETAIN_MODELS", raising=False)

    def transport(path, request, timeout):
        assert path == "/api/chat"
        if e.is_ollama_control_request(request):
            calls.append(("unload", request))
            assert timeout == 5
            return {"done": True, "done_reason": "unload"}
        calls.append(("inference", request))
        count = sum(kind == "inference" for kind, _ in calls)
        assert timeout == 240 and request["options"] == {
            "temperature": 0, "num_ctx": 8192, "num_predict": 1024 if count <= 2 else 384, "num_thread": 4}
        assert p.size(request["messages"][-1]["content"]) <= 3200
        if count <= 2:
            window = windows[count - 1]
            assert request["messages"][-1]["content"] == p.render_source(window)
            assert request["format"] == p.window_schema(window)
            response = {n.id: deepcopy(FACTS[n.id]) for n in window}
            if mode == "window_failure" and count == 2:
                response["n08"] = ["Δύο εθελοντές επιβεβαιώθηκαν."]
        else:
            assert count == 3
            assert all(f"[{n.id}.1]" in request["messages"][-1]["content"] for n in notes)
            response = deepcopy(FINAL)
            if mode == "final_counts":
                response["summary_ids"].remove("n08.1")
                response["key_points"].remove("n08.1")
            elif mode == "final_index":
                response["key_points"] = ["n99.1"]
            elif mode == "final_extra":
                response["chapter_title"] = "Ανεπιθύμητο πεδίο"
            elif mode == "final_quote":
                response["summary_ids"].remove("n06.2")
            elif mode == "final_order":
                response["summary_ids"].reverse()
            elif mode == "final_unselected":
                response["key_points"] = ["n02.1"]
        return {"done": True, "done_reason": "stop", "message": {"content": json.dumps(response, ensure_ascii=False)}}

    monkeypatch.setattr(e, "local_ollama_json", transport)
    report = {}
    if mode == "success":
        result = p.trial(notes, report)
        assert result["summary"] == " ".join(fact_for(key) for key in FINAL["summary_ids"])
        assert result["key_points"] == [fact_for(key) for key in FINAL["key_points"]]
        assert result["chapters"] == []  # experiment never claims integrated chapter output
        assert p.size(report["final_input"]) <= 3200
    else:
        with pytest.raises(e.EnhancementError):
            p.trial(notes, report)
    assert notes == before
    expected = ["inference", "inference", "unload"] if mode == "window_failure" else [
        "inference", "inference", "unload", "inference", "unload"]
    assert [kind for kind, _ in calls] == expected
