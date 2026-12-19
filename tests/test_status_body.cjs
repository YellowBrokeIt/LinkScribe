const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const { once } = require('node:events');
const { test } = require('node:test');
const source = fs.readFileSync(process.env.LINKSCRIBE_STATUS_SOURCE || path.join(__dirname, '../static/index.html'), 'utf8');
const begin = source.indexOf(' async function readError(');
const end = source.indexOf('\n const delay=', begin);
const code = source.slice(begin, end < 0 ? undefined : end);
assert.ok(begin >= 0 && code.includes('async function readStatus('));
const { api, readStatus } = new Function(code + '\nreturn {api,readStatus};')();
async function withServer(handler, check) {
  const server = http.createServer(handler);
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  try { await check('http://127.0.0.1:' + server.address().port); }
  finally { server.closeAllConnections(); await new Promise(resolve => server.close(resolve)); }
}
function reply(res, status, body) {
  res.writeHead(status, {'Content-Type':'application/json'}); res.end(body);
}
test('status body interrupted after headers is retryable; same GET then succeeds', async () => {
  let requests = 0;
  await withServer((req,res) => {
    assert.equal(req.method,'GET');
    if (++requests === 1) {
      res.writeHead(200, {'Content-Type':'application/json','Content-Length':1000});
      res.write('{"status":');
      setTimeout(() => res.destroy(), 100);
    } else reply(res,200,'{"status":"done"}');
  }, async url => {
    await assert.rejects(readStatus(url), e => e instanceof TypeError && e.statusRetryable === true);
    assert.deepEqual(await readStatus(url), {status:'done'});
    assert.equal(requests,2);
  });
});
test('malformed complete JSON is not a transport retry', async () => {
  await withServer((req,res) => reply(res,200,'not JSON'), async url => {
    await assert.rejects(readStatus(url), e => e instanceof SyntaxError && !e.statusRetryable);
  });
});
test('HTTP 404 remains terminal; 503 remains retryable', async () => {
  await withServer((req,res) => reply(res,req.url==='/missing'?404:503,'{"detail":"unavailable"}'), async url => {
    await assert.rejects(readStatus(url+'/missing'), e => e.message==='unavailable' && e.statusRetryable===false);
    await assert.rejects(readStatus(url+'/busy'), e => e.message==='unavailable' && e.statusRetryable===true);
  });
});
test('POST body interruption is surfaced without replay', async () => {
  let requests=0;
  await withServer((req,res) => {
    assert.equal(req.method,'POST'); requests++;
    res.writeHead(200, {'Content-Type':'application/json','Content-Length':1000});
    res.write('{"id":'); setTimeout(() => res.destroy(),100);
  }, async url => {
    await assert.rejects(api(url,{method:'POST',body:'test'}), e => e instanceof TypeError);
    assert.equal(requests,1);
  });
});
