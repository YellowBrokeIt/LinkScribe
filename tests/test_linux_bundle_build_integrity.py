"""Exercise archive creation against a changing wheelhouse."""
import zipfile

import pytest

from test_linux_bundle import bundle, candidate, pytestmark


@pytest.mark.parametrize('change', ['same-size', 'truncated', 'missing'])
def test_build_does_not_publish_stale_wheel_digest(candidate, tmp_path, monkeypatch, change):
    wheelhouse = tmp_path / 'wheelhouse'
    original_digest = bundle.digest

    def changing_digest(path):
        result = original_digest(path)
        if path.parent == wheelhouse:
            if change == 'missing':
                path.unlink()
            elif change == 'truncated':
                path.write_bytes(b'')
            else:
                data = path.read_bytes()
                path.write_bytes(bytes([data[0] ^ 1]) + data[1:])
        return result

    monkeypatch.setattr(bundle, 'digest', changing_digest)
    output = tmp_path / 'changed.zip'
    with pytest.raises((ValueError, FileNotFoundError)):
        bundle.build(tmp_path / 'checkout', wheelhouse, output)
    assert not output.exists()
    assert (candidate / 'app.py').read_text() == 'fixture\n'


def test_build_preserves_existing_output_and_archive_digest(candidate, tmp_path):
    wheelhouse = tmp_path / 'wheelhouse'
    output = tmp_path / 'second.zip'
    manifest = bundle.build(tmp_path / 'checkout', wheelhouse, output)
    original = output.read_bytes()
    with pytest.raises(FileExistsError):
        bundle.build(tmp_path / 'checkout', wheelhouse, output)
    assert output.read_bytes() == original
    dest = tmp_path / 'verified'
    bundle.extract(output, dest)
    assert bundle.verify(dest)
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
    assert manifest['files'] == {
        name: bundle.digest(dest / name) for name in manifest['files']
    }
