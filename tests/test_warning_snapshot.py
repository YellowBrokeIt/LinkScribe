"""A history poll spanning multiple SQL chunks must see one warning snapshot."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import library


@pytest.mark.parametrize("change", ["update", "delete"])
def test_warning_chunks_share_snapshot(tmp_path, monkeypatch, change):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    real_connect = library._connect
    identifiers = [f"job-{i:03}" for i in range(501)]
    writer = real_connect()
    try:
        with writer:
            for identifier in (identifiers[0], identifiers[-1]):
                writer.execute("""INSERT INTO transcripts
                    (id,source,title,language,method,segments,plain_text,
                     processing_metadata,created_at,updated_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (identifier, "upload", "Δοκιμή", "el", "speech", "[]", "",
                     json.dumps({"warnings": ["Αρχική προειδοποίηση"]}), 1, 1))
        class InterleavedReader:
            def __init__(self):
                self.connection = real_connect()
                self.selects = 0
                self.closed = False

            def execute(self, sql, *args):
                if sql.startswith("SELECT id,processing_metadata"):
                    self.selects += 1
                    if self.selects == 2:
                        with writer:
                            if change == "delete":
                                writer.execute("DELETE FROM transcripts")
                            else:
                                writer.execute("UPDATE transcripts SET processing_metadata=?",
                                               (json.dumps({"warnings": ["New warning"]}),))
                return self.connection.execute(sql, *args)

            def close(self):
                self.connection.close()
                self.closed = True

        reader = InterleavedReader()
        monkeypatch.setattr(library, "_connect", lambda: reader)
        original = library.get_processing_warnings(identifiers + [identifiers[0], ""])
        assert reader.selects == 2 and reader.closed
        assert original == {identifier: ["Αρχική προειδοποίηση"]
                            for identifier in (identifiers[0], identifiers[-1])}
        monkeypatch.setattr(library, "_connect", real_connect)
        expected = {} if change == "delete" else {
            identifier: ["New warning"] for identifier in (identifiers[0], identifiers[-1])}
        assert library.get_processing_warnings(identifiers) == expected
    finally:
        writer.close()
