import io
import zipfile

import pytest

import app


PAYLOAD = {'transcript.txt': 'Hello κόσμε\n'.encode(), 'transcript.json': b'{}\n'}


class ShortWriter:
    def __init__(self, stream, fail_at, zero):
        self.stream = stream
        self.fail_at = fail_at
        self.zero = zero
        self.calls = 0

    def write(self, data):
        if data:
            self.calls += 1
            if self.calls == self.fail_at:
                return self.stream.write(data[:0 if self.zero else len(data) - 1])
        return self.stream.write(data)

    def __getattr__(self, name):
        return getattr(self.stream, name)

    def __enter__(self):
        self.stream.__enter__()
        return self

    def __exit__(self, *args):
        return self.stream.__exit__(*args)


@pytest.mark.parametrize('zero', [False, True])
@pytest.mark.parametrize('existing', [False, True])
def test_atomic_payload_rejects_short_write(tmp_path, monkeypatch, zero, existing):
    destination = tmp_path / 'transcript.txt'
    if existing:
        destination.write_bytes(b'previous complete export')
    factory = app.tempfile.NamedTemporaryFile
    monkeypatch.setattr(app.tempfile, 'NamedTemporaryFile',
                        lambda **kw: ShortWriter(factory(**kw), 1, zero))
    with pytest.raises(OSError, match='Incomplete export write'):
        app._replace_job_export(destination, lambda stream: stream.write(PAYLOAD['transcript.txt']))
    assert not list(tmp_path.glob('.export-*'))
    if existing:
        assert destination.read_bytes() == b'previous complete export'
    else:
        assert not destination.exists()


@pytest.mark.parametrize('fail_at', [1, 2, 5])
@pytest.mark.parametrize('zero', [False, True])
def test_direct_zip_rejects_short_write(tmp_path, fail_at, zero):
    with (tmp_path / 'archive.zip').open('w+b') as stream:
        with pytest.raises(OSError, match='Incomplete export write'):
            app._write_transcript_zip(PAYLOAD, ShortWriter(stream, fail_at, zero))


def test_atomic_zip_failure_preserves_previous(tmp_path, monkeypatch):
    destination = tmp_path / 'transcript.zip'
    destination.write_bytes(b'previous complete export')
    factory = app.tempfile.NamedTemporaryFile
    monkeypatch.setattr(app.tempfile, 'NamedTemporaryFile',
                        lambda **kw: ShortWriter(factory(**kw), 2, False))
    with pytest.raises(OSError, match='Incomplete export write'):
        app._replace_job_export(destination, lambda stream: app._write_transcript_zip(PAYLOAD, stream))
    assert destination.read_bytes() == b'previous complete export'
    assert not list(tmp_path.glob('.export-*'))


def test_normal_zip_and_payload_are_byte_stable(tmp_path):
    direct = io.BytesIO()
    app._write_transcript_zip(PAYLOAD, direct)
    destination = tmp_path / 'transcript.zip'
    app._replace_job_export(destination, lambda stream: app._write_transcript_zip(PAYLOAD, stream))
    assert destination.read_bytes() == direct.getvalue()
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        assert {name: archive.read(name) for name in archive.namelist()} == PAYLOAD
    destination = tmp_path / 'transcript.txt'
    app._replace_job_export(destination, lambda stream: stream.write(PAYLOAD['transcript.txt']))
    assert destination.read_bytes() == PAYLOAD['transcript.txt']
    assert not list(tmp_path.glob('.export-*'))
