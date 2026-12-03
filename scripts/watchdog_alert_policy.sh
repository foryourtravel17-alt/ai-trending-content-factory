#!/usr/bin/env bash
# Return success only when this is a new actionable watchdog outcome.
# Repeated identical failures/cancellations are suppressed; a transition
# between failure and cancellation remains actionable.
should_send_watchdog_alert() {
  local current="${1:-}"
  local previous="${2:-}"
  current="${current,,}"
  previous="${previous,,}"

  case "$current" in
    failure|cancelled) ;;
    *) return 1 ;;
  esac

  [[ "$current" != "$previous" ]]
}
