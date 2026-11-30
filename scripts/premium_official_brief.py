#!/usr/bin/env python3
"""Publish original research alerts from official SEBI, RBI and NSE RSS feeds.

Only RSS headlines, source links and publication timestamps are consumed. The
script does not scrape filing pages or fetch/redistribute market-price data.
"""
from __future__ import annotations

import email.utils
import hashlib
import json
import logging
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import urlparse

# When executed as `python scripts/premium_official_brief.py`, Python places
# the scripts/ directory (not the repository root) on sys.path. Add the repo
# root so the sibling `agents` package is importable in GitHub Actions.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
import xml.etree.ElementTree as ET

import requests

from agents.premium_brief_card import render_official_brief

LOG = logging.getLogger("premium_official_brief")
STATE_PATH = Path(os.getenv("PREMIUM_BRIEF_STATE", "data/premium_official_brief_state.json"))
NSE_HOSTS = {"nsearchives.nseindia.com", "archives.nseindia.com", "www.nseindia.com", "nseindia.com"}
FEEDS = (
    ("SEBI", "https://www.sebi.gov.in/sebirss.xml", {"sebi.gov.in", "www.sebi.gov.in"}),
    ("RBI", "https://rbi.org.in/pressreleases_rss.xml", {"rbi.org.in", "www.rbi.org.in"}),
    ("NSE Announcements", "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml", NSE_HOSTS),
    ("NSE Financial Results", "https://nsearchives.nseindia.com/content/RSS/Financial_Results.xml", NSE_HOSTS),
    ("NSE Board Meetings", "https://nsearchives.nseindia.com/content/RSS/Board_Meetings.xml", NSE_HOSTS),
    ("NSE Corporate Actions", "https://nsearchives.nseindia.com/content/RSS/Corporate_action.xml", NSE_HOSTS),
    ("NSE Circulars", "https://nsearchives.nseindia.com/content/RSS/Circulars.xml", NSE_HOSTS),
    ("NSE Shareholding Patterns", "https://nsearchives.nseindia.com/content/RSS/Shareholding_Pattern.xml", NSE_HOSTS),
    ("NSE Annual Reports", "https://nsearchives.nseindia.com/content/RSS/Annual_Reports.xml", NSE_HOSTS),
)
SOURCE_PRIORITY = {
    "NSE Financial Results": 8, "NSE Corporate Actions": 7,
    "NSE Circulars": 7, "NSE Shareholding Patterns": 6,
    "NSE Board Meetings": 5, "NSE Annual Reports": 4,
    "SEBI": 4, "RBI": 4, "NSE Announcements": 2,
}
MARKET_TERMS = (
    "market", "securities", "stock", "exchange", "invest", "investor", "capital",
    "bank", "monetary", "inflation", "repo", "liquidity", "forex", "foreign exchange",
    "derivative", "mutual fund", "ipo", "listed", "corporate governance", "trading",
    "financial", "bond", "payment", "nbfc", "fpi", "fii", "dii", "commodity",
)
MAX_AGE_HOURS = 72
MAX_ITEMS_PER_RUN = 2
MAX_ITEMS_PER_DAY = 7
IST = ZoneInfo('Asia/Kolkata')


def _text(parent: ET.Element, names: tuple[str, ...]) -> str:
    for name in names:
        found = parent.find(name)
        if found is not None and found.text:
            return found.text.strip()
    return ""


def _parse_date(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def _entry_link(entry: ET.Element) -> str:
    link = _text(entry, ("link", "{http://www.w3.org/2005/Atom}link"))
    if link:
        return link
    atom_link = entry.find("{http://www.w3.org/2005/Atom}link")
    return str(atom_link.attrib.get("href", "")).strip() if atom_link is not None else ""


def parse_feed(xml_bytes: bytes, source: str, allowed_hosts: set[str],
               now: datetime | None = None) -> list[dict]:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    root = ET.fromstring(xml_bytes)
    entries = root.findall(".//item")
    if not entries:
        entries = root.findall(".//{http://www.w3.org/2005/Atom}entry")
    output = []
    for entry in entries:
        title = _text(entry, ("title", "{http://www.w3.org/2005/Atom}title"))
        link = _entry_link(entry)
        date_text = _text(entry, ("pubDate", "published", "updated",
                                  "{http://www.w3.org/2005/Atom}published",
                                  "{http://www.w3.org/2005/Atom}updated"))
        published = _parse_date(date_text)
        parsed = urlparse(link)
        if not title or not published or parsed.scheme != "https" or parsed.hostname not in allowed_hosts:
            continue
        age = (now - published).total_seconds()
        if age < -300 or age > MAX_AGE_HOURS * 3600:
            continue
        if source == "RBI" and not any(term in title.lower() for term in MARKET_TERMS):
            continue
        key = hashlib.sha256(link.encode("utf-8")).hexdigest()
        output.append({
            "id": key, "source": source, "title": re.sub(r"\s+", " ", title).strip()[:220],
            "url": link, "published_at": published.isoformat(),
            "published_label": published.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST"),
        })
    return sorted(output, key=lambda item: item["published_at"], reverse=True)


def select_candidates(fresh: list[dict], state: dict, now: datetime | None = None) -> list[dict]:
    """Enforce a daily ceiling of seven official alerts, counting ambiguous sends."""
    today = (now or datetime.now(timezone.utc)).astimezone(IST).date()
    used = 0
    for record in state.get("items", {}).values():
        if record.get("status") not in {"published", "unknown", "sending"}:
            continue
        stamp = record.get("published_at_utc") or record.get("started_at")
        parsed = _parse_date(str(stamp or ""))
        if parsed and parsed.astimezone(IST).date() == today:
            used += 1
    remaining = max(0, MAX_ITEMS_PER_DAY - used)
    return fresh[:min(MAX_ITEMS_PER_RUN, remaining)]


def fetch_items(now: datetime | None = None) -> list[dict]:
    all_items: list[dict] = []
    headers = {"User-Agent": "BullseyeTheoryOfficialBrief/1.0 (+https://github.com/foryourtravel17-alt/ai-trending-content-factory)"}
    successful_feeds = 0
    nse_permission = os.getenv("NSE_RSS_PREMIUM_REUSE_APPROVED", "false").strip().lower() in {"1", "true", "yes"}
    for source, url, hosts in FEEDS:
        if source.startswith("NSE ") and not nse_permission:
            LOG.info("Feed %s skipped: written NSE permission for automated/paid-channel use is not recorded", source)
            continue
        try:
            response = requests.get(url, headers=headers, timeout=20)
            response.raise_for_status()
            feed_items = parse_feed(response.content, source, hosts, now=now)
            successful_feeds += 1
            all_items.extend(feed_items)
            LOG.info("Feed %s: %d eligible items", source, len(feed_items))
        except (requests.RequestException, ET.ParseError, ValueError) as exc:
            LOG.warning("Feed %s unavailable (%s); continuing with other official feeds", source, type(exc).__name__)
    if successful_feeds == 0:
        raise RuntimeError("All official research feeds failed; no publishing permitted")
    unique = {item["id"]: item for item in all_items}
    return sorted(
        unique.values(),
        key=lambda item: (SOURCE_PRIORITY.get(item["source"], 0), item["published_at"]),
        reverse=True,
    )


def build_context(item: dict) -> str:
    title = item["title"].lower()
    if item["source"].startswith("NSE "):
        if item["source"] == "NSE Financial Results":
            return ("Company-reported financial results: review revenue, profitability, margins, cash flow, "
                    "debt and management commentary against prior periods. This headline alone is not a valuation "
                    "or buy/sell conclusion.")
        if item["source"] == "NSE Corporate Actions":
            return ("Company-reported corporate action: verify the board approval, record date, ex-date, "
                    "ratio and eligibility conditions in the primary filing. No price outcome is assumed.")
        if item["source"] == "NSE Shareholding Patterns":
            return ("Company-reported shareholding disclosure: compare promoter, public and institutional "
                    "holdings with prior quarters and check the filing's reporting period. No directional signal is inferred.")
        if item["source"] == "NSE Board Meetings":
            return ("Board-meeting notice: distinguish the announced agenda from any decision not yet taken. "
                    "Wait for the outcome filing before drawing conclusions.")
        if item["source"] == "NSE Circulars":
            return ("Official exchange circular: check the affected segment, entities, implementation date "
                    "and operational requirements in the original notice.")
        if item["source"] == "NSE Annual Reports":
            return ("Company annual-report filing: examine audited statements, notes, auditor observations, "
                    "risk disclosures and governance details; do not infer performance from the filing title.")
        return ("Official NSE corporate filing alert. Open the primary disclosure, verify the reporting period "
                "and distinguish company-reported facts from Bullseye analysis.")
    if item["source"] == "RBI":
        if any(word in title for word in ("repo", "monetary policy", "liquidity", "inflation", "rate")):
            return ("This is an official central-bank update. Check the release for the exact policy scope, "
                    "effective date and affected facilities. It does not, by itself, establish a market direction.")
        if any(word in title for word in ("forex", "foreign exchange", "currency", "rupee")):
            return ("This is an official update relevant to the financial system or foreign-exchange framework. "
                    "Read the source for applicability; no price reaction is assumed.")
        return ("This is an official RBI communication. We are highlighting the primary source, "
                "not inferring an equity-market signal from the headline alone.")
    if any(word in title for word in ("circular", "regulation", "framework", "consultation", "governance")):
        return ("This is an official securities-market regulatory update. Check the source for scope, "
                "affected entities and effective dates before drawing conclusions.")
    if any(word in title for word in ("investor", "fraud", "warning", "caution", "advisory")):
        return ("This is an official investor-protection communication. Verify the notice and follow "
                "the stated safeguards; it is not a stock recommendation.")
    return ("This is an official SEBI communication. Read the original notice for full details, "
            "applicability and timelines; no market direction is inferred.")


def load_state() -> dict:
    if not STATE_PATH.exists():
        return {"items": {}}
    try:
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        if not isinstance(state, dict) or not isinstance(state.get("items"), dict):
            raise ValueError("invalid state shape")
        return state
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError(f"Cannot safely read Premium brief state: {exc}") from exc


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(STATE_PATH)


def _telegram_photo(token: str, chat_id: str, photo_path: Path, caption: str) -> dict:
    with photo_path.open("rb") as photo:
        response = requests.post(
            f"https://api.telegram.org/bot{token}/sendPhoto",
            data={"chat_id": chat_id, "caption": caption},
            files={"photo": (photo_path.name, photo, "image/png")},
            timeout=(15, 45),
        )
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise ValueError(f"Telegram rejected sendPhoto: {payload.get('description', 'unknown error')}")
    return payload.get("result", {})


def main() -> int:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    dry_run = os.getenv("DRY_RUN", "true").strip().lower() not in {"0", "false", "no"}
    enabled = os.getenv("PREMIUM_OFFICIAL_BRIEF_AUTOPUBLISH", "false").strip().lower() in {"1", "true", "yes"}
    items = fetch_items()
    state = load_state()
    # A previously reserved send may have been interrupted after Telegram accepted it.
    # Never resend it automatically; reconcile manually from the Telegram channel.
    for item_id, record in state["items"].items():
        if record.get("status") == "sending":
            record["status"] = "unknown"
            record["note"] = "Previous run ended during delivery; do not auto-retry."
    fresh = [item for item in items if item["id"] not in state["items"]]
    selected = select_candidates(fresh, state)
    print(f"Official feed items={len(items)} new={len(fresh)} selected={len(selected)} daily_cap={MAX_ITEMS_PER_DAY} dry_run={dry_run}")
    if not selected:
        save_state(state)
        print("No eligible new official-source item or the daily publishing cap has been reached; no post sent.")
        return 0

    if dry_run:
        for item in selected:
            print(f"PREVIEW [{item['source']}] {item['title']} | {item['url']}")
            print(build_context(item))
        return 0
    if not enabled:
        print("SAFE STOP: PREMIUM_OFFICIAL_BRIEF_AUTOPUBLISH is not enabled.", file=sys.stderr)
        return 3

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("PREMIUM_TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("CONFIG ERROR: Premium Telegram credentials are missing.", file=sys.stderr)
        return 2

    errors = 0
    for item in selected:
        context = build_context(item)
        caption = (
            f"🎯 BULLSEYE THEORY | INDIA MARKET BRIEF\n"
            f"{item['source']} • {item['published_label']}\n\n"
            f"{item['title']}\n\n"
            f"Bullseye Context: {context}\n\n"
            f"Primary source: {item['url']}\n"
            "Educational information only — not investment advice."
        )
        state["items"][item["id"]] = {
            "status": "sending", "source": item["source"], "url": item["url"],
            "published_at": item["published_at"], "title": item["title"],
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        save_state(state)
        try:
            with tempfile.TemporaryDirectory(prefix="bullseye-brief-") as tmp:
                image_path = render_official_brief({**item, "context": context}, Path(tmp) / "brief.png")
                result = _telegram_photo(token, chat_id, image_path, caption[:1000])
            state["items"][item["id"]].update({
                "status": "published", "telegram_message_id": result.get("message_id"),
                "published_at_utc": datetime.now(timezone.utc).isoformat(),
            })
            print(f"PUBLISHED source={item['source']} message_id={result.get('message_id')}")
        except requests.Timeout as exc:
            state["items"][item["id"]].update({
                "status": "unknown", "note": f"Delivery timeout ({type(exc).__name__}); manual reconciliation required."
            })
            errors += 1
        except requests.RequestException as exc:
            # Network failures can occur after Telegram has accepted the upload.
            state["items"][item["id"]].update({
                "status": "unknown", "note": f"Network outcome ambiguous ({type(exc).__name__}); manual reconciliation required."
            })
            errors += 1
        except Exception as exc:
            state["items"][item["id"]].update({
                "status": "failed", "note": f"Delivery/render rejected ({type(exc).__name__}); not auto-retried."
            })
            errors += 1
        save_state(state)
    # Bound the state file while retaining newest records for dedupe.
    if len(state["items"]) > 1000:
        ordered = sorted(state["items"].items(), key=lambda pair: pair[1].get("started_at", pair[1].get("published_at_utc", "")), reverse=True)
        state["items"] = dict(ordered[:1000])
        save_state(state)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
