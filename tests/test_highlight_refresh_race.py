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
              "language": "el", "title": "Original", "highlights": None, "updated_at": 1.0}
    state = {"record": record}
    job = SimpleNamespace(status="done")
    updates = []
    selected = {"test": "selection"}

    def get(item_id):
        assert item_id == identifier
        return deepcopy(state["record"])

    def set_highlights(item_id, value, *, expected_updated_at):
        assert item_id == identifier and value == selected
        assert expected_updated_at == record["updated_at"]
        record["highlights"] = value
        record["updated_at"] = 2.0
        return 2.0

    class InterleavedLock:
        def __enter__(self):
            # Model an editor operation that committed and refreshed its job
            # while the selection request was waiting for the job-cache lock.
            assert record["highlights"] == selected
            if intervening == "edit":
                record["title"] = "Edited"
                record["segments"][0]["text"] = "Διορθωμένο κείμενο"
                record["highlights"] = None
                record["updated_at"] = 3.0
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
    monkeypatch.setattr(app.library, "set_highlights_revision", set_highlights)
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
