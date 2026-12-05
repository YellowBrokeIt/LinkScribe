"""A completed editor operation must not be undone by a stale highlight refresh."""
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import app


@pytest.mark.parametrize("intervening", ["edit", "delete", "none"])
def test_highlight_refresh_after_concurrent_editor_operation(monkeypatch, intervening):
    identifier = "a" * 32
    record = {"segments": [{"text": "Αρχικό κείμενο", "start": 0, "end": 2}],
              "language": "el", "title": "Original", "highlights": None}
    state = {"record": record}
    job = SimpleNamespace(status="done")
    updates = []
    selected = {"test": "selection"}

    def get(item_id):
        assert item_id == identifier
        return deepcopy(state["record"])

    def set_highlights(item_id, value):
        assert item_id == identifier and value == selected
        record["highlights"] = value
        return True

    class InterleavedLock:
        def __enter__(self):
            # Model an editor operation that committed and refreshed its job
            # while the selection request was waiting for the job-cache lock.
            assert record["highlights"] == selected
            if intervening == "edit":
                record["title"] = "Edited"
                record["segments"][0]["text"] = "Διορθωμένο κείμενο"
                record["highlights"] = None
                updates.append(("Edits saved", deepcopy(record)))
            elif intervening == "delete":
                state["record"] = None
                job.status = "error"
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(app, "lock", InterleavedLock())
    monkeypatch.setattr(app, "jobs", {identifier: job})
    monkeypatch.setattr(app, "_check_browser_origin", lambda _: None)
    monkeypatch.setattr(app.library, "get", get)
    monkeypatch.setattr(app.library, "set_highlights", set_highlights)
    monkeypatch.setattr(app, "select_highlights", lambda *_, **__: selected)
    monkeypatch.setattr(app, "_complete_job", lambda _, saved, stage: updates.append((stage, deepcopy(saved))))

    if intervening == "none":
        result = app.create_library_highlights(identifier, None)
        assert result == record
        assert updates == [("Source highlights saved", record)]
    else:
        with pytest.raises(HTTPException) as exc:
            app.create_library_highlights(identifier, None)
        assert exc.value.status_code == (409 if intervening == "edit" else 404)
        assert updates == ([("Edits saved", record)] if intervening == "edit" else [])
