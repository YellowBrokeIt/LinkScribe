"""Actual offline resolver checks for explicitly requested but undeclared extras."""
import subprocess

import pytest
from test_linux_bundle import bundle, candidate, _change_inventory, pytestmark


@pytest.mark.parametrize('mode', ['root-missing', 'nested-missing', 'root-present', 'nested-present', 'inactive'])
def test_extra_must_be_declared(candidate, mode):
    root = 'bundle-probe[default]==1.0\n'
    packages = {'bundle-probe': ''}
    if mode.startswith('nested'):
        packages = {'bundle-probe': 'Provides-Extra: default\nRequires-Dist: extra-helper[deep]; extra == "default"\n',
                    'extra-helper': 'Provides-Extra: deep\n' if mode.endswith('present') else ''}
    elif mode == 'root-present':
        packages['bundle-probe'] = 'Provides-Extra: default\n'
    elif mode == 'inactive':
        root = 'bundle-probe==1.0\nbundle-probe[default]; python_version < "3.0"\n'
    _change_inventory(candidate, root, packages)
    (candidate / 'data').mkdir()
    marker = candidate / 'data/preserve.txt'
    marker.write_text('keep')
    if mode.endswith('missing'):
        with pytest.raises(ValueError, match='does not provide the extra'):
            bundle.install(candidate)
        assert not (candidate / '.venv').exists()
    else:
        python = bundle.install(candidate)
        assert subprocess.check_output([str(python), '-c', 'import bundle_probe; print(bundle_probe.VALUE)']).strip() == b'42'
    assert marker.read_text() == 'keep'
