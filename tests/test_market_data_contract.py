import unittest
from datetime import datetime, timezone, timedelta

from src.market_data_contract import (
    MarketDataContractError,
    ProviderPermissions,
    assert_provider_publishable,
    validate_ohlc_batch,
)


class MarketDataContractTests(unittest.TestCase):
    def setUp(self):
        self.permission = ProviderPermissions(
            provider="Example Licensed Vendor",
            source_url="https://data.example.test/api",
            licence_reference="terms-v1#redistribution",
            automated_access=True,
            storage=True,
            commercial_use=True,
            paid_redistribution=True,
            derived_charts=True,
            attribution_required=True,
            attribution_text="Data: Example Licensed Vendor",
            agreement_reference="agreement-123",
        )
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
        self.rows = [{
            "timestamp": (self.now - timedelta(minutes=5)).isoformat(),
            "open": 100, "high": 105, "low": 98, "close": 103, "volume": 1200,
        }]

    def test_explicit_rights_pass(self):
        assert_provider_publishable(self.permission)

    def test_missing_paid_redistribution_right_fails_closed(self):
        permission = ProviderPermissions(**{
            **self.permission.__dict__, "paid_redistribution": False,
        })
        with self.assertRaisesRegex(MarketDataContractError, "paid_redistribution"):
            assert_provider_publishable(permission)

    def test_missing_written_agreement_fails_closed(self):
        permission = ProviderPermissions(**{
            **self.permission.__dict__, "agreement_reference": "",
        })
        with self.assertRaisesRegex(MarketDataContractError, "agreement"):
            assert_provider_publishable(permission)

    def test_synthetic_fixture_never_publishable(self):
        permission = ProviderPermissions(**{
            **self.permission.__dict__, "synthetic": True,
        })
        with self.assertRaisesRegex(MarketDataContractError, "test-only"):
            assert_provider_publishable(permission)

    def test_valid_batch_has_provenance_hash(self):
        batch = validate_ohlc_batch(
            self.rows, permission=self.permission, instrument="NIFTY 50",
            exchange="NSE", interval="15m", retrieved_at=self.now.isoformat(),
        )
        self.assertEqual(batch.instrument, "NIFTY 50")
        self.assertEqual(len(batch.provenance_sha256), 64)
        self.assertEqual(len(batch.candles), 1)

    def test_stale_batch_rejected(self):
        old = (self.now - timedelta(hours=2)).isoformat()
        rows = [{**self.rows[0], "timestamp": old}]
        with self.assertRaisesRegex(MarketDataContractError, "stale"):
            validate_ohlc_batch(
                rows, permission=self.permission, instrument="NIFTY 50",
                exchange="NSE", interval="15m", retrieved_at=self.now.isoformat(),
            )

    def test_inconsistent_ohlc_rejected(self):
        rows = [{**self.rows[0], "high": 99}]
        with self.assertRaisesRegex(MarketDataContractError, "high is inconsistent"):
            validate_ohlc_batch(
                rows, permission=self.permission, instrument="NIFTY 50",
                exchange="NSE", interval="15m", retrieved_at=self.now.isoformat(),
            )

    def test_duplicate_timestamp_rejected(self):
        rows = self.rows + [dict(self.rows[0])]
        with self.assertRaisesRegex(MarketDataContractError, "duplicate"):
            validate_ohlc_batch(
                rows, permission=self.permission, instrument="NIFTY 50",
                exchange="NSE", interval="15m", retrieved_at=self.now.isoformat(),
            )


if __name__ == "__main__":
    unittest.main()
