import subprocess
import unittest
from pathlib import Path


HELPER = Path(__file__).resolve().parents[1] / "scripts" / "watchdog_alert_policy.sh"


def should_send(current: str, previous: str) -> bool:
    result = subprocess.run(
        [
            "bash",
            "-c",
            'source "$1"; should_send_watchdog_alert "$2" "$3"',
            "watchdog-policy-test",
            str(HELPER),
            current,
            previous,
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode not in (0, 1):
        raise AssertionError(f"watchdog helper failed: {result.stderr}")
    return result.returncode == 0


class WatchdogAlertPolicyTests(unittest.TestCase):
    def test_new_failure_after_success_alerts(self):
        self.assertTrue(should_send("failure", "success"))

    def test_repeated_failure_is_suppressed(self):
        self.assertFalse(should_send("failure", "failure"))

    def test_repeated_cancellation_is_suppressed(self):
        self.assertFalse(should_send("cancelled", "cancelled"))

    def test_failure_after_cancellation_alerts(self):
        self.assertTrue(should_send("failure", "cancelled"))

    def test_cancellation_after_failure_alerts(self):
        self.assertTrue(should_send("cancelled", "failure"))

    def test_non_actionable_current_status_never_alerts(self):
        self.assertFalse(should_send("success", "failure"))

    def test_status_comparison_is_case_insensitive(self):
        self.assertFalse(should_send("CANCELLED", "cancelled"))


if __name__ == "__main__":
    unittest.main()
