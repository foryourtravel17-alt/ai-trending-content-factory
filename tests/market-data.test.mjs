import test from 'node:test';
import assert from 'node:assert/strict';
import {
  assertProviderRights,
  validateMarketCandles,
  prepareLicensedMarketData,
  MarketDataError
} from '../lib/market-data.mjs';

const instrument = { exchange: 'NSE', segment: 'CASH', symbol: 'RELIANCE' };
const provider = {
  name: 'Test Licensed Provider',
  licenceReference: 'TEST-LICENCE-001',
  rights: {
    automatedAccess: true,
    storage: true,
    derivedCharts: true,
    commercialUse: true,
    redistribution: true,
    channels: ['paid_telegram'],
    exchanges: ['NSE'],
    segments: ['CASH']
  }
};
const candles = Array.from({ length: 40 }, (_, i) => ({
  time: 1_800_000_000_000 + i * 60_000,
  open: 100 + i,
  high: 102 + i,
  low: 99 + i,
  close: 101 + i,
  volume: 1000 + i
}));

function expectCode(fn, code) {
  assert.throws(fn, (error) => error instanceof MarketDataError && error.code === code);
}

test('paid distribution fails closed when provider licence evidence is absent', () => {
  expectCode(() => assertProviderRights(null, instrument), 'PROVIDER_MISSING');
  expectCode(() => assertProviderRights({ name: 'Free API' }, instrument), 'LICENCE_EVIDENCE_MISSING');
});

test('paid distribution rejects missing commercial or redistribution rights', () => {
  const restricted = structuredClone(provider);
  restricted.rights.redistribution = false;
  expectCode(() => assertProviderRights(restricted, instrument), 'LICENCE_RIGHTS_INSUFFICIENT');
});

test('paid distribution rejects unlicensed channel, exchange and segment', () => {
  expectCode(() => assertProviderRights(provider, instrument, 'public_website'), 'CHANNEL_NOT_LICENSED');
  expectCode(() => assertProviderRights({ ...provider, rights: { ...provider.rights, exchanges: ['BSE'] } }, instrument), 'EXCHANGE_NOT_LICENSED');
  expectCode(() => assertProviderRights({ ...provider, rights: { ...provider.rights, segments: ['FO'] } }, instrument), 'SEGMENT_NOT_LICENSED');
});

test('validates chronological completed OHLC candles and rejects duplicates', () => {
  assert.equal(validateMarketCandles(candles, { now: candles.at(-1).time, maxStalenessMs: 0, intervalMs: 60_000 }).valid, true);
  const duplicate = candles.map((c) => ({ ...c }));
  duplicate[20].time = duplicate[19].time;
  expectCode(() => validateMarketCandles(duplicate, { now: candles.at(-1).time }), 'NON_CHRONOLOGICAL_DATA');
});

test('rejects malformed OHLC, gaps, stale and future data', () => {
  const malformed = candles.map((c) => ({ ...c }));
  malformed[10].high = malformed[10].low - 1;
  expectCode(() => validateMarketCandles(malformed, { now: candles.at(-1).time }), 'INVALID_OHLC');

  const gap = candles.map((c) => ({ ...c }));
  gap[15].time += 1;
  expectCode(() => validateMarketCandles(gap, { now: candles.at(-1).time, intervalMs: 60_000 }), 'CANDLE_GAP');

  expectCode(() => validateMarketCandles(candles, { now: candles.at(-1).time + 10_000, maxStalenessMs: 1 }), 'STALE_DATA');
  expectCode(() => validateMarketCandles(candles, { now: candles.at(-1).time - 1 }), 'FUTURE_CANDLE');
});

test('prepares a frozen, provenance-bearing licensed data packet', () => {
  const packet = prepareLicensedMarketData({
    provider, instrument, candles, channel: 'paid_telegram',
    validation: { now: candles.at(-1).time, maxStalenessMs: 0, intervalMs: 60_000 }
  });
  assert.equal(packet.provider, provider.name);
  assert.equal(packet.instrument.symbol, 'RELIANCE');
  assert.equal(packet.validation.count, 40);
  assert.equal(Object.isFrozen(packet.candles), true);
  expectCode(() => prepareLicensedMarketData({
    provider: { ...provider, rights: { ...provider.rights, commercialUse: false } },
    instrument, candles, channel: 'paid_telegram',
    validation: { now: candles.at(-1).time, maxStalenessMs: 0 }
  }), 'LICENCE_RIGHTS_INSUFFICIENT');
});
