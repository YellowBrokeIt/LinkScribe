"""A launcher must not reuse a service with ambiguous/non-JSON health identity."""
import json

import pytest
import desktop_launcher as launcher
from test_launcher_health_deadline import raw_server


@pytest.mark.parametrize('kind', ['duplicate_status', 'duplicate_service', 'duplicate_installation',
                                  'duplicate_nested', 'nan', 'infinity', 'utf16', 'utf32',
                                  'valid', 'valid_unicode'])
def test_health_identity_json(tmp_path, monkeypatch, kind):
    value = {'status':'ok', 'service':'LinkScribe', 'installation_id':launcher.installation_id(tmp_path),
             'js_runtime': {'supported':False, 'detail':'Ελληνικά' if kind == 'valid_unicode' else 'none'}}
    text = json.dumps(value, ensure_ascii=False)
    prefix = {'duplicate_status':'"status":"starting",',
              'duplicate_service':'"service":"OtherApp",',
              'duplicate_installation':'"installation_id":"other",'}.get(kind)
    if prefix:
        text = '{' + prefix + text[1:]
    if kind == 'duplicate_nested':
        text = text.replace('"supported": false', '"supported": true, "supported": false')
    if kind in ('nan', 'infinity'):
        text = text[:-1] + ', "metric":' + ('NaN' if kind == 'nan' else 'Infinity') + '}'
    body = text.encode({'utf16':'utf-16','utf32':'utf-32'}.get(kind, 'utf-8'))
    headers = (f'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n'
               f'Content-Length: {len(body)}\r\n\r\n').encode()
    monkeypatch.setattr(launcher.subprocess, 'Popen', lambda *a, **k: pytest.fail('must not spawn'))
    with raw_server([headers, body], delay=0) as port:
        if kind.startswith('valid'):
            assert launcher.ensure_server(tmp_path, port=port) is None
        else:
            with pytest.raises(launcher.LauncherError, match='not this LinkScribe installation'):
                launcher.ensure_server(tmp_path, port=port)
    with launcher._startup_lock(tmp_path, timeout=.2):
        pass
    assert not (tmp_path / 'server.log').exists()
