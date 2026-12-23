import hashlib, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import pytest
import marian_translation as mt
BODY=b'LinkScribe test payload'*10000
@pytest.mark.parametrize('framing', ['length','chunked','close'])
@pytest.mark.parametrize('condition', ['valid','short','corrupt','excess'])
def test_transfer(tmp_path, framing, condition):
    payload={'valid':BODY,'short':BODY[:-1], 'corrupt':BODY[:-1]+b'!', 'excess':BODY+b'!'}[condition]
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            if framing=='length': self.send_header('Content-Length', str(len(payload)))
            if framing=='chunked': self.send_header('Transfer-Encoding','chunked')
            self.end_headers()
            try:
                if framing=='chunked':
                    for i in range(0,len(payload), 8192):
                        p=payload[i:i+8192]; self.wfile.write(f'{len(p):x}\r\n'.encode()+p+b'\r\n')
                    self.wfile.write(b'0\r\n\r\n')
                else: self.wfile.write(payload)
            except OSError: pass
        def log_message(self,*a): pass
    with HTTPServer(('127.0.0.1',0),H) as server:
        t=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.01});t.start()
        try:
            spec={'url':f'http://127.0.0.1:{server.server_port}/owned','archive_bytes':len(BODY),'archive_sha256':hashlib.sha256(BODY).hexdigest()}
            p=tmp_path/'download'
            if condition=='valid':
                mt._download_archive(spec,p); assert p.read_bytes()==BODY
            else:
                with pytest.raises(mt.TranslationError): mt._download_archive(spec,p)
        finally:
            server.shutdown();t.join()
