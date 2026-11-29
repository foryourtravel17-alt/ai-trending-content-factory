import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:net';
import { spawn } from 'node:child_process';

let child;
let baseUrl;

async function freePort() {
  const server = createServer();
  await new Promise((resolve, reject) => server.listen(0, '127.0.0.1', resolve).once('error', reject));
  const { port } = server.address();
  await new Promise((resolve) => server.close(resolve));
  return port;
}

before(async () => {
  const port = await freePort();
  baseUrl = `http://127.0.0.1:${port}`;
  child = spawn(process.execPath, ['server.mjs'], {
    env: {
      ...process.env,
      PORT: String(port),
      BULLSEYE_PUBLISH_TOKEN: 'test-publish-token',
      BULLSEYE_TELEGRAM_PUBLISH_ENABLED: 'false'
    },
    stdio: 'ignore'
  });
  let ready = false;
  for (let attempt = 0; attempt < 60; attempt += 1) {
    if (child.exitCode !== null) throw new Error('Bullseye test server exited before becoming ready.');
    try {
      const response = await fetch(`${baseUrl}/health`);
      if (response.ok) { ready = true; break; }
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  if (!ready) throw new Error('Bullseye test server did not become ready.');
});

after(() => {
  if (child && child.exitCode === null) child.kill('SIGTERM');
});

test('India status endpoint reports no live feed until a licensed provider is configured', async () => {
  const response = await fetch(`${baseUrl}/api/india/status`);
  const data = await response.json();
  assert.equal(response.status, 200);
  assert.equal(data.providerStatus, 'DATA_SOURCE_NOT_CONFIGURED');
  assert.equal(data.liveQuotesEnabled, false);
  assert.equal(data.signalPublishingEnabled, false);
  assert.equal(data.instruments.length, 10);
});

test('crypto watchlist is served separately from Indian cash equities', async () => {
  const response = await fetch(`${baseUrl}/api/crypto/watchlist`);
  const data = await response.json();
  assert.equal(response.status, 200);
  assert.ok(data.symbols.includes('BTCUSDT'));
  assert.ok(!data.symbols.includes('RELIANCE'));
});

test('Indian stock symbols cannot be sent to the Binance indicator adapter', async () => {
  const response = await fetch(`${baseUrl}/api/indicator/RELIANCE/15m`);
  const data = await response.json();
  assert.equal(response.status, 400);
  assert.equal(data.status, 'NO_TRADE');
});

test('Telegram publishing endpoint rejects missing and incorrect bearer tokens', async () => {
  const noToken = await fetch(`${baseUrl}/internal/publish/indicator`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ symbol: 'BTCUSDT', timeframe: '15m' })
  });
  assert.equal(noToken.status, 401);

  const wrongToken = await fetch(`${baseUrl}/internal/publish/indicator`, {
    method: 'POST',
    headers: { authorization: 'Bearer wrong-token', 'content-type': 'application/json' },
    body: JSON.stringify({ symbol: 'BTCUSDT', timeframe: '15m' })
  });
  assert.equal(wrongToken.status, 401);
});

test('authenticated publisher rejects unsupported markets without fetching external data', async () => {
  const response = await fetch(`${baseUrl}/internal/publish/indicator`, {
    method: 'POST',
    headers: { authorization: 'Bearer test-publish-token', 'content-type': 'application/json' },
    body: JSON.stringify({ symbol: 'RELIANCE', timeframe: '15m' })
  });
  const data = await response.json();
  assert.equal(response.status, 400);
  assert.equal(data.status, 'NO_TRADE');
});
