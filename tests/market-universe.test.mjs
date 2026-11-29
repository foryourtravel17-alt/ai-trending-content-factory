import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const crypto = JSON.parse(await readFile(new URL('../config/crypto-watchlist.json', import.meta.url), 'utf8'));
const india = JSON.parse(await readFile(new URL('../config/india-watchlist.json', import.meta.url), 'utf8'));

test('Binance chart allowlist contains only configured crypto pairs', () => {
  assert.equal(crypto.provider, 'Binance Spot public klines API');
  assert.ok(crypto.symbols.includes('BTCUSDT'));
  assert.ok(crypto.symbols.includes('ETHUSDT'));
  assert.ok(crypto.symbols.every((symbol) => /^[A-Z0-9]{3,20}$/.test(symbol)));
  assert.ok(!crypto.symbols.includes('RELIANCE'));
  assert.ok(!crypto.symbols.includes('NIFTY'));
});

test('Indian equity pilot symbols are not routed to the Binance adapter', () => {
  assert.equal(india.exchange, 'NSE');
  assert.equal(india.segment, 'CASH');
  assert.equal(india.status, 'PILOT_UNIVERSE_ONLY');
  assert.equal(india.instruments.length, 10);
  assert.ok(india.instruments.some((item) => item.symbol === 'RELIANCE'));
  assert.ok(india.instruments.every((item) => !crypto.symbols.includes(item.symbol)));
});
