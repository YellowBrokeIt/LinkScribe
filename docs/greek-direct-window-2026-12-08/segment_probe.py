"""Bounded development-only fact extraction, one original source part per call."""
import re

PROMPT = (
    'Γράψε 2 έως 4 σύντομα, πλήρη γεγονότα από το κείμενο, μία πρόταση ανά στοιχείο. '
    'Διατήρησε ακριβείς αριθμούς, πρόσωπα, αρνήσεις, προϋποθέσεις και εκκρεμότητες. '
    'Μην αντιγράφεις ολόκληρη την παράγραφο. Μην προσθέτεις ομιλητές, χρονικές '
    'σημάνσεις, τίτλους ή πληροφορίες που δεν υπάρχουν στο κείμενο. '
    'Επίστρεψε μόνο το πεδίο facts του JSON, στα ελληνικά.'
)
LABEL = re.compile(r'\b(?:speaker|ομιλητ[ήη]ς|ομιλ[ήη]τρια)\s*\d+\b', re.IGNORECASE)


def collect(group, call, admit, schema, max_input_bytes):
    """Keep the old aggregate admission, plus independent per-part admission.

    This is exactly the exposed three-part screen, not a long-recording engine.
    Three 640-token calls fit inside the old 2048-token generation allowance.
    """
    if len(group) != 3:
        raise ValueError('Segment experiment requires exactly three source parts.')
    texts = [part['text'] for part in group]
    if any(not text.strip() or len(text.encode('utf-8')) > max_input_bytes for text in texts):
        raise ValueError('Empty or oversized source part.')
    facts = []
    for part, text in zip(group, texts):
        contract = schema()
        contract['properties']['facts'].update(minItems=2, maxItems=4)
        response = call(PROMPT, text, response_schema=contract, num_predict=640)
        selected = admit(response, [part], minimum=2, maximum=4)
        if any(LABEL.search(fact) for fact in selected):
            raise ValueError('Generated speaker identifier in isolated source part.')
        facts.extend(selected)
    return admit({'facts': facts}, group)
