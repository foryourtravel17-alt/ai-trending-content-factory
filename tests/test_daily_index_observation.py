"""Offline tests for the daily NIFTY/BANKNIFTY SMA20 + volume-spike screen."""
import unittest
import numpy as np
import pandas as pd
from scripts.daily_index_observation import add_daily_indicators, make_daily_signal, format_signal


def breakout_frame(volume_last=2200.0):
    count = 50
    index = pd.date_range("2026-09-01", periods=count, freq="B", tz="Asia/Kolkata")
    close = np.linspace(100.0, 105.0, count)
    close[-1] = 108.0
    high, low = close + 0.25, close - 0.25
    volume = np.full(count, 1000.0)
    volume[-1] = volume_last
    raw = pd.DataFrame({
        "Open": close - 0.1, "High": high, "Low": low,
        "Close": close, "Volume": volume,
    }, index=index)
    return add_daily_indicators(raw)


class DailyIndexSignalTests(unittest.TestCase):
    def test_breakout_requires_sma20_and_volume_spike(self):
        signal = make_daily_signal("^NSEI", "NIFTY 50", breakout_frame())
        self.assertIsNotNone(signal)
        self.assertEqual(signal["setup_type"], "Breakout")
        self.assertEqual(signal["direction"], "LONG")
        self.assertGreater(signal["entry"], signal["sma20"])
        self.assertGreaterEqual(signal["volume_ratio"], 1.5)
        self.assertAlmostEqual(signal["rr_tp2"], 2.0)
        self.assertLess(signal["stop_loss"], signal["entry"])
        self.assertGreater(signal["tp2"], signal["tp1"])

    def test_signal_cta_prioritizes_course_not_unlaunched_premium_alerts(self):
        signal = make_daily_signal("^NSEI", "NIFTY 50", breakout_frame())
        message = format_signal(signal, {"view": "Illustrative trend observation"})
        self.assertIn("Bullseye Theory course (₹999)", message)
        self.assertNotIn("Explore Bullseye Theory Premium", message)

    def test_zero_volume_never_creates_a_signal(self):
        self.assertIsNone(make_daily_signal("^NSEBANK", "BANK NIFTY", breakout_frame(0)))

    def test_volume_below_threshold_never_creates_a_signal(self):
        self.assertIsNone(make_daily_signal("^NSEI", "NIFTY 50", breakout_frame(1400)))

    def test_price_below_sma_is_skipped(self):
        frame = breakout_frame()
        frame.loc[frame.index[-1], "Close"] = float(frame["SMA20"].iloc[-1]) - 1
        refreshed = add_daily_indicators(frame[["Open", "High", "Low", "Close", "Volume"]])
        self.assertIsNone(make_daily_signal("^NSEI", "NIFTY 50", refreshed))


if __name__ == "__main__":
    unittest.main()
