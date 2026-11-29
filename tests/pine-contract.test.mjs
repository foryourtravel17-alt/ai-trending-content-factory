import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const pine = await readFile(new URL('../bullseye.pine', import.meta.url), 'utf8');

test('Pine rule constants stay locked to the shared Bullseye contract', () => {
  for (const rule of [
    /const int leftBars = 3/,
    /const int rightBars = 3/,
    /const int atrLength = 14/,
    /const float clusterAtr = 0\.25/,
    /const int minTouches = 2/,
    /const float breakoutAtr = 0\.10/,
    /const int volumeLength = 20/,
    /const float volumeMultiple = 1\.5/,
    /const float stopAtr = 0\.20/,
    /const float targetRR = 2\.0/,
    /const int cooldownBars = 12/
  ]) assert.match(pine, rule);
  assert.doesNotMatch(pine, /input\.(?:int|float)\(/);
  assert.match(pine, /Reset Wilder ATR at the same 500-bar window boundary/);
  assert.match(pine, /atrSeedCount == atrLength/);
  assert.doesNotMatch(pine, /ta\.atr\(atrLength\)/);
});

test('Pine signals and alerts remain confirmed-bar only', () => {
  assert.match(pine, /if barstate\.isconfirmed and supportedTf/);
  assert.match(pine, /alert\(message, alert\.freq_once_per_bar_close\)/);
});
