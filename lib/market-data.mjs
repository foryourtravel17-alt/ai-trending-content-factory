/**
 * Provider-neutral market data boundary for Bullseye Theory.
 *
 * This module deliberately does not fetch data or infer redistribution rights.
 * A provider must supply explicit licence evidence before its candles can enter
 * a paid/private publishing workflow.
 */

export const REQUIRED_RIGHTS = Object.freeze([
  'automatedAccess',
  'storage',
  'derivedCharts',
  'commercialUse',
  'redistribution'
]);

export class MarketDataError extends Error {
  constructor(code, message) {
    super(message);
    this.name = 'MarketDataError';
    this.code = code;
  }
}

export function assertProviderRights(provider, instrument, channel = 'paid_telegram') {
  if (!provider || typeof provider !== 'object') {
    throw new MarketDataError('PROVIDER_MISSING', 'A documented market-data provider is required.');
  }
  const rights = provider.rights;
  if (!provider.name || !provider.licenceReference || !rights || typeof rights !== 'object') {
    throw new MarketDataError('LICENCE_EVIDENCE_MISSING', 'Provider name, licence reference and explicit rights are required.');
  }
  const missing = REQUIRED_RIGHTS.filter((right) => rights[right] !== true);
  if (missing.length) {
    throw new MarketDataError('LICENCE_RIGHTS_INSUFFICIENT', `Provider rights missing: ${missing.join(', ')}.`);
  }
  if (!Array.isArray(rights.channels) || !rights.channels.includes(channel)) {
    throw new MarketDataError('CHANNEL_NOT_LICENSED', `Provider is not documented as licensed for ${channel}.`);
  }
  if (!Array.isArray(rights.exchanges) || !rights.exchanges.includes(instrument?.exchange)) {
    throw new MarketDataError('EXCHANGE_NOT_LICENSED', 'Provider is not documented for this exchange.');
  }
  if (!Array.isArray(rights.segments) || !rights.segments.includes(instrument?.segment)) {
    throw new MarketDataError('SEGMENT_NOT_LICENSED', 'Provider is not documented for this market segment.');
  }
  return true;
}

export function validateMarketCandles(candles, {
  now = Date.now(),
  maxStalenessMs = 5 * 60 * 1000,
  intervalMs
} = {}) {
  if (!Array.isArray(candles) || candles.length < 40) {
    throw new MarketDataError('INSUFFICIENT_HISTORY', 'At least 40 completed candles are required.');
  }
  if (!Number.isFinite(now) || !Number.isFinite(maxStalenessMs) || maxStalenessMs < 0) {
    throw new MarketDataError('INVALID_VALIDATION_OPTIONS', 'Invalid market-data validation options.');
  }
  let previousTime = -Infinity;
  for (let i = 0; i < candles.length; i += 1) {
    const c = candles[i];
    const values = [c?.open, c?.high, c?.low, c?.close, c?.volume, c?.time];
    if (!values.every(Number.isFinite)) {
      throw new MarketDataError('INVALID_CANDLE', `Candle ${i} contains missing or non-finite fields.`);
    }
    if (c.time <= previousTime) {
      throw new MarketDataError('NON_CHRONOLOGICAL_DATA', 'Candles must be strictly chronological with no duplicates.');
    }
    if (c.low > c.high || c.low > Math.min(c.open, c.close)
      || c.high < Math.max(c.open, c.close) || c.volume < 0
      || c.low < 0 || c.open < 0 || c.high < 0 || c.close < 0) {
      throw new MarketDataError('INVALID_OHLC', `Candle ${i} violates OHLC or volume bounds.`);
    }
    if (Number.isFinite(intervalMs) && i > 0 && c.time - previousTime !== intervalMs) {
      throw new MarketDataError('CANDLE_GAP', `Missing or irregular candle interval before candle ${i}.`);
    }
    previousTime = c.time;
  }
  const latest = candles[candles.length - 1];
  if (latest.time > now) {
    throw new MarketDataError('FUTURE_CANDLE', 'Latest candle timestamp is in the future.');
  }
  if (now - latest.time > maxStalenessMs) {
    throw new MarketDataError('STALE_DATA', 'Latest market candle is stale.');
  }
  return { valid: true, count: candles.length, latestTime: latest.time };
}

/**
 * Gate data before it is handed to a chart, signal engine or publisher.
 * The caller must pass the actual instrument and the required delivery channel.
 */
export function prepareLicensedMarketData({ provider, instrument, candles, channel, validation }) {
  assertProviderRights(provider, instrument, channel);
  const result = validateMarketCandles(candles, validation);
  return Object.freeze({
    provider: provider.name,
    licenceReference: provider.licenceReference,
    instrument: Object.freeze({ ...instrument }),
    channel,
    validation: Object.freeze(result),
    candles: Object.freeze(candles.map((c) => Object.freeze({ ...c })))
  });
}
